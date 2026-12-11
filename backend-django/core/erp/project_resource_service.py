# -*- coding: utf-8 -*-
"""多项目资源负载：报工工时 + WBS 责任人占用。"""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Any, Optional

from django.db.models import Q

from core.erp.project_model import BusinessProject, ProjectTimesheet, ProjectWbs
from core.erp.project_service import _money


def build_resource_load(
    *,
    book,
    projects_qs=None,
    year: Optional[int] = None,
    month: Optional[int] = None,
) -> dict[str, Any]:
    year = year or date.today().year
    if month:
        start = date(year, month, 1)
        if month == 12:
            end = date(year, 12, 31)
        else:
            end = date(year, month + 1, 1)
            from datetime import timedelta

            end = end - timedelta(days=1)
    else:
        start = date(year, 1, 1)
        end = date(year, 12, 31)

    if projects_qs is None:
        projects_qs = BusinessProject.objects.filter(
            book=book, is_deleted=False, is_archived=False
        )
    else:
        projects_qs = projects_qs.filter(is_deleted=False)

    proj_map = {str(p.id): p for p in projects_qs.only('id', 'code', 'name', 'status')}
    proj_ids = list(proj_map.keys())
    if not proj_ids:
        return {
            'year': year,
            'month': month,
            'range_start': start.isoformat(),
            'range_end': end.isoformat(),
            'people': [],
            'summary': {'people_count': 0, 'total_hours': 0, 'total_cost': 0},
        }

    by_person: dict[str, dict[str, Any]] = {}
    cost_map: dict[tuple[str, str], Decimal] = defaultdict(lambda: Decimal('0'))
    hour_map: dict[tuple[str, str], Decimal] = defaultdict(lambda: Decimal('0'))
    for row in ProjectTimesheet.objects.filter(
        project_id__in=proj_ids,
        is_deleted=False,
        work_date__gte=start,
        work_date__lte=end,
    ).only('user_id', 'user_name', 'project_id', 'hours', 'hourly_rate'):
        key_name = (row.user_name or row.user_id or '未命名').strip() or '未命名'
        uid = str(row.user_id or '')
        pid = str(row.project_id)
        hour_map[(key_name, pid)] += _money(row.hours)
        cost_map[(key_name, pid)] += _money(row.hours) * _money(row.hourly_rate)
        person = by_person.setdefault(
            key_name,
            {
                'user_name': key_name,
                'user_id': uid or None,
                'total_hours': Decimal('0'),
                'total_cost': Decimal('0'),
                'project_count': 0,
                'projects': {},
                'wbs_owner_count': 0,
                'overload': False,
            },
        )
        if uid and not person.get('user_id'):
            person['user_id'] = uid

    for (uname, pid), hours in hour_map.items():
        person = by_person[uname]
        proj = proj_map.get(pid)
        cost = cost_map[(uname, pid)]
        person['total_hours'] += hours
        person['total_cost'] += cost
        person['projects'][pid] = {
            'project_id': pid,
            'project_code': proj.code if proj else '',
            'project_name': proj.name if proj else '',
            'hours': float(hours),
            'cost': float(cost),
        }

    # WBS 责任人：进行中节点数（按 owner_name 挂）
    wbs_qs = ProjectWbs.objects.filter(
        project_id__in=proj_ids,
        is_deleted=False,
    ).exclude(status__in=['done', 'cancelled']).exclude(
        Q(owner_name__isnull=True) | Q(owner_name='')
    )
    for w in wbs_qs.only('owner_name', 'project_id'):
        name = (w.owner_name or '').strip()
        if not name:
            continue
        person = by_person.setdefault(
            name,
            {
                'user_name': name,
                'user_id': None,
                'total_hours': Decimal('0'),
                'total_cost': Decimal('0'),
                'project_count': 0,
                'projects': {},
                'wbs_owner_count': 0,
                'overload': False,
            },
        )
        person['wbs_owner_count'] += 1

    # 月度标准：22 天 * 8h = 176；年度按月放大
    capacity = Decimal('176') if month else Decimal('176') * Decimal('12')
    people = []
    total_hours = Decimal('0')
    total_cost = Decimal('0')
    for p in by_person.values():
        p['project_count'] = len(p['projects'])
        p['projects'] = sorted(
            p['projects'].values(), key=lambda x: -x['hours']
        )
        th = _money(p['total_hours'])
        tc = _money(p['total_cost'])
        load_pct = float((th / capacity * Decimal('100')) if capacity else 0)
        p['total_hours'] = float(th)
        p['total_cost'] = float(tc)
        p['capacity_hours'] = float(capacity)
        p['load_pct'] = round(load_pct, 1)
        p['overload'] = load_pct >= 100 or p['project_count'] >= 4
        total_hours += th
        total_cost += tc
        people.append(p)

    people.sort(key=lambda x: (-x['load_pct'], -x['total_hours'], x['user_name']))
    return {
        'year': year,
        'month': month,
        'range_start': start.isoformat(),
        'range_end': end.isoformat(),
        'capacity_hours': float(capacity),
        'people': people,
        'summary': {
            'people_count': len(people),
            'total_hours': float(total_hours),
            'total_cost': float(total_cost),
            'overload_count': sum(1 for p in people if p['overload']),
        },
    }
