# -*- coding: utf-8 -*-
from decimal import Decimal
from typing import List, Optional

from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.pagination import paginate

from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.hr.performance_model import PerformanceResult
from core.hr.performance_service import (
    create_performance_result,
    list_employee_performance,
    void_performance_result,
)

router = Router()


class PerformanceIn(Schema):
    employee_id: str
    period_year: int
    period_type: str = 'year'
    period_index: int = 0
    grade: str
    score: Optional[Decimal] = None
    remark: Optional[str] = None
    number: Optional[str] = None


class PerformanceOut(Schema):
    id: str
    number: str
    employee_id: str
    employee_code: Optional[str] = None
    employee_name: Optional[str] = None
    period_year: int
    period_type: str
    period_index: int
    grade: str
    score: Optional[Decimal] = None
    status: str
    remark: Optional[str] = None


def _out(row: PerformanceResult) -> dict:
    emp = row.employee
    return {
        'id': str(row.id),
        'number': row.number,
        'employee_id': str(row.employee_id),
        'employee_code': getattr(emp, 'code', None),
        'employee_name': getattr(emp, 'name', None),
        'period_year': row.period_year,
        'period_type': row.period_type,
        'period_index': row.period_index,
        'grade': row.grade,
        'score': row.score,
        'status': row.status,
        'remark': row.remark,
    }


@router.get('/hr/performance-results', response=List[PerformanceOut], summary='绩效结果列表')
@paginate(MyPagination)
def list_performance(
    request,
    employee_id: Optional[str] = None,
    period_year: Optional[int] = None,
    period_type: Optional[str] = None,
):
    qs = PerformanceResult.objects.filter(is_deleted=False).select_related('employee')
    if employee_id:
        qs = qs.filter(employee_id=employee_id)
    if period_year:
        qs = qs.filter(period_year=period_year)
    if period_type:
        qs = qs.filter(period_type=period_type)
    return [_out(x) for x in qs]


@router.get(
    '/hr/employees/{employee_id}/performance-results',
    response=List[PerformanceOut],
    summary='员工绩效联查',
)
def list_employee_perf(request, employee_id: str, period_year: Optional[int] = None):
    rows = list_employee_performance(employee_id, year=period_year)
    return [_out(x) for x in rows]


@router.post('/hr/performance-results', response=PerformanceOut, summary='登记绩效结果')
def create_performance(request, data: PerformanceIn):
    row = create_performance_result(
        employee_id=data.employee_id,
        period_year=data.period_year,
        period_type=data.period_type,
        period_index=data.period_index,
        grade=data.grade,
        score=data.score,
        remark=data.remark,
        number=data.number,
        creator=request.auth,
    )
    row = PerformanceResult.objects.select_related('employee').get(id=row.id)
    return _out(row)


@router.post('/hr/performance-results/{row_id}/void', summary='作废绩效结果')
def void_performance(request, row_id: str):
    row = get_object_or_404(PerformanceResult, id=row_id, is_deleted=False)
    void_performance_result(row, operator=request.auth)
    return response_success('已作废')
