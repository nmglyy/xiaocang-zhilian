# -*- coding: utf-8 -*-
"""五算服务：估算/概算/预算阶段 + 决算快照。核算口径沿用凭证实际。"""
from __future__ import annotations

from decimal import Decimal

from django.db import transaction
from django.db.models import Max

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.project_model import (
    BusinessProject,
    ProjectBudgetLine,
    ProjectBudgetSnapshot,
)
from core.erp.project_policy import CONFIG_GROUP
from core.system_config.system_config_service import SystemConfigService

STAGE_ORDER = ['estimate', 'rough', 'budget']
SNAPSHOT_STAGES = {c[0] for c in ProjectBudgetSnapshot.STAGE_CHOICES}


def close_require_settlement() -> bool:
    raw = (
        SystemConfigService.get_value(CONFIG_GROUP, 'close_require_settlement', 'false') or 'false'
    ).strip().lower()
    return raw in {'1', 'true', 'yes', 'on'}


def close_warn_no_settlement() -> bool:
    raw = (
        SystemConfigService.get_value(CONFIG_GROUP, 'close_warn_no_settlement', 'true') or 'true'
    ).strip().lower()
    return raw in {'1', 'true', 'yes', 'on'}


def _money(v) -> Decimal:
    try:
        return Decimal(str(v or 0)).quantize(Decimal('0.01'))
    except Exception:
        return Decimal('0.00')


def has_settlement(proj: BusinessProject) -> bool:
    return ProjectBudgetSnapshot.objects.filter(
        project=proj, stage='settlement', is_deleted=False
    ).exists()


def set_budget_stage(proj: BusinessProject, stage: str, *, operator=None) -> BusinessProject:
    if stage not in dict(BusinessProject.BUDGET_STAGE_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效预算编制阶段')
    proj.budget_stage = stage
    if operator is not None:
        proj.sys_modifier = operator
    proj.save(update_fields=['budget_stage', 'sys_update_datetime', 'sys_modifier'])
    return proj


def _collect_budget_totals(proj: BusinessProject) -> dict:
    lines = list(
        ProjectBudgetLine.objects.filter(project=proj, is_deleted=False).order_by(
            'sort', 'sys_create_datetime'
        )
    )
    income = Decimal('0')
    expenditure = Decimal('0')
    lines_json = []
    for ln in lines:
        amt = _money(ln.budget_amount)
        if ln.direction == 'income':
            income += amt
        else:
            expenditure += amt
        lines_json.append(
            {
                'id': str(ln.id),
                'direction': ln.direction,
                'expense_type': ln.expense_type,
                'subject_code': ln.subject_code,
                'budget_amount': float(amt),
                'remark': ln.remark,
            }
        )
    return {
        'budget_income': income,
        'budget_expenditure': expenditure,
        'lines_json': lines_json,
    }


@transaction.atomic
def create_snapshot(
    proj: BusinessProject,
    *,
    stage: str,
    remark: str | None = None,
    operator=None,
) -> ProjectBudgetSnapshot:
    if stage not in SNAPSHOT_STAGES:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效五算阶段')

    from core.erp.project_service import project_dashboard

    dash = project_dashboard(proj)
    budgets = _collect_budget_totals(proj)
    last_ver = (
        ProjectBudgetSnapshot.objects.filter(project=proj, stage=stage, is_deleted=False)
        .aggregate(m=Max('version'))
        .get('m')
        or 0
    )
    snap = ProjectBudgetSnapshot(
        project=proj,
        stage=stage,
        version=int(last_ver) + 1,
        budget_income=budgets['budget_income'],
        budget_expenditure=budgets['budget_expenditure'],
        actual_revenue=_money(dash.get('actual_revenue')),
        actual_cost=_money(dash.get('actual_cost')),
        actual_expense=_money(dash.get('actual_expense')),
        labor_cost=_money(dash.get('labor_cost')),
        gross_margin=_money(dash.get('gross_margin')),
        lines_json=budgets['lines_json'],
        remark=remark or None,
    )
    if operator is not None:
        snap.sys_creator = operator
    snap.save()
    return snap


def five_calc_overview(proj: BusinessProject) -> dict:
    """五算总览：当前阶段 + 各阶段最新快照 + 核算实际。"""
    from core.erp.project_service import project_dashboard

    dash = project_dashboard(proj)
    snaps = list(
        ProjectBudgetSnapshot.objects.filter(project=proj, is_deleted=False).order_by(
            '-sys_create_datetime'
        )[:50]
    )
    latest_by_stage = {}
    for s in snaps:
        if s.stage not in latest_by_stage:
            latest_by_stage[s.stage] = s

    def _snap_brief(s: ProjectBudgetSnapshot | None):
        if not s:
            return None
        return {
            'id': str(s.id),
            'stage': s.stage,
            'stage_display': dict(ProjectBudgetSnapshot.STAGE_CHOICES).get(s.stage, s.stage),
            'version': s.version,
            'budget_income': float(s.budget_income or 0),
            'budget_expenditure': float(s.budget_expenditure or 0),
            'actual_revenue': float(s.actual_revenue or 0),
            'actual_cost': float(s.actual_cost or 0),
            'actual_expense': float(s.actual_expense or 0),
            'labor_cost': float(s.labor_cost or 0),
            'gross_margin': float(s.gross_margin or 0),
            'remark': s.remark,
            'created_at': s.sys_create_datetime.isoformat() if s.sys_create_datetime else None,
        }

    return {
        'budget_stage': proj.budget_stage,
        'budget_stage_display': dict(BusinessProject.BUDGET_STAGE_CHOICES).get(
            proj.budget_stage, proj.budget_stage
        ),
        'budget_version': int(proj.budget_version or 1),
        'accounting': {
            'actual_revenue': float(dash.get('actual_revenue') or 0),
            'actual_cost': float(dash.get('actual_cost') or 0),
            'actual_expense': float(dash.get('actual_expense') or 0),
            'labor_cost': float(dash.get('labor_cost') or 0),
            'gross_margin': float(dash.get('gross_margin') or 0),
            'budget_income': float(dash.get('budget_income') or 0),
            'budget_expenditure': float(dash.get('budget_expenditure') or 0),
        },
        'latest': {
            'estimate': _snap_brief(latest_by_stage.get('estimate')),
            'rough': _snap_brief(latest_by_stage.get('rough')),
            'budget': _snap_brief(latest_by_stage.get('budget')),
            'settlement': _snap_brief(latest_by_stage.get('settlement')),
        },
        'has_settlement': 'settlement' in latest_by_stage,
        'snapshots': [_snap_brief(s) for s in snaps],
    }
