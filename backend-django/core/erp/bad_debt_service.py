# -*- coding: utf-8 -*-
"""
FIN-P1-02 坏账计提。

按应收账龄分档计提坏账准备：
    应有坏账准备 = Σ(各账龄区间应收余额 × 该区间计提比例)
    本期计提     = 应有坏账准备 − 期初已计提      （正数为补提，负数为冲回）

凭证：
    补提   借 6701 信用减值损失 / 贷 1231 坏账准备
    冲回   借 1231 坏账准备     / 贷 6701 信用减值损失
"""
from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from django.db import transaction

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import AccountBook, BadDebtProvision, Voucher
from core.erp.ledger_service import (
    SUBJ_BAD_DEBT_PROVISION,
    SUBJ_CREDIT_IMPAIRMENT_LOSS,
    _entry,
    assert_period_open,
    create_voucher,
    ensure_default_subjects,
    find_active_auto_voucher,
    get_subject,
    void_voucher,
)
from core.erp.money_utils import to_money

SOURCE_TYPE = 'bad_debt_provision'

AGING_BUCKETS = ('opening', 'within_30', 'within_60', 'within_90', 'over_90')

BUCKET_LABELS = {
    'opening': '期初欠款',
    'within_30': '30天以内',
    'within_60': '31-60天',
    'within_90': '61-90天',
    'over_90': '90天以上',
}

# 账龄越长回收概率越低，比例递增；期初欠款视同已逾期，按最严档计提
DEFAULT_RATES: dict[str, Decimal] = {
    'opening': Decimal('50'),
    'within_30': Decimal('1'),
    'within_60': Decimal('5'),
    'within_90': Decimal('20'),
    'over_90': Decimal('50'),
}

_OPEN_DOC_STATUSES = ('approved', 'processing', 'completed')


def aging_bucket_key(age_days: int) -> str:
    if age_days <= 30:
        return 'within_30'
    if age_days <= 60:
        return 'within_60'
    if age_days <= 90:
        return 'within_90'
    return 'over_90'


def last_day_of_month(year: int, month: int) -> date:
    return date(year, month, monthrange(year, month)[1])


def receivable_aging_buckets(*, as_of: date, partner_id: Optional[str] = None) -> dict[str, Decimal]:
    """
    汇总客户应收账龄区间余额（口径与「客户应收账龄」报表一致）。

    - opening：客户期初欠款，账龄未知，单独一档
    - 其余：按销售出库单未收余额、以单据日期距 as_of 的天数分档
    """
    from core.erp.base_model import Client
    from core.erp.sales_model import SalesOut

    # 与往来工作台统一：期初用未核销余额，出库用未收
    from core.erp.arap_service import aging_partner_rows

    buckets = {key: Decimal('0') for key in AGING_BUCKETS}
    for row in aging_partner_rows(
        direction='receivable', as_of=as_of, partner_id=partner_id, only_with_balance=False
    ):
        for key in AGING_BUCKETS:
            buckets[key] += to_money(row.get(key) or 0)
    return {key: to_money(value) for key, value in buckets.items()}


def normalize_rates(rates: Optional[dict]) -> dict[str, Decimal]:
    """校验并补全计提比例（百分数）。"""
    merged = dict(DEFAULT_RATES)
    for key, value in (rates or {}).items():
        if key not in AGING_BUCKETS:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f'未知的账龄区间 {key}',
                data={'allowed': list(AGING_BUCKETS)},
            )
        try:
            rate = to_money(Decimal(str(value)), '0.01')
        except Exception:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'区间 {key} 的计提比例不是合法数字')
        if rate < 0 or rate > 100:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f'区间 {key} 的计提比例必须在 0-100 之间',
            )
        merged[key] = rate
    return merged


def _provisioned_balance(*, book: AccountBook, as_of: date) -> Decimal:
    """截至 as_of，1231 坏账准备已计提余额（贷方为正）。"""
    from core.erp.ledger_reports import _subject_balances_as_of

    balances = _subject_balances_as_of(book, as_of)
    for row in balances.values():
        if row.get('subject_code') == SUBJ_BAD_DEBT_PROVISION:
            # 备抵科目余额在贷方，取「贷-借」
            return to_money(row['credit_amount'] - row['debit_amount'])
    return Decimal('0')


def bad_debt_provision_preview(
    *,
    book: Optional[AccountBook] = None,
    year: int,
    month: int,
    rates: Optional[dict] = None,
) -> dict:
    """试算：不出凭证，返回账龄分布、应有余额、期初已计提与本期应计提。"""
    book = book or ensure_default_book()
    ensure_default_subjects(book=book)
    if month < 1 or month > 12:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '月份必须在 1-12')

    as_of = last_day_of_month(year, month)
    prev_end = as_of.replace(day=1) - timedelta(days=1)

    merged_rates = normalize_rates(rates)
    buckets = receivable_aging_buckets(as_of=as_of)
    receivable_total = to_money(sum(buckets.values(), Decimal('0')))

    lines = []
    required_balance = Decimal('0')
    for key in AGING_BUCKETS:
        amount = buckets[key]
        rate = merged_rates[key]
        provision = to_money(amount * rate / Decimal('100'))
        required_balance += provision
        lines.append({
            'bucket': key,
            'label': BUCKET_LABELS[key],
            'receivable': amount,
            'rate': rate,
            'provision': provision,
        })
    required_balance = to_money(required_balance)

    opening_balance = _provisioned_balance(book=book, as_of=prev_end)
    provision_amount = to_money(required_balance - opening_balance)

    return {
        'year': year,
        'month': month,
        'as_of_date': as_of,
        'lines': lines,
        'rates': {k: str(v) for k, v in merged_rates.items()},
        'receivable_total': receivable_total,
        'required_balance': required_balance,
        'opening_balance': opening_balance,
        'provision_amount': provision_amount,
        'action': 'provision' if provision_amount > 0 else ('reversal' if provision_amount < 0 else 'none'),
    }


@transaction.atomic
def create_bad_debt_provision(
    *,
    book: Optional[AccountBook] = None,
    year: int,
    month: int,
    rates: Optional[dict] = None,
    remark: str = '',
    creator=None,
    request=None,
) -> dict:
    """计提并生成凭证。同一账套同一月份只能有一条，重复计提需先作废。"""
    book = book or ensure_default_book()
    preview = bad_debt_provision_preview(book=book, year=year, month=month, rates=rates)

    existing = BadDebtProvision.objects.filter(book=book, year=year, month=month).first()
    if existing and existing.voucher_id and existing.voucher.status == 'posted':
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'{year}年{month}月已计提（凭证 {existing.voucher.number}），请先作废再重新计提',
            data={'voucher_id': str(existing.voucher_id)},
        )

    as_of = preview['as_of_date']
    assert_period_open(as_of, book=book)

    provision_amount = preview['provision_amount']
    if provision_amount == 0:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '应有坏账准备与期初已计提一致，本期无需计提',
        )

    provision_subject = get_subject(SUBJ_BAD_DEBT_PROVISION, book=book)
    loss_subject = get_subject(SUBJ_CREDIT_IMPAIRMENT_LOSS, book=book)
    summary = f'计提{month}月坏账准备'
    amount = abs(provision_amount)
    if provision_amount > 0:
        entries = [
            _entry(loss_subject, debit=amount, summary=summary),
            _entry(provision_subject, credit=amount, summary=summary),
        ]
    else:
        entries = [
            _entry(provision_subject, debit=amount, summary=summary),
            _entry(loss_subject, credit=amount, summary=summary),
        ]

    voucher = create_voucher(
        voucher_date=as_of,
        summary=summary,
        entries=entries,
        source_type=SOURCE_TYPE,
        source_id=f'{year}-{month}',
        source_number=f'BD-{year}{month:02d}',
        status='posted',
        creator=creator,
        book=book,
        remark=remark or f'应收合计 {preview["receivable_total"]}，应有坏账准备 {preview["required_balance"]}',
        request=request,
    )

    record, _ = BadDebtProvision.objects.update_or_create(
        book=book,
        year=year,
        month=month,
        defaults={
            'as_of_date': as_of,
            'rates': {k: str(v) for k, v in normalize_rates(rates).items()},
            'bucket_amounts': {k: str(v) for k, v in _buckets_of(preview).items()},
            'receivable_total': preview['receivable_total'],
            'required_balance': preview['required_balance'],
            'opening_balance': preview['opening_balance'],
            'provision_amount': provision_amount,
            'voucher': voucher,
            'remark': remark or None,
            'is_deleted': False,
        },
    )
    return {**preview, 'voucher_id': str(voucher.id), 'voucher_number': voucher.number, 'record_id': str(record.id)}


def _buckets_of(preview: dict) -> dict:
    return {line['bucket']: line['receivable'] for line in preview['lines']}


@transaction.atomic
def void_bad_debt_provision(
    *,
    book: Optional[AccountBook] = None,
    year: int,
    month: int,
    remark: str = '',
    request=None,
) -> dict:
    """作废某月计提凭证（连同台账记录），便于按新比例重新计提。"""
    book = book or ensure_default_book()
    record = BadDebtProvision.objects.filter(book=book, year=year, month=month).first()
    if not record or not record.voucher_id:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, f'{year}年{month}月没有可作废的计提凭证')

    voucher = Voucher.objects.filter(id=record.voucher_id).first()
    if voucher and voucher.status == 'posted':
        void_voucher(voucher, remark or f'作废{year}年{month}月坏账计提', request=request)

    record.is_deleted = True
    record.save(update_fields=['is_deleted', 'sys_update_datetime'])
    return {
        'year': year,
        'month': month,
        'voucher_id': str(voucher.id) if voucher else None,
        'voucher_number': voucher.number if voucher else None,
        'voided': True,
    }


def list_bad_debt_provisions(*, book: Optional[AccountBook] = None) -> list[dict]:
    book = book or ensure_default_book()
    rows = []
    for r in BadDebtProvision.objects.filter(book=book, is_deleted=False).select_related('voucher'):
        rows.append({
            'id': str(r.id),
            'year': r.year,
            'month': r.month,
            'as_of_date': r.as_of_date.isoformat(),
            'rates': r.rates,
            'bucket_amounts': r.bucket_amounts,
            'receivable_total': to_money(r.receivable_total),
            'required_balance': to_money(r.required_balance),
            'opening_balance': to_money(r.opening_balance),
            'provision_amount': to_money(r.provision_amount),
            'voucher_id': str(r.voucher_id) if r.voucher_id else None,
            'voucher_number': getattr(r.voucher, 'number', None),
            'voucher_status': getattr(r.voucher, 'status', None),
            'remark': r.remark or '',
        })
    return rows


def find_provision_voucher(*, book: Optional[AccountBook] = None, year: int, month: int):
    return find_active_auto_voucher(SOURCE_TYPE, f'{year}-{month}', book=book or ensure_default_book())
