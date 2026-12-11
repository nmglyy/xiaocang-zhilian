# -*- coding: utf-8 -*-
"""编制占用与工资总额策略。"""
from __future__ import annotations

from decimal import Decimal
from typing import Optional

from django.db.models import Sum

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.money_utils import to_money
from core.hr.employee_model import Employee
from core.hr.headcount_model import EmployeeChangeLog, HeadcountQuota, WageYearCap
from core.hr.payroll_model import PayrollAccrual, PayrollAccrualLine
from core.system_config.system_config_service import SystemConfigService

HR_CONFIG_GROUP = 'hr'
OCCUPY_STATUSES = ('active', 'probation')
DEFAULT_MODE = 'none'  # none | warn | block


def _mode(key: str) -> str:
    raw = (
        SystemConfigService.get_value(HR_CONFIG_GROUP, key, DEFAULT_MODE) or DEFAULT_MODE
    ).strip().lower()
    if raw in {'1', 'true', 'yes', 'on', 'block', 'hard', 'rigid'}:
        return 'block'
    if raw in {'warn', 'soft', 'flexible'}:
        return 'warn'
    return 'none'


def headcount_over_mode() -> str:
    return _mode('headcount_over_mode')


def wage_cap_mode() -> str:
    return _mode('wage_cap_mode')


def occupied_count(*, dept_id: str, post_id: Optional[str] = None, exclude_employee_id: Optional[str] = None) -> int:
    qs = Employee.objects.filter(
        is_deleted=False,
        status__in=OCCUPY_STATUSES,
        dept_id=str(dept_id),
    )
    if post_id:
        qs = qs.filter(post_id=str(post_id))
    if exclude_employee_id:
        qs = qs.exclude(id=exclude_employee_id)
    return qs.count()


def resolve_quota(*, dept_id: str, post_id: Optional[str] = None) -> Optional[HeadcountQuota]:
    """优先部门+岗位编制，否则部门级。"""
    if post_id:
        row = HeadcountQuota.objects.filter(
            dept_id=str(dept_id), post_id=str(post_id), is_deleted=False
        ).first()
        if row:
            return row
    return HeadcountQuota.objects.filter(
        dept_id=str(dept_id), post__isnull=True, is_deleted=False
    ).first()


def check_headcount_capacity(
    *,
    dept_id: Optional[str],
    post_id: Optional[str] = None,
    status: str = 'active',
    exclude_employee_id: Optional[str] = None,
    mode: Optional[str] = None,
) -> Optional[str]:
    """
    入职/调入占用校验。无编制档案或策略 none 则跳过。
    仅对占用状态（在职/试用）检查。
    """
    if not dept_id:
        return None
    if status not in OCCUPY_STATUSES:
        return None
    mode = (mode or headcount_over_mode()).lower()
    if mode == 'none':
        return None
    quota_row = resolve_quota(dept_id=str(dept_id), post_id=post_id)
    if quota_row is None:
        return None
    used = occupied_count(
        dept_id=str(dept_id),
        post_id=str(quota_row.post_id) if quota_row.post_id else None,
        exclude_employee_id=exclude_employee_id,
    )
    # 本次将新增 1 人占用
    after = used + 1
    if after <= int(quota_row.quota or 0):
        return None
    scope = (
        f'部门+岗位'
        if quota_row.post_id
        else '部门'
    )
    msg = (
        f'{scope}编制超限：编制 {quota_row.quota}，占用将达 {after}'
    )
    if mode == 'block':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, msg)
    return msg


def year_posted_payroll_total(year: int) -> Decimal:
    return to_money(
        PayrollAccrualLine.objects.filter(
            is_deleted=False,
            accrual__is_deleted=False,
            accrual__status='posted',
            accrual__year=year,
        ).aggregate(s=Sum('amount'))['s']
        or 0
    )


def check_wage_cap(
    *,
    year: int,
    add_amount,
    mode: Optional[str] = None,
) -> Optional[str]:
    mode = (mode or wage_cap_mode()).lower()
    if mode == 'none':
        return None
    cap = WageYearCap.objects.filter(year=year, is_deleted=False).first()
    if cap is None or to_money(cap.amount) <= 0:
        return None
    used = year_posted_payroll_total(year)
    after = to_money(used + to_money(add_amount or 0))
    if after <= to_money(cap.amount):
        return None
    msg = f'{year} 年工资总额超限：上限 {cap.amount}，累计将达 {after}'
    if mode == 'block':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, msg)
    return msg


TRACKED_FIELDS = ('dept_id', 'post_id', 'status', 'hourly_rate', 'grade_code', 'can_timesheet')


def record_employee_changes(
    emp: Employee,
    *,
    before: dict,
    after: dict,
    operator=None,
    remark: str = '',
):
    op_id = ''
    op_name = ''
    if operator is not None:
        op_id = str(getattr(operator, 'id', '') or '')
        op_name = (
            getattr(operator, 'name', None)
            or getattr(operator, 'username', None)
            or ''
        )
    note = (remark or '')[:256]
    for field in TRACKED_FIELDS:
        old = '' if before.get(field) is None else str(before.get(field))
        new = '' if after.get(field) is None else str(after.get(field))
        if old == new:
            continue
        EmployeeChangeLog.objects.create(
            employee=emp,
            field=field,
            old_value=old[:256],
            new_value=new[:256],
            operator_id=op_id,
            operator_name=str(op_name)[:64],
            remark=note,
        )


def snapshot_employee(emp: Employee) -> dict:
    return {
        'dept_id': str(emp.dept_id) if emp.dept_id else None,
        'post_id': str(emp.post_id) if emp.post_id else None,
        'status': emp.status,
        'hourly_rate': str(to_money(emp.hourly_rate or 0)),
        'grade_code': emp.grade_code or '',
        'can_timesheet': str(bool(emp.can_timesheet)),
    }


def headcount_overview(*, dept_id: Optional[str] = None) -> list[dict]:
    qs = HeadcountQuota.objects.filter(is_deleted=False).select_related('dept', 'post')
    if dept_id:
        qs = qs.filter(dept_id=dept_id)
    rows = []
    for q in qs:
        used = occupied_count(
            dept_id=str(q.dept_id),
            post_id=str(q.post_id) if q.post_id else None,
        )
        rows.append({
            'id': str(q.id),
            'dept_id': str(q.dept_id),
            'dept_name': getattr(q.dept, 'name', None),
            'post_id': str(q.post_id) if q.post_id else None,
            'post_name': getattr(q.post, 'name', None) if q.post_id else None,
            'quota': q.quota,
            'occupied': used,
            'available': max(int(q.quota or 0) - used, 0),
            'over': max(used - int(q.quota or 0), 0),
            'remark': q.remark,
        })
    return rows
