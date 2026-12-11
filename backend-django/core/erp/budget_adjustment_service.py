# -*- coding: utf-8 -*-
"""预算调整单：提交/审批/驳回 + 版本对比。"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional

from django.db import transaction
from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.project_model import (
    BusinessProject,
    ProjectBudgetAdjustment,
    ProjectBudgetChangeLog,
    ProjectBudgetLine,
)
from core.erp.project_service import _money, bump_budget_version
from core.erp.wbs_service import resolve_wbs_for_project


def serialize_budget_lines(proj: BusinessProject) -> list[dict]:
    rows = []
    for line in ProjectBudgetLine.objects.filter(project=proj, is_deleted=False).select_related(
        'wbs'
    ):
        rows.append(
            {
                'id': str(line.id),
                'direction': line.direction,
                'expense_type': line.expense_type,
                'subject_code': line.subject_code,
                'budget_amount': float(_money(line.budget_amount)),
                'budget_year': line.budget_year,
                'phase': line.phase,
                'wbs_id': str(line.wbs_id) if line.wbs_id else None,
                'wbs_code': line.wbs.code if line.wbs_id and line.wbs else None,
                'remark': line.remark,
                'sort': line.sort,
            }
        )
    return rows


def snapshot_totals(lines: list[dict]) -> dict:
    income = Decimal('0')
    exp = Decimal('0')
    for r in lines:
        amt = _money(r.get('budget_amount'))
        if r.get('direction') == 'income':
            income += amt
        else:
            exp += amt
    return {
        'budget_income': float(income),
        'budget_expenditure': float(exp),
        'line_count': len(lines),
    }


def create_adjustment(
    proj: BusinessProject,
    *,
    title: str,
    reason: Optional[str] = None,
    lines: Optional[list] = None,
    remark: Optional[str] = None,
    operator=None,
) -> ProjectBudgetAdjustment:
    if not title:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请填写调整标题')
    row = ProjectBudgetAdjustment(
        project=proj,
        title=title.strip(),
        reason=reason,
        lines_json=lines or [],
        status='draft',
        before_version=int(proj.budget_version or 1),
        remark=remark,
    )
    if operator is not None:
        row.sys_creator = operator
    row.save()
    return row


def submit_adjustment(row: ProjectBudgetAdjustment, *, operator=None) -> ProjectBudgetAdjustment:
    if row.status not in {'draft', 'rejected'}:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '仅草稿/驳回单可提交')
    if not (row.lines_json or []):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请至少填写一条调整明细')
    row.status = 'submitted'
    row.submitted_at = timezone.now()
    row.before_version = int(row.project.budget_version or 1)
    row.reject_reason = None
    if operator is not None:
        row.sys_modifier = operator
    row.save()
    return row


def reject_adjustment(
    row: ProjectBudgetAdjustment, *, reason: Optional[str] = None, operator=None
) -> ProjectBudgetAdjustment:
    if row.status != 'submitted':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '仅待审单可驳回')
    row.status = 'rejected'
    row.reject_reason = (reason or '')[:256] or None
    if operator is not None:
        name = getattr(operator, 'name', None) or getattr(operator, 'username', None)
        row.approver_name = str(name or '')[:64] or None
        row.sys_modifier = operator
    row.approved_at = timezone.now()
    row.save()
    return row


@transaction.atomic
def approve_adjustment(
    row: ProjectBudgetAdjustment, *, operator=None
) -> ProjectBudgetAdjustment:
    if row.status != 'submitted':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '仅待审单可审批')
    proj = row.project
    for item in row.lines_json or []:
        op = (item.get('op') or 'add').lower()
        if op == 'delete':
            line_id = item.get('line_id')
            if not line_id:
                continue
            line = ProjectBudgetLine.objects.filter(
                id=line_id, project=proj, is_deleted=False
            ).first()
            if line:
                line.is_deleted = True
                line.save(update_fields=['is_deleted', 'sys_update_datetime'])
            continue

        direction = item.get('direction') or 'expenditure'
        if direction not in dict(ProjectBudgetLine.DIRECTION_CHOICES):
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'无效预算方向: {direction}')
        wbs_id = item.get('wbs_id') or None
        wbs = resolve_wbs_for_project(str(proj.id), wbs_id) if wbs_id else None
        payload = {
            'direction': direction,
            'expense_type': (item.get('expense_type') or '').strip() or '调整',
            'subject_code': item.get('subject_code') or None,
            'budget_amount': _money(item.get('budget_amount')),
            'budget_year': item.get('budget_year') or None,
            'phase': item.get('phase') or None,
            'remark': item.get('remark') or None,
            'sort': int(item.get('sort') or 1),
        }
        if op == 'update' and item.get('line_id'):
            line = ProjectBudgetLine.objects.filter(
                id=item['line_id'], project=proj, is_deleted=False
            ).first()
            if not line:
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR, f'预算行不存在: {item["line_id"]}'
                )
            for k, v in payload.items():
                setattr(line, k, v)
            line.wbs = wbs
            line.save()
        else:
            line = ProjectBudgetLine(project=proj, wbs=wbs, **payload)
            if operator is not None:
                line.sys_creator = operator
            line.save()

    name = None
    if operator is not None:
        name = getattr(operator, 'name', None) or getattr(operator, 'username', None)
        row.sys_modifier = operator
    row.status = 'approved'
    row.approved_at = timezone.now()
    row.approver_name = str(name or '')[:64] or None
    row.before_version = int(proj.budget_version or 1)
    new_ver = bump_budget_version(
        proj,
        action='approve',
        summary=f'审批通过预算调整：{row.title}',
        operator=operator,
    )
    row.after_version = new_ver
    row.save()
    return row


def compare_budget_versions(
    proj: BusinessProject, *, v1: int, v2: int
) -> dict[str, Any]:
    """用变更日志中最近一次该版本的 lines_snapshot 对比。"""
    def _snap(ver: int) -> Optional[dict]:
        log = (
            ProjectBudgetChangeLog.objects.filter(
                project=proj, version=ver, is_deleted=False
            )
            .exclude(lines_snapshot=None)
            .order_by('-sys_create_datetime')
            .first()
        )
        if log and log.lines_snapshot is not None:
            return {
                'version': ver,
                'lines': log.lines_snapshot,
                'totals': snapshot_totals(log.lines_snapshot),
                'at': log.sys_create_datetime.isoformat() if log.sys_create_datetime else None,
                'summary': log.summary,
            }
        # 当前版本且无快照：用现况
        if ver == int(proj.budget_version or 1):
            lines = serialize_budget_lines(proj)
            return {
                'version': ver,
                'lines': lines,
                'totals': snapshot_totals(lines),
                'at': None,
                'summary': '当前预算',
            }
        return None

    left = _snap(v1)
    right = _snap(v2)
    if not left or not right:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'缺少版本快照（v{v1} 或 v{v2}），请在有变更后的版本间对比',
        )
    left_ids = {str(x.get('id')): x for x in left['lines'] if x.get('id')}
    right_ids = {str(x.get('id')): x for x in right['lines'] if x.get('id')}
    diffs = []
    for lid, r in right_ids.items():
        if lid not in left_ids:
            diffs.append({'change': 'added', 'line': r})
        elif _money(left_ids[lid].get('budget_amount')) != _money(r.get('budget_amount')) or left_ids[
            lid
        ].get('expense_type') != r.get('expense_type'):
            diffs.append({'change': 'modified', 'before': left_ids[lid], 'after': r})
    for lid, r in left_ids.items():
        if lid not in right_ids:
            diffs.append({'change': 'removed', 'line': r})
    return {
        'project_id': str(proj.id),
        'v1': left,
        'v2': right,
        'diffs': diffs,
        'diff_count': len(diffs),
    }
