# -*- coding: utf-8 -*-
"""HR 员工档案 API。"""
from typing import List, Optional

from django.db.models import Q
from django.shortcuts import get_object_or_404
from ninja import Query, Router, Schema
from ninja.pagination import paginate

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.hr.employee_model import Employee
from core.hr.employee_schema import (
    EmployeeFilters,
    EmployeeOptionOut,
    EmployeeSchemaIn,
    EmployeeSchemaOut,
)
from core.hr.employee_service import list_timesheet_options

router = Router()


def _apply_filters(qs, filters: EmployeeFilters):
    if filters.keyword:
        kw = filters.keyword.strip()
        qs = qs.filter(Q(code__icontains=kw) | Q(name__icontains=kw) | Q(mobile__icontains=kw))
    if filters.status:
        qs = qs.filter(status=filters.status)
    if filters.dept_id:
        qs = qs.filter(dept_id=filters.dept_id)
    if filters.can_timesheet is not None:
        qs = qs.filter(can_timesheet=filters.can_timesheet)
    return qs


@router.get('/hr/employees', response=List[EmployeeSchemaOut], summary='员工列表')
@paginate(MyPagination)
def list_employees(request, filters: EmployeeFilters = Query(...)):
    qs = Employee.objects.filter(is_deleted=False).select_related('dept', 'post', 'user')
    return _apply_filters(qs, filters)


@router.get('/hr/employees/options', response=List[EmployeeOptionOut], summary='可报工员工选项')
def employee_timesheet_options(request, keyword: Optional[str] = None):
    return list_timesheet_options(keyword=keyword or '')


class EmployeeOaSyncIn(Schema):
    provider: str = 'both'  # wecom | dingtalk | both
    update_existing: bool = True
    dry_run: bool = False


@router.post('/hr/employees/sync-oa', summary='从企微/钉钉已绑账号生成员工档案')
def sync_employees_oa(request, data: EmployeeOaSyncIn):
    from core.hr.employee_oa_service import sync_employees_from_oa

    return sync_employees_from_oa(
        provider=data.provider,
        update_existing=data.update_existing,
        dry_run=data.dry_run,
        operator=request.auth,
    )


@router.get('/hr/employees/{employee_id}', response=EmployeeSchemaOut, summary='员工详情')
def get_employee(request, employee_id: str):
    return get_object_or_404(
        Employee.objects.select_related('dept', 'post', 'user'),
        id=employee_id,
        is_deleted=False,
    )


@router.post('/hr/employees', response=EmployeeSchemaOut, summary='创建员工')
def create_employee(request, data: EmployeeSchemaIn):
    from core.hr.headcount_service import check_headcount_capacity, record_employee_changes, snapshot_employee

    payload = data.dict()
    code = (payload.pop('code', None) or '').strip() or Employee.get_number()
    if Employee.objects.filter(code=code, is_deleted=False).exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'工号已存在: {code}')
    status = payload.get('status') or 'active'
    if status not in dict(Employee.STATUS_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效员工状态')
    warn = check_headcount_capacity(
        dept_id=payload.get('dept_id'),
        post_id=payload.get('post_id'),
        status=status,
    )
    if warn:
        import logging

        logging.getLogger(__name__).warning('headcount: %s', warn)
    emp = Employee(code=code, **payload)
    emp.sys_creator = request.auth
    emp.save()
    record_employee_changes(
        emp,
        before={},
        after=snapshot_employee(emp),
        operator=request.auth,
    )
    return (
        Employee.objects.select_related('dept', 'post', 'user').get(id=emp.id)
    )


@router.put('/hr/employees/{employee_id}', response=EmployeeSchemaOut, summary='更新员工')
def update_employee(request, employee_id: str, data: EmployeeSchemaIn):
    from core.hr.headcount_service import (
        check_headcount_capacity,
        record_employee_changes,
        snapshot_employee,
    )

    emp = get_object_or_404(Employee, id=employee_id, is_deleted=False)
    before = snapshot_employee(emp)
    payload = data.dict()
    code = (payload.pop('code', None) or emp.code).strip()
    if code != emp.code and Employee.objects.filter(code=code, is_deleted=False).exclude(id=emp.id).exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'工号已存在: {code}')
    status = payload.get('status') or emp.status
    if status not in dict(Employee.STATUS_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效员工状态')
    new_dept = payload.get('dept_id', emp.dept_id)
    new_post = payload.get('post_id', emp.post_id)
    warn = check_headcount_capacity(
        dept_id=new_dept,
        post_id=new_post,
        status=status,
        exclude_employee_id=str(emp.id),
    )
    if warn:
        import logging

        logging.getLogger(__name__).warning('headcount: %s', warn)
    emp.code = code
    for k, v in payload.items():
        setattr(emp, k, v)
    emp.sys_modifier = request.auth
    emp.save()
    record_employee_changes(
        emp,
        before=before,
        after=snapshot_employee(emp),
        operator=request.auth,
    )
    return Employee.objects.select_related('dept', 'post', 'user').get(id=emp.id)


@router.delete('/hr/employees/{employee_id}', summary='删除员工（软删）')
def delete_employee(request, employee_id: str):
    emp = get_object_or_404(Employee, id=employee_id, is_deleted=False)
    emp.is_deleted = True
    emp.sys_modifier = request.auth
    emp.save(update_fields=['is_deleted', 'sys_modifier', 'sys_update_datetime'])
    return response_success()
