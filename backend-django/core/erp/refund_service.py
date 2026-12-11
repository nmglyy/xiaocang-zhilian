"""Refund posting against approved return documents."""
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.finance_model import ReturnRefund
from core.erp.ledger_service import (
    SUBJ_AP,
    SUBJ_AR,
    _entry,
    _aux_dept_project,
    create_voucher,
    find_active_auto_voucher,
    get_subject,
    subject_for_settle_account,
    void_voucher,
)
from core.erp.status_service import _update_account_balance


@transaction.atomic
def change_refund_status(refund: ReturnRefund, new_status: str, *, operator=None):
    # Re-read and lock inside the transaction so duplicate/concurrent posts see
    # the committed status instead of acting on a stale instance from the API.
    refund = ReturnRefund.objects.select_for_update().get(id=refund.id)
    old_status = refund.status
    if old_status == new_status:
        return refund
    if old_status == 'cancelled':
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, '已取消退款单不可再次变更')
    if new_status not in {'completed', 'cancelled'}:
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, '退款单只支持完成或取消')

    if new_status == 'completed':
        if refund.refund_type == 'customer':
            if not refund.sales_return_id or refund.purchase_return_id:
                raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '客户退款必须且只能关联销售退货单')
            doc = type(refund.sales_return).objects.select_for_update().get(id=refund.sales_return_id)
            field = 'refund_amount'
            partner = {'aux_customer_id': str(doc.client_id), 'aux_customer_name': doc.client.name}
            total = Decimal(str(doc.total_amount or 0))
        else:
            if not refund.purchase_return_id or refund.sales_return_id:
                raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '供应商退款必须且只能关联采购退货单')
            doc = type(refund.purchase_return).objects.select_for_update().get(id=refund.purchase_return_id)
            field = 'refund_amount'
            partner = {'aux_supplier_id': str(doc.supplier_id), 'aux_supplier_name': doc.supplier.name}
            total = Decimal(str(doc.total_amount or 0))

        if doc.status not in {'approved', 'completed'}:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '退货单须先审核通过才能退款')
        completed = ReturnRefund.objects.filter(
            **({'sales_return_id': doc.id} if refund.refund_type == 'customer' else {'purchase_return_id': doc.id}),
            refund_type=refund.refund_type,
            status='completed',
            is_deleted=False,
        ).exclude(id=refund.id).aggregate(v=Sum('amount'))['v'] or Decimal('0')
        amount = Decimal(str(refund.amount or 0))
        if amount <= 0 or Decimal(str(completed)) + amount > total:
            raise_business_error(ErrorCode.ERP_WRITEOFF_EXCEEDED, '累计退款金额不能超过退货单金额')

        bank = subject_for_settle_account(refund.account)
        summary = f'退货退款 {refund.number}'
        dims = _aux_dept_project(doc)
        if refund.refund_type == 'customer':
            entries = [
                _entry(get_subject(SUBJ_AR), debit=amount, summary=summary, **partner, **dims),
                _entry(bank, credit=amount, summary=summary, **dims),
            ]
            _update_account_balance(str(refund.account_id), -amount)
        else:
            entries = [
                _entry(bank, debit=amount, summary=summary, **dims),
                _entry(get_subject(SUBJ_AP), credit=amount, summary=summary, **partner, **dims),
            ]
            _update_account_balance(str(refund.account_id), amount)
        voucher = create_voucher(
            voucher_date=refund.refund_date,
            summary=summary,
            entries=entries,
            source_type='return_refund',
            source_id=str(refund.id),
            source_number=refund.number,
            status='posted',
            auto_post=True,
        )
        refund.voucher_id = str(voucher.id) if voucher else None
        refund.status = 'completed'
        doc.refund_amount = Decimal(str(completed)) + amount
        doc.save(update_fields=[field, 'sys_update_datetime'])
        from core.erp.ledger_service import sync_return_refund_cash_journal

        sync_return_refund_cash_journal(refund, old_status, 'completed')
    else:
        if old_status == 'completed':
            existing = find_active_auto_voucher('return_refund', str(refund.id))
            if existing:
                void_voucher(existing, remark=f'退款单取消 {refund.number}')
            from core.erp.ledger_service import sync_return_refund_cash_journal

            sync_return_refund_cash_journal(refund, old_status, 'cancelled')
            delta = Decimal(str(refund.amount or 0))
            _update_account_balance(
                str(refund.account_id),
                delta if refund.refund_type == 'customer' else -delta,
            )
            model = type(refund.sales_return) if refund.sales_return_id else type(refund.purchase_return)
            doc = model.objects.select_for_update().get(
                id=refund.sales_return_id or refund.purchase_return_id
            )
            remaining = ReturnRefund.objects.filter(
                **({'sales_return_id': doc.id} if refund.sales_return_id else {'purchase_return_id': doc.id}),
                status='completed',
                is_deleted=False,
            ).exclude(id=refund.id).aggregate(v=Sum('amount'))['v'] or Decimal('0')
            doc.refund_amount = remaining
            doc.save(update_fields=['refund_amount', 'sys_update_datetime'])
        refund.status = 'cancelled'

    if operator is not None:
        refund.sys_modifier = operator
    refund.save(update_fields=['status', 'voucher_id', 'sys_modifier', 'sys_update_datetime'])
    return refund
