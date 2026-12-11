from datetime import date
from decimal import Decimal
from typing import Optional

from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from pydantic import field_validator

from common.data_scope import assert_object_in_scope
from common.fu_schema import response_success
from core.erp.base_model import Account
from core.erp.common_schema import StatusUpdateSchema
from core.erp.finance_model import ReturnRefund
from core.erp.purchase_model import PurchaseReturn
from core.erp.refund_service import change_refund_status
from core.erp.sales_model import SalesReturn

router = Router()


class RefundCreateIn(Schema):
    number: Optional[str] = None
    account_id: str
    refund_date: date
    amount: Decimal
    remark: Optional[str] = None

    @field_validator('amount')
    @classmethod
    def positive_amount(cls, value):
        if value <= 0:
            raise ValueError('退款金额必须大于 0')
        return value


class RefundOut(Schema):
    id: str
    number: str
    refund_type: str
    sales_return_id: Optional[str] = None
    purchase_return_id: Optional[str] = None
    account_id: str
    refund_date: date
    amount: Decimal
    status: str
    voucher_id: Optional[str] = None
    remark: Optional[str] = None


def _refund_payload(row):
    return {
        'id': str(row.id), 'number': row.number, 'refund_type': row.refund_type,
        'sales_return_id': str(row.sales_return_id) if row.sales_return_id else None,
        'purchase_return_id': str(row.purchase_return_id) if row.purchase_return_id else None,
        'account_id': str(row.account_id), 'refund_date': row.refund_date,
        'amount': row.amount, 'status': row.status, 'voucher_id': row.voucher_id,
        'remark': row.remark,
    }


@router.get('/sales-return/{return_id}/refunds', response=list[RefundOut])
def list_customer_refunds(request, return_id: str):
    doc = get_object_or_404(SalesReturn, id=return_id, is_deleted=False)
    assert_object_in_scope(doc, request.auth, 'sales_return')
    return [_refund_payload(x) for x in ReturnRefund.objects.filter(sales_return=doc, is_deleted=False)]


@router.post('/sales-return/{return_id}/refunds', response=RefundOut)
def create_customer_refund(request, return_id: str, data: RefundCreateIn):
    doc = get_object_or_404(SalesReturn, id=return_id, is_deleted=False)
    assert_object_in_scope(doc, request.auth, 'sales_return')
    if doc.status not in {'approved', 'completed'}:
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '退货单须先审核通过才能退款')
    account = get_object_or_404(Account, id=data.account_id, is_active=True)
    row = ReturnRefund.objects.create(
        number=data.number or ReturnRefund.get_number(),
        refund_type='customer', sales_return=doc, account=account,
        refund_date=data.refund_date, amount=data.amount, remark=data.remark,
        sys_creator=request.auth,
    )
    return _refund_payload(row)


@router.get('/purchase-return/{return_id}/refunds', response=list[RefundOut])
def list_supplier_refunds(request, return_id: str):
    doc = get_object_or_404(PurchaseReturn, id=return_id, is_deleted=False)
    assert_object_in_scope(doc, request.auth, 'purchase_return')
    return [_refund_payload(x) for x in ReturnRefund.objects.filter(purchase_return=doc, is_deleted=False)]


@router.post('/purchase-return/{return_id}/refunds', response=RefundOut)
def create_supplier_refund(request, return_id: str, data: RefundCreateIn):
    doc = get_object_or_404(PurchaseReturn, id=return_id, is_deleted=False)
    assert_object_in_scope(doc, request.auth, 'purchase_return')
    if doc.status not in {'approved', 'completed'}:
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '退货单须先审核通过才能登记退款')
    account = get_object_or_404(Account, id=data.account_id, is_active=True)
    row = ReturnRefund.objects.create(
        number=data.number or ReturnRefund.get_number(),
        refund_type='supplier', purchase_return=doc, account=account,
        refund_date=data.refund_date, amount=data.amount, remark=data.remark,
        sys_creator=request.auth,
    )
    return _refund_payload(row)


@router.put('/refunds/{refund_id}/status')
def update_refund_status(request, refund_id: str, data: StatusUpdateSchema):
    row = get_object_or_404(ReturnRefund.objects.select_related('sales_return', 'purchase_return'), id=refund_id, is_deleted=False)
    parent = row.sales_return or row.purchase_return
    assert_object_in_scope(parent, request.auth, 'sales_return' if row.sales_return_id else 'purchase_return')
    row = change_refund_status(row, data.status, operator=request.auth)
    return response_success(f'退款单状态已更新为: {dict(ReturnRefund.STATUS_CHOICES).get(row.status)}')
