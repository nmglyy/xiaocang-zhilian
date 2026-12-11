# -*- coding: utf-8 -*-
from decimal import Decimal
from typing import List, Optional

from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.pagination import paginate

from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.hr.payroll_model import PayrollAccrual
from core.hr.social_scheme_model import EmployeeSocialProfile, SocialContributionScheme
from core.hr.social_scheme_service import (
    apply_social_to_payroll_draft,
    calc_employee_contribution,
    delete_employee_social_profile,
    upsert_employee_social_profile,
    upsert_scheme,
    void_scheme,
)

router = Router()


class SchemeIn(Schema):
    code: Optional[str] = None
    name: str
    social_personal_rate: Decimal = Decimal('0')
    social_company_rate: Decimal = Decimal('0')
    housing_personal_rate: Decimal = Decimal('0')
    housing_company_rate: Decimal = Decimal('0')
    is_active: bool = True
    remark: Optional[str] = None


class SchemeOut(Schema):
    id: str
    code: str
    name: str
    social_personal_rate: Decimal
    social_company_rate: Decimal
    housing_personal_rate: Decimal
    housing_company_rate: Decimal
    is_active: bool
    remark: Optional[str] = None


class ProfileIn(Schema):
    employee_id: str
    scheme_id: str
    social_base: Decimal = Decimal('0')
    housing_base: Decimal = Decimal('0')
    remark: Optional[str] = None


class ProfileOut(Schema):
    id: str
    employee_id: str
    employee_code: Optional[str] = None
    employee_name: Optional[str] = None
    scheme_id: str
    scheme_code: Optional[str] = None
    scheme_name: Optional[str] = None
    social_base: Decimal
    housing_base: Decimal
    remark: Optional[str] = None


class CalcOut(Schema):
    employee_id: str
    employee_code: Optional[str] = None
    employee_name: Optional[str] = None
    scheme_id: str
    scheme_code: str
    scheme_name: str
    social_base: Decimal
    housing_base: Decimal
    social_personal: Decimal
    social_company: Decimal
    housing_personal: Decimal
    housing_company: Decimal


class ApplySocialIn(Schema):
    overwrite: bool = False


def _scheme_out(row: SocialContributionScheme) -> dict:
    return {
        'id': str(row.id),
        'code': row.code,
        'name': row.name,
        'social_personal_rate': row.social_personal_rate,
        'social_company_rate': row.social_company_rate,
        'housing_personal_rate': row.housing_personal_rate,
        'housing_company_rate': row.housing_company_rate,
        'is_active': row.is_active,
        'remark': row.remark,
    }


def _profile_out(row: EmployeeSocialProfile) -> dict:
    emp = row.employee
    scheme = row.scheme
    return {
        'id': str(row.id),
        'employee_id': str(row.employee_id),
        'employee_code': getattr(emp, 'code', None),
        'employee_name': getattr(emp, 'name', None),
        'scheme_id': str(row.scheme_id),
        'scheme_code': getattr(scheme, 'code', None),
        'scheme_name': getattr(scheme, 'name', None),
        'social_base': row.social_base,
        'housing_base': row.housing_base,
        'remark': row.remark,
    }


@router.get('/hr/social-schemes', response=List[SchemeOut], summary='社保方案列表')
@paginate(MyPagination)
def list_schemes(request, active_only: bool = False):
    qs = SocialContributionScheme.objects.filter(is_deleted=False)
    if active_only:
        qs = qs.filter(is_active=True)
    return [_scheme_out(x) for x in qs]


@router.post('/hr/social-schemes', response=SchemeOut, summary='新建社保方案')
def create_scheme(request, data: SchemeIn):
    row = upsert_scheme(
        code=data.code,
        name=data.name,
        social_personal_rate=data.social_personal_rate,
        social_company_rate=data.social_company_rate,
        housing_personal_rate=data.housing_personal_rate,
        housing_company_rate=data.housing_company_rate,
        is_active=data.is_active,
        remark=data.remark,
        operator=request.auth,
    )
    return _scheme_out(row)


@router.put('/hr/social-schemes/{scheme_id}', response=SchemeOut, summary='更新社保方案')
def update_scheme(request, scheme_id: str, data: SchemeIn):
    row = upsert_scheme(
        scheme_id=scheme_id,
        code=data.code,
        name=data.name,
        social_personal_rate=data.social_personal_rate,
        social_company_rate=data.social_company_rate,
        housing_personal_rate=data.housing_personal_rate,
        housing_company_rate=data.housing_company_rate,
        is_active=data.is_active,
        remark=data.remark,
        operator=request.auth,
    )
    return _scheme_out(row)


@router.delete('/hr/social-schemes/{scheme_id}', summary='删除社保方案')
def delete_scheme(request, scheme_id: str):
    row = get_object_or_404(SocialContributionScheme, id=scheme_id, is_deleted=False)
    void_scheme(row, operator=request.auth)
    return response_success()


@router.get('/hr/employee-social-profiles', response=List[ProfileOut], summary='员工参保档案列表')
@paginate(MyPagination)
def list_profiles(request, employee_id: Optional[str] = None):
    qs = EmployeeSocialProfile.objects.filter(is_deleted=False).select_related(
        'employee', 'scheme'
    )
    if employee_id:
        qs = qs.filter(employee_id=employee_id)
    return [_profile_out(x) for x in qs]


@router.post('/hr/employee-social-profiles', response=ProfileOut, summary='保存员工参保档案')
def save_profile(request, data: ProfileIn):
    row = upsert_employee_social_profile(
        employee_id=data.employee_id,
        scheme_id=data.scheme_id,
        social_base=data.social_base,
        housing_base=data.housing_base,
        remark=data.remark,
        operator=request.auth,
    )
    row = EmployeeSocialProfile.objects.select_related('employee', 'scheme').get(id=row.id)
    return _profile_out(row)


@router.delete('/hr/employee-social-profiles/{profile_id}', summary='删除员工参保档案')
def remove_profile(request, profile_id: str):
    row = get_object_or_404(EmployeeSocialProfile, id=profile_id, is_deleted=False)
    delete_employee_social_profile(row, operator=request.auth)
    return response_success()


@router.get(
    '/hr/employees/{employee_id}/social-contribution',
    response=Optional[CalcOut],
    summary='测算员工社保公积金',
)
def calc_contribution(request, employee_id: str):
    return calc_employee_contribution(employee_id)


@router.post(
    '/hr/payroll-accruals/{accrual_id}/apply-social',
    summary='按方案填充计提草稿社保',
)
def apply_social(request, accrual_id: str, data: ApplySocialIn = ApplySocialIn()):
    accrual = get_object_or_404(PayrollAccrual, id=accrual_id, is_deleted=False)
    result = apply_social_to_payroll_draft(
        accrual, overwrite=bool(data.overwrite), operator=request.auth
    )
    return response_success('已填充', result)
