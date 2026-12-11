# -*- coding: utf-8 -*-
"""
P0/P1 缺口补齐：凭证复制/断号重排/打印载荷、
科目·凭证·对账单 Excel 导入、固资折旧明细。
"""
from __future__ import annotations

import io
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Optional

import openpyxl
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from common.utils.excel_utils import dict_to_excel
from core.erp.finance_audit_service import record as audit
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import (
    AccountBook,
    AccountSubject,
    BankStatementLine,
    FixedAsset,
    Voucher,
    VoucherAttachment,
    VoucherEntry,
)
from core.erp.ledger_service import (
    create_voucher,
    next_voucher_number,
)
from core.erp.money_utils import to_money
from core.erp.number_service import DocumentNumberSequence


def _parse_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or '').strip()
    if not text:
        raise ValueError('日期为空')
    for fmt in ('%Y-%m-%d', '%Y/%m/%d', '%Y.%m.%d', '%Y%m%d'):
        try:
            return datetime.strptime(text[:10] if len(text) >= 8 else text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f'无法解析日期: {value}')


def _money(value) -> Decimal:
    if value is None or value == '':
        return Decimal('0')
    try:
        return to_money(value)
    except (InvalidOperation, TypeError, ValueError):
        return to_money(str(value).replace(',', '').strip() or 0)


def _sheet_rows(file_bytes: bytes) -> list[dict]:
    wb = openpyxl.load_workbook(filename=io.BytesIO(file_bytes), data_only=True)
    ws = wb.active
    headers = [str(c.value).strip() if c.value is not None else '' for c in next(ws.iter_rows(min_row=1, max_row=1))]
    rows = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        if not any(v not in (None, '') for v in row):
            continue
        item = {}
        for i, h in enumerate(headers):
            if not h:
                continue
            item[h] = row[i] if i < len(row) else None
        rows.append(item)
    return rows


def _col(row: dict, *names):
    for n in names:
        if n in row and row[n] not in (None, ''):
            return row[n]
        for k, v in row.items():
            if str(k).strip() == n and v not in (None, ''):
                return v
    return None


@transaction.atomic
def copy_voucher(
    voucher: Voucher,
    *,
    creator=None,
    request=None,
    voucher_date: Optional[date] = None,
) -> Voucher:
    """复制凭证为新草稿（新号）。"""
    book = voucher.book or ensure_default_book()
    target_date = voucher_date or voucher.voucher_date or date.today()
    entries = []
    for row in voucher.entries.select_related('subject').order_by('line_no'):
        entries.append(
            {
                'subject': row.subject,
                'debit_amount': row.debit_amount,
                'credit_amount': row.credit_amount,
                'summary': row.summary or voucher.summary,
                'aux_customer_id': row.aux_customer_id,
                'aux_customer_name': row.aux_customer_name,
                'aux_supplier_id': row.aux_supplier_id,
                'aux_supplier_name': row.aux_supplier_name,
                'aux_dept_id': row.aux_dept_id,
                'aux_dept_name': row.aux_dept_name,
                'aux_employee_id': row.aux_employee_id,
                'aux_employee_name': row.aux_employee_name,
                'aux_project_id': row.aux_project_id,
                'aux_project_name': row.aux_project_name,
                'aux_inventory_id': row.aux_inventory_id,
                'aux_inventory_name': row.aux_inventory_name,
                'cash_flow_item': row.cash_flow_item,
                'quantity': row.quantity,
                'unit_price': row.unit_price,
            }
        )
    copied = create_voucher(
        voucher_date=target_date,
        summary=f'复制自 {voucher.number}' + (f' · {voucher.summary}' if voucher.summary else ''),
        entries=entries,
        source_type='manual',
        status='draft',
        remark=voucher.remark or '',
        creator=creator,
        book=book,
        voucher_word=voucher.voucher_word or '记',
        attachment_count=0,
        auto_post=False,
        request=request,
    )
    audit(
        biz_type='voucher',
        action='create',
        biz_id=str(copied.id),
        biz_number=copied.number,
        book=book,
        request=request,
        remark=f'复制凭证 {voucher.number} → {copied.number}',
    )
    return copied


@transaction.atomic
def renumber_vouchers(
    *,
    book: AccountBook,
    year: int,
    month: int,
    voucher_word: str = '记',
    request=None,
) -> dict:
    """
    断号整理：按日期+创建时间重排同月同凭证字编号，并同步序列。
    仅处理非作废凭证；已过账凭证改号不改分录金额。
    """
    word = voucher_word or '记'
    prefix = f'{word}-{year}{month:02d}-'
    qs = (
        Voucher.objects.select_for_update()
        .filter(book=book, voucher_date__year=year, voucher_date__month=month, voucher_word=word)
        .exclude(status='void')
        .order_by('voucher_date', 'sys_create_datetime', 'id')
    )
    vouchers = list(qs)
    changed = []
    for idx, v in enumerate(vouchers, start=1):
        new_number = f'{prefix}{str(idx).zfill(4)}'
        if v.number != new_number:
            old = v.number
            v.number = new_number
            v.save(update_fields=['number', 'sys_update_datetime'])
            changed.append({'id': str(v.id), 'from': old, 'to': new_number})
    seq_key = f'Voucher:{book.id}:{prefix}'
    seq, _ = DocumentNumberSequence.objects.select_for_update().get_or_create(
        key=seq_key,
        defaults={'prefix': prefix, 'last_value': len(vouchers), 'pad_width': 4},
    )
    seq.last_value = len(vouchers)
    seq.pad_width = max(seq.pad_width or 4, 4)
    seq.save(update_fields=['last_value', 'pad_width', 'sys_update_datetime'])
    audit(
        biz_type='voucher',
        action='update',
        biz_id='',
        biz_number=prefix,
        book=book,
        period_year=year,
        period_month=month,
        request=request,
        remark=f'断号整理 {prefix}* 共 {len(vouchers)} 张，改号 {len(changed)} 张',
    )
    return {
        'prefix': prefix,
        'total': len(vouchers),
        'changed': len(changed),
        'items': changed[:200],
    }


def _amount_to_cn(amount) -> str:
    """人民币金额大写（套打用）。"""
    digits = '零壹贰叁肆伍陆柒捌玖'
    units = ['', '拾', '佰', '仟']
    sections = ['', '万', '亿']
    val = to_money(amount)
    if val < 0:
        return '负' + _amount_to_cn(-val)
    yuan = int(val)
    fen = int(round((val - yuan) * 100))
    if yuan == 0 and fen == 0:
        return '零元整'

    def _sec_to_cn(sec: int) -> str:
        if sec == 0:
            return ''
        out = ''
        zero_pending = False
        started = False
        for i in range(3, -1, -1):
            d = (sec // (10 ** i)) % 10
            if d == 0:
                if started:
                    zero_pending = True
                continue
            if zero_pending:
                out += '零'
                zero_pending = False
            out += digits[d] + units[i]
            started = True
        return out

    parts = []
    n = yuan
    sec_idx = 0
    zero_gap = False
    while True:
        sec = n % 10000
        n //= 10000
        if sec:
            piece = _sec_to_cn(sec) + sections[sec_idx]
            if zero_gap and parts:
                parts.append('零')
            parts.append(piece)
            zero_gap = False
        else:
            if n > 0 and parts:
                zero_gap = True
        sec_idx += 1
        if n == 0 or sec_idx > 2:
            break
    cn = ''.join(reversed(parts)) or '零'
    result = cn + '元'
    if fen == 0:
        return result + '整'
    jiao, f = fen // 10, fen % 10
    if jiao:
        result += digits[jiao] + '角'
    elif f:
        result += '零'
    if f:
        result += digits[f] + '分'
    return result


def voucher_print_payload(voucher: Voucher) -> dict:
    """凭证套打/浏览器打印用结构化数据。"""
    entries = []
    for row in voucher.entries.select_related('subject').order_by('line_no'):
        aux_bits = [
            row.aux_customer_name,
            row.aux_supplier_name,
            row.aux_dept_name,
            row.aux_employee_name,
            row.aux_project_name,
            row.aux_inventory_name,
        ]
        aux_label = ' / '.join([x for x in aux_bits if x])
        entries.append(
            {
                'line_no': row.line_no,
                'summary': row.summary or voucher.summary or '',
                'subject_code': row.subject.code if row.subject_id else '',
                'subject_name': row.subject.name if row.subject_id else '',
                'subject_full': (
                    f'{row.subject.code} {row.subject.name}' if row.subject_id else ''
                )
                + (f' [{aux_label}]' if aux_label else ''),
                'debit_amount': str(to_money(row.debit_amount)),
                'credit_amount': str(to_money(row.credit_amount)),
                'aux_customer_name': row.aux_customer_name or '',
                'aux_supplier_name': row.aux_supplier_name or '',
                'aux_dept_name': row.aux_dept_name or '',
                'aux_project_name': row.aux_project_name or '',
                'aux_label': aux_label,
            }
        )
    # 套打最少 5 行空行，便于对齐纸质凭证
    while len(entries) < 5:
        entries.append(
            {
                'line_no': len(entries) + 1,
                'summary': '',
                'subject_code': '',
                'subject_name': '',
                'subject_full': '',
                'debit_amount': '',
                'credit_amount': '',
                'aux_customer_name': '',
                'aux_supplier_name': '',
                'aux_dept_name': '',
                'aux_project_name': '',
                'aux_label': '',
            }
        )
    total_debit = to_money(voucher.total_debit)
    return {
        'id': str(voucher.id),
        'number': voucher.number,
        'voucher_word': voucher.voucher_word,
        'voucher_date': voucher.voucher_date.isoformat() if voucher.voucher_date else '',
        'summary': voucher.summary or '',
        'status': voucher.status,
        'status_display': voucher.get_status_display() if hasattr(voucher, 'get_status_display') else voucher.status,
        'total_debit': str(total_debit),
        'total_credit': str(to_money(voucher.total_credit)),
        'total_debit_cn': _amount_to_cn(total_debit),
        'attachment_count': voucher.attachment_count or 0,
        'book_name': voucher.book.name if voucher.book_id else '',
        'company_name': getattr(voucher.book, 'company_name', '') if voucher.book_id else '',
        'prepared_by': getattr(voucher.sys_creator, 'name', None)
        or getattr(voucher.sys_creator, 'username', '')
        or '',
        'approved_by': voucher.approved_by or '',
        'posted_by': voucher.posted_by or '',
        'printed_at': timezone.now().strftime('%Y-%m-%d %H:%M'),
        'template': 'cn_voucher_a4',
        'entries': entries,
    }


def import_subjects_excel(file_bytes: bytes, *, book: AccountBook) -> dict:
    rows = _sheet_rows(file_bytes)
    ok, errors = 0, []
    for i, row in enumerate(rows, start=2):
        code = str(_col(row, '科目编码', 'code', '编码') or '').strip()
        name = str(_col(row, '科目名称', 'name', '名称') or '').strip()
        if not code or not name:
            errors.append({'row': i, 'message': '科目编码/名称必填'})
            continue
        stype = str(_col(row, '科目类型', 'subject_type', '类型') or 'asset').strip()
        direction = str(_col(row, '余额方向', 'balance_direction', '方向') or 'debit').strip()
        type_map = {
            '资产': 'asset',
            '负债': 'liability',
            '权益': 'equity',
            '成本': 'cost',
            '损益': 'expense',
            '收入': 'income',
            '费用': 'expense',
        }
        dir_map = {'借': 'debit', '贷': 'credit'}
        stype = type_map.get(stype, stype if stype in type_map.values() else 'asset')
        direction = dir_map.get(direction, direction if direction in ('debit', 'credit') else 'debit')
        parent_code = str(_col(row, '上级编码', 'parent_code') or '').strip()
        parent = None
        if parent_code:
            parent = AccountSubject.objects.filter(book=book, code=parent_code).first()
        obj, created = AccountSubject.objects.update_or_create(
            book=book,
            code=code,
            defaults={
                'name': name,
                'subject_type': stype,
                'balance_direction': direction,
                'parent': parent,
                'level': (parent.level + 1) if parent else 1,
                'is_leaf': True,
                'is_enabled': True,
            },
        )
        if parent and parent.is_leaf:
            parent.is_leaf = False
            parent.save(update_fields=['is_leaf', 'sys_update_datetime'])
        ok += 1
    return {'success_count': ok, 'error_count': len(errors), 'errors': errors[:50]}


def _build_name_resolvers(book: AccountBook) -> dict:
    """S110：一次导入内共享的名称→对象解析缓存。

    按维度建立「名称/编码 → 实例」映射；重名主数据不进缓存，
    使用到时按名称精确查询报「重名需用编码」——绝不伪造 ID 兜底。
    """
    from core.dept.dept_model import Dept
    from core.erp.base_model import Client, Supplier
    from core.erp.goods_model import Goods
    from core.hr.employee_model import Employee
    from core.erp.ledger_model import AccountingProject

    resolvers: dict[str, dict] = {'customer': {}, 'supplier': {}, 'dept': {},
                                  'employee': {}, 'project': {}, 'inventory': {}}

    def _index(model, *, filters, fields):
        table: dict[str, object] = {}
        multi: set[str] = set()
        for obj in model.objects.filter(is_deleted=False, **filters):
            for f in fields:
                key = str(getattr(obj, f, '') or '').strip()
                if not key:
                    continue
                if key in table and table[key] is not obj:
                    multi.add(key)
                else:
                    table.setdefault(key, obj)
        for k in multi:
            table.pop(k, None)
        return table, multi

    resolvers['customer'], resolvers['customer_multi'] = _index(
        Client, filters={'is_active': True}, fields=('name', 'number')
    )
    resolvers['supplier'], resolvers['supplier_multi'] = _index(
        Supplier, filters={'is_active': True}, fields=('name', 'number')
    )
    resolvers['dept'], resolvers['dept_multi'] = _index(
        Dept, filters={'status': True}, fields=('name', 'code')
    )
    resolvers['employee'], resolvers['employee_multi'] = _index(
        Employee, filters={'status__in': ['active', 'probation']},
        fields=('name', 'code'),
    )
    resolvers['project'], resolvers['project_multi'] = _index(
        AccountingProject, filters={'book': book, 'is_enabled': True},
        fields=('name', 'code'),
    )
    resolvers['inventory'], resolvers['inventory_multi'] = _index(
        Goods, filters={}, fields=('name', 'number')
    )
    return resolvers


def _resolve_dimension_id(resolvers: dict, key: str, raw: str):
    """名称或编码 → 主数据实例；不存在/重名即抛错，由导入归入逐行 errors。"""
    table, multi = resolvers[key], resolvers[f'{key}_multi']
    label = {'customer': '客户', 'supplier': '供应商', 'dept': '部门',
             'employee': '员工', 'project': '项目', 'inventory': '存货'}[key]
    if raw in multi:
        raise ValueError(f'{label}「{raw}」重名，请在模板中改用编码')
    obj = table.get(raw)
    if obj is None:
        raise ValueError(f'{label}「{raw}」不存在、已停用或已离职，请核对后重试')
    return str(obj.id)


def import_vouchers_excel(file_bytes: bytes, *, book: AccountBook, creator=None, request=None) -> dict:
    """
    模板列：凭证号(可选)、日期、摘要、科目编码、借方、贷方、客户、供应商
    同一凭证号（或同日期+摘要分组）合并为一张草稿凭证。
    """
    rows = _sheet_rows(file_bytes)
    groups: dict[str, list] = {}
    meta: dict[str, dict] = {}
    errors = []
    for i, row in enumerate(rows, start=2):
        try:
            vdate = _parse_date(_col(row, '日期', 'voucher_date', '凭证日期'))
            code = str(_col(row, '科目编码', 'subject_code', '编码') or '').strip()
            debit = _money(_col(row, '借方', 'debit', '借方金额'))
            credit = _money(_col(row, '贷方', 'credit', '贷方金额'))
            summary = str(_col(row, '摘要', 'summary') or '').strip()
            number = str(_col(row, '凭证号', 'number') or '').strip()
            if not code:
                raise ValueError('科目编码必填')
            subject = AccountSubject.objects.filter(book=book, code=code, is_enabled=True).first()
            if not subject:
                raise ValueError(f'科目不存在: {code}')
            key = number or f'{vdate.isoformat()}|{summary or "导入"}|{i // 20}'
            groups.setdefault(key, []).append(
                {
                    'subject': subject,
                    'debit_amount': debit,
                    'credit_amount': credit,
                    'summary': summary,
                    'aux_customer_name': str(_col(row, '客户', 'aux_customer_name') or '').strip() or None,
                    'aux_supplier_name': str(_col(row, '供应商', 'aux_supplier_name') or '').strip() or None,
                    # S110：部门/员工/项目/存货维度支持按名称（或编码）解析
                    'aux_dept_name': str(_col(row, '部门', 'aux_dept_name') or '').strip() or None,
                    'aux_employee_name': str(_col(row, '员工', 'aux_employee_name') or '').strip() or None,
                    'aux_project_name': str(_col(row, '项目', 'aux_project_name') or '').strip() or None,
                    'aux_inventory_name': str(_col(row, '存货', 'aux_inventory_name') or '').strip() or None,
                }
            )
            meta[key] = {'date': vdate, 'summary': summary or 'Excel导入', 'number': number or None}
        except Exception as exc:  # noqa: BLE001
            errors.append({'row': i, 'message': str(exc)})

    ok = 0
    # S110：按名称解析真实维度 ID（重名/不存在→逐行报错），绝不伪造 ID 落账。
    # 解析缓存一次导入内共享（同名主数据通常反复出现）
    resolvers = _build_name_resolvers(book)
    for key, entries in groups.items():
        try:
            info = meta[key]
            safe_entries = []
            for e in entries:
                subj = e['subject']
                row = dict(e)
                for flag, name_key, resolver_key in (
                    ('aux_customer', 'aux_customer_name', 'customer'),
                    ('aux_supplier', 'aux_supplier_name', 'supplier'),
                    ('aux_dept', 'aux_dept_name', 'dept'),
                    ('aux_employee', 'aux_employee_name', 'employee'),
                    ('aux_project', 'aux_project_name', 'project'),
                    ('aux_inventory', 'aux_inventory_name', 'inventory'),
                ):
                    if not getattr(subj, flag, False):
                        continue
                    id_field = f'{flag}_id'
                    if row.get(id_field):
                        # 已带真实 ID（业务回流场景），交给 validate_aux_dimensions 统一校验
                        continue
                    raw_name = str(row.get(name_key) or '').strip()
                    if not raw_name:
                        raise ValueError(
                            f'科目 {subj.code} 启用{resolver_key}辅助：'
                            f'请在模板 {name_key} 列填写名称（或编码），不能留空'
                        )
                    row[id_field] = _resolve_dimension_id(
                        resolvers, resolver_key, raw_name
                    )
                safe_entries.append(row)
            create_voucher(
                voucher_date=info['date'],
                summary=info['summary'],
                entries=safe_entries,
                source_type='manual',
                status='draft',
                number=info['number'],
                remark='Excel导入',
                creator=creator,
                book=book,
                auto_post=False,
                request=request,
            )
            ok += 1
        except Exception as exc:  # noqa: BLE001
            errors.append({'row': key, 'message': str(exc)})
    return {'success_count': ok, 'error_count': len(errors), 'errors': errors[:50]}


def import_bank_statements_excel(file_bytes: bytes, *, book: AccountBook, creator=None) -> dict:
    rows = _sheet_rows(file_bytes)
    ok, errors = 0, []
    for i, row in enumerate(rows, start=2):
        try:
            entry_date = _parse_date(_col(row, '日期', 'entry_date', '交易日期'))
            amount = abs(_money(_col(row, '金额', 'amount')))
            raw_dir = str(_col(row, '方向', 'direction') or '').strip().lower()
            income = _money(_col(row, '收入', 'in', '贷方发生额'))
            outcome = _money(_col(row, '支出', 'out', '借方发生额'))
            if income > 0 or outcome > 0:
                direction = 'in' if income > 0 else 'out'
                amount = income if income > 0 else outcome
            elif raw_dir in ('in', '收入', '收', '贷'):
                direction = 'in'
            elif raw_dir in ('out', '支出', '付', '借'):
                direction = 'out'
            else:
                # 金额正为收、负为支
                signed = _money(_col(row, '金额', 'amount'))
                direction = 'in' if signed >= 0 else 'out'
                amount = abs(signed)
            if amount <= 0:
                raise ValueError('金额须大于 0')
            BankStatementLine.objects.create(
                book=book,
                entry_date=entry_date,
                direction=direction,
                amount=amount,
                summary=str(_col(row, '摘要', 'summary') or '').strip() or None,
                counterparty=str(_col(row, '对方户名', 'counterparty', '对方') or '').strip() or '',
                bank_account_name=str(_col(row, '银行账户', 'bank_account_name', '账号') or '').strip() or '',
                remark=str(_col(row, '备注', 'remark') or '').strip() or None,
                sys_creator=creator,
            )
            ok += 1
        except Exception as exc:  # noqa: BLE001
            errors.append({'row': i, 'message': str(exc)})
    return {'success_count': ok, 'error_count': len(errors), 'errors': errors[:50]}


def export_import_template(kind: str) -> str:
    templates = {
        'subjects': [
            {
                '科目编码': '1001',
                '科目名称': '库存现金',
                '科目类型': '资产',
                '余额方向': '借',
                '上级编码': '',
            }
        ],
        'vouchers': [
            {
                '凭证号': '',
                '日期': date.today().isoformat(),
                '摘要': '示例',
                '科目编码': '1001',
                '借方': 100,
                '贷方': 0,
                '客户': '',
                '供应商': '',
            },
            {
                '凭证号': '',
                '日期': date.today().isoformat(),
                '摘要': '示例',
                '科目编码': '1002',
                '借方': 0,
                '贷方': 100,
                '客户': '',
                '供应商': '',
            },
        ],
        'bank_statements': [
            {
                '日期': date.today().isoformat(),
                '方向': 'in',
                '金额': 1000,
                '摘要': '到账',
                '对方户名': '示例公司',
                '银行账户': '基本户',
                '备注': '',
            }
        ],
    }
    if kind not in templates:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '模板类型无效')
    return dict_to_excel(templates[kind])


def depreciation_detail(*, book: AccountBook, year: int, month: int) -> dict:
    """固资折旧明细：本月折旧凭证分录 + 卡片本期折旧额。"""
    cards = list(
        FixedAsset.objects.filter(book=book, is_deleted=False, status='in_use').order_by('code')
    )
    card_rows = []
    for a in cards:
        original = to_money(a.original_value)
        accum = to_money(getattr(a, 'accumulated_depr', 0) or 0)
        residual = original * to_money(a.residual_rate or 0) / Decimal('100')
        months = max(int(a.useful_months or 1), 1)
        monthly = to_money((original - residual) / months) if a.status == 'in_use' else Decimal('0')
        card_rows.append(
            {
                'code': a.code,
                'name': a.name,
                'category': a.category or '',
                'dept_name': a.dept_name or '',
                'original_value': str(original),
                'accum_depr': str(accum),
                'net_value': str(to_money(original - accum)),
                'monthly_depr': str(monthly),
                'depr_expense_code': a.depr_expense_code or '',
            }
        )
    source_id = f'{book.id}:{year}-{month:02d}'
    vouchers = Voucher.objects.filter(
        book=book,
        source_type='fixed_asset_depr',
        voucher_date__year=year,
        voucher_date__month=month,
    ).exclude(status='void')
    entry_rows = []
    for v in vouchers:
        for e in v.entries.select_related('subject').order_by('line_no'):
            entry_rows.append(
                {
                    'voucher_number': v.number,
                    'voucher_date': v.voucher_date.isoformat(),
                    'subject_code': e.subject.code if e.subject_id else '',
                    'subject_name': e.subject.name if e.subject_id else '',
                    'summary': e.summary or '',
                    'debit_amount': str(to_money(e.debit_amount)),
                    'credit_amount': str(to_money(e.credit_amount)),
                }
            )
    total_month = sum((to_money(r['monthly_depr']) for r in card_rows), Decimal('0'))
    return {
        'year': year,
        'month': month,
        'asset_count': len(card_rows),
        'monthly_total': str(to_money(total_month)),
        'assets': card_rows,
        'voucher_entries': entry_rows,
        'source_hint': source_id,
    }


def list_voucher_attachments(voucher: Voucher) -> list[dict]:
    rows = VoucherAttachment.objects.filter(voucher=voucher, is_deleted=False).order_by(
        'sort', 'sys_create_datetime'
    )
    return [
        {
            'id': str(r.id),
            'file_id': r.file,
            'name': r.name,
            'file_ext': r.file_ext,
            'mime_type': r.mime_type,
            'sort': r.sort,
        }
        for r in rows
    ]


@transaction.atomic
def add_voucher_attachment(
    voucher: Voucher, *, file_id: str, name: str = '', sort: int = 0, creator=None
) -> VoucherAttachment:
    from core.file_manager.file_manager_model import FileManager

    fobj = FileManager.objects.filter(id=file_id, type='file', is_deleted=False).first()
    if not fobj:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '附件文件不存在', status_code=404)
    att = VoucherAttachment(
        voucher=voucher,
        file=str(fobj.id),
        name=name or fobj.name or str(fobj.id),
        file_ext=fobj.file_ext,
        mime_type=fobj.mime_type,
        sort=sort,
    )
    if creator is not None:
        att.sys_creator = creator
    att.save()
    voucher.attachment_count = VoucherAttachment.objects.filter(
        voucher=voucher, is_deleted=False
    ).count()
    voucher.save(update_fields=['attachment_count', 'sys_update_datetime'])
    return att


@transaction.atomic
def delete_voucher_attachment(voucher: Voucher, attachment_id: str) -> None:
    att = VoucherAttachment.objects.filter(
        id=attachment_id, voucher=voucher, is_deleted=False
    ).first()
    if not att:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '附件不存在', status_code=404)
    att.is_deleted = True
    att.save(update_fields=['is_deleted', 'sys_update_datetime'])
    voucher.attachment_count = VoucherAttachment.objects.filter(
        voucher=voucher, is_deleted=False
    ).count()
    voucher.save(update_fields=['attachment_count', 'sys_update_datetime'])


# silence unused import warning for Sum if any
_ = Sum
_ = next_voucher_number
