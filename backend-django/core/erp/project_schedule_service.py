# -*- coding: utf-8 -*-
"""项目简版甘特：WBS 计划区间 + 里程碑日，延期高亮。"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Optional

from core.erp.project_model import BusinessProject, ProjectMilestone, ProjectWbs

_WBS_DONE = {'done', 'cancelled'}
_MS_DONE = {'done', 'cancelled'}


def _iso(d: Optional[date]) -> Optional[str]:
    return d.isoformat() if d else None


def build_project_schedule(proj: BusinessProject, *, as_of: Optional[date] = None) -> dict[str, Any]:
    today = as_of or date.today()
    wbs_rows = list(
        ProjectWbs.objects.filter(project=proj, is_deleted=False).order_by(
            'sort', 'code', 'sys_create_datetime'
        )
    )
    ms_rows = list(
        ProjectMilestone.objects.filter(project=proj, is_deleted=False)
        .select_related('wbs')
        .order_by('sort', 'plan_date', 'sys_create_datetime')
    )

    bars: list[dict[str, Any]] = []
    min_d: Optional[date] = None
    max_d: Optional[date] = None

    def _expand(a: Optional[date], b: Optional[date]):
        nonlocal min_d, max_d
        for x in (a, b):
            if not x:
                continue
            if min_d is None or x < min_d:
                min_d = x
            if max_d is None or x > max_d:
                max_d = x

    for w in wbs_rows:
        start = w.plan_start or w.plan_end
        end = w.plan_end or w.plan_start
        if not start and not end:
            continue
        overdue = bool(
            end and end < today and (w.status or '') not in _WBS_DONE
        )
        days_overdue = (today - end).days if overdue and end else 0
        bars.append(
            {
                'id': str(w.id),
                'kind': 'wbs',
                'label': f'{w.code} {w.name}'.strip(),
                'code': w.code,
                'name': w.name,
                'wbs_id': str(w.id),
                'plan_start': _iso(start),
                'plan_end': _iso(end),
                'progress_pct': float(w.progress_pct or 0),
                'status': w.status,
                'status_display': dict(ProjectWbs.STATUS_CHOICES).get(w.status, w.status),
                'overdue': overdue,
                'days_overdue': days_overdue,
            }
        )
        _expand(start, end)

    for m in ms_rows:
        d = m.plan_date
        if not d:
            continue
        overdue = bool(d < today and (m.status or '') not in _MS_DONE)
        days_overdue = (today - d).days if overdue else 0
        bars.append(
            {
                'id': str(m.id),
                'kind': 'milestone',
                'label': m.name,
                'code': None,
                'name': m.name,
                'wbs_id': str(m.wbs_id) if m.wbs_id else None,
                'wbs_code': m.wbs.code if m.wbs_id and m.wbs else None,
                'plan_start': _iso(d),
                'plan_end': _iso(d),
                'progress_pct': float(m.progress_pct or 0),
                'status': m.status,
                'status_display': dict(ProjectMilestone.STATUS_CHOICES).get(
                    m.status, m.status
                ),
                'overdue': overdue,
                'days_overdue': days_overdue,
            }
        )
        _expand(d, d)

    if min_d is None:
        min_d = proj.start_date or today
    if max_d is None:
        max_d = proj.end_date or (min_d + timedelta(days=30))
    if max_d < min_d:
        max_d = min_d
    # 两端各留 3 天视觉边距
    range_start = min_d - timedelta(days=3)
    range_end = max_d + timedelta(days=3)
    span = max((range_end - range_start).days, 1)

    for bar in bars:
        ps = date.fromisoformat(bar['plan_start']) if bar.get('plan_start') else range_start
        pe = date.fromisoformat(bar['plan_end']) if bar.get('plan_end') else ps
        left = max((ps - range_start).days, 0)
        width = max((pe - ps).days, 0) + (0 if bar['kind'] == 'milestone' else 1)
        if bar['kind'] == 'milestone':
            width = max(width, 1)
        bar['left_pct'] = round(left / span * 100, 2)
        bar['width_pct'] = round(min(width / span * 100, 100 - bar['left_pct']), 2)

    overdue_count = sum(1 for b in bars if b.get('overdue'))
    return {
        'project_id': str(proj.id),
        'as_of': today.isoformat(),
        'range_start': range_start.isoformat(),
        'range_end': range_end.isoformat(),
        'span_days': span,
        'bar_count': len(bars),
        'overdue_count': overdue_count,
        'bars': bars,
    }
