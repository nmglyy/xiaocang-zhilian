# -*- coding: utf-8 -*-
"""预算按 WBS 透视汇总。"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional

from django.db.models import Sum

from core.erp.project_model import BusinessProject, ProjectBudgetLine, ProjectWbs
from core.erp.project_service import filter_budget_qs_by_period


def budget_by_wbs(
    proj: BusinessProject, *, year: Optional[int] = None, phase: Optional[str] = None
) -> dict[str, Any]:
    qs = ProjectBudgetLine.objects.filter(project=proj, is_deleted=False).select_related('wbs')
    qs = filter_budget_qs_by_period(qs, year=year, phase=phase)
    lines = list(qs)
    wbs_rows = {
        str(w.id): w
        for w in ProjectWbs.objects.filter(project=proj, is_deleted=False).order_by(
            'sort', 'code'
        )
    }

    buckets: dict[str, dict[str, Any]] = {}
    unassigned_key = '__none__'

    def _bucket(key: str, wbs: ProjectWbs | None = None) -> dict[str, Any]:
        if key not in buckets:
            buckets[key] = {
                'wbs_id': str(wbs.id) if wbs else None,
                'wbs_code': wbs.code if wbs else None,
                'wbs_name': wbs.name if wbs else '未分配WBS',
                'income': Decimal('0'),
                'expenditure': Decimal('0'),
                'line_count': 0,
                'lines': [],
            }
        return buckets[key]

    for line in lines:
        key = str(line.wbs_id) if line.wbs_id else unassigned_key
        wbs = wbs_rows.get(key) if line.wbs_id else None
        b = _bucket(key, wbs)
        amt = Decimal(str(line.budget_amount or 0))
        if line.direction == 'income':
            b['income'] += amt
        else:
            b['expenditure'] += amt
        b['line_count'] += 1
        b['lines'].append(
            {
                'id': str(line.id),
                'direction': line.direction,
                'expense_type': line.expense_type,
                'subject_code': line.subject_code,
                'budget_amount': float(amt),
                'remark': line.remark,
            }
        )

    # 保证有预算挂接的 WBS 都出现；无预算的叶子可选不列
    groups = sorted(
        buckets.values(),
        key=lambda g: (g['wbs_code'] is None, g['wbs_code'] or '', g['wbs_name'] or ''),
    )
    total_income = sum((g['income'] for g in groups), Decimal('0'))
    total_expenditure = sum((g['expenditure'] for g in groups), Decimal('0'))

    # 序列化 Decimal
    for g in groups:
        g['income'] = float(g['income'])
        g['expenditure'] = float(g['expenditure'])
        g['net'] = round(g['income'] - g['expenditure'], 2)

    return {
        'project_id': str(proj.id),
        'total_income': float(total_income),
        'total_expenditure': float(total_expenditure),
        'groups': groups,
    }


def budget_wbs_totals(proj: BusinessProject) -> dict[str, Decimal]:
    """轻量合计（可选内部用）。"""
    qs = ProjectBudgetLine.objects.filter(project=proj, is_deleted=False)
    income = qs.filter(direction='income').aggregate(s=Sum('budget_amount'))['s'] or Decimal('0')
    exp = qs.filter(direction='expenditure').aggregate(s=Sum('budget_amount'))['s'] or Decimal(
        '0'
    )
    return {'income': income, 'expenditure': exp}


_ELEMENT_KEYWORDS = (
    ('labor', ('人工', '人力', '工时', 'labor', 'salary', '工资', '薪酬')),
    ('material', ('材料', '物料', '物资', 'material', 'goods', '存货')),
    ('outsource', ('外包', '外协', '分包', 'outsource', 'subcontract')),
    ('expense', ('费用', '差旅', '办公', 'expense', 'fee', '招待')),
)


def classify_expense_element(expense_type: Optional[str]) -> str:
    text = (expense_type or '').strip().lower()
    if not text:
        return 'other'
    for code, keys in _ELEMENT_KEYWORDS:
        for k in keys:
            if k.lower() in text:
                return code
    return 'other'


def budget_by_element(
    proj: BusinessProject, *, year: Optional[int] = None, phase: Optional[str] = None
) -> dict[str, Any]:
    """按成本要素（人工/材料/外包/费用/其他）透视预算。"""
    labels = {
        'labor': '人工',
        'material': '材料',
        'outsource': '外包',
        'expense': '费用',
        'other': '其他',
        'income': '收入预算',
    }
    qs = ProjectBudgetLine.objects.filter(project=proj, is_deleted=False)
    qs = filter_budget_qs_by_period(qs, year=year, phase=phase)
    buckets: dict[str, dict[str, Any]] = {}

    def _bucket(code: str) -> dict[str, Any]:
        if code not in buckets:
            buckets[code] = {
                'element': code,
                'element_name': labels.get(code, code),
                'amount': Decimal('0'),
                'line_count': 0,
                'types': {},
            }
        return buckets[code]

    for line in qs:
        amt = Decimal(str(line.budget_amount or 0))
        if line.direction == 'income':
            code = 'income'
        else:
            code = classify_expense_element(line.expense_type)
        b = _bucket(code)
        b['amount'] += amt
        b['line_count'] += 1
        t = (line.expense_type or '未分类').strip() or '未分类'
        b['types'][t] = float(Decimal(str(b['types'].get(t, 0))) + amt)

    order = ['income', 'labor', 'material', 'outsource', 'expense', 'other']
    groups = []
    for code in order:
        if code not in buckets:
            continue
        g = buckets[code]
        g['amount'] = float(g['amount'])
        g['type_rows'] = [
            {'expense_type': k, 'amount': v}
            for k, v in sorted(g.pop('types').items(), key=lambda x: -x[1])
        ]
        groups.append(g)
    total = sum((Decimal(str(g['amount'])) for g in groups), Decimal('0'))
    return {
        'project_id': str(proj.id),
        'year': year,
        'phase': phase,
        'total': float(total),
        'groups': groups,
    }
