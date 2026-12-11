# -*- coding: utf-8 -*-
"""绩效结果登记与作废。"""
from __future__ import annotations

from decimal import Decimal
from typing import Optional

from django.db import transaction

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.money_utils import to_money
from core.hr.employee_model import Employee
from core.hr.performance_model import PerformanceResult

PERIOD_INDEX_MAX = {
    'year': 0,
    'half': 2,
    'quarter': 4,
    'month': 12,
}


def _validate_period(period_type: str, period_index: int):
    if period_type not in dict(PerformanceResult.PERIOD_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'无效周期类型: {period_type}')
    mx = PERIOD_INDEX_MAX[period_type]
    idx = int(period_index or 0)
    if period_type == 'year':
        if idx != 0:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '年度周期序号须为 0')
    elif idx < 1 or idx > mx:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'{period_type} 周期序号须在 1–{mx}',
        )
    return idx


@transaction.atomic
def create_performance_result(
    *,
    employee_id: str,
    period_year: int,
    grade: str,
    period_type: str = 'year',
    period_index: int = 0,
    score=None,
    remark: Optional[str] = None,
    number: Optional[str] = None,
    creator=None,
) -> PerformanceResult:
    emp = Employee.objects.filter(id=employee_id, is_deleted=False).first()
    if not emp:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '员工不存在')
    year = int(period_year or 0)
    if year < 2000 or year > 2100:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '年度无效')
    idx = _validate_period(period_type, period_index)
    g = (grade or '').strip()
    if not g:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '等级不能为空')

    exists = PerformanceResult.objects.filter(
        employee_id=emp.id,
        period_year=year,
        period_type=period_type,
        period_index=idx,
        is_deleted=False,
    ).exclude(status='void').exists()
    if exists:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '该员工该周期已有生效绩效结果')

    score_val = None
    if score is not None and str(score) != '':
        score_val = to_money(score)
        if score_val < 0:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '分数不能为负')

    row = PerformanceResult(
        number=(number or '').strip() or PerformanceResult.get_number(),
        employee=emp,
        period_year=year,
        period_type=period_type,
        period_index=idx,
        grade=g[:32],
        score=score_val,
        status='effective',
        remark=remark,
    )
    if creator is not None:
        row.sys_creator = creator
    row.save()
    return row


@transaction.atomic
def void_performance_result(row: PerformanceResult, *, operator=None) -> PerformanceResult:
    row = PerformanceResult.objects.select_for_update().get(id=row.id)
    if row.status == 'void':
        return row
    row.status = 'void'
    if operator is not None:
        row.sys_modifier = operator
    row.save(update_fields=['status', 'sys_modifier', 'sys_update_datetime'])
    return row


def list_employee_performance(employee_id: str, *, year: Optional[int] = None) -> list[PerformanceResult]:
    qs = PerformanceResult.objects.filter(
        employee_id=str(employee_id),
        is_deleted=False,
        status='effective',
    ).select_related('employee')
    if year:
        qs = qs.filter(period_year=year)
    return list(qs)
