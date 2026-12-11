# -*- coding: utf-8 -*-
"""云财务总账服务：账套、预置科目、凭证状态机、业务自动凭证、余额缓存"""
from __future__ import annotations

import logging
from datetime import date
from decimal import Decimal
from typing import Iterable, Optional

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from common.business_exceptions import BusinessException, raise_business_error
from common.error_codes import ErrorCode
from core.erp.finance_audit_service import (
    period_snapshot,
    record as audit,
    voucher_snapshot,
)
from core.erp.ledger_aux_service import validate_aux_dimensions
from core.erp.ledger_book import ensure_default_book
from core.erp.number_service import DocumentNumberSequence
from core.erp.ledger_model import (
    AccountBook,
    AccountSubject,
    AccountingPeriod,
    SubjectBalance,
    Voucher,
    VoucherEntry,
)
from core.erp.money_utils import to_money


# 预置科目编码
SUBJ_CASH = '1001'
SUBJ_BANK = '1002'
SUBJ_AR = '1122'
SUBJ_ADVANCE_PAYMENT = '1123'  # 预付账款
SUBJ_INVENTORY = '1405'
SUBJ_AP = '2202'
SUBJ_ADVANCE_RECEIPT = '2203'  # 预收账款
SUBJ_TAX = '2221'
SUBJ_VAT = '222101'
SUBJ_VAT_INPUT = '22210101'
SUBJ_VAT_PAID = '22210102'
SUBJ_VAT_OUTPUT = '22210103'
SUBJ_VAT_INPUT_TRANSFER = '22210104'
SUBJ_VAT_INPUT_PENDING = '222102'
SUBJ_VAT_UNPAID = '222103'
SUBJ_REVENUE = '5001'
SUBJ_COGS = '5401'
SUBJ_OTHER_INCOME = '5051'
SUBJ_ADMIN_EXPENSE = '5602'
SUBJ_SELLING_EXPENSE = '5601'
SUBJ_FINANCE_EXPENSE = '5603'
SUBJ_MANUFACTURE_COST = '4101'
SUBJ_OTHER_COST = '5402'
SUBJ_TAX_SURCHARGE = '5403'
SUBJ_NON_OPERATING_INCOME = '5301'
SUBJ_NON_OPERATING_EXPENSE = '5711'
SUBJ_INCOME_TAX = '5801'
SUBJ_BAD_DEBT_PROVISION = '1231'
SUBJ_CREDIT_IMPAIRMENT_LOSS = '6701'

# code, name, type, direction, is_leaf, extra_flags(dict)
DEFAULT_SUBJECTS = [
    (SUBJ_CASH, '库存现金', 'asset', 'debit', True, {'is_cash_journal': True}),
    (SUBJ_BANK, '银行存款', 'asset', 'debit', True, {'is_bank_journal': True}),
    (SUBJ_AR, '应收账款', 'asset', 'debit', True, {'aux_customer': True}),
    # 坏账准备是应收账款的备抵科目，余额方向为贷
    (SUBJ_BAD_DEBT_PROVISION, '坏账准备', 'asset', 'credit', True, {}),
    (SUBJ_INVENTORY, '库存商品', 'asset', 'debit', True, {'aux_inventory': True, 'enable_qty': True}),
    (SUBJ_AP, '应付账款', 'liability', 'credit', True, {'aux_supplier': True}),
    (SUBJ_TAX, '应交税费', 'liability', 'credit', False, {}),
    (SUBJ_VAT, '应交税费-应交增值税', 'liability', 'credit', False, {}),
    (SUBJ_VAT_INPUT, '应交税费-应交增值税-进项税额', 'liability', 'debit', True, {}),
    (SUBJ_VAT_PAID, '应交税费-应交增值税-已交税金', 'liability', 'debit', True, {}),
    (SUBJ_VAT_OUTPUT, '应交税费-应交增值税-销项税额', 'liability', 'credit', True, {}),
    (SUBJ_VAT_INPUT_TRANSFER, '应交税费-应交增值税-进项税额转出', 'liability', 'credit', True, {}),
    (SUBJ_VAT_INPUT_PENDING, '应交税费-待认证进项税额', 'liability', 'debit', True, {}),
    (SUBJ_VAT_UNPAID, '应交税费-未交增值税', 'liability', 'credit', True, {}),
    # 经营类损益：科目层**允许**部门/项目辅助（单据有值时透传，看板按 aux_project 归集），
    # 但**不强制**。强制点应在单据层（require_project_on_docs）：无项目销售、POS 收银、
    # 分摊等合法场景不该因为科目预置 flag 而无法过账。
    (SUBJ_REVENUE, '主营业务收入', 'income', 'credit', True, {}),
    (SUBJ_OTHER_INCOME, '其他业务收入', 'income', 'credit', True, {}),
    (SUBJ_COGS, '主营业务成本', 'expense', 'debit', True, {}),
    (SUBJ_ADMIN_EXPENSE, '管理费用', 'expense', 'debit', True, {}),
    (SUBJ_MANUFACTURE_COST, '制造费用', 'cost', 'debit', True, {}),
    (SUBJ_SELLING_EXPENSE, '销售费用', 'expense', 'debit', True, {}),
    (SUBJ_OTHER_COST, '其他业务成本', 'expense', 'debit', True, {}),
    # 非项目经营类损益：不强制项目/部门（坏账、利息、税金、营业外、所得税等常无项目号）
    (SUBJ_FINANCE_EXPENSE, '财务费用', 'expense', 'debit', True, {}),
    (SUBJ_CREDIT_IMPAIRMENT_LOSS, '信用减值损失', 'expense', 'debit', True, {}),
    (SUBJ_TAX_SURCHARGE, '税金及附加', 'expense', 'debit', True, {}),
    (SUBJ_NON_OPERATING_INCOME, '营业外收入', 'income', 'credit', True, {}),
    (SUBJ_NON_OPERATING_EXPENSE, '营业外支出', 'expense', 'debit', True, {}),
    (SUBJ_INCOME_TAX, '所得税费用', 'expense', 'debit', True, {}),
    ('3103', '本年利润', 'equity', 'credit', True, {}),
    ('3104', '利润分配', 'equity', 'credit', False, {}),
    ('310401', '利润分配-未分配利润', 'equity', 'credit', True, {}),
    # 报表行映射常用科目（小企业/企业共用）
    ('1123', '预付账款', 'asset', 'debit', True, {'aux_supplier': True}),
    ('1221', '其他应收款', 'asset', 'debit', True, {'aux_customer': True}),
    ('1601', '固定资产', 'asset', 'debit', True, {}),
    ('1602', '累计折旧', 'asset', 'credit', True, {}),
    ('2001', '短期借款', 'liability', 'credit', True, {}),
    ('2203', '预收账款', 'liability', 'credit', True, {'aux_customer': True}),
    ('2211', '应付职工薪酬', 'liability', 'credit', True, {}),
    ('2241', '其他应付款', 'liability', 'credit', True, {'aux_supplier': True}),
    ('3001', '实收资本', 'equity', 'credit', True, {}),
]

# 企业会计准则额外预置（在共用表之上）
ENTERPRISE_EXTRA_SUBJECTS = [
    ('1403', '原材料', 'asset', 'debit', True, {'aux_inventory': True, 'enable_qty': True}),
    ('1408', '委托加工物资', 'asset', 'debit', True, {}),
    ('1471', '存货跌价准备', 'asset', 'credit', True, {}),
    ('1511', '长期股权投资', 'asset', 'debit', True, {}),
    ('1604', '在建工程', 'asset', 'debit', True, {}),
    ('1606', '固定资产清理', 'asset', 'debit', True, {}),
    ('1701', '无形资产', 'asset', 'debit', True, {}),
    ('1702', '累计摊销', 'asset', 'credit', True, {}),
    ('2501', '长期借款', 'liability', 'credit', True, {}),
    ('4001', '生产成本', 'cost', 'debit', True, {}),
    ('4101', '制造费用', 'cost', 'debit', True, {}),
    ('5051', '其他业务收入', 'income', 'credit', True, {}),
    ('5402', '其他业务成本', 'expense', 'debit', True, {}),
    ('6111', '投资收益', 'income', 'credit', True, {}),
]

SUBJ_CURRENT_YEAR_PROFIT = '3103'
SUBJ_RETAINED_EARNINGS = '310401'


def _subject_level(code: str) -> int:
    length = len(str(code or ''))
    if length <= 4:
        return 1
    if length <= 6:
        return 2
    if length <= 8:
        return 3
    return 4


def _seed_voucher_max(book: AccountBook, prefix: str) -> int:
    """续号基准：只扫描当前账套 + 凭证字 + 期间，避免全表扫描。"""
    max_val = 0
    for number in (
        Voucher.objects.filter(book=book, number__startswith=prefix)
        .values_list('number', flat=True)
        .iterator()
    ):
        tail = str(number).rsplit('-', 1)[-1]
        if tail.isdigit():
            max_val = max(max_val, int(tail))
    return max_val


@transaction.atomic
def next_voucher_number(*, book=None, voucher_date=None, voucher_word='记') -> str:
    """
    原子分配凭证号（FIN-P0-01）。
    按 账套 + 凭证字 + 年月 维维护序列行并加行锁，杜绝并发重号；
    首次使用时以该期间已有最大号续号，兼容历史数据。
    """
    book = book or ensure_default_book()
    d = voucher_date or date.today()
    word = voucher_word or '记'
    prefix = f'{word}-{d.year}{d.month:02d}-'
    seq_key = f'Voucher:{book.id}:{prefix}'
    seq, created = DocumentNumberSequence.objects.select_for_update().get_or_create(
        key=seq_key,
        defaults={'prefix': prefix, 'last_value': 0, 'pad_width': 4},
    )
    if created:
        seq.last_value = _seed_voucher_max(book, prefix)
    seq.last_value += 1
    if seq.pad_width < 4:
        seq.pad_width = 4
    seq.save(update_fields=['last_value', 'pad_width', 'sys_update_datetime'])
    return f'{prefix}{str(seq.last_value).zfill(seq.pad_width)}'


def is_general_taxpayer() -> bool:
    """一般纳税人拆分增值税；小规模不走进项抵扣科目。"""
    try:
        from core.system_config.system_config_service import SystemConfigService

        raw = str(
            SystemConfigService.get_value('erp_invoice', 'taxpayer_type', 'general') or 'general'
        ).strip().lower()
        return raw not in {'small', 'small_scale', '小规模'}
    except Exception:
        return True


def _maybe_enqueue_finance_sync(voucher: Voucher, *, action: str):
    """
    收款/付款/费用凭证外推；失败不影响主流程。
    事务提交后才入队，避免把未提交（可能回滚）的凭证投递到外部财务系统。
    """
    voucher_id = getattr(voucher, 'id', None)

    def _enqueue():
        try:
            from core.erp.finance_sync.service import enqueue_finance_sync

            enqueue_finance_sync(voucher, action=action)
        except Exception:
            import logging

            logging.getLogger(__name__).exception(
                'enqueue finance sync failed voucher=%s action=%s',
                voucher_id,
                action,
            )

    transaction.on_commit(_enqueue)


def period_key(year: int, month: int) -> str:
    return f'{year}-{month:02d}'


def get_or_create_period(year: int, month: int, *, book: Optional[AccountBook] = None) -> AccountingPeriod:
    if month < 1 or month > 12:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '月份必须在 1-12')
    book = book or ensure_default_book()
    period, _ = AccountingPeriod.objects.get_or_create(
        book=book,
        year=year,
        month=month,
        defaults={'status': 'open'},
    )
    return period


def ensure_year_periods(year: int, *, book: Optional[AccountBook] = None) -> list[AccountingPeriod]:
    book = book or ensure_default_book()
    return [get_or_create_period(year, m, book=book) for m in range(1, 13)]


def assert_period_open(voucher_date: date, *, book: Optional[AccountBook] = None):
    """已结账期间禁止过账/作废凭证。"""
    book = book or ensure_default_book()
    period = get_or_create_period(voucher_date.year, voucher_date.month, book=book)
    if period.status == 'closed':
        raise_business_error(
            ErrorCode.ERP_PERIOD_CLOSED,
            f'会计期间 {period.period_key} 已结账，禁止记账或作废',
            data={'year': period.year, 'month': period.month},
        )
    return period


@transaction.atomic
def close_period(
    year: int,
    month: int,
    *,
    operator: str = '',
    remark: str = '',
    book: Optional[AccountBook] = None,
    require_pl_closed: bool = True,
    request=None,
) -> AccountingPeriod:
    """
    期末结账（FIN-P0-03）。
    整体事务化：期间状态、账套结至标记、余额滚存要么全成功要么全回滚；
    并对期间行加行锁，防止并发重复结账。
    FIN-P1-07：结账动作写入财务审计日志。
    """
    book = book or ensure_default_book()
    period = get_or_create_period(year, month, book=book)
    period = AccountingPeriod.objects.select_for_update().get(id=period.id)
    if period.status == 'closed':
        return period

    if month == 1:
        prev_year, prev_month = year - 1, 12
    else:
        prev_year, prev_month = year, month - 1
    has_prev_vouchers = Voucher.objects.filter(
        book=book,
        voucher_date__year=prev_year,
        voucher_date__month=prev_month,
    ).exclude(status='void').exists()
    if has_prev_vouchers:
        prev = get_or_create_period(prev_year, prev_month, book=book)
        if prev.status != 'closed':
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f'请先结账上一期间 {period_key(prev_year, prev_month)}',
            )

    unposted = Voucher.objects.filter(
        book=book,
        voucher_date__year=year,
        voucher_date__month=month,
        status__in=['draft', 'approved'],
    ).count()
    if unposted:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'仍有 {unposted} 张未记账凭证，请先记账或作废',
        )

    if require_pl_closed and not period.pl_closed:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'{period_key(year, month)} 尚未结转损益，请先执行损益结转',
        )

    month_entries = VoucherEntry.objects.filter(
        voucher__book=book,
        voucher__status='posted',
        voucher__voucher_date__year=year,
        voucher__voucher_date__month=month,
    ).aggregate(d=Sum('debit_amount'), c=Sum('credit_amount'))
    month_debit = to_money(month_entries['d'] or 0)
    month_credit = to_money(month_entries['c'] or 0)
    if month_debit != month_credit:
        raise_business_error(
            ErrorCode.ERP_VOUCHER_UNBALANCED,
            f'{period_key(year, month)} 本月凭证借贷不平衡：借 {month_debit} / 贷 {month_credit}',
        )

    # S84：关账强制复用增强检查（银行未勾对/调节差额、往来与总账等）
    from core.erp.ledger_gap import enhanced_period_checks

    for check in enhanced_period_checks(book, year, month):
        if check.get('level') != 'error':
            continue
        # 跳过损益结转时允许资产负债表暂时因未结转损益而不平
        if not require_pl_closed and check.get('code') == 'bs_identity':
            continue
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f"{period_key(year, month)} 结账检查未通过：{check.get('message') or check.get('code')}",
        )

    snapshot_before = period_snapshot(period)
    period.status = 'closed'
    period.closed_at = timezone.now()
    period.closed_by = operator or None
    if remark:
        period.remark = remark
    period.save(update_fields=['status', 'closed_at', 'closed_by', 'remark', 'sys_update_datetime'])
    book.closed_through_year = year
    book.closed_through_month = month
    book.save(update_fields=['closed_through_year', 'closed_through_month', 'sys_update_datetime'])
    # 结账后滚存期末余额到下一期间期初
    roll_forward_balances(year, month, book=book)
    audit(
        biz_type='period',
        action='close',
        biz_id=str(period.id),
        biz_number=period_key(year, month),
        book=book,
        period_year=year,
        period_month=month,
        snapshot_before=snapshot_before,
        snapshot_after=period_snapshot(period),
        request=request,
        operator=operator,
        remark=remark or f'期末结账 {period_key(year, month)}',
    )
    return period


def _next_ym(year: int, month: int) -> tuple[int, int]:
    if month == 12:
        return year + 1, 1
    return year, month + 1


def _balance_aux_keys(obj) -> dict:
    """余额表辅助维查找键（空串统一为 None，避免重复行）。"""

    def _id(name: str):
        if isinstance(obj, dict):
            raw = obj.get(name)
        else:
            raw = getattr(obj, name, None)
        s = str(raw or '').strip()
        return s or None

    return {
        'aux_customer_id': _id('aux_customer_id'),
        'aux_supplier_id': _id('aux_supplier_id'),
        'aux_dept_id': _id('aux_dept_id'),
        'aux_employee_id': _id('aux_employee_id'),
        'aux_project_id': _id('aux_project_id'),
        'aux_inventory_id': _id('aux_inventory_id'),
    }


@transaction.atomic
def roll_forward_balances(year: int, month: int, *, book: Optional[AccountBook] = None) -> int:
    """将本期期末余额滚存为下一期期初（含辅助维）。"""
    book = book or ensure_default_book()
    next_year, next_month = _next_ym(year, month)
    get_or_create_period(next_year, next_month, book=book)
    count = 0
    for bal in SubjectBalance.objects.filter(book=book, year=year, month=month):
        aux = _balance_aux_keys(bal)
        nxt, _ = SubjectBalance.objects.get_or_create(
            book=book,
            year=next_year,
            month=next_month,
            subject_id=bal.subject_id,
            **aux,
            defaults=aux,
        )
        nxt.opening_debit = to_money(bal.closing_debit)
        nxt.opening_credit = to_money(bal.closing_credit)
        nxt.closing_debit = to_money(nxt.opening_debit) + to_money(nxt.period_debit)
        nxt.closing_credit = to_money(nxt.opening_credit) + to_money(nxt.period_credit)
        nxt.save(
            update_fields=[
                'opening_debit',
                'opening_credit',
                'closing_debit',
                'closing_credit',
                'sys_update_datetime',
            ]
        )
        count += 1
    return count


@transaction.atomic
def save_opening_balances(
    rows: list[dict],
    *,
    book: Optional[AccountBook] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
    force: bool = False,
    request=None,
) -> dict:
    """
    录入/覆盖期初余额（写入启用年/月 SubjectBalance.opening_*）。
    FIN-P0-04：借贷不平衡默认阻断并回滚；force=True 时允许强制保存（须前端二次确认）。
    FIN-P1-07：录入与"强制保存"均写入财务审计日志。
    """
    book = book or ensure_default_book()
    year = year or book.start_year
    month = month or book.start_month
    get_or_create_period(year, month, book=book)
    # S113 审计#10：期初带辅助维也过 S110 同一把校验尺——
    # 假/停用维度 ID 不许落进 SubjectBalance（「不落脏维度进辅助余额」）
    from core.erp.ledger_aux_service import validate_aux_dimensions

    validate_aux_dimensions([r for r in rows if r.get('subject_id')], book=book)
    total_debit = Decimal('0')
    total_credit = Decimal('0')
    saved = 0
    for row in rows:
        subject_id = row.get('subject_id')
        if not subject_id:
            continue
        subject = AccountSubject.objects.filter(book=book, id=subject_id, is_leaf=True).first()
        if not subject:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'科目不存在或非末级: {subject_id}')
        od = to_money(row.get('opening_debit') or 0)
        oc = to_money(row.get('opening_credit') or 0)
        if od < 0 or oc < 0:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '期初金额不能为负')
        if od > 0 and oc > 0:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '同一科目期初不能借贷同时有值')
        aux = _balance_aux_keys(row)
        bal, _ = SubjectBalance.objects.get_or_create(
            book=book,
            year=year,
            month=month,
            subject_id=subject.id,
            **aux,
            defaults=aux,
        )
        bal.opening_debit = od
        bal.opening_credit = oc
        bal.closing_debit = od + to_money(bal.period_debit)
        bal.closing_credit = oc + to_money(bal.period_credit)
        bal.save(
            update_fields=[
                'opening_debit',
                'opening_credit',
                'closing_debit',
                'closing_credit',
                'sys_update_datetime',
            ]
        )
        total_debit += od
        total_credit += oc
        saved += 1

    balanced = total_debit == total_credit
    if not balanced and not force:
        raise_business_error(
            ErrorCode.ERP_OPENING_UNBALANCED,
            f'期初余额借贷不平衡，无法保存：借 {total_debit} / 贷 {total_credit}',
            data={
                'total_debit': str(total_debit),
                'total_credit': str(total_credit),
                'diff': str(total_debit - total_credit),
            },
        )
    forced = bool(not balanced and force)
    audit(
        biz_type='opening',
        action='force_save' if forced else 'update',
        biz_id=str(book.id),
        biz_number=f'{period_key(year, month)}-期初',
        book=book,
        period_year=year,
        period_month=month,
        snapshot_after={
            'saved': saved,
            'total_debit': str(total_debit),
            'total_credit': str(total_credit),
            'balanced': balanced,
            'forced': forced,
        },
        request=request,
        remark='期初余额强制保存（借贷不平衡）' if forced else '录入/覆盖期初余额',
    )
    return {
        'year': year,
        'month': month,
        'saved': saved,
        'total_debit': total_debit,
        'total_credit': total_credit,
        'balanced': balanced,
        'forced': forced,
    }


def _aux_dim_names(aux: dict) -> dict:
    """按 AUX_DIM_SPECS 批量解析辅助维 ID → 名称（查不到留空，不猜）。"""
    from core.erp.ledger_aux_service import AUX_DIM_SPECS

    out: dict = {}
    for dim, (_label, model, filters, _book_field) in AUX_DIM_SPECS.items():
        name_key = f'{dim}_name'
        val = aux.get(f'{dim}_id')
        if not val:
            out[name_key] = None
            continue
        try:
            obj = model.objects.filter(id=val, is_deleted=False, **filters).first()
            out[name_key] = getattr(obj, 'name', None) if obj else None
        except Exception:
            out[name_key] = None
    return out


def list_opening_balances(
    *, book: Optional[AccountBook] = None, year: Optional[int] = None, month: Optional[int] = None
) -> list[dict]:
    """期初余额。S113 审计#10：按 SubjectBalance 行展开——同一科目按
    辅助维拆的桶各成一行（原来 dict 按 subject_id 建 map 会互相覆盖，
    aux 桶行根本显示不出来）。"""
    book = book or ensure_default_book()
    year = year or book.start_year
    month = month or book.start_month
    ensure_default_subjects(book=book)
    subjects = AccountSubject.objects.filter(book=book, is_enabled=True, is_leaf=True).order_by('code')
    subject_map = {str(s.id): s for s in subjects}
    bal_rows = SubjectBalance.objects.filter(book=book, year=year, month=month)
    rows = []
    for bal in bal_rows:
        s = subject_map.get(str(bal.subject_id))
        if not s:
            continue
        aux = _balance_aux_keys(bal)
        row = {
            'subject_id': str(s.id),
            'subject_code': s.code,
            'subject_name': s.name,
            'subject_type': s.subject_type,
            'balance_direction': s.balance_direction,
            'opening_debit': to_money(bal.opening_debit),
            'opening_credit': to_money(bal.opening_credit),
        }
        row.update(aux)
        row.update(_aux_dim_names(aux))
        rows.append(row)
    rows.sort(key=lambda r: (r['subject_code'],))
    return rows


def subject_balance_sheet(
    *,
    book: Optional[AccountBook] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
) -> list[dict]:
    """科目余额表：期初/本期/期末。"""
    book = book or ensure_default_book()
    today = date.today()
    year = year or today.year
    month = month or today.month
    ensure_default_subjects(book=book)
    # 确保有余额行（无缓存则按分录汇总补）
    bals = {
        str(b.subject_id): b
        for b in SubjectBalance.objects.filter(book=book, year=year, month=month).select_related('subject')
    }
    # 补全有发生额但无余额缓存的科目
    start = date(year, month, 1)
    end = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    agg = (
        VoucherEntry.objects.filter(
            voucher__book=book,
            voucher__status='posted',
            voucher__voucher_date__gte=start,
            voucher__voucher_date__lt=end,
        )
        .values('subject_id', 'subject__code', 'subject__name', 'subject__subject_type', 'subject__balance_direction')
        .annotate(debit=Sum('debit_amount'), credit=Sum('credit_amount'))
    )
    result = []
    seen = set()
    for b in bals.values():
        seen.add(str(b.subject_id))
        result.append({
            'subject_id': str(b.subject_id),
            'subject_code': b.subject.code,
            'subject_name': b.subject.name,
            'subject_type': b.subject.subject_type,
            'opening_debit': to_money(b.opening_debit),
            'opening_credit': to_money(b.opening_credit),
            'period_debit': to_money(b.period_debit),
            'period_credit': to_money(b.period_credit),
            'closing_debit': to_money(b.closing_debit),
            'closing_credit': to_money(b.closing_credit),
        })
    for row in agg:
        sid = str(row['subject_id'])
        if sid in seen:
            continue
        debit = to_money(row['debit'] or 0)
        credit = to_money(row['credit'] or 0)
        result.append({
            'subject_id': sid,
            'subject_code': row['subject__code'],
            'subject_name': row['subject__name'],
            'subject_type': row['subject__subject_type'],
            'opening_debit': Decimal('0'),
            'opening_credit': Decimal('0'),
            'period_debit': debit,
            'period_credit': credit,
            'closing_debit': debit,
            'closing_credit': credit,
        })
    result.sort(key=lambda x: x['subject_code'])
    return result


@transaction.atomic
def reopen_period(
    year: int,
    month: int,
    *,
    operator: str = '',
    remark: str = '',
    book: Optional[AccountBook] = None,
    request=None,
) -> AccountingPeriod:
    """
    反结账（FIN-P0-03）：事务化 + 期间行锁，避免并发重复反结账。
    FIN-P1-07：反结账是财务域最高危操作，必须留痕。
    """
    book = book or ensure_default_book()
    period = get_or_create_period(year, month, book=book)
    period = AccountingPeriod.objects.select_for_update().get(id=period.id)
    if period.status == 'open':
        return period

    later_closed = AccountingPeriod.objects.filter(book=book, status='closed').filter(
        Q(year__gt=year) | Q(year=year, month__gt=month)
    ).exists()
    if later_closed:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '存在更晚的已结账期间，请先反结后续期间',
        )

    snapshot_before = period_snapshot(period)
    period.status = 'open'
    period.closed_at = None
    period.closed_by = None
    note = remark or ''
    if operator:
        note = f'{note} | 反结账人:{operator}' if note else f'反结账人:{operator}'
    period.remark = note or None
    period.save(update_fields=['status', 'closed_at', 'closed_by', 'remark', 'sys_update_datetime'])
    audit(
        biz_type='period',
        action='reopen',
        biz_id=str(period.id),
        biz_number=period_key(year, month),
        book=book,
        period_year=year,
        period_month=month,
        snapshot_before=snapshot_before,
        snapshot_after=period_snapshot(period),
        request=request,
        operator=operator,
        remark=note or f'反结账 {period_key(year, month)}',
    )
    return period


def ensure_default_subjects(*, book: Optional[AccountBook] = None) -> int:
    """幂等写入预置科目，返回新建数量。企业准则账套追加 ENTERPRISE_EXTRA_SUBJECTS。"""
    book = book or ensure_default_book()
    created = 0
    rows = list(DEFAULT_SUBJECTS)
    if getattr(book, 'standard', 'small') == 'enterprise':
        rows.extend(ENTERPRISE_EXTRA_SUBJECTS)
    for row in rows:
        code, name, subject_type, direction, is_leaf, flags = row
        defaults = {
            'name': name,
            'subject_type': subject_type,
            'balance_direction': direction,
            'is_leaf': is_leaf,
            'is_system': True,
            'is_enabled': True,
            'level': _subject_level(code),
            **flags,
        }
        obj, was_created = AccountSubject.objects.get_or_create(
            book=book,
            code=code,
            defaults=defaults,
        )
        if was_created:
            created += 1
        else:
            updates = []
            if obj.is_system and obj.is_leaf != is_leaf:
                obj.is_leaf = is_leaf
                updates.append('is_leaf')
            if obj.is_system and obj.name != name:
                obj.name = name
                updates.append('name')
            if obj.level != _subject_level(code):
                obj.level = _subject_level(code)
                updates.append('level')
            if obj.book_id != book.id:
                obj.book = book
                updates.append('book')
            for key, value in flags.items():
                if getattr(obj, key, None) != value:
                    setattr(obj, key, value)
                    updates.append(key)
            if obj.is_system:
                # 系统科目的部门/项目辅助开关以代码为准：flags 未声明的维度回退 False。
                # 否则 5001 等从「强制」改为「允许」后，存量账套仍保留 True，下次过账照旧被拦。
                for key in ('aux_dept', 'aux_project'):
                    want = bool(flags.get(key, False))
                    if getattr(obj, key, None) != want and key not in updates:
                        setattr(obj, key, want)
                        updates.append(key)
            if updates:
                obj.save(update_fields=[*updates, 'sys_update_datetime'])

    parent_map = {
        SUBJ_VAT: SUBJ_TAX,
        SUBJ_VAT_INPUT: SUBJ_VAT,
        SUBJ_VAT_PAID: SUBJ_VAT,
        SUBJ_VAT_OUTPUT: SUBJ_VAT,
        SUBJ_VAT_INPUT_TRANSFER: SUBJ_VAT,
        SUBJ_VAT_INPUT_PENDING: SUBJ_TAX,
        SUBJ_VAT_UNPAID: SUBJ_TAX,
        SUBJ_RETAINED_EARNINGS: '3104',
    }
    for code, parent_code in parent_map.items():
        child = AccountSubject.objects.filter(book=book, code=code).first()
        parent = AccountSubject.objects.filter(book=book, code=parent_code).first()
        if child and parent and str(child.parent_id or '') != str(parent.id):
            child.parent = parent
            child.save(update_fields=['parent', 'sys_update_datetime'])
    return created


def get_subject(code: str, *, book: Optional[AccountBook] = None) -> AccountSubject:
    book = book or ensure_default_book()
    ensure_default_subjects(book=book)
    subject = AccountSubject.objects.filter(book=book, code=code, is_enabled=True).first()
    if not subject:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, f'未找到会计科目 {code}', status_code=404)
    return subject


def _entry(subject: AccountSubject, debit: Decimal = Decimal('0'), credit: Decimal = Decimal('0'), summary: str = '', **aux):
    row = {
        'subject': subject,
        'debit_amount': to_money(debit),
        'credit_amount': to_money(credit),
        'summary': summary or None,
    }
    # 应收/应付等科目启用了辅助核算，调用方可通过 aux_* 直接透传客户/供应商
    row.update({k: v for k, v in aux.items() if v not in (None, '')})
    return row


# 系统结转/减值/账户类自动凭证：按科目合计生成，不携带部门/项目辅助
# （与「经营单据强制项目穿透」正交；客商/存货辅助仍校验）
# - red_reversal：红冲结转/计提凭证时按原分录反向，天然不带 aux
# - expense_alloc：分摊凭证据所选分摊维度生成，按部门分摊时只有部门没有项目
AUX_DIM_EXEMPT_SOURCE_TYPES = frozenset(
    {
        'bad_debt_provision',
        'period_pl_close',
        'account_transfer',
        'advance_apply',
        'fixed_asset_depr',
        'red_reversal',
        'expense_alloc',
    }
)

# 允许「无项目」但仍校验部门的来源：手工凭证常录总部管理费用等非项目费用，
# 但部门通常仍应指定。
AUX_PROJECT_EXEMPT_SOURCE_TYPES = frozenset(
    {'manual', 'hr_payroll', 'hr_payroll_pay', 'hr_social_remit'}
)

# 已知来源分类：不在上面两个豁免集里的一律走强制侧。
# 新增 source_type 必须在此声明归属，否则 test_every_source_type_declares_side 会失败——
# 这是「豁免集漏配就再炸一次」的防呆。
AUX_DIM_STRICT_SOURCE_TYPES = frozenset(
    {
        'receipt',
        'payment',
        'charge',
        'purchase_in',
        'purchase_return',
        'other_out',
        'work_order_return',
        'production_in',
        'subcontract_issue',
        'subcontract_receipt',
        'standard_cost_reval',
        'sales_out',
        'sales_return',
        'return_refund',
        'tax_invoice_certify',
        'tax_invoice_sales',
        'tax_invoice_purchase',
        'cash_journal',
        'bank_journal',
        'pm_timesheet',
        'hr_payroll',
        'hr_payroll_pay',
        'hr_social_remit',
        'pm_revenue',
    }
)


def validate_balanced_entries(entries: Iterable[dict], *, source_type: str = 'manual'):
    total_debit = Decimal('0')
    total_credit = Decimal('0')
    rows = list(entries)
    if len(rows) < 2:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '凭证至少需要两行分录')
    source = source_type or 'manual'
    skip_dept_project = source in AUX_DIM_EXEMPT_SOURCE_TYPES
    # 项目维度可单独放宽（手工凭证允许录非项目费用），部门维度仍按原规则校验
    skip_project = skip_dept_project or source in AUX_PROJECT_EXEMPT_SOURCE_TYPES

    for row in rows:
        subject = row.get('subject')
        debit = to_money(row.get('debit_amount') or 0)
        credit = to_money(row.get('credit_amount') or 0)
        if debit < 0 or credit < 0:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '分录金额不能为负')
        if debit > 0 and credit > 0:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '同一分录不能同时有借方和贷方')
        if debit == 0 and credit == 0:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '分录借贷金额不能同时为 0')
        if subject is not None:
            if getattr(subject, 'aux_customer', False) and not row.get('aux_customer_id'):
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    f'科目 {subject.code} 启用客户核算，请选择客户',
                )
            if getattr(subject, 'aux_supplier', False) and not row.get('aux_supplier_id'):
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    f'科目 {subject.code} 启用供应商核算，请选择供应商',
                )
            if (
                not skip_dept_project
                and getattr(subject, 'aux_dept', False)
                and not row.get('aux_dept_id')
            ):
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    f'科目 {subject.code} 启用部门核算，请在业务单据或凭证分录上选择部门',
                )
            if getattr(subject, 'aux_employee', False) and not row.get('aux_employee_id'):
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    f'科目 {subject.code} 启用员工核算，请选择员工',
                )
            if (
                not skip_project
                and getattr(subject, 'aux_project', False)
                and not row.get('aux_project_id')
            ):
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    f'科目 {subject.code} 启用项目核算，请在业务单据或凭证分录上选择项目',
                )
            if getattr(subject, 'aux_inventory', False) and not row.get('aux_inventory_id'):
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    f'科目 {subject.code} 启用存货核算，请选择存货',
                )
            if not getattr(subject, 'is_leaf', True):
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    f'科目 {subject.code} 非末级，不可录入分录',
                )
        total_debit += debit
        total_credit += credit

    if total_debit != total_credit:
        raise_business_error(
            ErrorCode.ERP_VOUCHER_UNBALANCED,
            f'借贷不平衡：借方 {total_debit} / 贷方 {total_credit}',
            data={'total_debit': str(total_debit), 'total_credit': str(total_credit)},
        )
    return total_debit, total_credit


def _apply_balance_delta(voucher: Voucher, *, sign: int = 1):
    """过账 +1 / 反过账 -1 更新 SubjectBalance（按辅助维分桶）。"""
    if not voucher.book_id:
        return
    year, month = voucher.voucher_date.year, voucher.voucher_date.month
    for entry in voucher.entries.select_related('subject').all():
        aux = _balance_aux_keys(entry)
        bal, _ = SubjectBalance.objects.get_or_create(
            book_id=voucher.book_id,
            year=year,
            month=month,
            subject_id=entry.subject_id,
            **aux,
            defaults=aux,
        )
        bal.period_debit = to_money(bal.period_debit) + sign * to_money(entry.debit_amount)
        bal.period_credit = to_money(bal.period_credit) + sign * to_money(entry.credit_amount)
        bal.closing_debit = to_money(bal.opening_debit) + to_money(bal.period_debit)
        bal.closing_credit = to_money(bal.opening_credit) + to_money(bal.period_credit)
        bal.save(
            update_fields=[
                'period_debit',
                'period_credit',
                'closing_debit',
                'closing_credit',
                'sys_update_datetime',
            ]
        )


def _entry_aux_kwargs(row: dict) -> dict:
    keys = [
        'aux_customer_id',
        'aux_customer_name',
        'aux_supplier_id',
        'aux_supplier_name',
        'aux_dept_id',
        'aux_dept_name',
        'aux_employee_id',
        'aux_employee_name',
        'aux_project_id',
        'aux_project_name',
        'aux_inventory_id',
        'aux_inventory_name',
        'cash_flow_item',
        'quantity',
        'unit_price',
    ]
    return {k: row.get(k) for k in keys if row.get(k) not in (None, '')}


@transaction.atomic
def create_voucher(
    *,
    voucher_date: date,
    summary: str,
    entries: list[dict],
    source_type: str = 'manual',
    source_id: Optional[str] = None,
    source_number: Optional[str] = None,
    status: str = 'posted',
    number: Optional[str] = None,
    remark: str = '',
    creator=None,
    book: Optional[AccountBook] = None,
    voucher_word: str = '记',
    attachment_count: int = 0,
    auto_post: bool = True,
    request=None,
) -> Voucher:
    book = book or ensure_default_book()
    assert_period_open(voucher_date, book=book)
    total_debit, total_credit = validate_balanced_entries(
        entries, source_type=source_type or 'manual'
    )
    # S110：辅助维度有效性（存在/启用/属当前账套）——所有来源同一把尺
    validate_aux_dimensions(entries, book=book)

    # 自动凭证默认直接过账；手工可走审核
    if status == 'posted' and book.require_approve and source_type == 'manual' and not auto_post:
        status = 'draft'

    voucher = Voucher(
        book=book,
        number=number or next_voucher_number(book=book, voucher_date=voucher_date, voucher_word=voucher_word),
        voucher_word=voucher_word or '记',
        voucher_date=voucher_date,
        attachment_count=attachment_count or 0,
        summary=summary or '',
        status=status,
        source_type=source_type,
        source_id=source_id,
        source_number=source_number,
        total_debit=total_debit,
        total_credit=total_credit,
        remark=remark or None,
    )
    if status == 'posted':
        voucher.posted_at = timezone.now()
        voucher.posted_by = getattr(creator, 'username', None) or getattr(creator, 'name', None) or ''
    if creator is not None:
        voucher.sys_creator = creator
    voucher.save()

    for idx, row in enumerate(entries, start=1):
        VoucherEntry.objects.create(
            voucher=voucher,
            subject=row['subject'],
            summary=row.get('summary') or summary or None,
            debit_amount=to_money(row.get('debit_amount') or 0),
            credit_amount=to_money(row.get('credit_amount') or 0),
            line_no=idx,
            **_entry_aux_kwargs(row),
        )
    if voucher.status == 'posted':
        _apply_balance_delta(voucher, sign=1)
        _maybe_enqueue_finance_sync(voucher, action='create')
    # 业务自动凭证量很大，只对手工制单留痕，避免日志表被自动凭证淹没
    if source_type == 'manual':
        _audit_voucher(voucher, 'create', request=request)
    return voucher


def _audit_voucher(
    voucher: Voucher,
    action: str,
    *,
    before: Optional[dict] = None,
    request=None,
    operator: str = '',
    remark: str = '',
):
    """FIN-P1-07：凭证类操作统一留痕。"""
    v_date = getattr(voucher, 'voucher_date', None)
    audit(
        biz_type='voucher',
        action=action,
        biz_id=str(voucher.id),
        biz_number=voucher.number,
        book=getattr(voucher, 'book', None),
        period_year=v_date.year if v_date else None,
        period_month=v_date.month if v_date else None,
        snapshot_before=before,
        snapshot_after=voucher_snapshot(voucher),
        request=request,
        operator=operator,
        remark=remark,
    )


def find_active_auto_voucher(
    source_type: str, source_id: str, *, book: Optional[AccountBook] = None
) -> Optional[Voucher]:
    qs = Voucher.objects.filter(
        source_type=source_type,
        source_id=str(source_id),
        status='posted',
    )
    if book is not None:
        qs = qs.filter(book=book)
    return qs.order_by('-sys_create_datetime').first()


@transaction.atomic
def approve_voucher(voucher: Voucher, *, operator: str = '', request=None) -> Voucher:
    if voucher.status != 'draft':
        raise_business_error(ErrorCode.ERP_VOUCHER_STATUS_FORBIDDEN, '仅草稿凭证可审核')
    assert_period_open(voucher.voucher_date, book=voucher.book)
    before = voucher_snapshot(voucher)
    voucher.status = 'approved'
    voucher.approved_by = operator or None
    voucher.approved_at = timezone.now()
    voucher.save(update_fields=['status', 'approved_by', 'approved_at', 'sys_update_datetime'])
    _audit_voucher(voucher, 'approve', before=before, request=request, operator=operator)
    return voucher


@transaction.atomic
def unapprove_voucher(voucher: Voucher, *, request=None) -> Voucher:
    if voucher.status != 'approved':
        raise_business_error(ErrorCode.ERP_VOUCHER_STATUS_FORBIDDEN, '仅已审核凭证可反审核')
    assert_period_open(voucher.voucher_date, book=voucher.book)
    before = voucher_snapshot(voucher)
    voucher.status = 'draft'
    voucher.approved_by = None
    voucher.approved_at = None
    voucher.save(update_fields=['status', 'approved_by', 'approved_at', 'sys_update_datetime'])
    _audit_voucher(voucher, 'unapprove', before=before, request=request)
    return voucher


@transaction.atomic
def post_voucher(voucher: Voucher, *, operator: str = '', request=None) -> Voucher:
    book = voucher.book or ensure_default_book()
    if voucher.status == 'posted':
        return voucher
    if book.require_approve and voucher.status != 'approved':
        raise_business_error(ErrorCode.ERP_VOUCHER_STATUS_FORBIDDEN, '请先审核再记账')
    if voucher.status not in ('draft', 'approved'):
        raise_business_error(ErrorCode.ERP_VOUCHER_STATUS_FORBIDDEN, '当前状态不可记账')
    assert_period_open(voucher.voucher_date, book=book)
    before = voucher_snapshot(voucher)
    voucher.status = 'posted'
    voucher.posted_by = operator or None
    voucher.posted_at = timezone.now()
    voucher.save(update_fields=['status', 'posted_by', 'posted_at', 'sys_update_datetime'])
    _apply_balance_delta(voucher, sign=1)
    _maybe_enqueue_finance_sync(voucher, action='create')
    _audit_voucher(voucher, 'post', before=before, request=request, operator=operator)
    return voucher


@transaction.atomic
def unpost_voucher(voucher: Voucher, *, operator: str = '', request=None) -> Voucher:
    """反记账：已过账 → 已审核（若需审核）或草稿。"""
    if voucher.status != 'posted':
        raise_business_error(ErrorCode.ERP_VOUCHER_STATUS_FORBIDDEN, '仅已过账凭证可反记账')
    book = voucher.book or ensure_default_book()
    assert_period_open(voucher.voucher_date, book=book)
    before = voucher_snapshot(voucher)
    _apply_balance_delta(voucher, sign=-1)
    voucher.status = 'approved' if book.require_approve else 'draft'
    voucher.posted_by = None
    voucher.posted_at = None
    voucher.save(update_fields=['status', 'posted_by', 'posted_at', 'sys_update_datetime'])
    _maybe_enqueue_finance_sync(voucher, action='void')
    _audit_voucher(
        voucher, 'unpost', before=before, request=request, operator=operator, remark='反记账'
    )
    return voucher


@transaction.atomic
def update_draft_voucher(
    voucher: Voucher,
    *,
    voucher_date: date,
    summary: str,
    entries: list[dict],
    remark: str = '',
    voucher_word: str = '记',
    number: Optional[str] = None,
    attachment_count: int = 0,
    request=None,
) -> Voucher:
    """仅草稿可改。"""
    if voucher.status != 'draft':
        raise_business_error(ErrorCode.ERP_VOUCHER_STATUS_FORBIDDEN, '仅草稿凭证可修改')
    book = voucher.book or ensure_default_book()
    assert_period_open(voucher_date, book=book)
    total_debit, total_credit = validate_balanced_entries(
        entries, source_type=getattr(voucher, 'source_type', None) or 'manual'
    )
    validate_aux_dimensions(entries, book=book)
    before = voucher_snapshot(voucher)
    voucher.voucher_date = voucher_date
    voucher.summary = summary or ''
    voucher.remark = remark or None
    voucher.voucher_word = voucher_word or '记'
    voucher.attachment_count = attachment_count or 0
    voucher.total_debit = total_debit
    voucher.total_credit = total_credit
    if number:
        voucher.number = number
    voucher.save()
    voucher.entries.all().delete()
    for idx, row in enumerate(entries, start=1):
        VoucherEntry.objects.create(
            voucher=voucher,
            subject=row['subject'],
            summary=row.get('summary') or summary or None,
            debit_amount=to_money(row.get('debit_amount') or 0),
            credit_amount=to_money(row.get('credit_amount') or 0),
            line_no=idx,
            **_entry_aux_kwargs(row),
        )
    _audit_voucher(voucher, 'update', before=before, request=request)
    return voucher


@transaction.atomic
def void_voucher(voucher: Voucher, remark: str = '', *, request=None):
    before = voucher_snapshot(voucher)
    if voucher.status == 'void':
        return voucher
    if voucher.status == 'posted':
        assert_period_open(voucher.voucher_date, book=voucher.book)
        _apply_balance_delta(voucher, sign=-1)
        voucher.status = 'void'
        if remark:
            voucher.remark = remark
        voucher.save(update_fields=['status', 'remark', 'sys_update_datetime'])
        _maybe_enqueue_finance_sync(voucher, action='void')
        _audit_voucher(voucher, 'void', before=before, request=request, remark=remark)
        return voucher
    if voucher.status in ('draft', 'approved'):
        voucher.status = 'void'
        if remark:
            voucher.remark = remark
        voucher.save(update_fields=['status', 'remark', 'sys_update_datetime'])
        _audit_voucher(voucher, 'void', before=before, request=request, remark=remark)
        return voucher
    raise_business_error(ErrorCode.ERP_VOUCHER_STATUS_FORBIDDEN, '当前状态不可作废')


@transaction.atomic
def create_red_reversal(voucher: Voucher, *, creator=None, request=None) -> Voucher:
    """红字冲销：生成借贷相反的已过账凭证。"""
    if voucher.status != 'posted':
        raise_business_error(ErrorCode.ERP_VOUCHER_STATUS_FORBIDDEN, '仅已过账凭证可红字冲销')
    assert_period_open(voucher.voucher_date, book=voucher.book)
    entries = []
    for row in voucher.entries.select_related('subject').all():
        entries.append({
            'subject': row.subject,
            'debit_amount': row.credit_amount,
            'credit_amount': row.debit_amount,
            'summary': f'红字冲销 {voucher.number}',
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
        })
    rev = create_voucher(
        voucher_date=date.today(),
        summary=f'红字冲销 {voucher.number}',
        entries=entries,
        source_type='red_reversal',
        source_id=str(voucher.id),
        source_number=voucher.number,
        status='posted',
        book=voucher.book,
        creator=creator,
        auto_post=True,
    )
    rev.reversed_from = voucher
    rev.save(update_fields=['reversed_from', 'sys_update_datetime'])
    _audit_voucher(
        rev,
        'reverse',
        before=voucher_snapshot(voucher),
        request=request,
        remark=f'红字冲销原凭证 {voucher.number}',
    )
    return rev


@transaction.atomic
def close_profit_and_loss(
    year: int,
    month: int,
    *,
    book: Optional[AccountBook] = None,
    creator=None,
    request=None,
) -> Optional[Voucher]:
    """结转损益：收入贷方余额、费用借方余额结转到本年利润。"""
    book = book or ensure_default_book()
    ensure_default_subjects(book=book)
    period = get_or_create_period(year, month, book=book)
    if period.status == 'closed':
        raise_business_error(ErrorCode.ERP_PERIOD_CLOSED, '期间已结账，无法结转损益')
    if period.pl_closed:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '本月已结转损益')

    qs = VoucherEntry.objects.filter(
        voucher__book=book,
        voucher__status='posted',
        voucher__voucher_date__year=year,
        voucher__voucher_date__month=month,
        subject__subject_type__in=['income', 'expense', 'cost'],
    )
    rows = qs.values('subject_id', 'subject__code', 'subject__subject_type').annotate(
        debit=Sum('debit_amount'), credit=Sum('credit_amount')
    )
    profit = get_subject(SUBJ_CURRENT_YEAR_PROFIT, book=book)
    entries = []
    summary = f'{year}-{month:02d} 损益结转'
    for row in rows:
        debit = to_money(row['debit'] or 0)
        credit = to_money(row['credit'] or 0)
        subject = AccountSubject.objects.get(id=row['subject_id'])
        if row['subject__subject_type'] == 'income':
            net = credit - debit
            if net == 0:
                continue
            # 结转收入：借收入 贷本年利润
            entries.append(_entry(subject, debit=net, summary=summary))
            entries.append(_entry(profit, credit=net, summary=summary))
        else:
            net = debit - credit
            if net == 0:
                continue
            # 结转费用/成本：借本年利润 贷费用
            entries.append(_entry(profit, debit=net, summary=summary))
            entries.append(_entry(subject, credit=net, summary=summary))

    if not entries:
        # 仍可能需要 12 月利润分配结转
        if month != 12:
            period.pl_closed = True
            period.save(update_fields=['pl_closed', 'sys_update_datetime'])
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '本月无损益发生额可结转')

    voucher = None
    if entries:
        voucher = create_voucher(
            voucher_date=date(year, month, 28),
            summary=summary,
            entries=entries,
            source_type='period_pl_close',
            source_id=f'{book.id}:{year}-{month:02d}',
            source_number=period.period_key,
            status='posted',
            book=book,
            creator=creator,
            voucher_word='转',
            auto_post=True,
        )

    # 12 月：本年利润 → 利润分配-未分配利润（对齐好会计/精斗云年结）
    if month == 12:
        profit = get_subject(SUBJ_CURRENT_YEAR_PROFIT, book=book)
        retained = get_subject(SUBJ_RETAINED_EARNINGS, book=book)
        # 损益结转后本年利润余额
        agg = VoucherEntry.objects.filter(
            voucher__book=book,
            voucher__status='posted',
            voucher__voucher_date__year=year,
            subject=profit,
        ).aggregate(d=Sum('debit_amount'), c=Sum('credit_amount'))
        net = to_money(agg['c'] or 0) - to_money(agg['d'] or 0)
        if net != 0:
            ye_summary = f'{year} 年本年利润结转未分配利润'
            if net > 0:
                ye_entries = [
                    _entry(profit, debit=net, summary=ye_summary),
                    _entry(retained, credit=net, summary=ye_summary),
                ]
            else:
                amt = abs(net)
                ye_entries = [
                    _entry(retained, debit=amt, summary=ye_summary),
                    _entry(profit, credit=amt, summary=ye_summary),
                ]
            create_voucher(
                voucher_date=date(year, 12, 31),
                summary=ye_summary,
                entries=ye_entries,
                source_type='period_pl_close',
                source_id=f'{book.id}:{year}-YE',
                source_number=f'{year}-YE',
                status='posted',
                book=book,
                creator=creator,
                voucher_word='转',
                auto_post=True,
            )

    if not entries and month != 12:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '本月无损益发生额可结转')

    period.pl_closed = True
    period.save(update_fields=['pl_closed', 'sys_update_datetime'])
    audit(
        biz_type='period',
        action='close',
        biz_id=str(period.id),
        biz_number=f'{period_key(year, month)}-损益结转',
        book=book,
        period_year=year,
        period_month=month,
        snapshot_before={'pl_closed': False},
        snapshot_after={'pl_closed': True, 'voucher': voucher.number if voucher else None},
        request=request,
        remark=f'结转损益 {period_key(year, month)}',
    )
    return voucher


def sync_auto_voucher_by_status(
    *,
    source_type: str,
    source_id: str,
    old_status: str,
    new_status: str,
    build_entries,
    voucher_date: date,
    summary: str,
    source_number: str = '',
    post_statuses: tuple[str, ...] = ('completed',),
    book: Optional[AccountBook] = None,
):
    """
    业务单据状态变化时同步自动凭证：
    - 进入 post_statuses：生成已过账凭证（若尚无）
    - 离开 post_statuses：作废已过账自动凭证
    """
    book = book or ensure_default_book()
    ensure_default_subjects(book=book)
    entered = old_status not in post_statuses and new_status in post_statuses
    left = old_status in post_statuses and new_status not in post_statuses

    if entered:
        existing = find_active_auto_voucher(source_type, source_id, book=book)
        if existing:
            return existing
        entries = build_entries()
        if not entries:
            return None
        return create_voucher(
            voucher_date=voucher_date or date.today(),
            summary=summary,
            entries=entries,
            source_type=source_type,
            source_id=str(source_id),
            source_number=source_number or None,
            status='posted',
            book=book,
            auto_post=True,
        )

    if left:
        existing = find_active_auto_voucher(source_type, source_id, book=book)
        if existing:
            return void_voucher(existing, remark=f'来源单据状态由 {old_status} 变更为 {new_status}')
    return None


def find_active_cash_journal(
    source_type: str, source_id: str, *, book: Optional[AccountBook] = None
):
    """按业务来源查找未删除的现金/银行日记账。"""
    from core.erp.ledger_model import JournalEntry

    book = book or ensure_default_book()
    return (
        JournalEntry.objects.filter(
            book=book,
            source_type=source_type,
            source_id=str(source_id),
            is_deleted=False,
        )
        .order_by('-sys_create_datetime')
        .first()
    )


def sync_cash_journal_by_status(
    *,
    source_type: str,
    source_id: str,
    old_status: str,
    new_status: str,
    build_payload,
    post_statuses: tuple[str, ...] = ('completed',),
    book: Optional[AccountBook] = None,
):
    """
    业务单据状态变化时同步唯一现金/银行日记账（S84）：
    - 进入 post_statuses：生成日记账（若尚无），并挂接已过账自动凭证；
    - 离开 post_statuses：解除银行勾对后软删除日记账。
    不另行生成凭证，避免与收款/付款/退款自动凭证重复。
    """
    from core.erp.ledger_model import BankStatementLine, JournalEntry

    book = book or ensure_default_book()
    entered = old_status not in post_statuses and new_status in post_statuses
    left = old_status in post_statuses and new_status not in post_statuses

    if entered:
        existing = find_active_cash_journal(source_type, source_id, book=book)
        if existing:
            voucher = find_active_auto_voucher(source_type, source_id, book=book)
            if voucher and existing.voucher_id != voucher.id:
                existing.voucher = voucher
                existing.save(update_fields=['voucher', 'sys_update_datetime'])
            return existing
        payload = build_payload()
        if not payload:
            return None
        amount = to_money(payload.get('amount') or 0)
        if amount <= 0:
            return None
        voucher = find_active_auto_voucher(source_type, source_id, book=book)
        entry = JournalEntry(
            book=book,
            journal_type=payload.get('journal_type') or 'bank',
            entry_date=payload.get('entry_date') or date.today(),
            direction=payload.get('direction') or 'in',
            amount=amount,
            counterparty=payload.get('counterparty') or '',
            summary=payload.get('summary') or '',
            bank_account_name=payload.get('bank_account_name') or '',
            remark=payload.get('remark'),
            source_type=source_type,
            source_id=str(source_id),
            source_number=payload.get('source_number') or '',
            voucher=voucher,
        )
        entry.save()
        return entry

    if left:
        existing = find_active_cash_journal(source_type, source_id, book=book)
        if not existing:
            return None
        matched = BankStatementLine.objects.filter(
            matched_journal=existing, is_matched=True, is_deleted=False
        )
        for line in matched:
            line.is_matched = False
            line.matched_journal = None
            line.save(update_fields=['is_matched', 'matched_journal', 'sys_update_datetime'])
        existing.is_deleted = True
        existing.save(update_fields=['is_deleted', 'sys_update_datetime'])
        return existing
    return None


def _journal_type_for_account(account) -> str:
    if account is not None and getattr(account, 'type', None) == 'cash':
        return 'cash'
    return 'bank'


def _account_display_name(account) -> str:
    if account is None:
        return ''
    return getattr(account, 'name', '') or ''


def sync_receipt_cash_journal(receipt, old_status: str, new_status: str):
    """收款完成 → 收入日记账。"""

    def build():
        amount = to_money(getattr(receipt, 'total_amount', 0) or 0)
        if amount <= 0:
            return None
        account = getattr(receipt, 'account', None)
        client = getattr(receipt, 'client', None)
        return {
            'journal_type': _journal_type_for_account(account),
            'entry_date': getattr(receipt, 'receipt_date', None) or date.today(),
            'direction': 'in',
            'amount': amount,
            'counterparty': getattr(client, 'name', '') or '',
            'summary': f'收款 {receipt.number}',
            'bank_account_name': _account_display_name(account),
            'source_number': receipt.number,
        }

    return sync_cash_journal_by_status(
        source_type='receipt',
        source_id=str(receipt.id),
        old_status=old_status,
        new_status=new_status,
        build_payload=build,
        post_statuses=('completed',),
    )


def sync_payment_cash_journal(payment, old_status: str, new_status: str):
    """付款完成 → 支出日记账。"""

    def build():
        amount = to_money(getattr(payment, 'total_amount', 0) or 0)
        if amount <= 0:
            return None
        account = getattr(payment, 'account', None)
        supplier = getattr(payment, 'supplier', None)
        return {
            'journal_type': _journal_type_for_account(account),
            'entry_date': getattr(payment, 'payment_date', None) or date.today(),
            'direction': 'out',
            'amount': amount,
            'counterparty': getattr(supplier, 'name', '') or '',
            'summary': f'付款 {payment.number}',
            'bank_account_name': _account_display_name(account),
            'source_number': payment.number,
        }

    return sync_cash_journal_by_status(
        source_type='payment',
        source_id=str(payment.id),
        old_status=old_status,
        new_status=new_status,
        build_payload=build,
        post_statuses=('completed',),
    )


def sync_return_refund_cash_journal(refund, old_status: str, new_status: str):
    """退货退款完成 → 客户退款记支出，供应商退款记收入。"""

    def build():
        amount = to_money(getattr(refund, 'amount', 0) or 0)
        if amount <= 0:
            return None
        account = getattr(refund, 'account', None)
        is_customer = getattr(refund, 'refund_type', '') == 'customer'
        if is_customer:
            doc = getattr(refund, 'sales_return', None)
            party = getattr(doc, 'client', None) if doc is not None else None
            direction = 'out'
        else:
            doc = getattr(refund, 'purchase_return', None)
            party = getattr(doc, 'supplier', None) if doc is not None else None
            direction = 'in'
        return {
            'journal_type': _journal_type_for_account(account),
            'entry_date': getattr(refund, 'refund_date', None) or date.today(),
            'direction': direction,
            'amount': amount,
            'counterparty': getattr(party, 'name', '') or '',
            'summary': f'退货退款 {refund.number}',
            'bank_account_name': _account_display_name(account),
            'source_number': refund.number,
        }

    return sync_cash_journal_by_status(
        source_type='return_refund',
        source_id=str(refund.id),
        old_status=old_status,
        new_status=new_status,
        build_payload=build,
        post_statuses=('completed',),
    )


def subject_for_settle_account(account, *, book: Optional[AccountBook] = None) -> AccountSubject:
    """结算账户 → 现金/银行科目（现金走 1001，其余默认 1002）。"""
    book = book or ensure_default_book()
    if account is not None and getattr(account, 'type', None) == 'cash':
        return get_subject(SUBJ_CASH, book=book)
    return get_subject(SUBJ_BANK, book=book)


def _aux_party(doc, kind: str) -> dict:
    """
    构造应收/应付分录的辅助核算字段。

    预置科目里 1122 应收账款启用了客户核算、2202 应付账款启用了供应商核算，
    validate_balanced_entries 会强制要求 aux_customer_id / aux_supplier_id，
    自动凭证不带就会被整张拒绝（收款/付款一完成即报错）。
    """
    if kind == 'customer':
        party = getattr(doc, 'client', None)
        party_id = getattr(party, 'id', None) or getattr(doc, 'client_id', None)
        if not party_id:
            return {}
        return {
            'aux_customer_id': str(party_id),
            'aux_customer_name': getattr(party, 'name', None),
        }
    party = getattr(doc, 'supplier', None)
    party_id = getattr(party, 'id', None) or getattr(doc, 'supplier_id', None)
    if not party_id:
        return {}
    return {
        'aux_supplier_id': str(party_id),
        'aux_supplier_name': getattr(party, 'name', None),
    }


def _aux_dept_project(doc) -> dict:
    """
    从业务单（及来源单）取部门/项目，写入损益类自动凭证分录。

    对齐用友/金蝶：业务单据上的部门、核算项目透传到收入/成本/费用分录；
    科目启用对应辅助核算时，缺维度会在 validate_balanced_entries 拒绝生凭证。
    """
    sources = [doc]
    so = getattr(doc, 'sales_order', None)
    if so is not None:
        sources.append(so)
    elif getattr(doc, 'sales_order_id', None):
        try:
            from core.erp.sales_model import SalesOrder

            so = (
                SalesOrder.objects.filter(id=doc.sales_order_id)
                .select_related('dept')
                .first()
            )
            if so:
                sources.append(so)
        except Exception:
            pass

    po = getattr(doc, 'purchase_order', None)
    if po is not None:
        sources.append(po)
    elif getattr(doc, 'purchase_order_id', None):
        try:
            from core.erp.purchase_model import PurchaseOrder

            po = (
                PurchaseOrder.objects.filter(id=doc.purchase_order_id)
                .select_related('dept')
                .first()
            )
            if po:
                sources.append(po)
        except Exception:
            pass

    pin = getattr(doc, 'purchase_in', None)
    if pin is not None:
        sources.append(pin)
        nested_po = getattr(pin, 'purchase_order', None)
        if nested_po is not None:
            sources.append(nested_po)
    elif getattr(doc, 'purchase_in_id', None):
        try:
            from core.erp.purchase_model import PurchaseIn

            pin = (
                PurchaseIn.objects.filter(id=doc.purchase_in_id)
                .select_related('dept', 'purchase_order', 'purchase_order__dept')
                .first()
            )
            if pin:
                sources.append(pin)
                if getattr(pin, 'purchase_order', None):
                    sources.append(pin.purchase_order)
        except Exception:
            pass

    sout = getattr(doc, 'sales_out', None)
    if sout is not None:
        sources.append(sout)
        nested_so = getattr(sout, 'sales_order', None)
        if nested_so is not None:
            sources.append(nested_so)
    elif getattr(doc, 'sales_out_id', None):
        try:
            from core.erp.sales_model import SalesOut

            sout = (
                SalesOut.objects.filter(id=doc.sales_out_id)
                .select_related('dept', 'sales_order', 'sales_order__dept')
                .first()
            )
            if sout:
                sources.append(sout)
                if getattr(sout, 'sales_order', None):
                    sources.append(sout.sales_order)
        except Exception:
            pass

    dept_id = None
    dept_name = None
    project_id = None
    project_name = None
    for src in sources:
        if not dept_id:
            did = getattr(src, 'dept_id', None)
            if did:
                dept_id = str(did)
                d = getattr(src, 'dept', None)
                dept_name = getattr(d, 'name', None) if d is not None else None
        if not project_id:
            pid = getattr(src, 'project_id', None)
            if pid:
                project_id = str(pid)
                project_name = getattr(src, 'project_name', None)

    if project_id and not project_name:
        try:
            from core.erp.ledger_model import AccountingProject

            p = AccountingProject.objects.filter(id=project_id, is_deleted=False).first()
            if p:
                project_name = p.name
        except Exception:
            pass

    out: dict = {}
    if dept_id:
        out['aux_dept_id'] = dept_id
        out['aux_dept_name'] = dept_name
    if project_id:
        out['aux_project_id'] = project_id
        out['aux_project_name'] = project_name
    return out


def _inventory_entries(
    doc,
    subject: AccountSubject,
    summary: str,
    *,
    debit: bool,
    deduct_tax: bool,
    fallback_amount,
):
    """
    展开 1405 库存商品分录。

    预置科目里 1405 启用了存货核算，validate_balanced_entries 强制要求
    aux_inventory_id；而一张单据可能有多个存货，单条汇总分录无法承载「哪个存货」，
    因此必须按单据明细逐行展开，每行带自己的存货。

    deduct_tax：一般纳税人有进项税时，库存按不含税金额入账。
    没有明细可展开时退回单条汇总分录，此时仍会因缺少存货被拒绝——这是有意为之：
    无法归集到具体存货的库存金额不应静默入账。
    """
    rows = []
    items = getattr(doc, 'items', None)
    if items is not None:
        for item in items.all():
            goods_id = getattr(item, 'goods_id', None)
            if not goods_id:
                continue
            line_total = to_money(getattr(item, 'total_amount', 0) or 0)
            line_tax = to_money(getattr(item, 'tax_amount', 0) or 0) if deduct_tax else Decimal('0')
            amount = to_money(line_total - line_tax)
            if amount == 0:
                continue
            rows.append((goods_id, getattr(item, 'goods', None), amount))

    if not rows:
        return [
            _entry(
                subject,
                debit=fallback_amount if debit else Decimal('0'),
                credit=Decimal('0') if debit else fallback_amount,
                summary=summary,
            )
        ]

    return [
        _entry(
            subject,
            debit=amount if debit else Decimal('0'),
            credit=Decimal('0') if debit else amount,
            summary=summary,
            aux_inventory_id=str(goods_id),
            aux_inventory_name=getattr(goods, 'name', None),
        )
        for goods_id, goods, amount in rows
    ]


def sync_receipt_voucher(receipt, old_status: str, new_status: str):
    """收款凭证：核销出库/期初 → 贷应收；预收 → 贷预收。"""
    from core.erp.arap_service import split_receipt_amounts

    def build():
        parts = split_receipt_amounts(receipt)
        total = to_money(parts['total'] or getattr(receipt, 'total_amount', 0))
        if total <= 0:
            return []
        cash_bank = subject_for_settle_account(getattr(receipt, 'account', None))
        summary = f'收款 {receipt.number}'
        aux = _aux_party(receipt, 'customer')
        entries = [_entry(cash_bank, debit=total, summary=summary)]
        ar_amt = to_money(parts['ar'] + parts['opening'])
        adv_amt = to_money(parts['advance'])
        if ar_amt <= 0 and adv_amt <= 0:
            # 未指定核销明细：整笔默认冲应收，否则只生成单边分录，校验「至少两行分录」直接失败
            logging.getLogger(__name__).warning(
                '收款单 %s 无核销明细，凭证按整笔冲应收处理', getattr(receipt, 'number', receipt.id)
            )
            ar_amt = total
        if ar_amt > 0:
            entries.append(
                _entry(get_subject(SUBJ_AR), credit=ar_amt, summary=summary, **aux)
            )
        if adv_amt > 0:
            entries.append(
                _entry(
                    get_subject(SUBJ_ADVANCE_RECEIPT),
                    credit=adv_amt,
                    summary=f'{summary} 预收',
                    **aux,
                )
            )
        return entries

    voucher = sync_auto_voucher_by_status(
        source_type='receipt',
        source_id=str(receipt.id),
        old_status=old_status,
        new_status=new_status,
        build_entries=build,
        voucher_date=getattr(receipt, 'receipt_date', None) or date.today(),
        summary=f'收款单 {receipt.number}',
        source_number=receipt.number,
        post_statuses=('completed',),
    )
    sync_receipt_cash_journal(receipt, old_status, new_status)
    return voucher


def sync_other_out_voucher(other_out, old_status: str, new_status: str):
    """领料出库凭证：借 生产成本 / 贷 库存商品（按存货展开，借方带项目·部门）。

    只对 `material`（领料出库）生成成本凭证：盘亏、调拨、报废等不构成项目材料成本，
    一律入账会把非成本损耗计进项目损益，故用类型白名单。
    """
    cost_type = 'material'

    def build():
        if getattr(other_out, 'type', None) != cost_type:
            return []
        rows = []
        total = Decimal('0')
        for item in other_out.items.select_related('goods').all():
            goods_id = getattr(item, 'goods_id', None)
            if not goods_id:
                continue
            qty = to_money(getattr(item, 'quantity', 0) or 0)
            unit_cost = to_money(getattr(item, 'cost_price', 0) or 0)
            amount = to_money(qty * unit_cost)
            if amount <= 0:
                continue
            rows.append((goods_id, getattr(item, 'goods', None), amount))
            total += amount
        if not rows:
            logging.getLogger(__name__).warning(
                '领料出库单 %s 无成本金额（缺少成本单价），未生成成本凭证',
                getattr(other_out, 'number', ''),
            )
            return []
        summary = f'领料出库 {other_out.number}'
        dims = _aux_dept_project(other_out)
        try:
            cost_subject = get_subject('4001')
        except BusinessException:
            # 小企业准则账套没有 4001 生产成本，退回主营业务成本
            cost_subject = get_subject(SUBJ_COGS)
        entries = [_entry(cost_subject, debit=total, summary=summary, **dims)]
        entries.extend(
            _entry(
                get_subject(SUBJ_INVENTORY),
                credit=amount,
                summary=summary,
                aux_inventory_id=str(goods_id),
                aux_inventory_name=getattr(goods, 'name', None),
            )
            for goods_id, goods, amount in rows
        )
        return entries

    return sync_auto_voucher_by_status(
        source_type='other_out',
        source_id=str(other_out.id),
        old_status=old_status,
        new_status=new_status,
        build_entries=build,
        voucher_date=getattr(other_out, 'out_date', None) or date.today(),
        summary=f'领料出库 {other_out.number}',
        source_number=other_out.number,
        post_statuses=('approved', 'completed'),
    )


def sync_production_in_voucher(
    work_order,
    *,
    qty,
    unit_cost,
    complete_key: str,
    voucher_date: date | None = None,
):
    """完工入库凭证：借 1405 / 贷 4001（或 5401），金额=本次入库成本。

    complete_key 用于区分分批完工的多次凭证（建议 `{wo_id}:{completed_qty}`）。
    """
    amount = to_money(to_money(qty, '0.0001') * to_money(unit_cost or 0, '0.0001'))
    if amount <= 0:
        logging.getLogger(__name__).warning(
            '工单 %s 完工入库成本为 0，未生成凭证', getattr(work_order, 'number', '')
        )
        return None

    summary = f'完工入库 {work_order.number}'
    dims = _aux_dept_project(work_order)
    try:
        cost_subject = get_subject('4001')
    except BusinessException:
        cost_subject = get_subject(SUBJ_COGS)
    product = getattr(work_order, 'product', None)
    entries = [
        _entry(
            get_subject(SUBJ_INVENTORY),
            debit=amount,
            summary=summary,
            aux_inventory_id=str(work_order.product_id),
            aux_inventory_name=getattr(product, 'name', None),
        ),
        _entry(cost_subject, credit=amount, summary=summary, **dims),
    ]
    return create_voucher(
        voucher_date=voucher_date or date.today(),
        summary=summary,
        entries=entries,
        source_type='production_in',
        source_id=str(complete_key),
        source_number=work_order.number,
        status='posted',
        auto_post=True,
    )


def sync_payment_voucher(payment, old_status: str, new_status: str):
    """付款凭证：核销入库/期初 → 借应付；预付 → 借预付。"""
    from core.erp.arap_service import split_payment_amounts

    def build():
        parts = split_payment_amounts(payment)
        total = to_money(parts['total'] or getattr(payment, 'total_amount', 0))
        if total <= 0:
            return []
        cash_bank = subject_for_settle_account(getattr(payment, 'account', None))
        summary = f'付款 {payment.number}'
        aux = _aux_party(payment, 'supplier')
        entries = []
        ap_amt = to_money(parts['ap'] + parts['opening'])
        adv_amt = to_money(parts['advance'])
        if ap_amt <= 0 and adv_amt <= 0:
            # 未指定核销明细：整笔默认冲应付，否则只生成单边分录，校验「至少两行分录」直接失败
            logging.getLogger(__name__).warning(
                '付款单 %s 无核销明细，凭证按整笔冲应付处理', getattr(payment, 'number', payment.id)
            )
            ap_amt = total
        if ap_amt > 0:
            entries.append(
                _entry(get_subject(SUBJ_AP), debit=ap_amt, summary=summary, **aux)
            )
        if adv_amt > 0:
            entries.append(
                _entry(
                    get_subject(SUBJ_ADVANCE_PAYMENT),
                    debit=adv_amt,
                    summary=f'{summary} 预付',
                    **aux,
                )
            )
        entries.append(_entry(cash_bank, credit=total, summary=summary))
        return entries

    voucher = sync_auto_voucher_by_status(
        source_type='payment',
        source_id=str(payment.id),
        old_status=old_status,
        new_status=new_status,
        build_entries=build,
        voucher_date=getattr(payment, 'payment_date', None) or date.today(),
        summary=f'付款单 {payment.number}',
        source_number=payment.number,
        post_statuses=('completed',),
    )
    sync_payment_cash_journal(payment, old_status, new_status)
    return voucher


def sync_advance_apply_voucher(
    *,
    direction: str,
    amount,
    apply_date: date,
    client_id: Optional[str] = None,
    supplier_id: Optional[str] = None,
    writeoff_ids: Optional[list] = None,
    application_id: Optional[str] = None,
):
    """预收冲应收：借预收/贷应收；预付冲应付：借应付/贷预付。"""
    amount = to_money(amount)
    if amount <= 0:
        return None
    ensure_default_subjects()
    source_type = 'advance_apply'
    source_id = str(application_id or f"{direction}-{(writeoff_ids or ['x'])[0]}")
    existing = find_active_auto_voucher(source_type, source_id)
    if existing:
        return existing

    class _Party:
        pass

    party = _Party()
    if direction == 'receivable':
        party.client_id = client_id
        from core.erp.base_model import Client

        party.client = Client.objects.filter(id=client_id).first() if client_id else None
        aux = _aux_party(party, 'customer')
        summary = f'预收冲应收 {apply_date}'
        entries = [
            _entry(get_subject(SUBJ_ADVANCE_RECEIPT), debit=amount, summary=summary, **aux),
            _entry(get_subject(SUBJ_AR), credit=amount, summary=summary, **aux),
        ]
    else:
        party.supplier_id = supplier_id
        from core.erp.base_model import Supplier

        party.supplier = Supplier.objects.filter(id=supplier_id).first() if supplier_id else None
        aux = _aux_party(party, 'supplier')
        summary = f'预付冲应付 {apply_date}'
        entries = [
            _entry(get_subject(SUBJ_AP), debit=amount, summary=summary, **aux),
            _entry(get_subject(SUBJ_ADVANCE_PAYMENT), credit=amount, summary=summary, **aux),
        ]

    return create_voucher(
        voucher_date=apply_date or date.today(),
        summary=summary,
        entries=entries,
        source_type=source_type,
        source_id=source_id,
        source_number=','.join(writeoff_ids or [])[:64],
        status='posted',
        auto_post=True,
    )


def sync_charge_voucher(charge, old_status: str, new_status: str):
    amount = to_money(getattr(charge, 'amount', 0))

    def build():
        if amount <= 0:
            return []
        cash_bank = subject_for_settle_account(getattr(charge, 'account', None))
        summary = f'其他收支 {charge.number}'
        dims = _aux_dept_project(charge)
        if getattr(charge, 'type', '') == 'income':
            income = get_subject(SUBJ_OTHER_INCOME)
            return [
                _entry(cash_bank, debit=amount, summary=summary),
                _entry(income, credit=amount, summary=summary, **dims),
            ]
        expense = get_subject(SUBJ_ADMIN_EXPENSE)
        return [
            _entry(expense, debit=amount, summary=summary, **dims),
            _entry(cash_bank, credit=amount, summary=summary),
        ]

    return sync_auto_voucher_by_status(
        source_type='charge',
        source_id=str(charge.id),
        old_status=old_status,
        new_status=new_status,
        build_entries=build,
        voucher_date=getattr(charge, 'charge_date', None) or date.today(),
        summary=f'其他收支 {charge.number}',
        source_number=charge.number,
        post_statuses=('completed',),
    )


def sync_account_transfer_voucher(transfer, *, create: bool = True):
    """账户转账无审批态：创建时过账，删除时作废。"""
    ensure_default_subjects()
    source_type = 'account_transfer'
    source_id = str(transfer.id)

    if not create:
        existing = find_active_auto_voucher(source_type, source_id)
        if existing:
            return void_voucher(existing, remark=f'转账单 {transfer.number} 已删除')
        return None

    existing = find_active_auto_voucher(source_type, source_id)
    if existing:
        return existing

    amount = to_money(getattr(transfer, 'transfer_amount', 0))
    fee = to_money(getattr(transfer, 'service_charge', 0))
    if amount <= 0 and fee <= 0:
        return None

    out_subj = subject_for_settle_account(getattr(transfer, 'out_account', None))
    in_subj = subject_for_settle_account(getattr(transfer, 'in_account', None))
    summary = f'账户转账 {transfer.number}'
    entries = []
    if amount > 0:
        entries.extend([
            _entry(in_subj, debit=amount, summary=summary),
            _entry(out_subj, credit=amount, summary=summary),
        ])
    if fee > 0:
        expense = get_subject(SUBJ_ADMIN_EXPENSE)
        entries.extend([
            _entry(expense, debit=fee, summary=f'{summary} 手续费'),
            _entry(out_subj, credit=fee, summary=f'{summary} 手续费'),
        ])
    return create_voucher(
        voucher_date=getattr(transfer, 'transfer_date', None) or date.today(),
        summary=summary,
        entries=entries,
        source_type=source_type,
        source_id=source_id,
        source_number=transfer.number,
        status='posted',
    )


def _doc_tax_totals(doc) -> tuple[Decimal, Decimal, Decimal]:
    """从明细汇总 (不含税, 税额, 价税合计)。无明细税时回退抬头 total_amount。"""
    tax_total = Decimal('0')
    line_total = Decimal('0')
    items = getattr(doc, 'items', None)
    if items is not None:
        for item in items.all():
            tax_total += to_money(getattr(item, 'tax_amount', 0) or 0)
            line_total += to_money(getattr(item, 'total_amount', 0) or 0)
    tax_total = to_money(tax_total)
    if line_total > 0:
        gross = to_money(line_total)
    else:
        gross = to_money(getattr(doc, 'total_amount', 0) or 0)
    net = to_money(gross - tax_total)
    if net < 0:
        net = Decimal('0')
    return net, tax_total, gross


def sync_purchase_in_voucher(purchase_in, old_status: str, new_status: str):
    net, tax, gross = _doc_tax_totals(purchase_in)

    def build():
        if gross <= 0:
            return []
        inventory = get_subject(SUBJ_INVENTORY)
        ap = get_subject(SUBJ_AP)
        summary = f'采购入库 {purchase_in.number}'
        # 单据项目/部门写入存货分录（1405 当前不强制项目辅助，落库供存货维项目联查；
        # 损益归集仍靠后续出库结转成本等经营凭证的 aux_project）
        dims = _aux_dept_project(purchase_in)
        # 一般纳税人且有税额：借库存(不含税)+待认证进项 / 贷应付(价税合计)
        if is_general_taxpayer() and tax > 0:
            pending = get_subject(SUBJ_VAT_INPUT_PENDING)
            inv_rows = _inventory_entries(
                purchase_in, inventory, summary, debit=True, deduct_tax=True, fallback_amount=net
            )
            if dims:
                for row in inv_rows:
                    row.update({k: v for k, v in dims.items() if v not in (None, '')})
            return [
                *inv_rows,
                _entry(pending, debit=tax, summary=summary),
                _entry(ap, credit=gross, summary=summary, **_aux_party(purchase_in, 'supplier')),
            ]
        inv_rows = _inventory_entries(
            purchase_in, inventory, summary, debit=True, deduct_tax=False, fallback_amount=gross
        )
        if dims:
            for row in inv_rows:
                row.update({k: v for k, v in dims.items() if v not in (None, '')})
        return [
            *inv_rows,
            _entry(ap, credit=gross, summary=summary, **_aux_party(purchase_in, 'supplier')),
        ]

    return sync_auto_voucher_by_status(
        source_type='purchase_in',
        source_id=str(purchase_in.id),
        old_status=old_status,
        new_status=new_status,
        build_entries=build,
        voucher_date=getattr(purchase_in, 'in_date', None) or date.today(),
        summary=f'采购入库 {purchase_in.number}',
        source_number=purchase_in.number,
        post_statuses=('approved', 'completed'),
    )


def sync_sales_out_voucher(sales_out, old_status: str, new_status: str):
    net, tax, gross = _doc_tax_totals(sales_out)

    def build():
        entries = []
        summary = f'销售出库 {sales_out.number}'
        dims = _aux_dept_project(sales_out)
        if gross > 0:
            ar = get_subject(SUBJ_AR)
            income = get_subject(SUBJ_REVENUE)
            if is_general_taxpayer() and tax > 0:
                output = get_subject(SUBJ_VAT_OUTPUT)
                entries.extend([
                    _entry(ar, debit=gross, summary=summary, **_aux_party(sales_out, 'customer')),
                    _entry(income, credit=net, summary=summary, **dims),
                    _entry(output, credit=tax, summary=summary),
                ])
            else:
                entries.extend([
                    _entry(ar, debit=gross, summary=summary, **_aux_party(sales_out, 'customer')),
                    _entry(income, credit=gross, summary=summary, **dims),
                ])

        # 结转成本：1405 启用存货核算，必须按存货逐行出贷方分录，
        # 汇总成一条会因为缺 aux_inventory_id 被整张凭证拒绝
        cost_rows = []
        for item in sales_out.items.all():
            qty = Decimal(str(item.quantity or 0))
            unit_cost = Decimal(str(item.cost_price if item.cost_price is not None else 0))
            line_cost = to_money(qty * unit_cost)
            if line_cost > 0:
                cost_rows.append((item.goods_id, getattr(item, 'goods', None), line_cost))
        if cost_rows:
            cogs = get_subject(SUBJ_COGS)
            inventory = get_subject(SUBJ_INVENTORY)
            for goods_id, goods, line_cost in cost_rows:
                entries.extend([
                    _entry(cogs, debit=line_cost, summary=summary, **dims),
                    _entry(
                        inventory,
                        credit=line_cost,
                        summary=summary,
                        aux_inventory_id=str(goods_id),
                        aux_inventory_name=getattr(goods, 'name', None),
                    ),
                ])
        return entries

    return sync_auto_voucher_by_status(
        source_type='sales_out',
        source_id=str(sales_out.id),
        old_status=old_status,
        new_status=new_status,
        build_entries=build,
        voucher_date=getattr(sales_out, 'out_date', None) or date.today(),
        summary=f'销售出库 {sales_out.number}',
        source_number=sales_out.number,
        post_statuses=('approved', 'completed'),
    )


def _purchase_return_input_vat_subject(purchase_return):
    """
    S83：原入库进项已认证时冲「进项税额」；否则冲「待认证进项」。
    """
    from core.erp.invoice_model import TaxInvoice

    pin_id = getattr(purchase_return, 'purchase_in_id', None)
    if pin_id and TaxInvoice.objects.filter(
        purchase_in_id=pin_id,
        direction='input',
        status='certified',
        is_deleted=False,
    ).exists():
        return get_subject(SUBJ_VAT_INPUT)
    return get_subject(SUBJ_VAT_INPUT_PENDING)


def sync_purchase_return_voucher(purchase_return, old_status: str, new_status: str):
    """采购退货：冲减库存与应付；有税时按认证状态冲正确进项科目。"""
    net, tax, gross = _doc_tax_totals(purchase_return)

    def build():
        if gross <= 0:
            return []
        inventory = get_subject(SUBJ_INVENTORY)
        ap = get_subject(SUBJ_AP)
        summary = f'采购退货 {purchase_return.number}'
        if is_general_taxpayer() and tax > 0:
            vat_subj = _purchase_return_input_vat_subject(purchase_return)
            return [
                _entry(ap, debit=gross, summary=summary, **_aux_party(purchase_return, 'supplier')),
                *_inventory_entries(
                    purchase_return, inventory, summary, debit=False, deduct_tax=True, fallback_amount=net
                ),
                _entry(vat_subj, credit=tax, summary=summary),
            ]
        return [
            _entry(ap, debit=gross, summary=summary, **_aux_party(purchase_return, 'supplier')),
            *_inventory_entries(
                purchase_return, inventory, summary, debit=False, deduct_tax=False, fallback_amount=gross
            ),
        ]

    return sync_auto_voucher_by_status(
        source_type='purchase_return',
        source_id=str(purchase_return.id),
        old_status=old_status,
        new_status=new_status,
        build_entries=build,
        voucher_date=getattr(purchase_return, 'return_date', None) or date.today(),
        summary=f'采购退货 {purchase_return.number}',
        source_number=purchase_return.number,
        post_statuses=('approved', 'completed'),
    )


def _stock_flow_cost_rows(*, order_type: str, order_id: str) -> list[tuple]:
    """按存货拆分单据流水成本，返回 [(Goods, 金额)]。"""
    from core.erp.goods_model import Goods
    from core.erp.stock_flow_model import StockFlow

    totals: dict[str, Decimal] = {}
    for flow in StockFlow.objects.filter(
        order_type=order_type,
        order_id=str(order_id),
        is_deleted=False,
    ):
        qty = abs(Decimal(str(flow.change_quantity or 0)))
        price = Decimal(str(flow.price or 0))
        amount = to_money(qty * price)
        if amount <= 0:
            continue
        key = str(flow.goods_id)
        totals[key] = to_money(totals.get(key, Decimal('0')) + amount)
    if not totals:
        return []
    goods_map = {str(g.id): g for g in Goods.objects.filter(id__in=list(totals.keys()))}
    return [(goods_map[key], amount) for key, amount in totals.items() if goods_map.get(key)]





def sync_sales_return_voucher(sales_return, old_status: str, new_status: str):
    """销售退货：冲减收入与应收（含销项），并按流水成本回冲主营成本/库存。"""
    net, tax, gross = _doc_tax_totals(sales_return)

    def build():
        entries = []
        summary = f'销售退货 {sales_return.number}'
        dims = _aux_dept_project(sales_return)
        if gross > 0:
            ar = get_subject(SUBJ_AR)
            income = get_subject(SUBJ_REVENUE)
            if is_general_taxpayer() and tax > 0:
                output = get_subject(SUBJ_VAT_OUTPUT)
                entries.extend([
                    _entry(income, debit=net, summary=summary, **dims),
                    _entry(output, debit=tax, summary=summary),
                    _entry(ar, credit=gross, summary=summary, **_aux_party(sales_return, 'customer')),
                ])
            else:
                entries.extend([
                    _entry(income, debit=gross, summary=summary, **dims),
                    _entry(ar, credit=gross, summary=summary, **_aux_party(sales_return, 'customer')),
                ])

        # 同销售出库：库存商品按存货逐行回冲，不能汇总成一条
        cost_rows = _stock_flow_cost_rows(
            order_type='sales_return',
            order_id=str(sales_return.id),
        )
        if cost_rows:
            cogs = get_subject(SUBJ_COGS)
            inventory = get_subject(SUBJ_INVENTORY)
            for goods, line_cost in cost_rows:
                entries.extend([
                    _entry(
                        inventory,
                        debit=line_cost,
                        summary=summary,
                        aux_inventory_id=str(goods.id),
                        aux_inventory_name=getattr(goods, 'name', None),
                    ),
                    _entry(cogs, credit=line_cost, summary=summary, **dims),
                ])
        return entries

    return sync_auto_voucher_by_status(
        source_type='sales_return',
        source_id=str(sales_return.id),
        old_status=old_status,
        new_status=new_status,
        build_entries=build,
        voucher_date=getattr(sales_return, 'return_date', None) or date.today(),
        summary=f'销售退货 {sales_return.number}',
        source_number=sales_return.number,
        post_statuses=('approved', 'completed'),
    )


def sync_tax_invoice_certify_voucher(invoice, *, old_status: str, new_status: str):
    """进项认证结转：借进项税额 / 贷待认证进项税额。离开 certified 时作废。"""
    tax = to_money(getattr(invoice, 'tax_amount', 0) or 0)
    certified_at = getattr(invoice, 'certified_at', None)
    if certified_at is not None and hasattr(certified_at, 'date'):
        voucher_date = certified_at.date()
    else:
        voucher_date = date.today()

    def build():
        if tax <= 0:
            return []
        inp = get_subject(SUBJ_VAT_INPUT)
        pending = get_subject(SUBJ_VAT_INPUT_PENDING)
        summary = f'进项认证结转 {invoice.invoice_no}'
        return [
            _entry(inp, debit=tax, summary=summary),
            _entry(pending, credit=tax, summary=summary),
        ]

    return sync_auto_voucher_by_status(
        source_type='tax_invoice_certify',
        source_id=str(invoice.id),
        old_status=old_status,
        new_status=new_status,
        build_entries=build,
        voucher_date=voucher_date,
        summary=f'进项认证结转 {invoice.invoice_no}',
        source_number=invoice.number or invoice.invoice_no,
        post_statuses=('certified',),
    )


def subject_trial_balance(
    as_of: Optional[date] = None, *, book: Optional[AccountBook] = None
) -> list[dict]:
    """简易试算：按已过账凭证汇总科目借/贷发生额。"""
    book = book or ensure_default_book()
    ensure_default_subjects(book=book)
    qs = VoucherEntry.objects.filter(voucher__status='posted', voucher__book=book)
    if as_of:
        qs = qs.filter(voucher__voucher_date__lte=as_of)

    rows = (
        qs.values('subject_id', 'subject__code', 'subject__name', 'subject__subject_type')
        .annotate(
            debit=Sum('debit_amount'),
            credit=Sum('credit_amount'),
        )
        .order_by('subject__code')
    )
    result = []
    for row in rows:
        debit = to_money(row['debit'] or 0)
        credit = to_money(row['credit'] or 0)
        result.append({
            'subject_id': str(row['subject_id']),
            'subject_code': row['subject__code'],
            'subject_name': row['subject__name'],
            'subject_type': row['subject__subject_type'],
            'debit_amount': debit,
            'credit_amount': credit,
            'balance': debit - credit,
        })
    return result


def _subcontract_transit_subject(*, book: Optional[AccountBook] = None):
    """委托加工物资 1408（不启用存货辅助）；缺失时按企业准则补建，避免回退 1405 触发存货必填。"""
    book = book or ensure_default_book()
    ensure_default_subjects(book=book)
    try:
        return get_subject('1408', book=book)
    except BusinessException:
        subj, _ = AccountSubject.objects.get_or_create(
            book=book,
            code='1408',
            defaults={
                'name': '委托加工物资',
                'subject_type': 'asset',
                'balance_direction': 'debit',
                'is_leaf': True,
                'level': 1,
                'is_system': True,
                'is_enabled': True,
                'aux_inventory': False,
            },
        )
        return subj


def sync_subcontract_issue_voucher(issue, cost_rows: list):
    """委外发料：借 委托加工物资 / 贷 库存商品（不计入工单料费）。"""
    total = sum((to_money(amt) for _, _, amt in cost_rows), Decimal('0'))
    if total <= 0:
        return None
    summary = f'委外发料 {issue.number}'
    transit = _subcontract_transit_subject()
    inventory = get_subject(SUBJ_INVENTORY)
    entries = [_entry(transit, debit=total, summary=summary)]
    for goods_id, goods, amount in cost_rows:
        amt = to_money(amount)
        if amt <= 0:
            continue
        entries.append(
            _entry(
                inventory,
                credit=amt,
                summary=summary,
                aux_inventory_id=str(goods_id),
                aux_inventory_name=getattr(goods, 'name', None),
            )
        )
    order = issue.order
    return create_voucher(
        voucher_date=getattr(issue, 'issue_date', None) or date.today(),
        summary=summary,
        entries=entries,
        source_type='subcontract_issue',
        source_id=str(issue.id),
        source_number=issue.number,
        status='posted',
        auto_post=True,
    )


def sync_subcontract_receipt_voucher(receipt, order):
    """委外收货：借 库存商品 / 贷 委托加工物资 + 应付账款(加工费)。"""
    mat = to_money(getattr(receipt, 'material_cost', 0) or 0)
    fee = to_money(getattr(receipt, 'process_amount', 0) or 0)
    good = to_money(getattr(receipt, 'good_qty', 0) or 0, '0.0001')
    if mat <= 0 and fee <= 0:
        return None
    # 无合格入库时仅记应付（不合格不入库），发料成本暂留委托加工
    summary = f'委外收货 {receipt.number}'
    inventory = get_subject(SUBJ_INVENTORY)
    product = getattr(order, 'product', None)
    entries = []
    inbound_total = to_money(mat + fee) if good > 0 else fee
    if good > 0 and inbound_total > 0:
        entries.append(
            _entry(
                inventory,
                debit=inbound_total,
                summary=summary,
                aux_inventory_id=str(order.product_id),
                aux_inventory_name=getattr(product, 'name', None),
            )
        )
    elif fee > 0 and good <= 0:
        # 纯不合格：加工费进费用
        try:
            expense = get_subject(SUBJ_MANUFACTURE_COST)
        except BusinessException:
            expense = get_subject(SUBJ_COGS)
        entries.append(_entry(expense, debit=fee, summary=summary))

    if mat > 0 and good > 0:
        entries.append(_entry(_subcontract_transit_subject(), credit=mat, summary=summary))
    if fee > 0:
        ap = get_subject(SUBJ_AP)
        entries.append(
            _entry(ap, credit=fee, summary=summary, **_aux_party(order, 'supplier'))
        )
    if not entries or len(entries) < 2:
        return None
    return create_voucher(
        voucher_date=getattr(receipt, 'receipt_date', None) or date.today(),
        summary=summary,
        entries=entries,
        source_type='subcontract_receipt',
        source_id=str(receipt.id),
        source_number=receipt.number,
        status='posted',
        auto_post=True,
    )
