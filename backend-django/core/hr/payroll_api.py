# -*- coding: utf-8 -*-
from decimal import Decimal
from typing import List, Optional

from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.pagination import paginate

from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.hr.payroll_model import PayrollAccrual
from core.hr.payroll_service import (
    labor_payroll_diff,
    post_payroll_accrual,
    save_payroll_draft,
    void_payroll_accrual,
)

router = Router()


class PayrollLineIn(Schema):
    employee_id: str
    amount: Decimal
    social_personal: Decimal = Decimal('0')
    social_company: Decimal = Decimal('0')
    housing_personal: Decimal = Decimal('0')
    housing_company: Decimal = Decimal('0')
    dept_id: Optional[str] = None
    remark: Optional[str] = None


class PayrollCreateIn(Schema):
    year: int
    month: int
    number: Optional[str] = None
    remark: Optional[str] = None
    lines: List[PayrollLineIn]


class PayrollLineOut(Schema):
    id: str
    employee_id: str
    employee_code: Optional[str] = None
    employee_name: Optional[str] = None
    amount: Decimal
    social_personal: Decimal = Decimal('0')
    social_company: Decimal = Decimal('0')
    housing_personal: Decimal = Decimal('0')
    housing_company: Decimal = Decimal('0')
    dept_id: Optional[str] = None
    remark: Optional[str] = None


class PayrollOut(Schema):
    id: str
    number: str
    year: int
    month: int
    status: str
    total_amount: Decimal
    total_social_company: Decimal = Decimal('0')
    total_housing_company: Decimal = Decimal('0')
    total_social_personal: Decimal = Decimal('0')
    total_housing_personal: Decimal = Decimal('0')
    employer_burden: Decimal = Decimal('0')
    personal_withholding: Decimal = Decimal('0')
    net_payable: Decimal = Decimal('0')
    voucher_id: Optional[str] = None
    remark: Optional[str] = None
    lines: List[PayrollLineOut] = []


def _payroll_out(obj: PayrollAccrual) -> dict:
    lines = []
    for line in obj.lines.filter(is_deleted=False).select_related('employee'):
        lines.append({
            'id': str(line.id),
            'employee_id': str(line.employee_id),
            'employee_code': getattr(line.employee, 'code', None),
            'employee_name': getattr(line.employee, 'name', None),
            'amount': line.amount,
            'social_personal': line.social_personal,
            'social_company': line.social_company,
            'housing_personal': line.housing_personal,
            'housing_company': line.housing_company,
            'dept_id': str(line.dept_id) if line.dept_id else None,
            'remark': line.remark,
        })
    return {
        'id': str(obj.id),
        'number': obj.number,
        'year': obj.year,
        'month': obj.month,
        'status': obj.status,
        'total_amount': obj.total_amount,
        'total_social_company': obj.total_social_company,
        'total_housing_company': obj.total_housing_company,
        'total_social_personal': obj.total_social_personal,
        'total_housing_personal': obj.total_housing_personal,
        'employer_burden': obj.employer_burden,
        'personal_withholding': obj.personal_withholding,
        'net_payable': obj.net_payable,
        'voucher_id': obj.voucher_id,
        'remark': obj.remark,
        'lines': lines,
    }


@router.get('/hr/payroll-accruals', response=List[PayrollOut], summary='薪酬计提列表')
@paginate(MyPagination)
def list_payroll(request, year: Optional[int] = None, month: Optional[int] = None):
    qs = PayrollAccrual.objects.filter(is_deleted=False).prefetch_related('lines', 'lines__employee')
    if year:
        qs = qs.filter(year=year)
    if month:
        qs = qs.filter(month=month)
    return [_payroll_out(x) for x in qs]


@router.get('/hr/payroll-accruals/{accrual_id}', response=PayrollOut, summary='薪酬计提详情')
def get_payroll(request, accrual_id: str):
    obj = get_object_or_404(
        PayrollAccrual.objects.prefetch_related('lines', 'lines__employee'),
        id=accrual_id,
        is_deleted=False,
    )
    return _payroll_out(obj)


@router.post('/hr/payroll-accruals', response=PayrollOut, summary='创建薪酬计提草稿')
def create_payroll(request, data: PayrollCreateIn):
    obj = save_payroll_draft(
        year=data.year,
        month=data.month,
        lines=[x.dict() for x in data.lines],
        number=data.number,
        remark=data.remark,
        creator=request.auth,
    )
    obj = PayrollAccrual.objects.prefetch_related('lines', 'lines__employee').get(id=obj.id)
    return _payroll_out(obj)


@router.post('/hr/payroll-accruals/{accrual_id}/post', response=PayrollOut, summary='过账薪酬计提')
def post_payroll(request, accrual_id: str):
    obj = get_object_or_404(PayrollAccrual, id=accrual_id, is_deleted=False)
    obj = post_payroll_accrual(obj, operator=request.auth)
    obj = PayrollAccrual.objects.prefetch_related('lines', 'lines__employee').get(id=obj.id)
    return _payroll_out(obj)


@router.post('/hr/payroll-accruals/{accrual_id}/void', summary='作废薪酬计提')
def void_payroll(request, accrual_id: str):
    obj = get_object_or_404(PayrollAccrual, id=accrual_id, is_deleted=False)
    void_payroll_accrual(obj, operator=request.auth)
    return response_success('已作废')


@router.get('/hr/labor-payroll-diff', summary='报工人工 vs 薪酬计提差异')
def api_labor_payroll_diff(request, year: int, month: int):
    return labor_payroll_diff(year=year, month=month)


@router.get('/hr/labor-payroll-diff/export', summary='导出业人差异清单')
def api_labor_payroll_diff_export(request, year: int, month: int):
    from core.erp.ledger_gap import export_rows_excel
    from core.hr.payroll_service import labor_payroll_diff_export_rows

    rows = labor_payroll_diff_export_rows(year=year, month=month)
    return {'file_url': export_rows_excel(rows)}
