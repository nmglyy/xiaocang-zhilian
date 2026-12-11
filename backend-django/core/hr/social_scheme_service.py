# -*- coding: utf-8 -*-
"""社保方案维护与基数×费率测算；可回填计提草稿。"""
from __future__ import annotations

from decimal import Decimal
from typing import Optional

from django.db import transaction

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.money_utils import to_money
from core.hr.employee_model import Employee
from core.hr.payroll_model import PayrollAccrual, PayrollAccrualLine
from core.hr.social_scheme_model import EmployeeSocialProfile, SocialContributionScheme


def _rate_ok(v: Decimal, label: str):
    if v < 0 or v > 100:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'{label}须在 0–100 之间')


def _pct(amount: Decimal, rate: Decimal) -> Decimal:
    return to_money(to_money(amount) * to_money(rate) / Decimal('100'))


@transaction.atomic
def upsert_scheme(
    *,
    code: Optional[str] = None,
    name: str,
    social_personal_rate=0,
    social_company_rate=0,
    housing_personal_rate=0,
    housing_company_rate=0,
    is_active: bool = True,
    remark: Optional[str] = None,
    scheme_id: Optional[str] = None,
    operator=None,
) -> SocialContributionScheme:
    sp = to_money(social_personal_rate)
    sc = to_money(social_company_rate)
    hp = to_money(housing_personal_rate)
    hc = to_money(housing_company_rate)
    for label, val in (
        ('个人社保比例', sp),
        ('单位社保比例', sc),
        ('个人公积金比例', hp),
        ('单位公积金比例', hc),
    ):
        _rate_ok(val, label)

    if scheme_id:
        row = SocialContributionScheme.objects.select_for_update().filter(
            id=scheme_id, is_deleted=False
        ).first()
        if not row:
            raise_business_error(ErrorCode.COMMON_NOT_FOUND, '方案不存在')
        new_code = (code or row.code).strip()
    else:
        row = SocialContributionScheme(
            code=(code or '').strip() or SocialContributionScheme.get_number(),
        )
        new_code = row.code

    dup = SocialContributionScheme.objects.filter(code=new_code, is_deleted=False)
    if getattr(row, 'id', None):
        dup = dup.exclude(id=row.id)
    if dup.exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'方案编码已存在: {new_code}')

    row.code = new_code
    row.name = (name or '').strip()
    if not row.name:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '方案名称不能为空')
    row.social_personal_rate = sp
    row.social_company_rate = sc
    row.housing_personal_rate = hp
    row.housing_company_rate = hc
    row.is_active = bool(is_active)
    row.remark = remark
    if operator is not None:
        if not row.id:
            row.sys_creator = operator
        row.sys_modifier = operator
    row.save()
    return row


@transaction.atomic
def void_scheme(row: SocialContributionScheme, *, operator=None) -> SocialContributionScheme:
    row = SocialContributionScheme.objects.select_for_update().get(id=row.id)
    if EmployeeSocialProfile.objects.filter(scheme_id=row.id, is_deleted=False).exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '仍有员工使用该方案，不可删除')
    row.is_deleted = True
    if operator is not None:
        row.sys_modifier = operator
    row.save(update_fields=['is_deleted', 'sys_modifier', 'sys_update_datetime'])
    return row


@transaction.atomic
def upsert_employee_social_profile(
    *,
    employee_id: str,
    scheme_id: str,
    social_base=0,
    housing_base=0,
    remark: Optional[str] = None,
    operator=None,
) -> EmployeeSocialProfile:
    emp = Employee.objects.filter(id=employee_id, is_deleted=False).first()
    if not emp:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '员工不存在')
    scheme = SocialContributionScheme.objects.filter(
        id=scheme_id, is_deleted=False, is_active=True
    ).first()
    if not scheme:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '方案不存在或未启用')

    sb = to_money(social_base)
    hb = to_money(housing_base)
    if sb < 0 or hb < 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '基数不能为负')

    row = EmployeeSocialProfile.objects.filter(employee_id=emp.id).first()
    if row is None:
        row = EmployeeSocialProfile(employee=emp)
        if operator is not None:
            row.sys_creator = operator
    row.is_deleted = False
    row.scheme = scheme
    row.social_base = sb
    row.housing_base = hb
    row.remark = remark
    if operator is not None:
        row.sys_modifier = operator
    row.save()
    return row


@transaction.atomic
def delete_employee_social_profile(row: EmployeeSocialProfile, *, operator=None):
    row = EmployeeSocialProfile.objects.select_for_update().get(id=row.id)
    row.is_deleted = True
    if operator is not None:
        row.sys_modifier = operator
    row.save(update_fields=['is_deleted', 'sys_modifier', 'sys_update_datetime'])


def calc_employee_contribution(employee_id: str) -> Optional[dict]:
    """按员工参保档案测算四项金额；无档案返回 None。"""
    profile = (
        EmployeeSocialProfile.objects.filter(employee_id=employee_id, is_deleted=False)
        .select_related('scheme', 'employee')
        .first()
    )
    if not profile or not profile.scheme_id or profile.scheme.is_deleted or not profile.scheme.is_active:
        return None
    scheme = profile.scheme
    return {
        'employee_id': str(profile.employee_id),
        'employee_code': getattr(profile.employee, 'code', None),
        'employee_name': getattr(profile.employee, 'name', None),
        'scheme_id': str(scheme.id),
        'scheme_code': scheme.code,
        'scheme_name': scheme.name,
        'social_base': to_money(profile.social_base),
        'housing_base': to_money(profile.housing_base),
        'social_personal': _pct(profile.social_base, scheme.social_personal_rate),
        'social_company': _pct(profile.social_base, scheme.social_company_rate),
        'housing_personal': _pct(profile.housing_base, scheme.housing_personal_rate),
        'housing_company': _pct(profile.housing_base, scheme.housing_company_rate),
    }


@transaction.atomic
def apply_social_to_payroll_draft(
    accrual: PayrollAccrual,
    *,
    overwrite: bool = False,
    operator=None,
) -> dict:
    """
    将方案测算回填到草稿明细。
    overwrite=False：仅四项均为 0 的行填充；True：有档案则覆盖。
    """
    accrual = PayrollAccrual.objects.select_for_update().get(id=accrual.id)
    if accrual.status != 'draft':
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, '仅草稿可按方案填充社保')

    filled = 0
    skipped = 0
    missing = 0
    total_sc = Decimal('0')
    total_hc = Decimal('0')
    total_sp = Decimal('0')
    total_hp = Decimal('0')

    lines = list(
        PayrollAccrualLine.objects.select_for_update()
        .filter(accrual_id=accrual.id, is_deleted=False)
        .select_related('employee')
    )
    for line in lines:
        calc = calc_employee_contribution(str(line.employee_id))
        if calc is None:
            missing += 1
            total_sp += to_money(line.social_personal)
            total_sc += to_money(line.social_company)
            total_hp += to_money(line.housing_personal)
            total_hc += to_money(line.housing_company)
            continue

        all_zero = (
            to_money(line.social_personal) == 0
            and to_money(line.social_company) == 0
            and to_money(line.housing_personal) == 0
            and to_money(line.housing_company) == 0
        )
        if not overwrite and not all_zero:
            skipped += 1
            total_sp += to_money(line.social_personal)
            total_sc += to_money(line.social_company)
            total_hp += to_money(line.housing_personal)
            total_hc += to_money(line.housing_company)
            continue

        sp = calc['social_personal']
        sc = calc['social_company']
        hp = calc['housing_personal']
        hc = calc['housing_company']
        if sp + hp > to_money(line.amount):
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f'员工 {line.employee.code} 按方案个人代扣超过应发，请调整基数或应发',
            )
        line.social_personal = sp
        line.social_company = sc
        line.housing_personal = hp
        line.housing_company = hc
        if operator is not None:
            line.sys_modifier = operator
        line.save(
            update_fields=[
                'social_personal',
                'social_company',
                'housing_personal',
                'housing_company',
                'sys_modifier',
                'sys_update_datetime',
            ]
        )
        filled += 1
        total_sp += sp
        total_sc += sc
        total_hp += hp
        total_hc += hc

    accrual.total_social_personal = to_money(total_sp)
    accrual.total_social_company = to_money(total_sc)
    accrual.total_housing_personal = to_money(total_hp)
    accrual.total_housing_company = to_money(total_hc)
    if operator is not None:
        accrual.sys_modifier = operator
    accrual.save(
        update_fields=[
            'total_social_personal',
            'total_social_company',
            'total_housing_personal',
            'total_housing_company',
            'sys_modifier',
            'sys_update_datetime',
        ]
    )
    return {
        'filled': filled,
        'skipped': skipped,
        'missing_profile': missing,
        'accrual_id': str(accrual.id),
    }
