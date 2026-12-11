# -*- coding: utf-8 -*-
"""社保/公积金缴纳：借 2211 / 贷 现金|银行 + 唯一日记账。

清缴基数 = 单位社保 + 单位公积金 + 个人社保 + 个人公积金
（计提贷 2211 含应发与单位部分；发放按实发后，2211 留存即上述四项合计）。
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from django.db import transaction
from django.db.models import Sum

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.base_model import Account
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_service import (
    _entry,
    _journal_type_for_account,
    _account_display_name,
    assert_period_open,
    create_voucher,
    find_active_auto_voucher,
    get_subject,
    subject_for_settle_account,
    sync_cash_journal_by_status,
    void_voucher,
)
from core.erp.money_utils import to_money
from core.erp.status_service import _update_account_balance
from core.hr.payroll_model import PayrollAccrual
from core.hr.remittance_model import SocialRemittance

SOURCE_TYPE = 'hr_social_remit'
SUBJ_PAYROLL = '2211'


def remittance_base(accrual: PayrollAccrual) -> Decimal:
    """应清缴基数（单位社保公积金 + 个人代扣）。"""
    return to_money(
        to_money(getattr(accrual, 'total_social_company', 0) or 0)
        + to_money(getattr(accrual, 'total_housing_company', 0) or 0)
        + to_money(getattr(accrual, 'total_social_personal', 0) or 0)
        + to_money(getattr(accrual, 'total_housing_personal', 0) or 0)
    )


def posted_remittance_total(accrual_id: str, *, exclude_id: Optional[str] = None) -> Decimal:
    qs = SocialRemittance.objects.filter(
        accrual_id=str(accrual_id),
        status='posted',
        is_deleted=False,
    )
    if exclude_id:
        qs = qs.exclude(id=exclude_id)
    return to_money(qs.aggregate(s=Sum('amount'))['s'] or 0)


def remaining_remittance(accrual: PayrollAccrual) -> Decimal:
    return to_money(remittance_base(accrual) - posted_remittance_total(str(accrual.id)))


@transaction.atomic
def create_social_remittance(
    *,
    accrual_id: str,
    account_id: str,
    amount,
    remit_date: Optional[date] = None,
    number: Optional[str] = None,
    remark: Optional[str] = None,
    creator=None,
    auto_post: bool = False,
) -> SocialRemittance:
    accrual = PayrollAccrual.objects.select_for_update().filter(id=accrual_id, is_deleted=False).first()
    if not accrual:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '计提单不存在')
    if accrual.status != 'posted':
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, '仅已过账计提单可缴纳清缴')
    account = Account.objects.filter(id=account_id, is_deleted=False).first()
    if not account:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '付款账户不存在')

    base = remittance_base(accrual)
    if base <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '该计提单无可清缴的社保/公积金')

    amt = to_money(amount)
    if amt <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '缴纳金额须大于 0')
    remain = remaining_remittance(accrual)
    if amt > remain + Decimal('0.001'):
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'缴纳金额超过可清缴余额 {remain}',
        )

    obj = SocialRemittance(
        number=(number or '').strip() or SocialRemittance.get_number(),
        accrual=accrual,
        account=account,
        remit_date=remit_date or date.today(),
        amount=amt,
        status='draft',
        remark=remark,
    )
    if creator is not None:
        obj.sys_creator = creator
    obj.save()
    if auto_post:
        obj = post_social_remittance(obj, operator=creator)
    return obj


@transaction.atomic
def post_social_remittance(remit: SocialRemittance, *, operator=None) -> SocialRemittance:
    remit = SocialRemittance.objects.select_for_update().select_related(
        'accrual', 'account'
    ).get(id=remit.id)
    if remit.status == 'posted':
        return remit
    if remit.status == 'void':
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, '已作废缴纳单不可过账')
    if remit.accrual.status != 'posted':
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, '计提单未过账')

    remain = remaining_remittance(remit.accrual)
    if to_money(remit.amount) > remain + Decimal('0.001'):
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'缴纳金额超过可清缴余额 {remain}',
        )

    book = ensure_default_book()
    assert_period_open(remit.remit_date, book=book)
    payable = get_subject(SUBJ_PAYROLL, book=book)
    cash_subj = subject_for_settle_account(remit.account, book=book)
    summary = f'社保公积金缴纳 {remit.number} / 计提 {remit.accrual.number}'
    amount = to_money(remit.amount)
    entries = [
        _entry(payable, debit=amount, summary=summary),
        _entry(cash_subj, credit=amount, summary=summary),
    ]
    existing = find_active_auto_voucher(SOURCE_TYPE, str(remit.id), book=book)
    if existing:
        void_voucher(existing, remark='社保缴纳重过账')

    old_status = remit.status
    voucher = create_voucher(
        voucher_date=remit.remit_date,
        summary=summary,
        entries=entries,
        source_type=SOURCE_TYPE,
        source_id=str(remit.id),
        source_number=remit.number,
        status='posted',
        book=book,
        creator=operator,
        auto_post=True,
    )
    remit.status = 'posted'
    remit.voucher_id = str(voucher.id) if voucher else None
    if operator is not None:
        remit.sys_modifier = operator
    remit.save(update_fields=['status', 'voucher_id', 'sys_modifier', 'sys_update_datetime'])

    _update_account_balance(str(remit.account_id), -amount)
    sync_cash_journal_by_status(
        source_type=SOURCE_TYPE,
        source_id=str(remit.id),
        old_status=old_status,
        new_status='posted',
        post_statuses=('posted',),
        book=book,
        build_payload=lambda: {
            'journal_type': _journal_type_for_account(remit.account),
            'entry_date': remit.remit_date,
            'direction': 'out',
            'amount': amount,
            'counterparty': '社保公积金',
            'summary': summary,
            'bank_account_name': _account_display_name(remit.account),
            'source_number': remit.number,
            'remark': remit.remark,
        },
    )
    return remit


@transaction.atomic
def void_social_remittance(remit: SocialRemittance, *, operator=None, remark: str = '') -> SocialRemittance:
    remit = SocialRemittance.objects.select_for_update().select_related('account').get(id=remit.id)
    if remit.status == 'void':
        return remit
    book = ensure_default_book()
    old_status = remit.status
    if remit.status == 'posted':
        existing = find_active_auto_voucher(SOURCE_TYPE, str(remit.id), book=book)
        if existing:
            void_voucher(existing, remark=remark or f'社保缴纳作废 {remit.number}')
        _update_account_balance(str(remit.account_id), to_money(remit.amount))
        sync_cash_journal_by_status(
            source_type=SOURCE_TYPE,
            source_id=str(remit.id),
            old_status=old_status,
            new_status='void',
            post_statuses=('posted',),
            book=book,
            build_payload=lambda: None,
        )
    remit.status = 'void'
    remit.voucher_id = None
    if operator is not None:
        remit.sys_modifier = operator
    remit.save(update_fields=['status', 'voucher_id', 'sys_modifier', 'sys_update_datetime'])
    return remit
