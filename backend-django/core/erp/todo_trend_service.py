# -*- coding: utf-8 -*-
"""S47：待办趋势 —— 采集每日快照并做对比。

两个必须坚持的口径：
1. **快照永远是全公司口径**（`build_todo_center()` 不传 user）。
   如果按触发人的权限裁剪后再落库，一个只有财务权限的用户采集那天，
   历史里就会凭空少掉库存/ECN/对账的数字，趋势线出现假跳水。
   个人视角是「看的时候怎么裁」，不是「记的时候记多少」。
2. **一天一个点**，重复采集覆盖当天。追加会让当天的多次采集变成锯齿，
   看起来像待办数在剧烈波动，其实只是当天进了几次页面。
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from django.utils import timezone

from core.erp.todo_model import TodoCenterSnapshot


def _today() -> date:
    now = timezone.now()
    return (timezone.localtime(now) if timezone.is_aware(now) else now).date()


def capture_todo_snapshot(
    user=None, note: Optional[str] = None, as_of: Optional[date] = None
) -> dict:
    """采集当天待办快照。同一日期重复调用覆盖，不新增行。"""
    from core.erp.todo_center_service import build_todo_center

    day = as_of or _today()
    # 关键：不传 user，避免把「触发人的可见范围」写进历史
    data = build_todo_center()

    group_totals = {g['key']: g['total'] for g in data['groups']}
    item_counts = {}
    for group in data['groups']:
        for item in group['items']:
            item_counts[item['key']] = item['count']

    snapshot, created = TodoCenterSnapshot.objects.update_or_create(
        snapshot_date=day,
        defaults={
            'total_count': data['total_count'],
            'group_totals': group_totals,
            'item_counts': item_counts,
            'threshold': data['threshold'],
            'note': note,
        },
    )
    return {
        'snapshot_date': snapshot.snapshot_date.isoformat(),
        'total_count': snapshot.total_count,
        'group_totals': group_totals,
        'created': created,
        'generated_at': data['generated_at'],
    }


def _point(row: TodoCenterSnapshot) -> dict:
    return {
        'date': row.snapshot_date.isoformat(),
        'total': row.total_count,
        'groups': row.group_totals or {},
        'items': row.item_counts or {},
    }


def todo_trend(days: int = 14) -> dict:
    """最近 N 天的待办趋势（只返回有快照的日期，不补零）。

    补零是错的：缺数据不代表当天没有待办，画成 0 会让人误以为「问题解决了」。
    """
    # 注意不要写 `days or 14`：显式传 0 会被悄悄改成 14，与「至少看 1 天」的直觉相反
    try:
        days = int(days)
    except (TypeError, ValueError):
        days = 14
    days = max(1, min(days, 180))
    start = _today() - timedelta(days=days - 1)

    rows = list(
        TodoCenterSnapshot.objects.filter(
            is_deleted=False, snapshot_date__gte=start
        ).order_by('snapshot_date')
    )
    points = [_point(r) for r in rows]

    summary = {
        'latest': points[-1] if points else None,
        'earliest': points[0] if points else None,
        'point_count': len(points),
        'delta_day': None,
        'delta_week': None,
        'direction': 'unknown',
    }

    if len(points) >= 2:
        summary['delta_day'] = points[-1]['total'] - points[-2]['total']

        # 一周对比取「7 天前当天或之前最近的一个点」；没有就不编造
        week_ago = _today() - timedelta(days=7)
        older = [p for p in points[:-1] if date.fromisoformat(p['date']) <= week_ago]
        if older:
            summary['delta_week'] = points[-1]['total'] - older[-1]['total']

        delta = summary['delta_day']
        # 待办少 = 好事，方向语义按「积压变化」定，不要按数值大小定
        summary['direction'] = 'down' if delta < 0 else ('up' if delta > 0 else 'flat')

    return {'days': days, 'points': points, 'summary': summary}
