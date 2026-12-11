# -*- coding: utf-8 -*-
"""招聘薄做：需求/候选人/入职转员工。"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from django.db import transaction
from django.db.models import Count

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.hr.employee_model import Employee
from core.hr.headcount_service import check_headcount_capacity, record_employee_changes, snapshot_employee
from core.hr.recruit_model import Candidate, JobRequisition

HIRED_STATUSES = ('hired',)
ACTIVE_CANDIDATE = ('applied', 'interview', 'offer')


def hired_count(requisition_id: str) -> int:
    return Candidate.objects.filter(
        requisition_id=str(requisition_id),
        status='hired',
        is_deleted=False,
    ).count()


def maybe_auto_close_requisition(req: JobRequisition):
    if req.status != 'open':
        return
    if hired_count(str(req.id)) >= int(req.headcount or 0):
        req.status = 'closed'
        req.save(update_fields=['status', 'sys_update_datetime'])


@transaction.atomic
def create_job_requisition(
    *,
    title: str,
    headcount: int = 1,
    dept_id: Optional[str] = None,
    post_id: Optional[str] = None,
    number: Optional[str] = None,
    remark: Optional[str] = None,
    creator=None,
) -> JobRequisition:
    title = (title or '').strip()
    if not title:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '职位名称不能为空')
    hc = int(headcount or 0)
    if hc < 1:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '计划人数至少为 1')
    req = JobRequisition(
        number=(number or '').strip() or JobRequisition.get_number(),
        title=title,
        dept_id=dept_id or None,
        post_id=post_id or None,
        headcount=hc,
        status='open',
        remark=remark,
    )
    if creator is not None:
        req.sys_creator = creator
    req.save()
    return req


@transaction.atomic
def close_job_requisition(req: JobRequisition, *, operator=None) -> JobRequisition:
    req = JobRequisition.objects.select_for_update().get(id=req.id)
    if req.status == 'void':
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, '已作废需求不可关闭')
    req.status = 'closed'
    if operator is not None:
        req.sys_modifier = operator
    req.save(update_fields=['status', 'sys_modifier', 'sys_update_datetime'])
    return req


@transaction.atomic
def void_job_requisition(req: JobRequisition, *, operator=None) -> JobRequisition:
    req = JobRequisition.objects.select_for_update().get(id=req.id)
    if req.status == 'void':
        return req
    if hired_count(str(req.id)) > 0:
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, '已有入职候选人，不可作废需求')
    req.status = 'void'
    if operator is not None:
        req.sys_modifier = operator
    req.save(update_fields=['status', 'sys_modifier', 'sys_update_datetime'])
    return req


@transaction.atomic
def create_candidate(
    *,
    name: str,
    mobile: str = '',
    requisition_id: Optional[str] = None,
    status: str = 'applied',
    number: Optional[str] = None,
    remark: Optional[str] = None,
    creator=None,
) -> Candidate:
    name = (name or '').strip()
    if not name:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '候选人姓名不能为空')
    st = (status or 'applied').strip()
    if st not in dict(Candidate.STATUS_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效候选人状态')
    if st == 'hired':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请通过入职接口办理入职')
    req = None
    if requisition_id:
        req = JobRequisition.objects.filter(id=requisition_id, is_deleted=False).first()
        if not req:
            raise_business_error(ErrorCode.COMMON_NOT_FOUND, '招聘需求不存在')
        if req.status != 'open':
            raise_business_error(ErrorCode.ERP_INVALID_STATUS, '仅招聘中的需求可登记候选人')
    cand = Candidate(
        number=(number or '').strip() or Candidate.get_number(),
        name=name,
        mobile=(mobile or '').strip(),
        requisition=req,
        status=st,
        remark=remark,
    )
    if creator is not None:
        cand.sys_creator = creator
    cand.save()
    return cand


@transaction.atomic
def update_candidate_status(
    cand: Candidate,
    *,
    status: str,
    operator=None,
) -> Candidate:
    cand = Candidate.objects.select_for_update().get(id=cand.id)
    if cand.status == 'hired':
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, '已入职候选人不可改状态')
    st = (status or '').strip()
    if st not in dict(Candidate.STATUS_CHOICES) or st == 'hired':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效状态（入职请用入职接口）')
    cand.status = st
    if operator is not None:
        cand.sys_modifier = operator
    cand.save(update_fields=['status', 'sys_modifier', 'sys_update_datetime'])
    return cand


@transaction.atomic
def hire_candidate(
    cand: Candidate,
    *,
    code: Optional[str] = None,
    dept_id: Optional[str] = None,
    post_id: Optional[str] = None,
    hire_date: Optional[date] = None,
    hourly_rate=None,
    status: str = 'probation',
    operator=None,
) -> Candidate:
    """候选人入职 → 创建员工档案并回写。"""
    cand = Candidate.objects.select_for_update().get(id=cand.id)
    if cand.status == 'hired' and cand.employee_id:
        return cand
    if cand.status in ('rejected', 'withdrawn'):
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, '已淘汰/放弃的候选人不可入职')

    req = None
    if cand.requisition_id:
        req = JobRequisition.objects.select_for_update().filter(id=cand.requisition_id).first()
    if req is not None:
        if req.status == 'void':
            raise_business_error(ErrorCode.ERP_INVALID_STATUS, '需求已作废')
        if req.status == 'closed' and hired_count(str(req.id)) >= int(req.headcount or 0):
            raise_business_error(ErrorCode.ERP_INVALID_STATUS, '需求已招满并关闭')

    use_dept = dept_id or (str(req.dept_id) if req and req.dept_id else None)
    use_post = post_id or (str(req.post_id) if req and req.post_id else None)
    emp_status = status if status in dict(Employee.STATUS_CHOICES) else 'probation'
    if emp_status == 'left':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '入职状态不可为离职')

    warn = check_headcount_capacity(
        dept_id=use_dept,
        post_id=use_post,
        status=emp_status,
    )
    if warn:
        import logging

        logging.getLogger(__name__).warning('headcount on hire: %s', warn)

    emp_code = (code or '').strip() or Employee.get_number()
    if Employee.objects.filter(code=emp_code, is_deleted=False).exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'工号已存在: {emp_code}')

    rate = Decimal(str(hourly_rate or 0))
    emp = Employee(
        code=emp_code,
        name=cand.name,
        mobile=cand.mobile or '',
        dept_id=use_dept,
        post_id=use_post,
        status=emp_status,
        hire_date=hire_date or date.today(),
        hourly_rate=rate,
        can_timesheet=True,
    )
    if operator is not None:
        emp.sys_creator = operator
    emp.save()
    record_employee_changes(
        emp,
        before={},
        after=snapshot_employee(emp),
        operator=operator,
    )

    cand.status = 'hired'
    cand.employee = emp
    cand.hire_date = emp.hire_date
    if operator is not None:
        cand.sys_modifier = operator
    cand.save(
        update_fields=[
            'status',
            'employee',
            'hire_date',
            'sys_modifier',
            'sys_update_datetime',
        ]
    )
    if req is not None:
        maybe_auto_close_requisition(req)
    return cand


def requisition_summary(req: JobRequisition) -> dict:
    stats = (
        Candidate.objects.filter(requisition_id=req.id, is_deleted=False)
        .values('status')
        .annotate(c=Count('id'))
    )
    by_status = {x['status']: x['c'] for x in stats}
    return {
        'hired_count': by_status.get('hired', 0),
        'active_count': sum(by_status.get(s, 0) for s in ACTIVE_CANDIDATE),
        'by_status': by_status,
    }
