# -*- coding: utf-8 -*-
"""项目管理 ↔ 工作流：预算调整 / 结项申请状态回写。"""
from __future__ import annotations

from typing import Optional

from django.db import transaction

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.budget_adjustment_service import (
    approve_adjustment,
    reject_adjustment,
    submit_adjustment,
)
from core.erp.project_model import BusinessProject, ProjectBudgetAdjustment, ProjectCloseRequest
from core.erp.project_service import evaluate_close


def sync_budget_adjustment_from_workflow(
    business_id: str, status: str, *, operator=None
) -> Optional[ProjectBudgetAdjustment]:
    """工单状态 → 预算调整单。pending=待审，approved=落行升版，draft=驳回。"""
    row = (
        ProjectBudgetAdjustment.objects.select_related('project')
        .filter(id=business_id, is_deleted=False)
        .first()
    )
    if not row:
        return None
    if status == 'pending':
        if row.status in {'draft', 'rejected'}:
            return submit_adjustment(row, operator=operator)
        return row
    if status == 'approved':
        if row.status == 'approved':
            return row
        if row.status in {'draft', 'rejected'}:
            submit_adjustment(row, operator=operator)
            row.refresh_from_db()
        if row.status == 'submitted':
            return approve_adjustment(row, operator=operator)
        return row
    if status == 'draft':
        # 工作流拒绝统一回写为 draft
        if row.status == 'submitted':
            return reject_adjustment(row, reason='审批驳回', operator=operator)
        if row.status == 'approved':
            # 已生效不可被工单回退为草稿
            return row
        row.status = 'draft'
        row.save(update_fields=['status', 'sys_update_datetime'])
        return row
    return row


@transaction.atomic
def apply_project_close(
    proj: BusinessProject, *, force_close: bool = False, operator=None
) -> BusinessProject:
    """将项目置为关闭（复用结项校验）。"""
    if proj.status == 'closed':
        return proj
    from core.erp.project_service import assert_status_transition

    assert_status_transition(proj.status, 'closed')
    check = evaluate_close(proj)
    if check['blockers'] and not force_close:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '结项校验未通过：' + '；'.join(check['blockers']),
            data=check,
        )
    proj.status = 'closed'
    if operator is not None:
        proj.sys_modifier = operator
    proj.save(update_fields=['status', 'sys_update_datetime'])
    return proj


def sync_close_request_from_workflow(
    business_id: str, status: str, *, operator=None
) -> Optional[ProjectCloseRequest]:
    """工单状态 → 结项申请；通过后关闭项目。"""
    row = (
        ProjectCloseRequest.objects.select_related('project')
        .filter(id=business_id, is_deleted=False)
        .first()
    )
    if not row:
        return None
    if status == 'pending':
        if row.status in {'draft', 'rejected'}:
            row.status = 'pending'
            if operator is not None:
                row.sys_modifier = operator
            row.save()
        return row
    if status == 'approved':
        if row.status == 'approved':
            return row
        apply_project_close(
            row.project, force_close=bool(row.force_close), operator=operator
        )
        row.status = 'approved'
        if operator is not None:
            name = getattr(operator, 'name', None) or getattr(operator, 'username', None)
            row.approver_name = str(name or '')[:64] or None
            row.sys_modifier = operator
        from django.utils import timezone

        row.approved_at = timezone.now()
        row.save()
        return row
    if status == 'draft':
        if row.status == 'approved':
            return row
        row.status = 'rejected'
        if operator is not None:
            row.sys_modifier = operator
        row.save(update_fields=['status', 'sys_update_datetime'])
        return row
    return row


def create_close_request(
    proj: BusinessProject,
    *,
    reason: Optional[str] = None,
    force_close: bool = False,
    remark: Optional[str] = None,
    operator=None,
) -> ProjectCloseRequest:
    if proj.status == 'closed':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '项目已关闭')
    if ProjectCloseRequest.objects.filter(
        project=proj, status='pending', is_deleted=False
    ).exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已有待审结项申请')
    row = ProjectCloseRequest(
        project=proj,
        reason=reason,
        force_close=force_close,
        remark=remark,
        status='draft',
    )
    if operator is not None:
        row.sys_creator = operator
    row.save()
    return row


def approve_close_request(
    row: ProjectCloseRequest, *, operator=None
) -> ProjectCloseRequest:
    if row.status == 'approved':
        return row
    if row.status not in {'pending', 'draft'}:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '仅待审/草稿结项申请可通过')
    return sync_close_request_from_workflow(
        str(row.id), 'approved', operator=operator
    ) or row


def reject_close_request(
    row: ProjectCloseRequest, *, reason: Optional[str] = None, operator=None
) -> ProjectCloseRequest:
    if row.status == 'approved':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已通过的结项申请不可驳回')
    if row.status not in {'pending', 'draft'}:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '仅待审/草稿结项申请可驳回')
    if reason:
        note = (row.remark or '').strip()
        tip = f'驳回：{reason}'[:256]
        row.remark = f'{note}；{tip}'[-256:] if note else tip
        row.save(update_fields=['remark', 'sys_update_datetime'])
    return sync_close_request_from_workflow(
        str(row.id), 'draft', operator=operator
    ) or row
