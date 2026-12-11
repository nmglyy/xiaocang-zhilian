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
from core.hr.remittance_model import SocialRemittance
from core.hr.remittance_service import (
    create_social_remittance,
    post_social_remittance,
    remaining_remittance,
    remittance_base,
    void_social_remittance,
)

router = Router()


class SocialRemittanceCreateIn(Schema):
    accrual_id: str
    account_id: str
    amount: Decimal
    remit_date: Optional[date] = None
    number: Optional[str] = None
    remark: Optional[str] = None
    auto_post: bool = False


class SocialRemittanceOut(Schema):
    id: str
    number: str
    accrual_id: str
    accrual_number: Optional[str] = None
    account_id: str
    account_name: Optional[str] = None
    remit_date: date
    amount: Decimal
    status: str
    voucher_id: Optional[str] = None
    remark: Optional[str] = None
    remaining_after: Optional[Decimal] = None


def _out(obj: SocialRemittance) -> dict:
    remain = None
    if obj.accrual_id:
        remain = remaining_remittance(obj.accrual)
    return {
        'id': str(obj.id),
        'number': obj.number,
        'accrual_id': str(obj.accrual_id),
        'accrual_number': getattr(obj.accrual, 'number', None),
        'account_id': str(obj.account_id),
        'account_name': getattr(obj.account, 'name', None),
        'remit_date': obj.remit_date,
        'amount': obj.amount,
        'status': obj.status,
        'voucher_id': obj.voucher_id,
        'remark': obj.remark,
        'remaining_after': remain,
    }


@router.get('/hr/social-remittances', response=List[SocialRemittanceOut], summary='社保公积金缴纳列表')
@paginate(MyPagination)
def list_remittances(request, accrual_id: Optional[str] = None):
    qs = SocialRemittance.objects.filter(is_deleted=False).select_related('accrual', 'account')
    if accrual_id:
        qs = qs.filter(accrual_id=accrual_id)
    return [_out(x) for x in qs]


@router.get('/hr/payroll-accruals/{accrual_id}/remittance', summary='计提可清缴余额')
def accrual_remittance(request, accrual_id: str):
    obj = get_object_or_404(PayrollAccrual, id=accrual_id, is_deleted=False)
    return {
        'accrual_id': str(obj.id),
        'number': obj.number,
        'status': obj.status,
        'total_social_company': obj.total_social_company,
        'total_housing_company': obj.total_housing_company,
        'total_social_personal': obj.total_social_personal,
        'total_housing_personal': obj.total_housing_personal,
        'remittance_base': remittance_base(obj),
        'remaining': remaining_remittance(obj),
    }


@router.post('/hr/social-remittances', response=SocialRemittanceOut, summary='创建社保公积金缴纳')
def create_remittance(request, data: SocialRemittanceCreateIn):
    obj = create_social_remittance(
        accrual_id=data.accrual_id,
        account_id=data.account_id,
        amount=data.amount,
        remit_date=data.remit_date,
        number=data.number,
        remark=data.remark,
        creator=request.auth,
        auto_post=data.auto_post,
    )
    obj = SocialRemittance.objects.select_related('accrual', 'account').get(id=obj.id)
    return _out(obj)


@router.post('/hr/social-remittances/{remit_id}/post', response=SocialRemittanceOut, summary='过账缴纳')
def post_remittance(request, remit_id: str):
    obj = get_object_or_404(SocialRemittance, id=remit_id, is_deleted=False)
    obj = post_social_remittance(obj, operator=request.auth)
    obj = SocialRemittance.objects.select_related('accrual', 'account').get(id=obj.id)
    return _out(obj)


@router.post('/hr/social-remittances/{remit_id}/void', summary='作废缴纳')
def void_remittance(request, remit_id: str):
    obj = get_object_or_404(SocialRemittance, id=remit_id, is_deleted=False)
    void_social_remittance(obj, operator=request.auth)
    return response_success('已作废')
