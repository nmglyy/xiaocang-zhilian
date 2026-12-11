# -*- coding: utf-8 -*-
"""员工选人与报工费率解析（HR → PM 供给契约）。"""
from __future__ import annotations

from decimal import Decimal
from typing import Optional

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.money_utils import to_money
from core.hr.employee_model import Employee

RATE_SOURCE_HR_EMPLOYEE = 'hr_employee'
RATE_SOURCE_MANUAL = 'manual'
RATE_SOURCE_NONE = 'none'

REPORTABLE_STATUSES = ('active', 'probation')


def get_employee(employee_id: Optional[str]) -> Optional[Employee]:
    if not employee_id:
        return None
    return Employee.objects.filter(id=str(employee_id), is_deleted=False).first()


def find_employee_by_user(user_id: Optional[str]) -> Optional[Employee]:
    if not user_id:
        return None
    return (
        Employee.objects.filter(user_id=str(user_id), is_deleted=False)
        .exclude(status='left')
        .order_by('-sys_create_datetime')
        .first()
    )


def assert_employee_reportable(emp: Employee):
    if emp.is_deleted:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '员工已删除，不可报工')
    if emp.status == 'left':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '离职员工不可登记新报工')
    if not emp.can_timesheet:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '该员工未开放项目报工')
    if emp.status not in REPORTABLE_STATUSES:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'员工状态 {emp.status} 不可报工')


def resolve_timesheet_person_and_rate(
    *,
    employee_id: Optional[str] = None,
    user_id: Optional[str] = None,
    user_name: Optional[str] = None,
    hourly_rate=None,
    rate_source: Optional[str] = None,
) -> dict:
    """
    解析报工人员与费率。

    - rate_source=manual：沿用入参费率
    - 否则优先员工档案默认费率（hr_employee）
    - 无员工且未手填费率：rate_source=none，费率为 0
    """
    emp = get_employee(employee_id)
    if emp is None and user_id:
        emp = find_employee_by_user(user_id)

    if employee_id and emp is None:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '员工不存在')

    if emp is not None:
        assert_employee_reportable(emp)

    explicit = to_money(hourly_rate if hourly_rate is not None else 0)
    src = (rate_source or '').strip().lower()

    if src == RATE_SOURCE_MANUAL:
        return {
            'employee': emp,
            'employee_id': str(emp.id) if emp else None,
            'user_id': str(emp.user_id) if emp and emp.user_id else (user_id or None),
            'user_name': (emp.name if emp else None) or (user_name or ''),
            'hourly_rate': explicit,
            'rate_source': RATE_SOURCE_MANUAL,
        }

    if emp is not None:
        hr_rate = to_money(emp.hourly_rate or 0)
        base = {
            'employee': emp,
            'employee_id': str(emp.id),
            'user_id': str(emp.user_id) if emp.user_id else (user_id or None),
            'user_name': emp.name or (user_name or ''),
        }
        # 显式非零且与档案不同、未声明来源 → 手工覆盖
        if src in ('', RATE_SOURCE_NONE) and explicit > 0 and explicit != hr_rate:
            return {**base, 'hourly_rate': explicit, 'rate_source': RATE_SOURCE_MANUAL}
        if hr_rate > 0 or src == RATE_SOURCE_HR_EMPLOYEE:
            return {**base, 'hourly_rate': hr_rate, 'rate_source': RATE_SOURCE_HR_EMPLOYEE}
        if explicit > 0:
            return {**base, 'hourly_rate': explicit, 'rate_source': RATE_SOURCE_MANUAL}
        return {**base, 'hourly_rate': Decimal('0'), 'rate_source': RATE_SOURCE_NONE}

    if explicit > 0:
        return {
            'employee': None,
            'employee_id': None,
            'user_id': user_id or None,
            'user_name': user_name or '',
            'hourly_rate': explicit,
            'rate_source': RATE_SOURCE_MANUAL,
        }

    return {
        'employee': None,
        'employee_id': None,
        'user_id': user_id or None,
        'user_name': user_name or '',
        'hourly_rate': Decimal('0'),
        'rate_source': RATE_SOURCE_NONE,
    }


def list_timesheet_options(*, keyword: str = '') -> list[dict]:
    qs = Employee.objects.filter(
        is_deleted=False,
        status__in=REPORTABLE_STATUSES,
        can_timesheet=True,
    ).select_related('dept', 'post')
    kw = (keyword or '').strip()
    if kw:
        qs = qs.filter(models_Q_code_name(kw))
    rows = []
    for e in qs.order_by('code')[:200]:
        rows.append({
            'id': str(e.id),
            'code': e.code,
            'name': e.name,
            'dept_id': str(e.dept_id) if e.dept_id else None,
            'dept_name': getattr(e.dept, 'name', None) if e.dept_id else None,
            'post_id': str(e.post_id) if e.post_id else None,
            'post_name': getattr(e.post, 'name', None) if e.post_id else None,
            'grade_code': e.grade_code or '',
            'grade_name': e.grade_name or '',
            'hourly_rate': to_money(e.hourly_rate or 0),
            'user_id': str(e.user_id) if e.user_id else None,
        })
    return rows


def models_Q_code_name(kw: str):
    from django.db.models import Q

    return Q(code__icontains=kw) | Q(name__icontains=kw)
