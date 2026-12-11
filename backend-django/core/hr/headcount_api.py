# -*- coding: utf-8 -*-
from decimal import Decimal
from typing import List, Optional

from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.pagination import paginate

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.dept.dept_model import Dept
from core.hr.headcount_model import EmployeeChangeLog, HeadcountQuota, WageYearCap
from core.hr.headcount_service import (
    headcount_overview,
    headcount_over_mode,
    wage_cap_mode,
    year_posted_payroll_total,
)
from core.post.post_model import Post

router = Router()


class HeadcountIn(Schema):
    dept_id: str
    post_id: Optional[str] = None
    quota: int = 0
    remark: Optional[str] = None


class HeadcountOut(Schema):
    id: str
    dept_id: str
    dept_name: Optional[str] = None
    post_id: Optional[str] = None
    post_name: Optional[str] = None
    quota: int
    occupied: int = 0
    available: int = 0
    over: int = 0
    remark: Optional[str] = None


class WageCapIn(Schema):
    year: int
    amount: Decimal
    remark: Optional[str] = None


class WageCapOut(Schema):
    id: str
    year: int
    amount: Decimal
    posted_total: Decimal = Decimal('0')
    remark: Optional[str] = None


class ChangeLogOut(Schema):
    id: str
    employee_id: str
    field: str
    old_value: str
    new_value: str
    operator_name: str
    sys_create_datetime: Optional[str] = None


class StrategyOut(Schema):
    headcount_over_mode: str
    wage_cap_mode: str


@router.get('/hr/headcount-quotas', response=List[HeadcountOut], summary='编制列表（含占用）')
def list_headcount(request, dept_id: Optional[str] = None):
    return headcount_overview(dept_id=dept_id)


@router.post('/hr/headcount-quotas', response=HeadcountOut, summary='创建/覆盖编制')
def upsert_headcount(request, data: HeadcountIn):
    if not Dept.objects.filter(id=data.dept_id, is_deleted=False).exists():
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '部门不存在')
    if data.post_id and not Post.objects.filter(id=data.post_id, is_deleted=False).exists():
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '岗位不存在')
    if data.quota < 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '编制数不能为负')

    qs = HeadcountQuota.objects.filter(dept_id=data.dept_id, is_deleted=False)
    if data.post_id:
        qs = qs.filter(post_id=data.post_id)
    else:
        qs = qs.filter(post__isnull=True)
    row = qs.first()
    if row:
        row.quota = data.quota
        row.remark = data.remark
        row.sys_modifier = request.auth
        row.save()
    else:
        row = HeadcountQuota(
            dept_id=data.dept_id,
            post_id=data.post_id,
            quota=data.quota,
            remark=data.remark,
        )
        row.sys_creator = request.auth
        row.save()
    overview = headcount_overview(dept_id=data.dept_id)
    for item in overview:
        if item['id'] == str(row.id):
            return item
    return headcount_overview()[0]


@router.delete('/hr/headcount-quotas/{row_id}', summary='删除编制')
def delete_headcount(request, row_id: str):
    row = get_object_or_404(HeadcountQuota, id=row_id, is_deleted=False)
    row.is_deleted = True
    row.sys_modifier = request.auth
    row.save(update_fields=['is_deleted', 'sys_modifier', 'sys_update_datetime'])
    return response_success()


@router.get('/hr/wage-caps', response=List[WageCapOut], summary='工资总额列表')
@paginate(MyPagination)
def list_wage_caps(request):
    rows = []
    for cap in WageYearCap.objects.filter(is_deleted=False):
        rows.append({
            'id': str(cap.id),
            'year': cap.year,
            'amount': cap.amount,
            'posted_total': year_posted_payroll_total(cap.year),
            'remark': cap.remark,
        })
    return rows


@router.post('/hr/wage-caps', response=WageCapOut, summary='创建/覆盖工资总额')
def upsert_wage_cap(request, data: WageCapIn):
    if data.year < 2000 or data.year > 2100:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '年度无效')
    if data.amount < 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '总额不能为负')
    row = WageYearCap.objects.filter(year=data.year, is_deleted=False).first()
    if row:
        row.amount = data.amount
        row.remark = data.remark
        row.sys_modifier = request.auth
        row.save()
    else:
        row = WageYearCap(year=data.year, amount=data.amount, remark=data.remark)
        row.sys_creator = request.auth
        row.save()
    return {
        'id': str(row.id),
        'year': row.year,
        'amount': row.amount,
        'posted_total': year_posted_payroll_total(row.year),
        'remark': row.remark,
    }


@router.delete('/hr/wage-caps/{row_id}', summary='删除工资总额')
def delete_wage_cap(request, row_id: str):
    row = get_object_or_404(WageYearCap, id=row_id, is_deleted=False)
    row.is_deleted = True
    row.sys_modifier = request.auth
    row.save(update_fields=['is_deleted', 'sys_modifier', 'sys_update_datetime'])
    return response_success()


@router.get('/hr/control-strategy', response=StrategyOut, summary='编制/总额策略（只读）')
def get_strategy(request):
    return {
        'headcount_over_mode': headcount_over_mode(),
        'wage_cap_mode': wage_cap_mode(),
    }


@router.get('/hr/employees/{employee_id}/change-logs', response=List[ChangeLogOut], summary='员工变更日志')
@paginate(MyPagination)
def list_change_logs(request, employee_id: str):
    qs = EmployeeChangeLog.objects.filter(employee_id=employee_id, is_deleted=False)
    rows = []
    for x in qs:
        rows.append({
            'id': str(x.id),
            'employee_id': str(x.employee_id),
            'field': x.field,
            'old_value': x.old_value,
            'new_value': x.new_value,
            'operator_name': x.operator_name,
            'sys_create_datetime': x.sys_create_datetime.isoformat() if x.sys_create_datetime else None,
        })
    return rows
