# -*- coding: utf-8 -*-
"""S40：对账快照服务 —— 采集、查询、趋势对比。

设计取舍：
- 只存汇总（行数/差异合计/负库位数），不存明细。明细每天都在变，
  落库会迅速膨胀；需要明细时直接查实时对账列表。
- 一次采集覆盖一个「口径 + 仓库」维度；仓库为空表示全仓。
"""
from decimal import Decimal

from django.db.models import Sum

from core.erp.reconcile_model import InventoryReconcileSnapshot

SCOPES = ('location', 'batch')


def _scope_check(scope: str) -> str:
    scope = (scope or '').strip()
    if scope not in SCOPES:
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(
            ErrorCode.ERP_INVALID_STATUS,
            f'无效对账口径，可选值: {", ".join(SCOPES)}',
            data={'valid_scopes': list(SCOPES)},
        )
    return scope


def _location_metrics(warehouse_id=None) -> dict:
    from core.erp.wms_api import _location_reconcile_qs

    base = _location_reconcile_qs(warehouse_id, None)
    total_rows = base.count()
    diff_rows = base.exclude(diff_quantity=0).count()
    positive = base.filter(diff_quantity__gt=0).aggregate(s=Sum('diff_quantity'))['s'] or Decimal('0')
    negative = base.filter(diff_quantity__lt=0).aggregate(s=Sum('diff_quantity'))['s'] or Decimal('0')

    from core.erp.wms_model import StockLocationQty

    neg_count_qs = StockLocationQty.objects.filter(is_deleted=False, quantity__lt=0)
    if warehouse_id:
        neg_count_qs = neg_count_qs.filter(warehouse_id=warehouse_id)

    return {
        'total_rows': total_rows,
        'diff_rows': diff_rows,
        'positive_total': positive,
        'negative_total': negative,
        'negative_location_count': neg_count_qs.count(),
        'metrics': {
            'unassigned_total': str(positive),
            'over_total': str(negative),
        },
    }


def _batch_metrics(warehouse_id=None) -> dict:
    from core.erp.wms_api import _batch_reconcile_qs

    base = _batch_reconcile_qs(warehouse_id, None)
    total_rows = base.count()
    diff_rows = base.exclude(diff_quantity=0).count()
    gap = base.filter(diff_quantity__gt=0).aggregate(s=Sum('diff_quantity'))['s'] or Decimal('0')
    extra = base.filter(diff_quantity__lt=0).aggregate(s=Sum('diff_quantity'))['s'] or Decimal('0')

    return {
        'total_rows': total_rows,
        'diff_rows': diff_rows,
        'positive_total': gap,
        'negative_total': extra,
        'negative_location_count': 0,
        'metrics': {'gap_total': str(gap), 'extra_total': str(extra)},
    }


def capture_snapshot(
    scope: str, warehouse_id=None, user=None, note=None, dedupe_same_day: bool = False
) -> dict:
    """采集一次快照。

    `dedupe_same_day`：同一天同口径同仓库已有快照时**更新**而不是新增。
    定时任务用它防止调度器重试/手动补跑把一天的采样点刷成好几条，
    否则趋势图上的「每天」就变成「每次运行」。
    """
    scope = _scope_check(scope)
    data = _location_metrics(warehouse_id) if scope == 'location' else _batch_metrics(warehouse_id)

    if dedupe_same_day:
        from django.utils import timezone

        # USE_TZ=False 时 now() 是 naive，localdate() 会抛错，这里显式两种模式都兼容
        now = timezone.now()
        today = (timezone.localtime(now) if timezone.is_aware(now) else now).date()

        existing = (
            InventoryReconcileSnapshot.objects.filter(
                is_deleted=False,
                scope=scope,
                warehouse_id=warehouse_id or None,
                sys_create_datetime__date=today,
            )
            .order_by('-sys_create_datetime')
            .first()
        )
        if existing:
            for field, value in data.items():
                setattr(existing, field, value)
            if note:
                existing.note = note
            existing.save()
            return snapshot_out(existing)

    snapshot = InventoryReconcileSnapshot.objects.create(
        scope=scope,
        warehouse_id=warehouse_id or None,
        note=note,
        sys_creator=user if getattr(user, 'pk', None) else None,
        **data,
    )
    return snapshot_out(snapshot)


def snapshot_out(snapshot: InventoryReconcileSnapshot) -> dict:
    return {
        'id': str(snapshot.id),
        'scope': snapshot.scope,
        'scope_display': snapshot.get_scope_display(),
        'warehouse_id': str(snapshot.warehouse_id) if snapshot.warehouse_id else None,
        'warehouse_name': snapshot.warehouse.name if snapshot.warehouse_id else '全部仓库',
        'total_rows': snapshot.total_rows,
        'diff_rows': snapshot.diff_rows,
        'positive_total': str(snapshot.positive_total),
        'negative_total': str(snapshot.negative_total),
        'negative_location_count': snapshot.negative_location_count,
        'metrics': snapshot.metrics or {},
        'note': snapshot.note,
        'captured_at': snapshot.sys_create_datetime.strftime('%Y-%m-%d %H:%M'),
        'captured_by': snapshot.get_creator_name(),
    }


def list_snapshots(scope=None, warehouse_id=None, limit: int = 50) -> list:
    qs = InventoryReconcileSnapshot.objects.filter(is_deleted=False).select_related(
        'warehouse', 'sys_creator'
    )
    if scope:
        qs = qs.filter(scope=_scope_check(scope))
    if warehouse_id:
        qs = qs.filter(warehouse_id=warehouse_id)
    return [snapshot_out(s) for s in qs.order_by('-sys_create_datetime')[: max(1, min(limit, 200))]]


def snapshot_trend(scope: str, warehouse_id=None, limit: int = 12) -> dict:
    """返回时间升序的快照序列，并附「相对上一条」的变化量。

    变化量以 diff_rows 与差异合计为主：diff_rows 下降 = 在收敛。
    """
    scope = _scope_check(scope)
    qs = InventoryReconcileSnapshot.objects.filter(is_deleted=False, scope=scope)
    if warehouse_id:
        qs = qs.filter(warehouse_id=warehouse_id)
    rows = list(qs.select_related('warehouse', 'sys_creator').order_by('-sys_create_datetime')[: max(2, min(limit, 60))])
    rows.reverse()

    items = []
    prev = None
    for snap in rows:
        item = snapshot_out(snap)
        if prev:
            item['diff_rows_delta'] = snap.diff_rows - prev.diff_rows
            item['positive_delta'] = str(snap.positive_total - prev.positive_total)
            item['negative_delta'] = str(snap.negative_total - prev.negative_total)
        else:
            item['diff_rows_delta'] = None
            item['positive_delta'] = None
            item['negative_delta'] = None
        items.append(item)
        prev = snap

    latest = items[-1] if items else None
    return {
        'scope': scope,
        'items': items,
        'latest': latest,
        'previous': items[-2] if len(items) >= 2 else None,
    }
