# -*- coding: utf-8 -*-
from datetime import date
from typing import List, Optional

from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.pagination import paginate

from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.hr.cadre_model import CadreAppointment
from core.hr.cadre_service import create_cadre_appointment, void_cadre_appointment

router = Router()


class CadreIn(Schema):
    employee_id: str
    action: str = 'appoint'
    effective_date: date
    title_from: Optional[str] = ''
    title_to: Optional[str] = ''
    dept_from_name: Optional[str] = ''
    dept_to_name: Optional[str] = ''
    decision_org: Optional[str] = ''
    doc_ref: Optional[str] = ''
    remark: Optional[str] = None
    number: Optional[str] = None
    sync_employee_title: bool = False


class CadreOut(Schema):
    id: str
    number: str
    employee_id: str
    employee_code: Optional[str] = None
    employee_name: Optional[str] = None
    action: str
    title_from: str
    title_to: str
    dept_from_name: str
    dept_to_name: str
    effective_date: date
    decision_org: str
    doc_ref: str
    status: str
    remark: Optional[str] = None


def _out(row: CadreAppointment) -> dict:
    emp = row.employee
    return {
        'id': str(row.id),
        'number': row.number,
        'employee_id': str(row.employee_id),
        'employee_code': getattr(emp, 'code', None),
        'employee_name': getattr(emp, 'name', None),
        'action': row.action,
        'title_from': row.title_from,
        'title_to': row.title_to,
        'dept_from_name': row.dept_from_name,
        'dept_to_name': row.dept_to_name,
        'effective_date': row.effective_date,
        'decision_org': row.decision_org,
        'doc_ref': row.doc_ref,
        'status': row.status,
        'remark': row.remark,
    }


@router.get('/hr/cadre-appointments', response=List[CadreOut], summary='干部任免列表')
@paginate(MyPagination)
def list_cadre(request, employee_id: Optional[str] = None, action: Optional[str] = None):
    qs = CadreAppointment.objects.filter(is_deleted=False).select_related('employee')
    if employee_id:
        qs = qs.filter(employee_id=employee_id)
    if action:
        qs = qs.filter(action=action)
    return [_out(x) for x in qs]


@router.get('/hr/employees/{employee_id}/cadre-appointments', response=List[CadreOut], summary='员工任免联查')
def list_employee_cadre(request, employee_id: str):
    qs = (
        CadreAppointment.objects.filter(employee_id=employee_id, is_deleted=False)
        .select_related('employee')
        .order_by('-effective_date', '-sys_create_datetime')
    )
    return [_out(x) for x in qs]


@router.post('/hr/cadre-appointments', response=CadreOut, summary='登记任免')
def create_cadre(request, data: CadreIn):
    row = create_cadre_appointment(
        employee_id=data.employee_id,
        action=data.action,
        effective_date=data.effective_date,
        title_from=data.title_from or '',
        title_to=data.title_to or '',
        dept_from_name=data.dept_from_name or '',
        dept_to_name=data.dept_to_name or '',
        decision_org=data.decision_org or '',
        doc_ref=data.doc_ref or '',
        remark=data.remark,
        number=data.number,
        sync_employee_title=data.sync_employee_title,
        creator=request.auth,
    )
    row = CadreAppointment.objects.select_related('employee').get(id=row.id)
    return _out(row)


@router.post('/hr/cadre-appointments/{row_id}/void', summary='作废任免')
def void_cadre(request, row_id: str):
    row = get_object_or_404(CadreAppointment, id=row_id, is_deleted=False)
    void_cadre_appointment(row, operator=request.auth)
    return response_success('已作废')
