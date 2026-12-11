# -*- coding: utf-8 -*-
"""薪酬发放过账：借 2211 / 贷 现金|银行 + 唯一日记账。"""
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
from core.hr.payment_model import PayrollPayment

SOURCE_TYPE = 'hr_payroll_pay'
SUBJ_PAYROLL = '2211'


def posted_payment_total(accrual_id: str, *, exclude_id: Optional[str] = None) -> Decimal:
    qs = PayrollPayment.objects.filter(
        accrual_id=str(accrual_id),
        status='posted',
        is_deleted=False,
    )
    if exclude_id:
        qs = qs.exclude(id=exclude_id)
    return to_money(qs.aggregate(s=Sum('amount'))['s'] or 0)


def personal_withholding_total(accrual: PayrollAccrual) -> Decimal:
    """个人代扣合计（发放时从应发中扣减）。"""
    if hasattr(accrual, 'personal_withholding'):
        return to_money(accrual.personal_withholding)
    return to_money(
        to_money(getattr(accrual, 'total_social_personal', 0) or 0)
        + to_money(getattr(accrual, 'total_housing_personal', 0) or 0)
    )


def net_payable_base(accrual: PayrollAccrual) -> Decimal:
    """实发基数 = 应发 − 个人代扣。"""
    if hasattr(accrual, 'net_payable'):
        return to_money(accrual.net_payable)
    net = to_money(accrual.total_amount or 0) - personal_withholding_total(accrual)
    return net if net > 0 else to_money(0)


def remaining_payable(accrual: PayrollAccrual) -> Decimal:
    """可发余额按实发基数，不含单位社保/公积金与个人代扣。"""
    return to_money(net_payable_base(accrual) - posted_payment_total(str(accrual.id)))


@transaction.atomic
def create_payroll_payment(
    *,
    accrual_id: str,
    account_id: str,
    amount,
    pay_date: Optional[date] = None,
    number: Optional[str] = None,
    remark: Optional[str] = None,
    creator=None,
    auto_post: bool = False,
) -> PayrollPayment:
    accrual = PayrollAccrual.objects.select_for_update().filter(id=accrual_id, is_deleted=False).first()
    if not accrual:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '计提单不存在')
    if accrual.status != 'posted':
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, '仅已过账计提单可发放')
    account = Account.objects.filter(id=account_id, is_deleted=False).first()
    if not account:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '付款账户不存在')

    amt = to_money(amount)
    if amt <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '发放金额须大于 0')
    remain = remaining_payable(accrual)
    if amt > remain + Decimal('0.001'):
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'发放金额超过可发余额 {remain}',
        )

    pay = PayrollPayment(
        number=(number or '').strip() or PayrollPayment.get_number(),
        accrual=accrual,
        account=account,
        pay_date=pay_date or date.today(),
        amount=amt,
        status='draft',
        remark=remark,
    )
    if creator is not None:
        pay.sys_creator = creator
    pay.save()
    if auto_post:
        pay = post_payroll_payment(pay, operator=creator)
    return pay


@transaction.atomic
def post_payroll_payment(payment: PayrollPayment, *, operator=None) -> PayrollPayment:
    payment = PayrollPayment.objects.select_for_update().select_related(
        'accrual', 'account'
    ).get(id=payment.id)
    if payment.status == 'posted':
        return payment
    if payment.status == 'void':
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, '已作废发放单不可过账')
    if payment.accrual.status != 'posted':
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, '计提单未过账')

    remain = remaining_payable(payment.accrual)
    # 本单尚未计入 posted，故 remain 已含本单可发额度
    if to_money(payment.amount) > remain + Decimal('0.001'):
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'发放金额超过可发余额 {remain}',
        )

    book = ensure_default_book()
    assert_period_open(payment.pay_date, book=book)
    payable = get_subject(SUBJ_PAYROLL, book=book)
    cash_subj = subject_for_settle_account(payment.account, book=book)
    summary = f'薪酬发放 {payment.number} / 计提 {payment.accrual.number}'
    amount = to_money(payment.amount)
    entries = [
        _entry(payable, debit=amount, summary=summary),
        _entry(cash_subj, credit=amount, summary=summary),
    ]
    existing = find_active_auto_voucher(SOURCE_TYPE, str(payment.id), book=book)
    if existing:
        void_voucher(existing, remark='薪酬发放重过账')

    old_status = payment.status
    voucher = create_voucher(
        voucher_date=payment.pay_date,
        summary=summary,
        entries=entries,
        source_type=SOURCE_TYPE,
        source_id=str(payment.id),
        source_number=payment.number,
        status='posted',
        book=book,
        creator=operator,
        auto_post=True,
    )
    payment.status = 'posted'
    payment.voucher_id = str(voucher.id) if voucher else None
    if operator is not None:
        payment.sys_modifier = operator
    payment.save(update_fields=['status', 'voucher_id', 'sys_modifier', 'sys_update_datetime'])

    _update_account_balance(str(payment.account_id), -amount)
    sync_cash_journal_by_status(
        source_type=SOURCE_TYPE,
        source_id=str(payment.id),
        old_status=old_status,
        new_status='posted',
        post_statuses=('posted',),
        book=book,
        build_payload=lambda: {
            'journal_type': _journal_type_for_account(payment.account),
            'entry_date': payment.pay_date,
            'direction': 'out',
            'amount': amount,
            'counterparty': '职工薪酬',
            'summary': summary,
            'bank_account_name': _account_display_name(payment.account),
            'source_number': payment.number,
            'remark': payment.remark,
        },
    )
    return payment


@transaction.atomic
def void_payroll_payment(payment: PayrollPayment, *, operator=None, remark: str = '') -> PayrollPayment:
    payment = PayrollPayment.objects.select_for_update().select_related('account').get(id=payment.id)
    if payment.status == 'void':
        return payment
    book = ensure_default_book()
    old_status = payment.status
    if payment.status == 'posted':
        existing = find_active_auto_voucher(SOURCE_TYPE, str(payment.id), book=book)
        if existing:
            void_voucher(existing, remark=remark or f'薪酬发放作废 {payment.number}')
        _update_account_balance(str(payment.account_id), to_money(payment.amount))
        sync_cash_journal_by_status(
            source_type=SOURCE_TYPE,
            source_id=str(payment.id),
            old_status=old_status,
            new_status='void',
            post_statuses=('posted',),
            book=book,
            build_payload=lambda: None,
        )
    payment.status = 'void'
    payment.voucher_id = None
    if operator is not None:
        payment.sys_modifier = operator
    payment.save(update_fields=['status', 'voucher_id', 'sys_modifier', 'sys_update_datetime'])
    return payment
