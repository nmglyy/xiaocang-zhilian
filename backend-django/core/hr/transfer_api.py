# -*- coding: utf-8 -*-
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.pagination import paginate

from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.hr.transfer_model import EmployeeTransfer
from core.hr.transfer_service import (
    apply_employee_transfer,
    create_employee_transfer,
    void_employee_transfer,
)

router = Router()


class TransferIn(Schema):
    employee_id: str
    effective_date: date
    dept_to_id: Optional[str] = None
    post_to_id: Optional[str] = None
    hourly_rate_to: Optional[Decimal] = None
    grade_code_to: Optional[str] = None
    grade_name_to: Optional[str] = None
    remark: Optional[str] = None
    number: Optional[str] = None
    apply_now: Optional[bool] = None


class TransferOut(Schema):
    id: str
    number: str
    employee_id: str
    employee_code: Optional[str] = None
    employee_name: Optional[str] = None
    effective_date: date
    dept_from_id: Optional[str] = None
    dept_from_name: Optional[str] = None
    dept_to_id: Optional[str] = None
    dept_to_name: Optional[str] = None
    post_from_id: Optional[str] = None
    post_from_name: Optional[str] = None
    post_to_id: Optional[str] = None
    post_to_name: Optional[str] = None
    hourly_rate_from: Decimal
    hourly_rate_to: Decimal
    grade_code_from: str
    grade_code_to: str
    grade_name_from: str
    grade_name_to: str
    status: str
    applied_at: Optional[datetime] = None
    remark: Optional[str] = None


def _out(row: EmployeeTransfer) -> dict:
    emp = row.employee
    return {
        'id': str(row.id),
        'number': row.number,
        'employee_id': str(row.employee_id),
        'employee_code': getattr(emp, 'code', None),
        'employee_name': getattr(emp, 'name', None),
        'effective_date': row.effective_date,
        'dept_from_id': str(row.dept_from_id) if row.dept_from_id else None,
        'dept_from_name': getattr(row.dept_from, 'name', None) if row.dept_from_id else None,
        'dept_to_id': str(row.dept_to_id) if row.dept_to_id else None,
        'dept_to_name': getattr(row.dept_to, 'name', None) if row.dept_to_id else None,
        'post_from_id': str(row.post_from_id) if row.post_from_id else None,
        'post_from_name': getattr(row.post_from, 'name', None) if row.post_from_id else None,
        'post_to_id': str(row.post_to_id) if row.post_to_id else None,
        'post_to_name': getattr(row.post_to, 'name', None) if row.post_to_id else None,
        'hourly_rate_from': row.hourly_rate_from,
        'hourly_rate_to': row.hourly_rate_to,
        'grade_code_from': row.grade_code_from,
        'grade_code_to': row.grade_code_to,
        'grade_name_from': row.grade_name_from,
        'grade_name_to': row.grade_name_to,
        'status': row.status,
        'applied_at': row.applied_at,
        'remark': row.remark,
    }


def _qs():
    return EmployeeTransfer.objects.filter(is_deleted=False).select_related(
        'employee', 'dept_from', 'dept_to', 'post_from', 'post_to'
    )


@router.get('/hr/transfers', response=List[TransferOut], summary='调岗单列表')
@paginate(MyPagination)
def list_transfers(
    request,
    employee_id: Optional[str] = None,
    status: Optional[str] = None,
):
    qs = _qs()
    if employee_id:
        qs = qs.filter(employee_id=employee_id)
    if status:
        qs = qs.filter(status=status)
    return [_out(x) for x in qs]


@router.get('/hr/employees/{employee_id}/transfers', response=List[TransferOut], summary='员工调岗联查')
def list_employee_transfers(request, employee_id: str):
    qs = _qs().filter(employee_id=employee_id).order_by('-effective_date', '-sys_create_datetime')
    return [_out(x) for x in qs]


@router.post('/hr/transfers', response=TransferOut, summary='办理调岗')
def create_transfer(request, data: TransferIn):
    raw = data.dict(exclude_unset=True)
    kwargs = {}
    for key in (
        'dept_to_id',
        'post_to_id',
        'hourly_rate_to',
        'grade_code_to',
        'grade_name_to',
        'apply_now',
    ):
        if key in raw:
            kwargs[key] = raw[key]
    row = create_employee_transfer(
        employee_id=data.employee_id,
        effective_date=data.effective_date,
        remark=data.remark,
        number=data.number,
        creator=request.auth,
        **kwargs,
    )
    return _out(_qs().get(id=row.id))


@router.post('/hr/transfers/{row_id}/apply', response=TransferOut, summary='调岗生效')
def apply_transfer(request, row_id: str):
    row = get_object_or_404(EmployeeTransfer, id=row_id, is_deleted=False)
    apply_employee_transfer(row, operator=request.auth)
    return _out(_qs().get(id=row_id))


@router.post('/hr/transfers/{row_id}/void', summary='作废调岗')
def void_transfer(request, row_id: str):
    row = get_object_or_404(EmployeeTransfer, id=row_id, is_deleted=False)
    void_employee_transfer(row, operator=request.auth)
    return response_success('已作废')
