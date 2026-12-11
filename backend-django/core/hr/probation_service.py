# -*- coding: utf-8 -*-
"""试用期转正办理：通过→在职；延期→保持试用；不通过→离职。"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from django.db import transaction

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.money_utils import to_money
from core.hr.employee_model import Employee
from core.hr.headcount_service import record_employee_changes, snapshot_employee
from core.hr.probation_model import ProbationConfirm


def _resolve_status_to(result: str) -> str:
    if result == 'pass':
        return 'active'
    if result == 'extend':
        return 'probation'
    if result == 'fail':
        return 'left'
    raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'无效转正结论: {result}')


@transaction.atomic
def create_probation_confirm(
    *,
    employee_id: str,
    effective_date: date,
    result: str = 'pass',
    grade_code_to: str = '',
    grade_name_to: str = '',
    hourly_rate_to: Optional[Decimal] = None,
    extend_months: int = 0,
    remark: Optional[str] = None,
    number: Optional[str] = None,
    creator=None,
) -> ProbationConfirm:
    emp = Employee.objects.select_for_update().filter(id=str(employee_id), is_deleted=False).first()
    if not emp:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '员工不存在')
    if emp.status != 'probation':
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'仅试用期员工可办理转正（当前: {emp.status}）',
        )
    if result not in dict(ProbationConfirm.RESULT_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'无效转正结论: {result}')
    if result == 'extend' and (extend_months or 0) <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '延期试用须填写延期月数')
    if extend_months < 0 or extend_months > 24:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '延期月数须在 0–24')

    before = snapshot_employee(emp)
    status_from = emp.status
    status_to = _resolve_status_to(result)

    row = ProbationConfirm(
        number=(number or '').strip() or ProbationConfirm.get_number(),
        employee=emp,
        effective_date=effective_date,
        result=result,
        status_from=status_from,
        status_to=status_to,
        grade_code_to=(grade_code_to or '').strip(),
        grade_name_to=(grade_name_to or '').strip(),
        hourly_rate_to=to_money(hourly_rate_to) if hourly_rate_to is not None else None,
        extend_months=int(extend_months or 0),
        status='effective',
        remark=remark,
    )
    if creator is not None:
        row.sys_creator = creator
    row.save()

    emp.status = status_to
    if result == 'pass':
        if row.grade_code_to:
            emp.grade_code = row.grade_code_to
        if row.grade_name_to:
            emp.grade_name = row.grade_name_to
        if row.hourly_rate_to is not None:
            emp.hourly_rate = row.hourly_rate_to
    elif result == 'fail':
        emp.leave_date = effective_date
        emp.can_timesheet = False
    # extend: keep probation; months recorded on document only

    if creator is not None:
        emp.sys_modifier = creator
    emp.save()
    record_employee_changes(
        emp,
        before=before,
        after=snapshot_employee(emp),
        operator=creator,
        remark=f'试用期转正 {row.number} ({result})',
    )
    try:
        from core.hr.hr_oa_notify_service import notify_probation_confirmed

        row = ProbationConfirm.objects.select_related('employee').get(id=row.id)
        notify_probation_confirmed(row)
    except Exception:
        import logging

        logging.getLogger(__name__).exception('hr oa notify probation failed')
    return row


@transaction.atomic
def void_probation_confirm(*, confirm_id: str, operator=None) -> ProbationConfirm:
    row = (
        ProbationConfirm.objects.select_for_update()
        .select_related('employee')
        .filter(id=str(confirm_id), is_deleted=False)
        .first()
    )
    if not row:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '转正单不存在')
    if row.status == 'void':
        return row

    emp = Employee.objects.select_for_update().filter(id=row.employee_id, is_deleted=False).first()
    if not emp:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '员工不存在')

    # 仅当员工当前状态仍是本单写入的 status_to 时回滚，避免覆盖后续变更
    if emp.status == row.status_to and row.status_from:
        before = snapshot_employee(emp)
        emp.status = row.status_from
        if row.result == 'fail':
            emp.leave_date = None
            emp.can_timesheet = True
        if operator is not None:
            emp.sys_modifier = operator
        emp.save()
        record_employee_changes(
            emp,
            before=before,
            after=snapshot_employee(emp),
            operator=operator,
            remark=f'作废转正单 {row.number}',
        )

    row.status = 'void'
    if operator is not None:
        row.sys_modifier = operator
    row.save(update_fields=['status', 'sys_modifier', 'sys_update_datetime'])
    return row
