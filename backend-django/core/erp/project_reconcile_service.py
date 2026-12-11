# -*- coding: utf-8 -*-
"""业财对账：项目维 vs 总账实际差异清单。"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Optional

from django.db.models import Sum

from core.erp.project_model import (
    BusinessProject,
    ProjectReceiptPlan,
    ProjectRevenueConfirm,
    ProjectTimesheet,
)
from core.erp.project_service import _money, project_actuals, project_dashboard


def _diff(a: Decimal, b: Decimal) -> Decimal:
    return _money(a - b)


def build_project_reconcile(
    proj: BusinessProject, *, year: Optional[int] = None
) -> dict[str, Any]:
    """
    对账行：
    - 预算 vs 已发生（项目看板口径）
    - 总账实际（凭证 aux_project）
    - 报工人工 / 收入确认 / 收款计划执行
    """
    year = year or date.today().year
    dash = project_dashboard(proj, year=year)
    gl = {
        'actual_revenue': Decimal('0'),
        'actual_cost': Decimal('0'),
        'actual_expense': Decimal('0'),
    }
    if proj.accounting_project_id:
        gl = project_actuals(
            book=proj.book,
            accounting_project_id=str(proj.accounting_project_id),
            year=year,
        )

    labor = _money(dash.get('labor_cost'))
    labor_in_gl = bool(dash.get('labor_posted_to_gl'))
    # 看板 spent 口径
    board_cost = _money(dash.get('actual_cost'))
    board_expense = _money(dash.get('actual_expense'))
    board_revenue = _money(dash.get('actual_revenue'))

    ts_hours = _money(
        ProjectTimesheet.objects.filter(project=proj, is_deleted=False).aggregate(
            s=Sum('hours')
        )['s']
    )
    rev_posted = _money(
        ProjectRevenueConfirm.objects.filter(
            project=proj, is_deleted=False, status='posted'
        ).aggregate(s=Sum('amount'))['s']
    )
    plan_amt = _money(
        ProjectReceiptPlan.objects.filter(project=proj, is_deleted=False)
        .exclude(status='cancelled')
        .aggregate(s=Sum('plan_amount'))['s']
    )
    plan_recv = _money(
        ProjectReceiptPlan.objects.filter(project=proj, is_deleted=False)
        .exclude(status='cancelled')
        .aggregate(s=Sum('received_amount'))['s']
    )

    budget_exp = _money(dash.get('budget_expenditure'))
    budget_inc = _money(dash.get('budget_income'))
    spent = board_cost + board_expense + (Decimal('0') if labor_in_gl else labor)

    rows = [
        {
            'category': '预算-支出',
            'metric': '支出预算',
            'project_side': float(budget_exp),
            'gl_side': None,
            'diff': None,
            'note': f'{year}年度口径（含未拆年度行）',
        },
        {
            'category': '预算-收入',
            'metric': '收入预算',
            'project_side': float(budget_inc),
            'gl_side': None,
            'diff': None,
            'note': '',
        },
        {
            'category': '核算-收入',
            'metric': '实际收入',
            'project_side': float(board_revenue),
            'gl_side': float(_money(gl['actual_revenue'])),
            'diff': float(_diff(board_revenue, _money(gl['actual_revenue']))),
            'note': '项目看板 vs 凭证 aux_project',
        },
        {
            'category': '核算-成本',
            'metric': '实际成本',
            'project_side': float(board_cost),
            'gl_side': float(_money(gl['actual_cost'])),
            'diff': float(_diff(board_cost, _money(gl['actual_cost']))),
            'note': '',
        },
        {
            'category': '核算-费用',
            'metric': '实际费用',
            'project_side': float(board_expense),
            'gl_side': float(_money(gl['actual_expense'])),
            'diff': float(_diff(board_expense, _money(gl['actual_expense']))),
            'note': '含分摊费用视看板口径',
        },
        {
            'category': '人工',
            'metric': '报工人工成本',
            'project_side': float(labor),
            'gl_side': None,
            'diff': None,
            'note': f'工时 {ts_hours}；{"已入总账" if labor_in_gl else "未入总账(毛利另计)"}',
        },
        {
            'category': '预算执行',
            'metric': '支出预算-已发生',
            'project_side': float(budget_exp),
            'gl_side': float(spent),
            'diff': float(_diff(budget_exp, spent)),
            'note': 'diff>0 表示预算尚有余额',
        },
        {
            'category': '收入确认',
            'metric': '已入账收入确认',
            'project_side': float(rev_posted),
            'gl_side': float(_money(gl['actual_revenue'])),
            'diff': float(_diff(rev_posted, _money(gl['actual_revenue']))),
            'note': '收入确认合计 vs 凭证收入（可能含其它来源）',
        },
        {
            'category': '收款计划',
            'metric': '计划收款 vs 已收',
            'project_side': float(plan_amt),
            'gl_side': float(plan_recv),
            'diff': float(_diff(plan_amt, plan_recv)),
            'note': '未收差额',
        },
    ]

    mismatch = [
        r
        for r in rows
        if r.get('diff') is not None and abs(float(r['diff'])) >= 0.01
    ]
    return {
        'project_id': str(proj.id),
        'project_code': proj.code,
        'project_name': proj.name,
        'year': year,
        'accounting_project_id': (
            str(proj.accounting_project_id) if proj.accounting_project_id else None
        ),
        'mismatch_count': len(mismatch),
        'rows': rows,
    }


def reconcile_export_rows(data: dict) -> list[dict]:
    """中文表头，供 Excel/CSV。"""
    out = []
    for r in data.get('rows') or []:
        out.append(
            {
                '项目编码': data.get('project_code'),
                '项目名称': data.get('project_name'),
                '年度': data.get('year'),
                '分类': r.get('category'),
                '指标': r.get('metric'),
                '项目侧': r.get('project_side'),
                '总账/对照侧': r.get('gl_side'),
                '差异': r.get('diff'),
                '说明': r.get('note'),
            }
        )
    return out
