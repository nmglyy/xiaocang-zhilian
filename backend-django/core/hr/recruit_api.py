# -*- coding: utf-8 -*-
from datetime import date
from decimal import Decimal
from typing import List, Optional

from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.pagination import paginate

from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.hr.recruit_model import Candidate, JobRequisition
from core.hr.recruit_service import (
    close_job_requisition,
    create_candidate,
    create_job_requisition,
    hire_candidate,
    requisition_summary,
    update_candidate_status,
    void_job_requisition,
)

router = Router()


class JobRequisitionIn(Schema):
    title: str
    headcount: int = 1
    dept_id: Optional[str] = None
    post_id: Optional[str] = None
    number: Optional[str] = None
    remark: Optional[str] = None


class JobRequisitionOut(Schema):
    id: str
    number: str
    title: str
    headcount: int
    dept_id: Optional[str] = None
    dept_name: Optional[str] = None
    post_id: Optional[str] = None
    post_name: Optional[str] = None
    status: str
    hired_count: int = 0
    active_count: int = 0
    remark: Optional[str] = None


class CandidateIn(Schema):
    name: str
    mobile: Optional[str] = ''
    requisition_id: Optional[str] = None
    status: str = 'applied'
    number: Optional[str] = None
    remark: Optional[str] = None


class CandidateStatusIn(Schema):
    status: str


class HireIn(Schema):
    code: Optional[str] = None
    dept_id: Optional[str] = None
    post_id: Optional[str] = None
    hire_date: Optional[date] = None
    hourly_rate: Decimal = Decimal('0')
    status: str = 'probation'


class CandidateOut(Schema):
    id: str
    number: str
    name: str
    mobile: str
    requisition_id: Optional[str] = None
    requisition_title: Optional[str] = None
    status: str
    employee_id: Optional[str] = None
    employee_code: Optional[str] = None
    hire_date: Optional[date] = None
    remark: Optional[str] = None


def _req_out(row: JobRequisition) -> dict:
    summary = requisition_summary(row)
    return {
        'id': str(row.id),
        'number': row.number,
        'title': row.title,
        'headcount': row.headcount,
        'dept_id': str(row.dept_id) if row.dept_id else None,
        'dept_name': getattr(row.dept, 'name', None) if row.dept_id else None,
        'post_id': str(row.post_id) if row.post_id else None,
        'post_name': getattr(row.post, 'name', None) if row.post_id else None,
        'status': row.status,
        'hired_count': summary['hired_count'],
        'active_count': summary['active_count'],
        'remark': row.remark,
    }


def _cand_out(row: Candidate) -> dict:
    return {
        'id': str(row.id),
        'number': row.number,
        'name': row.name,
        'mobile': row.mobile or '',
        'requisition_id': str(row.requisition_id) if row.requisition_id else None,
        'requisition_title': getattr(row.requisition, 'title', None) if row.requisition_id else None,
        'status': row.status,
        'employee_id': str(row.employee_id) if row.employee_id else None,
        'employee_code': getattr(row.employee, 'code', None) if row.employee_id else None,
        'hire_date': row.hire_date,
        'remark': row.remark,
    }


@router.get('/hr/job-requisitions', response=List[JobRequisitionOut], summary='招聘需求列表')
@paginate(MyPagination)
def list_requisitions(request, status: Optional[str] = None):
    qs = JobRequisition.objects.filter(is_deleted=False).select_related('dept', 'post')
    if status:
        qs = qs.filter(status=status)
    return [_req_out(x) for x in qs]


@router.post('/hr/job-requisitions', response=JobRequisitionOut, summary='创建招聘需求')
def api_create_requisition(request, data: JobRequisitionIn):
    obj = create_job_requisition(
        title=data.title,
        headcount=data.headcount,
        dept_id=data.dept_id,
        post_id=data.post_id,
        number=data.number,
        remark=data.remark,
        creator=request.auth,
    )
    obj = JobRequisition.objects.select_related('dept', 'post').get(id=obj.id)
    return _req_out(obj)


@router.post('/hr/job-requisitions/{req_id}/close', response=JobRequisitionOut, summary='关闭招聘需求')
def api_close_requisition(request, req_id: str):
    obj = get_object_or_404(JobRequisition, id=req_id, is_deleted=False)
    obj = close_job_requisition(obj, operator=request.auth)
    obj = JobRequisition.objects.select_related('dept', 'post').get(id=obj.id)
    return _req_out(obj)


@router.post('/hr/job-requisitions/{req_id}/void', summary='作废招聘需求')
def api_void_requisition(request, req_id: str):
    obj = get_object_or_404(JobRequisition, id=req_id, is_deleted=False)
    void_job_requisition(obj, operator=request.auth)
    return response_success('已作废')


@router.get('/hr/candidates', response=List[CandidateOut], summary='候选人列表')
@paginate(MyPagination)
def list_candidates(
    request,
    requisition_id: Optional[str] = None,
    status: Optional[str] = None,
):
    qs = Candidate.objects.filter(is_deleted=False).select_related('requisition', 'employee')
    if requisition_id:
        qs = qs.filter(requisition_id=requisition_id)
    if status:
        qs = qs.filter(status=status)
    return [_cand_out(x) for x in qs]


@router.post('/hr/candidates', response=CandidateOut, summary='登记候选人')
def api_create_candidate(request, data: CandidateIn):
    obj = create_candidate(
        name=data.name,
        mobile=data.mobile or '',
        requisition_id=data.requisition_id,
        status=data.status,
        number=data.number,
        remark=data.remark,
        creator=request.auth,
    )
    obj = Candidate.objects.select_related('requisition', 'employee').get(id=obj.id)
    return _cand_out(obj)


@router.post('/hr/candidates/{cand_id}/status', response=CandidateOut, summary='更新候选人状态')
def api_update_candidate_status(request, cand_id: str, data: CandidateStatusIn):
    obj = get_object_or_404(Candidate, id=cand_id, is_deleted=False)
    obj = update_candidate_status(obj, status=data.status, operator=request.auth)
    obj = Candidate.objects.select_related('requisition', 'employee').get(id=obj.id)
    return _cand_out(obj)


@router.post('/hr/candidates/{cand_id}/hire', response=CandidateOut, summary='候选人入职')
def api_hire_candidate(request, cand_id: str, data: HireIn):
    obj = get_object_or_404(Candidate, id=cand_id, is_deleted=False)
    obj = hire_candidate(
        obj,
        code=data.code,
        dept_id=data.dept_id,
        post_id=data.post_id,
        hire_date=data.hire_date,
        hourly_rate=data.hourly_rate,
        status=data.status,
        operator=request.auth,
    )
    obj = Candidate.objects.select_related('requisition', 'employee').get(id=obj.id)
    return _cand_out(obj)
