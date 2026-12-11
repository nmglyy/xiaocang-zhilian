# -*- coding: utf-8 -*-
"""试用期转正 API。"""
from datetime import date
from decimal import Decimal
from typing import List, Optional

from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.pagination import paginate

from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.hr.probation_model import ProbationConfirm
from core.hr.probation_service import create_probation_confirm, void_probation_confirm

router = Router()


class ProbationIn(Schema):
    employee_id: str
    effective_date: date
    result: str = 'pass'
    grade_code_to: Optional[str] = ''
    grade_name_to: Optional[str] = ''
    hourly_rate_to: Optional[Decimal] = None
    extend_months: int = 0
    remark: Optional[str] = None
    number: Optional[str] = None


class ProbationOut(Schema):
    id: str
    number: str
    employee_id: str
    employee_code: Optional[str] = None
    employee_name: Optional[str] = None
    effective_date: date
    result: str
    status_from: str
    status_to: str
    grade_code_to: str
    grade_name_to: str
    hourly_rate_to: Optional[Decimal] = None
    extend_months: int
    status: str
    remark: Optional[str] = None


def _out(row: ProbationConfirm) -> dict:
    emp = row.employee
    return {
        'id': str(row.id),
        'number': row.number,
        'employee_id': str(row.employee_id),
        'employee_code': getattr(emp, 'code', None),
        'employee_name': getattr(emp, 'name', None),
        'effective_date': row.effective_date,
        'result': row.result,
        'status_from': row.status_from or '',
        'status_to': row.status_to or '',
        'grade_code_to': row.grade_code_to or '',
        'grade_name_to': row.grade_name_to or '',
        'hourly_rate_to': row.hourly_rate_to,
        'extend_months': row.extend_months or 0,
        'status': row.status,
        'remark': row.remark,
    }


def _qs():
    return ProbationConfirm.objects.filter(is_deleted=False).select_related('employee')


@router.get('/hr/probation-confirms', response=List[ProbationOut], summary='试用期转正列表')
@paginate(MyPagination)
def list_probation(
    request,
    employee_id: Optional[str] = None,
    result: Optional[str] = None,
    status: Optional[str] = None,
):
    qs = _qs()
    if employee_id:
        qs = qs.filter(employee_id=employee_id)
    if result:
        qs = qs.filter(result=result)
    if status:
        qs = qs.filter(status=status)
    return [_out(x) for x in qs]


@router.get(
    '/hr/employees/{employee_id}/probation-confirms',
    response=List[ProbationOut],
    summary='员工转正联查',
)
def list_employee_probation(request, employee_id: str):
    qs = _qs().filter(employee_id=employee_id).order_by('-effective_date', '-sys_create_datetime')
    return [_out(x) for x in qs]


@router.post('/hr/probation-confirms', response=ProbationOut, summary='办理试用期转正')
def create_probation(request, data: ProbationIn):
    row = create_probation_confirm(
        employee_id=data.employee_id,
        effective_date=data.effective_date,
        result=data.result or 'pass',
        grade_code_to=data.grade_code_to or '',
        grade_name_to=data.grade_name_to or '',
        hourly_rate_to=data.hourly_rate_to,
        extend_months=data.extend_months or 0,
        remark=data.remark,
        number=data.number,
        creator=request.auth,
    )
    return _out(_qs().get(id=row.id))


@router.post('/hr/probation-confirms/{confirm_id}/void', summary='作废转正单')
def void_probation(request, confirm_id: str):
    get_object_or_404(ProbationConfirm, id=confirm_id, is_deleted=False)
    void_probation_confirm(confirm_id=confirm_id, operator=request.auth)
    return response_success('已作废')
