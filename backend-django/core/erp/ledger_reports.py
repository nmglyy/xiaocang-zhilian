# -*- coding: utf-8 -*-
"""账簿与报表：明细账、总账、标准资产负债/利润、现金流量表、辅助核算账。"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from django.db.models import Sum

from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import (
    AccountBook,
    AccountSubject,
    ReportLineMap,
    SubjectBalance,
    VoucherEntry,
)
from core.erp.money_utils import to_money

# 小企业会计准则 · 标准报表行
# 资产负债表 / 利润表 tuple:
#   line_code, line_name, section, subject_type, subject_codes, sign, sort, formula
# 现金流量表 tuple:
#   line_code, line_name, section, flow_key, sign, sort, formula
# formula 为计算行：元素为被引用的 line_code，前缀 '-' 表示减；
# 计算行的 sort 必须大于被引用行，保证按顺序求值。

DEFAULT_BALANCE_SHEET = [
    ('A1001', '货币资金', '流动资产', '', ['1001', '1002'], 1, 10, []),
    ('A1122', '应收账款', '流动资产', '', ['1122'], 1, 20, []),
    # 坏账准备为备抵科目，余额在贷方，取数后为负数，故 sign 取 1 即为「减」
    ('A1231', '减：坏账准备', '流动资产', '', ['1231'], 1, 25, []),
    ('A1129', '应收账款净额', '流动资产', '', [], 1, 28, ['A1122', 'A1231']),
    ('A1123', '预付账款', '流动资产', '', ['1123'], 1, 29, []),
    ('A1221', '其他应收款', '流动资产', '', ['1221'], 1, 30, []),
    ('A1405', '存货', '流动资产', '', ['1405'], 1, 35, []),
    ('A1601', '固定资产原价', '非流动资产', '', ['1601'], 1, 40, []),
    ('A1602', '减：累计折旧', '非流动资产', '', ['1602'], 1, 41, []),
    ('A1609', '固定资产账面价值', '非流动资产', '', [], 1, 42, ['A1601', 'A1602']),
    ('A9999', '资产总计', '合计', 'asset', [], 1, 90, []),
    ('L2001', '短期借款', '流动负债', '', ['2001'], 1, 100, []),
    ('L2202', '应付账款', '流动负债', '', ['2202'], 1, 110, []),
    ('L2203', '预收账款', '流动负债', '', ['2203'], 1, 115, []),
    ('L2211', '应付职工薪酬', '流动负债', '', ['2211'], 1, 118, []),
    ('L2221', '应交税费', '流动负债', '', ['2221', '222101', '22210101', '22210102', '22210103', '22210104', '222102', '222103'], 1, 120, []),
    ('L2241', '其他应付款', '流动负债', '', ['2241'], 1, 125, []),
    ('L9999', '负债合计', '合计', 'liability', [], 1, 190, []),
    ('E3001', '实收资本', '所有者权益', '', ['3001'], 1, 200, []),
    ('E3103', '本年利润', '所有者权益', '', ['3103'], 1, 210, []),
    ('E3104', '未分配利润', '所有者权益', '', ['3104', '310401'], 1, 220, []),
    ('E9999', '所有者权益合计', '合计', 'equity', [], 1, 290, []),
    ('LE9999', '负债和所有者权益总计', '合计', '', [], 1, 295, ['L9999', 'E9999']),
]

# FIN-P1-05：利润表补齐到净利润
DEFAULT_INCOME_STATEMENT = [
    ('I5001', '营业收入', '一、营业收入', '', ['5001', '5051'], 1, 10, []),
    ('I5401', '营业成本', '减：营业成本', '', ['5401', '5402'], -1, 20, []),
    ('I5403', '税金及附加', '减：税金及附加', '', ['5403'], -1, 30, []),
    ('I5601', '销售费用', '减：销售费用', '', ['5601'], -1, 40, []),
    ('I5602', '管理费用', '减：管理费用', '', ['5602'], -1, 50, []),
    ('I5603', '财务费用', '减：财务费用', '', ['5603'], -1, 60, []),
    ('I6701', '信用减值损失', '减：信用减值损失', '', ['6701'], -1, 65, []),
    ('I6001', '营业利润', '二、营业利润', '', [], 1, 90,
     ['I5001', 'I5401', 'I5403', 'I5601', 'I5602', 'I5603', 'I6701']),
    ('I5301', '营业外收入', '加：营业外收入', '', ['5301'], 1, 100, []),
    ('I5711', '营业外支出', '减：营业外支出', '', ['5711'], -1, 110, []),
    ('I6002', '利润总额', '三、利润总额', '', [], 1, 120, ['I6001', 'I5301', 'I5711']),
    ('I5801', '所得税费用', '减：所得税费用', '', ['5801'], -1, 130, []),
    ('I6003', '净利润', '四、净利润', '', [], 1, 140, ['I6002', 'I5801']),
]

NET_PROFIT_LINE = 'I6003'

DEFAULT_CASH_FLOW = [
    ('CF01', '经营活动现金流入', '经营', 'operating_in', 1, 10, []),
    ('CF02', '经营活动现金流出', '经营', 'operating_out', -1, 20, []),
    ('CF03', '经营活动现金流量净额', '经营', 'operating_net', 1, 30, ['CF01', 'CF02']),
    ('CF11', '投资活动现金流量净额', '投资', 'investing_net', 1, 40, []),
    ('CF21', '筹资活动现金流量净额', '筹资', 'financing_net', 1, 50, []),
    ('CF99', '现金净增加额', '合计', 'cash_net', 1, 90, ['CF03', 'CF11', 'CF21']),
]

# 企业会计准则：在小企业表样上覆盖/追加行次（与 ENTERPRISE_EXTRA_SUBJECTS 对齐）
ENTERPRISE_BALANCE_SHEET_OVERRIDES = {
    'A1405': ('A1405', '存货', '流动资产', '', ['1403', '1405', '1408'], 1, 35, []),
}
ENTERPRISE_BALANCE_SHEET_EXTRA = [
    ('A1403', '原材料', '流动资产', '', ['1403'], 1, 33, []),
    ('A1408', '委托加工物资', '流动资产', '', ['1408'], 1, 34, []),
    ('A1471', '减：存货跌价准备', '流动资产', '', ['1471'], 1, 36, []),
    ('A1511', '长期股权投资', '非流动资产', '', ['1511'], 1, 38, []),
    ('A1604', '在建工程', '非流动资产', '', ['1604'], 1, 43, []),
    ('A1606', '固定资产清理', '非流动资产', '', ['1606'], 1, 44, []),
    ('A1701', '无形资产', '非流动资产', '', ['1701'], 1, 45, []),
    ('A1702', '减：累计摊销', '非流动资产', '', ['1702'], 1, 46, []),
    ('A1709', '无形资产账面价值', '非流动资产', '', [], 1, 47, ['A1701', 'A1702']),
    ('L2501', '长期借款', '非流动负债', '', ['2501'], 1, 150, []),
]
ENTERPRISE_INCOME_STATEMENT_EXTRA = [
    ('I6111', '投资收益', '加：投资收益', '', ['6111'], 1, 70, []),
]
ENTERPRISE_INCOME_STATEMENT_OVERRIDES = {
    'I6001': (
        'I6001',
        '营业利润',
        '二、营业利润',
        '',
        [],
        1,
        90,
        ['I5001', 'I5401', 'I5403', 'I5601', 'I5602', 'I5603', 'I6701', 'I6111'],
    ),
}


def _upsert_report_line(
    book: AccountBook,
    report_type: str,
    line_code: str,
    line_name: str,
    section: str,
    subject_type: str,
    subject_codes: list,
    sign: int,
    sort: int,
    formula: list,
) -> bool:
    """
    标准报表行以系统定义为准（update_or_create）。
    这样老账套在下次打开报表时会自动补齐/升级新行次，无需手工刷新。
    """
    _, created = ReportLineMap.objects.update_or_create(
        book=book,
        report_type=report_type,
        line_code=line_code,
        defaults={
            'line_name': line_name,
            'section': section,
            'subject_type': subject_type,
            'subject_codes': subject_codes,
            'formula': formula,
            'sign': sign,
            'sort': sort,
        },
    )
    return created


def ensure_default_report_maps(*, book: Optional[AccountBook] = None, force_refresh: bool = False) -> int:
    book = book or ensure_default_book()
    if force_refresh:
        ReportLineMap.objects.filter(book=book).delete()

    created = 0
    for row in DEFAULT_BALANCE_SHEET:
        if _upsert_report_line(book, 'balance_sheet', *row):
            created += 1
    for row in DEFAULT_INCOME_STATEMENT:
        if _upsert_report_line(book, 'income_statement', *row):
            created += 1
    for line_code, line_name, section, flow_key, sign, sort, formula in DEFAULT_CASH_FLOW:
        if _upsert_report_line(
            book, 'cash_flow', line_code, line_name, section, flow_key, [], sign, sort, formula
        ):
            created += 1

    # 企业准则账套：覆盖存货等行次，并追加无形资产/长期借款/投资收益等
    if getattr(book, 'standard', 'small') == 'enterprise':
        for row in ENTERPRISE_BALANCE_SHEET_OVERRIDES.values():
            if _upsert_report_line(book, 'balance_sheet', *row):
                created += 1
        for row in ENTERPRISE_BALANCE_SHEET_EXTRA:
            if _upsert_report_line(book, 'balance_sheet', *row):
                created += 1
        for row in ENTERPRISE_INCOME_STATEMENT_EXTRA:
            if _upsert_report_line(book, 'income_statement', *row):
                created += 1
        for row in ENTERPRISE_INCOME_STATEMENT_OVERRIDES.values():
            if _upsert_report_line(book, 'income_statement', *row):
                created += 1
    return created


def _subject_balances_as_of(book: AccountBook, as_of: date) -> dict[str, dict]:
    qs = VoucherEntry.objects.filter(
        voucher__book=book,
        voucher__status='posted',
        voucher__voucher_date__lte=as_of,
    )
    rows = qs.values(
        'subject_id',
        'subject__code',
        'subject__name',
        'subject__subject_type',
        'subject__balance_direction',
    ).annotate(debit=Sum('debit_amount'), credit=Sum('credit_amount'))
    result = {}
    for row in rows:
        debit = to_money(row['debit'] or 0)
        credit = to_money(row['credit'] or 0)
        result[str(row['subject_id'])] = {
            'subject_id': str(row['subject_id']),
            'subject_code': row['subject__code'],
            'subject_name': row['subject__name'],
            'subject_type': row['subject__subject_type'],
            'balance_direction': row['subject__balance_direction'],
            'debit_amount': debit,
            'credit_amount': credit,
            'balance': debit - credit,
        }
    # 叠加期初（启用月 SubjectBalance.opening）
    for bal in SubjectBalance.objects.filter(book=book).select_related('subject'):
        # 仅把早于 as_of 所属月之前的期末视作期初较复杂；简化：同月 opening + 发生
        key = str(bal.subject_id)
        if bal.year > as_of.year or (bal.year == as_of.year and bal.month > as_of.month):
            continue
        if bal.year == as_of.year and bal.month == as_of.month:
            if key not in result:
                result[key] = {
                    'subject_id': key,
                    'subject_code': bal.subject.code,
                    'subject_name': bal.subject.name,
                    'subject_type': bal.subject.subject_type,
                    'balance_direction': bal.subject.balance_direction,
                    'debit_amount': to_money(bal.opening_debit),
                    'credit_amount': to_money(bal.opening_credit),
                    'balance': to_money(bal.opening_debit) - to_money(bal.opening_credit),
                }
            else:
                result[key]['debit_amount'] = to_money(result[key]['debit_amount']) + to_money(
                    bal.opening_debit
                )
                result[key]['credit_amount'] = to_money(result[key]['credit_amount']) + to_money(
                    bal.opening_credit
                )
                result[key]['balance'] = (
                    result[key]['debit_amount'] - result[key]['credit_amount']
                )
    return result


def _signed_balance(row: dict) -> Decimal:
    """
    取带符号余额：借方科目取借-贷，贷方科目取贷-借。

    例外是资产类一律取「借-贷」：坏账准备、累计折旧这类**备抵科目**余额在贷方，
    若按余额方向取数会算成正数加进资产总计，把资产虚增一倍备抵额。
    """
    debit = to_money(row.get('debit_amount') or 0)
    credit = to_money(row.get('credit_amount') or 0)
    if row.get('subject_type') == 'asset' or row.get('balance_direction') == 'debit':
        return to_money(debit - credit)
    return to_money(credit - debit)


def _type_total(balances: dict[str, dict], subject_type: str) -> Decimal:
    """按科目类别汇总余额。"""
    total = Decimal('0')
    for row in balances.values():
        if row['subject_type'] != subject_type:
            continue
        total += _signed_balance(row)
    return to_money(total)


def _amount_for_formula(m: ReportLineMap, computed: dict[str, Decimal]) -> Decimal:
    """计算行：['I5001', '-I5401'] → 已求值行编码的加减合计。"""
    total = Decimal('0')
    for token in m.formula or []:
        text = str(token).strip()
        if not text:
            continue
        sign = -1 if text.startswith('-') else 1
        code = text.lstrip('+-').strip()
        total += sign * to_money(computed.get(code, Decimal('0')))
    return to_money(total * m.sign)


def _amount_for_map_line(
    balances: dict[str, dict],
    m: ReportLineMap,
    computed: Optional[dict[str, Decimal]] = None,
) -> Decimal:
    """取数优先级：公式计算行 > 科目编码区间 > 科目类型汇总。"""
    if m.formula:
        return _amount_for_formula(m, computed or {})
    amount = Decimal('0')
    if m.subject_codes:
        codes = set(m.subject_codes or [])
        for row in balances.values():
            code = row['subject_code']
            if code in codes or any(code.startswith(c) for c in codes if len(c) >= 4):
                amount += _signed_balance(row)
        return to_money(amount * m.sign)
    if m.subject_type in ('asset', 'liability', 'equity', 'income', 'expense', 'cost'):
        for row in balances.values():
            if row['subject_type'] != m.subject_type:
                continue
            amount += _signed_balance(row)
        return to_money(amount * m.sign)
    return Decimal('0')


def general_ledger(
    *,
    book: Optional[AccountBook] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
    subject_id: Optional[str] = None,
) -> list[dict]:
    from core.erp.ledger_service import subject_balance_sheet

    book = book or ensure_default_book()
    rows = subject_balance_sheet(book=book, year=year, month=month)
    if subject_id:
        rows = [r for r in rows if r['subject_id'] == subject_id]
    return rows


def subsidiary_ledger(
    *,
    book: Optional[AccountBook] = None,
    subject_id: str,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> dict:
    book = book or ensure_default_book()
    subject = AccountSubject.objects.filter(book=book, id=subject_id).first()
    if not subject:
        return {'subject': None, 'rows': []}

    qs = (
        VoucherEntry.objects.filter(
            voucher__book=book,
            voucher__status='posted',
            subject_id=subject_id,
        )
        .select_related('voucher')
        .order_by('voucher__voucher_date', 'line_no')
    )
    if start_date:
        qs = qs.filter(voucher__voucher_date__gte=start_date)
    if end_date:
        qs = qs.filter(voucher__voucher_date__lte=end_date)

    running = Decimal('0')
    rows = []
    for e in qs:
        running += to_money(e.debit_amount) - to_money(e.credit_amount)
        rows.append({
            'voucher_id': str(e.voucher_id),
            'voucher_number': e.voucher.number,
            'voucher_date': e.voucher.voucher_date,
            'summary': e.summary or e.voucher.summary,
            'debit_amount': e.debit_amount,
            'credit_amount': e.credit_amount,
            'balance': running,
            'line_no': e.line_no,
            'aux_customer_name': e.aux_customer_name,
            'aux_supplier_name': e.aux_supplier_name,
            'aux_project_name': e.aux_project_name,
        })
    return {
        'subject': {'id': str(subject.id), 'code': subject.code, 'name': subject.name},
        'rows': rows,
    }


def aux_ledger(
    *,
    book: Optional[AccountBook] = None,
    aux_type: str = 'customer',
    year: Optional[int] = None,
    month: Optional[int] = None,
) -> list[dict]:
    """辅助核算余额表：customer/supplier/project/dept/employee/inventory。

    S113 审计#09：原实现只有当月发生额（VoucherEntry 聚合），期初/跨期
    全缺。现在补齐三段式口径（与科目余额表一致）：
    - 期初：SubjectBalance (year,month) 按辅助维分桶的 opening_*（过账
      `_apply_balance_delta` 与结账 `roll_forward_balances` 均按 aux 分桶，
      滚存表已维护跨期期初）；
    - 本期：VoucherEntry 实算（与科目余额表混合口径相同）；
    - 期末：期初 + 本期（借/贷两列，同 SubjectBalance.closing 口径）。
    """
    book = book or ensure_default_book()
    today = date.today()
    year = year or today.year
    month = month or today.month
    start = date(year, month, 1)
    end = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)

    field_id = f'aux_{aux_type}_id'
    field_name = f'aux_{aux_type}_name'
    if not hasattr(VoucherEntry, field_id):
        return []

    # 本期发生额（按 aux 维分组的凭证明细）
    qs = VoucherEntry.objects.filter(
        voucher__book=book,
        voucher__status='posted',
        voucher__voucher_date__gte=start,
        voucher__voucher_date__lt=end,
    ).exclude(**{f'{field_id}__isnull': True}).exclude(**{field_id: ''})

    rows = qs.values(
        field_id, field_name, 'subject_id', 'subject__code', 'subject__name'
    ).annotate(debit=Sum('debit_amount'), credit=Sum('credit_amount'))

    # 期初（滚存缓存按 aux 分桶）；key=(subject_id, aux_id)
    opening_rows = SubjectBalance.objects.filter(
        book=book, year=year, month=month,
    ).exclude(**{f'{field_id}__isnull': True}).exclude(**{field_id: ''})
    opening_map = {}
    for b in opening_rows:
        aux_val = getattr(b, field_id)
        opening_map[(str(b.subject_id), str(aux_val))] = (
            to_money(b.opening_debit), to_money(b.opening_credit),
        )

    result = []
    for r in rows:
        aux_id = r[field_id]
        od, oc = opening_map.get((str(r['subject_id']), str(aux_id)), (Decimal('0'), Decimal('0')))
        pd_ = to_money(r['debit'] or 0)
        pc = to_money(r['credit'] or 0)
        result.append({
            'aux_id': aux_id,
            'aux_name': r[field_name] or '',
            'subject_code': r['subject__code'],
            'subject_name': r['subject__name'],
            'opening_debit': od,
            'opening_credit': oc,
            'period_debit': pd_,
            'period_credit': pc,
            'closing_debit': to_money(od + pd_),
            'closing_credit': to_money(oc + pc),
            'balance': to_money((od + pd_) - (oc + pc)),
        })
    result.sort(key=lambda x: (x['aux_name'], x['subject_code']))
    return result


def dimension_profit_statement(
    *,
    book: Optional[AccountBook] = None,
    dim: str = 'project',
    year: Optional[int] = None,
    month: Optional[int] = None,
) -> dict:
    """
    责任中心/项目损益表（对齐用友·金蝶常见用法）。

    - dim=project：按核算项目汇总收入/成本/费用/利润
    - dim=dept：按部门汇总
    - 仅统计损益类科目（income/expense/cost）已记账分录
    - 未挂辅助的损益发生额归入「未分配」，便于对账与补录
    """
    book = book or ensure_default_book()
    if dim not in ('project', 'dept'):
        dim = 'project'
    today = date.today()
    year = year or today.year
    month = month or today.month
    # 与利润表一致：取年初至所选月末
    start = date(year, 1, 1)
    end = date(year, 12, 31) if month == 12 else date(year, month + 1, 1) - timedelta(days=1)

    field_id = f'aux_{dim}_id'
    field_name = f'aux_{dim}_name'

    qs = VoucherEntry.objects.filter(
        voucher__book=book,
        voucher__status='posted',
        voucher__voucher_date__gte=start,
        voucher__voucher_date__lte=end,
        subject__subject_type__in=['income', 'expense', 'cost'],
    ).select_related('subject')

    buckets: dict[str, dict] = {}

    def _bucket(key: str, name: str) -> dict:
        if key not in buckets:
            buckets[key] = {
                'dim_id': key,
                'dim_name': name,
                'revenue': Decimal('0'),
                'cost': Decimal('0'),
                'expense': Decimal('0'),
                'profit': Decimal('0'),
                'entry_count': 0,
            }
        return buckets[key]

    unallocated_key = '__unallocated__'
    for e in qs.iterator():
        aux_id = (getattr(e, field_id, None) or '').strip()
        aux_name = (getattr(e, field_name, None) or '').strip()
        if aux_id:
            b = _bucket(aux_id, aux_name or aux_id)
        else:
            b = _bucket(unallocated_key, '未分配（未选辅助）')

        debit = to_money(e.debit_amount)
        credit = to_money(e.credit_amount)
        stype = e.subject.subject_type
        # 收入：贷增；成本/费用：借增
        if stype == 'income':
            b['revenue'] += credit - debit
        elif stype == 'cost':
            b['cost'] += debit - credit
        else:  # expense
            b['expense'] += debit - credit
        b['entry_count'] += 1

    rows = []
    total = {
        'revenue': Decimal('0'),
        'cost': Decimal('0'),
        'expense': Decimal('0'),
        'profit': Decimal('0'),
        'entry_count': 0,
    }
    for key, b in buckets.items():
        b['revenue'] = to_money(b['revenue'])
        b['cost'] = to_money(b['cost'])
        b['expense'] = to_money(b['expense'])
        b['profit'] = to_money(b['revenue'] - b['cost'] - b['expense'])
        for k in ('revenue', 'cost', 'expense', 'profit'):
            total[k] += b[k]
        total['entry_count'] += b['entry_count']
        rows.append(b)

    rows.sort(key=lambda r: (r['dim_id'] == unallocated_key, -float(r['profit']), r['dim_name']))
    for k in ('revenue', 'cost', 'expense', 'profit'):
        total[k] = to_money(total[k])

    unallocated = next((r for r in rows if r['dim_id'] == unallocated_key), None)
    hint = ''
    if unallocated and (unallocated['revenue'] or unallocated['cost'] or unallocated['expense']):
        hint = (
            f'有未挂{("项目" if dim == "project" else "部门")}的损益发生额 '
            f'{unallocated["profit"]}，请补录辅助或做费用分摊后再看责任利润'
        )

    return {
        'dim': dim,
        'dim_label': '项目' if dim == 'project' else '部门',
        'year': year,
        'month': month,
        'start_date': start.isoformat(),
        'end_date': end.isoformat(),
        'rows': rows,
        'total': total,
        'hint': hint,
    }


def balance_sheet(*, book: Optional[AccountBook] = None, as_of: Optional[date] = None) -> dict:
    """
    资产负债表（FIN-P0-05）。
    除行项目外同时给出 资产 / 负债 / 权益 合计与差额，
    让不平的报表在系统内就能被发现，而不是被直接导出报送。
    """
    book = book or ensure_default_book()
    ensure_default_report_maps(book=book)
    as_of = as_of or date.today()
    balances = _subject_balances_as_of(book, as_of)
    maps = ReportLineMap.objects.filter(book=book, report_type='balance_sheet').order_by('sort')
    computed: dict[str, Decimal] = {}
    lines = []
    for m in maps:
        amount = _amount_for_map_line(balances, m, computed=computed)
        computed[m.line_code] = amount
        lines.append({
            'line_code': m.line_code,
            'line_name': m.line_name,
            'section': m.section,
            'amount': amount,
        })

    total_assets = _type_total(balances, 'asset')
    total_liabilities = _type_total(balances, 'liability')
    total_equity = _type_total(balances, 'equity')
    total_liability_equity = to_money(total_liabilities + total_equity)
    diff = to_money(total_assets - total_liability_equity)
    balanced = diff == Decimal('0')

    hint = ''
    if not balanced:
        unclosed_pl = to_money(
            _type_total(balances, 'income')
            - _type_total(balances, 'expense')
            - _type_total(balances, 'cost')
        )
        hint = f'资产与「负债+所有者权益」相差 {diff}'
        if unclosed_pl != Decimal('0'):
            hint += f'；本期损益尚未结转（未结转净额 {unclosed_pl}）'
        else:
            hint += '；请检查期初余额是否平衡、是否存在未过账凭证'

    return {
        'as_of': as_of,
        'lines': lines,
        'total_assets': total_assets,
        'total_liabilities': total_liabilities,
        'total_equity': total_equity,
        'total_liability_equity': total_liability_equity,
        'diff': diff,
        'balanced': balanced,
        'hint': hint,
    }


def income_statement(
    *,
    book: Optional[AccountBook] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
) -> dict:
    book = book or ensure_default_book()
    ensure_default_report_maps(book=book)
    today = date.today()
    year = year or today.year
    month = month or today.month
    start = date(year, 1, 1)
    end = date(year, 12, 31) if month == 12 else date(year, month + 1, 1) - timedelta(days=1)
    balances = _subject_balances_as_of(book, end)
    # 损益类只取本年发生：重算收入费用成本
    qs = VoucherEntry.objects.filter(
        voucher__book=book,
        voucher__status='posted',
        voucher__voucher_date__gte=start,
        voucher__voucher_date__lte=end,
        subject__subject_type__in=['income', 'expense', 'cost'],
    )
    rows = qs.values(
        'subject_id', 'subject__code', 'subject__name', 'subject__subject_type', 'subject__balance_direction'
    ).annotate(debit=Sum('debit_amount'), credit=Sum('credit_amount'))
    pl_balances = {}
    for row in rows:
        debit = to_money(row['debit'] or 0)
        credit = to_money(row['credit'] or 0)
        pl_balances[str(row['subject_id'])] = {
            'subject_code': row['subject__code'],
            'subject_type': row['subject__subject_type'],
            'balance_direction': row['subject__balance_direction'],
            'debit_amount': debit,
            'credit_amount': credit,
        }

    maps = ReportLineMap.objects.filter(book=book, report_type='income_statement').order_by('sort')
    computed: dict[str, Decimal] = {}
    lines = []
    for m in maps:
        amount = _amount_for_map_line(pl_balances, m, computed=computed)
        computed[m.line_code] = amount
        lines.append({
            'line_code': m.line_code,
            'line_name': m.line_name,
            'section': m.section,
            'amount': amount,
        })

    net_profit = computed.get(NET_PROFIT_LINE)
    if net_profit is None:
        # 兜底：账套映射尚未升级到 FIN-P1-05 行次时，按 收入 - (成本+费用) 计算
        revenue = Decimal('0')
        cost = Decimal('0')
        for row in pl_balances.values():
            if row['subject_type'] == 'income':
                revenue += row['credit_amount'] - row['debit_amount']
            else:
                cost += row['debit_amount'] - row['credit_amount']
        net_profit = to_money(revenue - cost)

    return {
        'year': year,
        'month': month,
        'lines': lines,
        'net_profit': net_profit,
    }


def cash_flow_statement(
    *,
    book: Optional[AccountBook] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
) -> dict:
    """简易现金流量表：按现金/银行科目分录方向 + cash_flow_item 归类。"""
    book = book or ensure_default_book()
    ensure_default_report_maps(book=book)
    today = date.today()
    year = year or today.year
    month = month or today.month
    start = date(year, month, 1)
    end = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)

    from django.db.models import Q

    cash_subjects = AccountSubject.objects.filter(book=book, is_enabled=True).filter(
        Q(is_cash_journal=True) | Q(is_bank_journal=True) | Q(code__in=['1001', '1002'])
    )
    cash_ids = list(cash_subjects.values_list('id', flat=True))

    qs = VoucherEntry.objects.filter(
        voucher__book=book,
        voucher__status='posted',
        voucher__voucher_date__gte=start,
        voucher__voucher_date__lt=end,
        subject_id__in=cash_ids,
    )
    operating_in = Decimal('0')
    operating_out = Decimal('0')
    investing = Decimal('0')
    financing = Decimal('0')
    for e in qs:
        item = (e.cash_flow_item or 'operating').lower()
        debit = to_money(e.debit_amount)
        credit = to_money(e.credit_amount)
        net_in = debit - credit  # 借=流入
        if item.startswith('invest'):
            investing += net_in
        elif item.startswith('financ'):
            financing += net_in
        else:
            if net_in >= 0:
                operating_in += net_in
            else:
                operating_out += abs(net_in)

    operating_net = operating_in - operating_out
    cash_net = operating_net + investing + financing
    buckets = {
        'operating_in': operating_in,
        'operating_out': operating_out,
        'operating_net': operating_net,
        'investing_net': investing,
        'financing_net': financing,
        'cash_net': cash_net,
    }
    maps = ReportLineMap.objects.filter(book=book, report_type='cash_flow').order_by('sort')
    computed: dict[str, Decimal] = {}
    lines = []
    for m in maps:
        if m.formula:
            amt = _amount_for_formula(m, computed)
        else:
            amt = to_money(buckets.get(m.subject_type, Decimal('0')) * m.sign)
        computed[m.line_code] = amt
        lines.append({
            'line_code': m.line_code,
            'line_name': m.line_name,
            'section': m.section,
            'amount': amt,
        })
    return {'year': year, 'month': month, 'lines': lines, 'cash_net': to_money(cash_net)}
