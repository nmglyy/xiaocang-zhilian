# -*- coding: utf-8 -*-
from datetime import date
from decimal import Decimal
from typing import List, Optional

from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.pagination import paginate

from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.hr.payroll_model import PayrollAccrual
from core.hr.payment_model import PayrollPayment
from core.hr.payment_service import (
    create_payroll_payment,
    post_payroll_payment,
    remaining_payable,
    void_payroll_payment,
)

router = Router()


class PayrollPaymentCreateIn(Schema):
    accrual_id: str
    account_id: str
    amount: Decimal
    pay_date: Optional[date] = None
    number: Optional[str] = None
    remark: Optional[str] = None
    auto_post: bool = False


class PayrollPaymentOut(Schema):
    id: str
    number: str
    accrual_id: str
    accrual_number: Optional[str] = None
    account_id: str
    account_name: Optional[str] = None
    pay_date: date
    amount: Decimal
    status: str
    voucher_id: Optional[str] = None
    remark: Optional[str] = None
    remaining_after: Optional[Decimal] = None


def _out(obj: PayrollPayment) -> dict:
    remain = None
    if obj.accrual_id:
        remain = remaining_payable(obj.accrual)
    return {
        'id': str(obj.id),
        'number': obj.number,
        'accrual_id': str(obj.accrual_id),
        'accrual_number': getattr(obj.accrual, 'number', None),
        'account_id': str(obj.account_id),
        'account_name': getattr(obj.account, 'name', None),
        'pay_date': obj.pay_date,
        'amount': obj.amount,
        'status': obj.status,
        'voucher_id': obj.voucher_id,
        'remark': obj.remark,
        'remaining_after': remain,
    }


@router.get('/hr/payroll-payments', response=List[PayrollPaymentOut], summary='薪酬发放列表')
@paginate(MyPagination)
def list_payments(request, accrual_id: Optional[str] = None):
    qs = PayrollPayment.objects.filter(is_deleted=False).select_related('accrual', 'account')
    if accrual_id:
        qs = qs.filter(accrual_id=accrual_id)
    return [_out(x) for x in qs]


@router.get('/hr/payroll-accruals/{accrual_id}/payable', summary='计提可发余额')
def accrual_payable(request, accrual_id: str):
    from core.hr.payment_service import net_payable_base, personal_withholding_total

    obj = get_object_or_404(PayrollAccrual, id=accrual_id, is_deleted=False)
    return {
        'accrual_id': str(obj.id),
        'number': obj.number,
        'status': obj.status,
        'total_amount': obj.total_amount,
        'personal_withholding': personal_withholding_total(obj),
        'net_payable': net_payable_base(obj),
        'remaining': remaining_payable(obj),
    }


@router.post('/hr/payroll-payments', response=PayrollPaymentOut, summary='创建薪酬发放')
def create_payment(request, data: PayrollPaymentCreateIn):
    obj = create_payroll_payment(
        accrual_id=data.accrual_id,
        account_id=data.account_id,
        amount=data.amount,
        pay_date=data.pay_date,
        number=data.number,
        remark=data.remark,
        creator=request.auth,
        auto_post=data.auto_post,
    )
    obj = PayrollPayment.objects.select_related('accrual', 'account').get(id=obj.id)
    return _out(obj)


@router.post('/hr/payroll-payments/{payment_id}/post', response=PayrollPaymentOut, summary='过账发放')
def post_payment(request, payment_id: str):
    obj = get_object_or_404(PayrollPayment, id=payment_id, is_deleted=False)
    obj = post_payroll_payment(obj, operator=request.auth)
    obj = PayrollPayment.objects.select_related('accrual', 'account').get(id=obj.id)
    return _out(obj)


@router.post('/hr/payroll-payments/{payment_id}/void', summary='作废发放')
def void_payment(request, payment_id: str):
    obj = get_object_or_404(PayrollPayment, id=payment_id, is_deleted=False)
    void_payroll_payment(obj, operator=request.auth)
    return response_success('已作废')
