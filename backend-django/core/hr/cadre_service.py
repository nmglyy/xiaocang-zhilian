# -*- coding: utf-8 -*-
"""干部任免登记与可选回写职级名称。"""
from __future__ import annotations

from datetime import date
from typing import Optional

from django.db import transaction

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.hr.cadre_model import CadreAppointment
from core.hr.employee_model import Employee
from core.hr.headcount_model import EmployeeChangeLog


@transaction.atomic
def create_cadre_appointment(
    *,
    employee_id: str,
    action: str,
    effective_date: date,
    title_from: str = '',
    title_to: str = '',
    dept_from_name: str = '',
    dept_to_name: str = '',
    decision_org: str = '',
    doc_ref: str = '',
    remark: Optional[str] = None,
    number: Optional[str] = None,
    sync_employee_title: bool = False,
    creator=None,
) -> CadreAppointment:
    emp = Employee.objects.filter(id=employee_id, is_deleted=False).first()
    if not emp:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '员工不存在')
    if action not in dict(CadreAppointment.ACTION_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'无效任免类型: {action}')

    row = CadreAppointment(
        number=(number or '').strip() or CadreAppointment.get_number(),
        employee=emp,
        action=action,
        title_from=(title_from or '').strip() or (emp.grade_name or ''),
        title_to=(title_to or '').strip(),
        dept_from_name=(dept_from_name or '').strip() or (getattr(emp.dept, 'name', '') if emp.dept_id else ''),
        dept_to_name=(dept_to_name or '').strip(),
        effective_date=effective_date,
        decision_org=(decision_org or '').strip(),
        doc_ref=(doc_ref or '').strip(),
        status='effective',
        remark=remark,
    )
    if creator is not None:
        row.sys_creator = creator
    row.save()

    if sync_employee_title and row.title_to:
        before = emp.grade_name or ''
        if before != row.title_to:
            emp.grade_name = row.title_to
            if creator is not None:
                emp.sys_modifier = creator
            emp.save(update_fields=['grade_name', 'sys_modifier', 'sys_update_datetime'])
            op_id = str(getattr(creator, 'id', '') or '') if creator else ''
            op_name = ''
            if creator is not None:
                op_name = getattr(creator, 'name', None) or getattr(creator, 'username', None) or ''
            EmployeeChangeLog.objects.create(
                employee=emp,
                field='grade_name',
                old_value=before[:256],
                new_value=row.title_to[:256],
                operator_id=op_id,
                operator_name=str(op_name)[:64],
                remark=f'任免单 {row.number}',
            )
    return row


@transaction.atomic
def void_cadre_appointment(row: CadreAppointment, *, operator=None) -> CadreAppointment:
    row = CadreAppointment.objects.select_for_update().get(id=row.id)
    if row.status == 'void':
        return row
    row.status = 'void'
    if operator is not None:
        row.sys_modifier = operator
    row.save(update_fields=['status', 'sys_modifier', 'sys_update_datetime'])
    return row
