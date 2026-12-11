# -*- coding: utf-8 -*-
"""请假 API。"""
from datetime import date
from decimal import Decimal
from typing import List, Optional

from django.db.models import Q
from ninja import Query, Router, Schema
from ninja.pagination import paginate

from common.fu_pagination import MyPagination
from core.hr.leave_model import LeaveRecord
from core.hr.leave_service import create_leave_record, sync_leave_from_oa, void_leave_record

router = Router()


class LeaveIn(Schema):
    employee_id: str
    leave_date: date
    hours: Decimal = Decimal('8')
    leave_type: str = 'personal'
    remark: Optional[str] = None


class LeaveOut(Schema):
    id: str
    employee_id: str
    employee_code: Optional[str] = None
    employee_name: Optional[str] = None
    leave_date: date
    hours: Decimal
    leave_type: str
    source: str
    external_id: str
    status: str
    remark: Optional[str] = None


class LeaveFilters(Schema):
    employee_id: Optional[str] = None
    status: Optional[str] = None
    source: Optional[str] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    keyword: Optional[str] = None


class LeaveOaSyncIn(Schema):
    provider: str  # wecom | dingtalk
    date_from: date
    date_to: date


def _out(row: LeaveRecord) -> dict:
    emp = row.employee
    return {
        'id': str(row.id),
        'employee_id': str(row.employee_id),
        'employee_code': getattr(emp, 'code', None),
        'employee_name': getattr(emp, 'name', None),
        'leave_date': row.leave_date,
        'hours': row.hours,
        'leave_type': row.leave_type,
        'source': row.source,
        'external_id': row.external_id or '',
        'status': row.status,
        'remark': row.remark,
    }


@router.get('/hr/leave-records', response=List[LeaveOut], summary='请假列表')
@paginate(MyPagination)
def list_leaves(request, filters: LeaveFilters = Query(...)):
    qs = LeaveRecord.objects.filter(is_deleted=False).select_related('employee')
    if filters.employee_id:
        qs = qs.filter(employee_id=filters.employee_id)
    if filters.status:
        qs = qs.filter(status=filters.status)
    if filters.source:
        qs = qs.filter(source=filters.source)
    if filters.date_from:
        qs = qs.filter(leave_date__gte=filters.date_from)
    if filters.date_to:
        qs = qs.filter(leave_date__lte=filters.date_to)
    if filters.keyword:
        kw = filters.keyword.strip()
        qs = qs.filter(
            Q(employee__code__icontains=kw)
            | Q(employee__name__icontains=kw)
            | Q(external_id__icontains=kw)
        )
    return [_out(r) for r in qs]


@router.post('/hr/leave-records', response=LeaveOut, summary='登记请假（扣减可报工时）')
def create_leave(request, data: LeaveIn):
    row = create_leave_record(
        employee_id=data.employee_id,
        leave_date=data.leave_date,
        hours=data.hours,
        leave_type=data.leave_type or 'personal',
        source='manual',
        remark=data.remark,
        operator=request.auth,
    )
    return _out(LeaveRecord.objects.select_related('employee').get(id=row.id))


@router.post('/hr/leave-records/{leave_id}/void', response=LeaveOut, summary='作废请假（回补可报工时）')
def void_leave(request, leave_id: str):
    row = void_leave_record(leave_id=leave_id, operator=request.auth)
    return _out(LeaveRecord.objects.select_related('employee').get(id=row.id))


@router.post('/hr/leave-records/sync-oa', summary='从企微/钉钉同步请假并回写可报工时')
def sync_leave_oa(request, data: LeaveOaSyncIn):
    return sync_leave_from_oa(
        provider=data.provider,
        date_from=data.date_from,
        date_to=data.date_to,
        operator=request.auth,
    )
