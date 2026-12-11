# -*- coding: utf-8 -*-
"""调岗单：创建/待生效/生效回写/作废回滚档案。"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from django.db import transaction
from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.dept.dept_model import Dept
from core.erp.money_utils import to_money
from core.hr.employee_model import Employee
from core.hr.headcount_service import (
    check_headcount_capacity,
    record_employee_changes,
    snapshot_employee,
)
from core.hr.transfer_model import EmployeeTransfer
from core.post.post_model import Post

_UNSET = object()


def _opt_str(v) -> Optional[str]:
    if v is None:
        return None
    s = str(v).strip()
    return s or None


def _resolve_dept(dept_id: Optional[str]) -> Optional[Dept]:
    if not dept_id:
        return None
    row = Dept.objects.filter(id=dept_id, is_deleted=False).first()
    if not row:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, f'部门不存在: {dept_id}')
    return row


def _resolve_post(post_id: Optional[str]) -> Optional[Post]:
    if not post_id:
        return None
    row = Post.objects.filter(id=post_id, is_deleted=False).first()
    if not row:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, f'岗位不存在: {post_id}')
    return row


def _apply_fields_to_employee(emp: Employee, row: EmployeeTransfer, *, operator=None):
    before = snapshot_employee(emp)
    emp.dept_id = row.dept_to_id
    emp.post_id = row.post_to_id
    emp.hourly_rate = to_money(row.hourly_rate_to)
    emp.grade_code = row.grade_code_to or ''
    emp.grade_name = row.grade_name_to or ''
    if operator is not None:
        emp.sys_modifier = operator
    emp.save(
        update_fields=[
            'dept_id',
            'post_id',
            'hourly_rate',
            'grade_code',
            'grade_name',
            'sys_modifier',
            'sys_update_datetime',
        ]
    )
    record_employee_changes(
        emp,
        before=before,
        after=snapshot_employee(emp),
        operator=operator,
        remark=f'调岗单 {row.number}',
    )


def _restore_fields_from_transfer(emp: Employee, row: EmployeeTransfer, *, operator=None):
    before = snapshot_employee(emp)
    emp.dept_id = row.dept_from_id
    emp.post_id = row.post_from_id
    emp.hourly_rate = to_money(row.hourly_rate_from)
    emp.grade_code = row.grade_code_from or ''
    emp.grade_name = row.grade_name_from or ''
    if operator is not None:
        emp.sys_modifier = operator
    emp.save(
        update_fields=[
            'dept_id',
            'post_id',
            'hourly_rate',
            'grade_code',
            'grade_name',
            'sys_modifier',
            'sys_update_datetime',
        ]
    )
    record_employee_changes(
        emp,
        before=before,
        after=snapshot_employee(emp),
        operator=operator,
        remark=f'调岗单作废回滚 {row.number}',
    )


@transaction.atomic
def create_employee_transfer(
    *,
    employee_id: str,
    effective_date: date,
    dept_to_id=_UNSET,
    post_to_id=_UNSET,
    hourly_rate_to=_UNSET,
    grade_code_to=_UNSET,
    grade_name_to=_UNSET,
    remark: Optional[str] = None,
    number: Optional[str] = None,
    apply_now: Optional[bool] = None,
    creator=None,
) -> EmployeeTransfer:
    """
    未传的目标字段保持档案现值（用 _UNSET 区分「未传」与「显式清空」）。
    apply_now=None：生效日≤今天则立即回写，否则待生效。
    """
    emp = (
        Employee.objects.select_for_update()
        .filter(id=employee_id, is_deleted=False)
        .first()
    )
    if not emp:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '员工不存在')
    if emp.status == 'left':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已离职员工不可调岗')

    has_dept = dept_to_id is not _UNSET
    has_post = post_to_id is not _UNSET
    has_rate = hourly_rate_to is not _UNSET
    has_gcode = grade_code_to is not _UNSET
    has_gname = grade_name_to is not _UNSET
    if not any((has_dept, has_post, has_rate, has_gcode, has_gname)):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请至少指定一项调岗变更')

    new_dept_id = _opt_str(dept_to_id) if has_dept else (str(emp.dept_id) if emp.dept_id else None)
    new_post_id = _opt_str(post_to_id) if has_post else (str(emp.post_id) if emp.post_id else None)
    new_rate = to_money(hourly_rate_to) if has_rate else to_money(emp.hourly_rate or 0)
    new_gcode = (grade_code_to or '').strip() if has_gcode else (emp.grade_code or '')
    new_gname = (grade_name_to or '').strip() if has_gname else (emp.grade_name or '')

    if has_dept and new_dept_id:
        _resolve_dept(new_dept_id)
    if has_post and new_post_id:
        _resolve_post(new_post_id)

    old_dept = str(emp.dept_id) if emp.dept_id else None
    old_post = str(emp.post_id) if emp.post_id else None
    old_rate = to_money(emp.hourly_rate or 0)
    old_gcode = emp.grade_code or ''
    old_gname = emp.grade_name or ''

    changed = (
        new_dept_id != old_dept
        or new_post_id != old_post
        or new_rate != old_rate
        or new_gcode != old_gcode
        or new_gname != old_gname
    )
    if not changed:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '调岗前后无变化')

    warn = check_headcount_capacity(
        dept_id=new_dept_id,
        post_id=new_post_id,
        status=emp.status,
        exclude_employee_id=str(emp.id),
    )
    if warn:
        import logging

        logging.getLogger(__name__).warning('headcount transfer: %s', warn)

    should_apply = bool(apply_now) if apply_now is not None else (effective_date <= date.today())

    row = EmployeeTransfer(
        number=(number or '').strip() or EmployeeTransfer.get_number(),
        employee=emp,
        effective_date=effective_date,
        dept_from_id=emp.dept_id,
        dept_to_id=new_dept_id,
        post_from_id=emp.post_id,
        post_to_id=new_post_id,
        hourly_rate_from=old_rate,
        hourly_rate_to=new_rate,
        grade_code_from=old_gcode,
        grade_code_to=new_gcode,
        grade_name_from=old_gname,
        grade_name_to=new_gname,
        status='scheduled',
        remark=remark,
    )
    if creator is not None:
        row.sys_creator = creator
    row.save()

    if should_apply:
        _apply_fields_to_employee(emp, row, operator=creator)
        row.status = 'effective'
        row.applied_at = timezone.now()
        if creator is not None:
            row.sys_modifier = creator
        row.save(update_fields=['status', 'applied_at', 'sys_modifier', 'sys_update_datetime'])
    return row


@transaction.atomic
def apply_employee_transfer(row: EmployeeTransfer, *, operator=None) -> EmployeeTransfer:
    row = EmployeeTransfer.objects.select_for_update().get(id=row.id)
    if row.status == 'void':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已作废不可生效')
    if row.status == 'effective':
        return row

    emp = Employee.objects.select_for_update().filter(id=row.employee_id, is_deleted=False).first()
    if not emp:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '员工不存在')
    if emp.status == 'left':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已离职员工不可调岗生效')

    warn = check_headcount_capacity(
        dept_id=str(row.dept_to_id) if row.dept_to_id else None,
        post_id=str(row.post_to_id) if row.post_to_id else None,
        status=emp.status,
        exclude_employee_id=str(emp.id),
    )
    if warn:
        import logging

        logging.getLogger(__name__).warning('headcount transfer apply: %s', warn)

    _apply_fields_to_employee(emp, row, operator=operator)
    row.status = 'effective'
    row.applied_at = timezone.now()
    if operator is not None:
        row.sys_modifier = operator
    row.save(update_fields=['status', 'applied_at', 'sys_modifier', 'sys_update_datetime'])
    try:
        from core.hr.hr_oa_notify_service import notify_transfer_applied

        # refresh relation for notify
        row = EmployeeTransfer.objects.select_related('employee', 'dept_to').get(id=row.id)
        notify_transfer_applied(row)
    except Exception:
        import logging

        logging.getLogger(__name__).exception('hr oa notify transfer failed')
    return row


@transaction.atomic
def void_employee_transfer(row: EmployeeTransfer, *, operator=None, restore: bool = True) -> EmployeeTransfer:
    row = EmployeeTransfer.objects.select_for_update().get(id=row.id)
    if row.status == 'void':
        return row

    was_effective = row.status == 'effective'
    if was_effective and restore:
        emp = Employee.objects.select_for_update().filter(id=row.employee_id, is_deleted=False).first()
        if emp:
            warn = check_headcount_capacity(
                dept_id=str(row.dept_from_id) if row.dept_from_id else None,
                post_id=str(row.post_from_id) if row.post_from_id else None,
                status=emp.status,
                exclude_employee_id=str(emp.id),
            )
            if warn:
                import logging

                logging.getLogger(__name__).warning('headcount transfer void: %s', warn)
            _restore_fields_from_transfer(emp, row, operator=operator)

    row.status = 'void'
    if operator is not None:
        row.sys_modifier = operator
    row.save(update_fields=['status', 'sys_modifier', 'sys_update_datetime'])
    return row
