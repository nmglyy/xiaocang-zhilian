# -*- coding: utf-8 -*-
"""
@Desc: S34 WMS 库位 API —— 库位档案 CRUD + 库位库存汇总查询
"""
from decimal import Decimal
from typing import List, Optional

from django.db import transaction
from django.db.models import DecimalField, Exists, F, OuterRef, Subquery, Sum, Value
from django.http import HttpResponse
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from ninja import Query, Router, Schema
from ninja.pagination import paginate

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.erp.goods_model import Batch, Inventory
from core.erp.stock_operation_model import OtherInItem, OtherOutItem, TransferOrderItem
from core.erp.wms_model import StockLocationQty, StorageLocation

router = Router()


class LocationSchemaIn(Schema):
    warehouse_id: str
    code: str
    name: Optional[str] = None
    location_type: Optional[str] = None
    is_active: bool = True
    remark: Optional[str] = None


class LocationSchemaOut(Schema):
    id: str
    warehouse_id: str
    code: str
    name: Optional[str] = None
    location_type: Optional[str] = None
    is_active: bool = True
    remark: Optional[str] = None


def _loc_out(loc: StorageLocation) -> dict:
    return {
        'id': str(loc.id),
        'warehouse_id': str(loc.warehouse_id),
        'code': loc.code,
        'name': loc.name,
        'location_type': loc.location_type,
        'is_active': loc.is_active,
        'remark': loc.remark,
    }


@router.get("/storage-location", response=List[LocationSchemaOut], summary="库位列表")
@paginate(MyPagination)
def list_locations(
    request,
    warehouse_id: Optional[str] = None,
    code: Optional[str] = None,
    is_active: Optional[bool] = None,
):
    qs = StorageLocation.objects.filter(is_deleted=False).select_related('warehouse')
    if warehouse_id:
        qs = qs.filter(warehouse_id=warehouse_id)
    if code:
        qs = qs.filter(code__icontains=code)
    if is_active is not None:
        qs = qs.filter(is_active=is_active)
    return qs


@router.get("/storage-location/all", response=List[LocationSchemaOut], summary="库位全量（下拉用）")
def list_all_locations(request, warehouse_id: Optional[str] = None):
    qs = StorageLocation.objects.filter(is_deleted=False, is_active=True)
    if warehouse_id:
        qs = qs.filter(warehouse_id=warehouse_id)
    return [_loc_out(loc) for loc in qs.order_by('warehouse_id', 'code')]


@router.post("/storage-location", response=LocationSchemaOut, summary="新建库位")
def create_location(request, data: LocationSchemaIn):
    if data.location_type and data.location_type not in dict(StorageLocation.TYPE_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '库位类型取值非法')
    if StorageLocation.objects.filter(
        warehouse_id=data.warehouse_id, code=data.code, is_deleted=False
    ).exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '同仓库下库位编码已存在')
    loc = StorageLocation.objects.create(
        warehouse_id=data.warehouse_id,
        code=data.code,
        name=data.name,
        location_type=data.location_type or 'storage',
        is_active=data.is_active,
        remark=data.remark,
        sys_creator=request.auth,
    )
    return _loc_out(loc)


@router.put("/storage-location/{location_id}", response=LocationSchemaOut, summary="更新库位")
def update_location(request, location_id: str, data: LocationSchemaIn):
    loc = get_object_or_404(StorageLocation, id=location_id, is_deleted=False)
    if data.location_type and data.location_type not in dict(StorageLocation.TYPE_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '库位类型取值非法')
    dup = StorageLocation.objects.filter(
        warehouse_id=data.warehouse_id, code=data.code, is_deleted=False
    ).exclude(id=location_id)
    if dup.exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '同仓库下库位编码已存在')
    loc.warehouse_id = data.warehouse_id
    loc.code = data.code
    loc.name = data.name
    loc.location_type = data.location_type or loc.location_type
    loc.is_active = data.is_active
    loc.remark = data.remark
    loc.sys_modifier = request.auth
    loc.save()
    return _loc_out(loc)


@router.delete("/storage-location/{location_id}", summary="删除库位")
def delete_location(request, location_id: str):
    loc = get_object_or_404(StorageLocation, id=location_id, is_deleted=False)
    used = (
        OtherInItem.objects.filter(location_id=location_id).exists()
        or OtherOutItem.objects.filter(location_id=location_id).exists()
        or TransferOrderItem.objects.filter(
            from_location_id=location_id
        ).exists()
        or TransferOrderItem.objects.filter(to_location_id=location_id).exists()
    )
    if used:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '库位已被单据引用，建议停用而非删除')
    loc.is_deleted = True
    loc.sys_modifier = request.auth
    loc.save(update_fields=['is_deleted', 'sys_modifier', 'sys_update_datetime'])
    return response_success('已删除')


@router.get("/location-stock", summary="库位库存汇总")
def list_location_stock(
    request,
    warehouse_id: Optional[str] = None,
    goods_id: Optional[str] = None,
    location_id: Optional[str] = None,
):
    """按 仓库+商品+库位 汇总存量（辅助维度；主库存以 Inventory 为准）。"""
    qs = StockLocationQty.objects.filter(is_deleted=False).exclude(quantity=0)
    qs = qs.select_related('warehouse', 'goods', 'location')
    if warehouse_id:
        qs = qs.filter(warehouse_id=warehouse_id)
    if goods_id:
        qs = qs.filter(goods_id=goods_id)
    if location_id:
        qs = qs.filter(location_id=location_id)
    items = [
        {
            'id': str(q.id),
            'warehouse_id': str(q.warehouse_id),
            'warehouse_name': q.warehouse.name,
            'goods_id': str(q.goods_id),
            'goods_number': q.goods.number,
            'goods_name': q.goods.name,
            'location_id': str(q.location_id),
            'location_code': q.location.code,
            'location_name': q.location.name,
            'quantity': str(q.quantity),
        }
        for q in qs.order_by('warehouse_id', 'location__code', 'goods__number')[:500]
    ]
    return response_success(data={'items': items})


# ---------- S39：对账查询抽出，列表与导出共用同一口径 ----------

RECONCILE_EXPORT_LIMIT = 20_000


def _fmt_num(value):
    """导出用数值格式：去掉尾随零（30.0000 → 30），不可解析原样返回。"""
    try:
        d = Decimal(str(value))
    except Exception:
        return value
    if d == d.to_integral_value():
        return str(int(d))
    return format(d.normalize(), 'f')


# S52：CSV 助手上移到公共模块，这里保留别名以兼容既有引用
from core.erp.csv_export import csv_response as _csv_response  # noqa: E402


def _location_reconcile_qs(warehouse_id: Optional[str] = None, keyword: Optional[str] = None):
    from django.db.models import Q

    amount_field = DecimalField(max_digits=18, decimal_places=4)
    loc_sum = (
        StockLocationQty.objects.filter(
            is_deleted=False,
            warehouse_id=OuterRef('warehouse_id'),
            goods_id=OuterRef('goods_id'),
        )
        .values('goods_id')
        .annotate(total=Sum('quantity'))
        .values('total')
    )

    qs = Inventory.objects.filter(is_deleted=False).select_related('warehouse', 'goods')
    qs = qs.annotate(
        location_quantity=Coalesce(
            Subquery(loc_sum, output_field=amount_field),
            Value(Decimal('0'), output_field=amount_field),
        )
    ).annotate(diff_quantity=F('total_quantity') - F('location_quantity'))

    if warehouse_id:
        qs = qs.filter(warehouse_id=warehouse_id)
    if keyword:
        qs = qs.filter(
            Q(goods__number__icontains=keyword) | Q(goods__name__icontains=keyword)
        )
    return qs


def _location_reconcile_items(rows: list) -> list:
    neg_map: dict = {}
    if rows:
        neg_qs = StockLocationQty.objects.filter(
            is_deleted=False,
            quantity__lt=0,
            warehouse_id__in={r.warehouse_id for r in rows},
            goods_id__in={r.goods_id for r in rows},
        ).select_related('location')
        for neg in neg_qs:
            key = (neg.warehouse_id, neg.goods_id)
            neg_map.setdefault(key, []).append(f'{neg.location.code}:{neg.quantity}')

    items = []
    for row in rows:
        diff = row.diff_quantity
        if diff > 0:
            status = 'unassigned'
        elif diff < 0:
            status = 'over'
        else:
            status = 'ok'
        items.append(
            {
                'warehouse_id': str(row.warehouse_id),
                'warehouse_name': row.warehouse.name,
                'goods_id': str(row.goods_id),
                'goods_number': row.goods.number,
                'goods_name': row.goods.name,
                'inventory_quantity': str(row.total_quantity),
                'location_quantity': str(row.location_quantity),
                'diff_quantity': str(diff),
                'status': status,
                'negative_locations': neg_map.get((row.warehouse_id, row.goods_id), []),
            }
        )
    return items


@router.get("/location-stock/reconcile", summary="库位库存对账（差异清单）")
def reconcile_location_stock(
    request,
    warehouse_id: Optional[str] = None,
    keyword: Optional[str] = None,
    only_diff: bool = True,
    page: int = 1,
    page_size: int = 50,
):
    """S36：库位存量 Σ 与仓级 Inventory 对账。

    diff = 仓级库存 - 库位合计：正数为「未分位库存」（有货未落位），负数为「超分位」
    （库位明细多于账面，通常是历史未带库位出库导致）。库位为辅助维度，
    本接口只做可视化核对，不改任何库存数据。
    """
    qs = _location_reconcile_qs(warehouse_id, keyword)

    # 汇总口径始终对全量算（不受 only_diff / 分页影响）
    base = qs
    total_rows = base.count()
    diff_rows = base.exclude(diff_quantity=0).count()
    unassigned = base.filter(diff_quantity__gt=0).aggregate(s=Sum('diff_quantity'))['s'] or Decimal('0')
    over = base.filter(diff_quantity__lt=0).aggregate(s=Sum('diff_quantity'))['s'] or Decimal('0')

    page = max(1, page)
    page_size = max(1, min(page_size, 200))
    rows_qs = base.exclude(diff_quantity=0) if only_diff else base
    rows = list(
        rows_qs.order_by('-diff_quantity', 'warehouse_id', 'goods__number')[
            (page - 1) * page_size : page * page_size
        ]
    )

    items = _location_reconcile_items(rows)

    negative_location_count = StockLocationQty.objects.filter(
        is_deleted=False, quantity__lt=0, **({'warehouse_id': warehouse_id} if warehouse_id else {})
    ).count()

    return response_success(
        data={
            'items': items,
            'total': diff_rows if only_diff else total_rows,
            'page': page,
            'page_size': page_size,
            'summary': {
                'total_rows': total_rows,
                'diff_rows': diff_rows,
                'unassigned_total': str(unassigned),
                'over_total': str(over),
                'negative_location_count': negative_location_count,
            },
        }
    )


@router.get("/location-stock/reconcile/trace", summary="对账差异查因（库位分布 + 流水链）")
def trace_location_reconcile(
    request,
    goods_id: str,
    warehouse_id: str,
    limit: int = 50,
):
    """S56：只读。回答「为什么差」，不生成任何调整单。"""
    from core.erp.reconcile_drill_service import goods_flow_trace

    return goods_flow_trace(goods_id, warehouse_id, limit=limit)


@router.get("/location-stock/reconcile/export", summary="库位库存对账导出 CSV")
def export_location_reconcile(
    request,
    warehouse_id: Optional[str] = None,
    keyword: Optional[str] = None,
    only_diff: bool = True,
):
    """S39：对账结果导出（与列表同口径，默认只导差异行）。"""
    base = _location_reconcile_qs(warehouse_id, keyword)
    rows_qs = base.exclude(diff_quantity=0) if only_diff else base
    rows = list(
        rows_qs.order_by('-diff_quantity', 'warehouse_id', 'goods__number')[
            :RECONCILE_EXPORT_LIMIT
        ]
    )
    items = _location_reconcile_items(rows)
    label = {'unassigned': '未分位', 'over': '超分位', 'ok': '一致'}
    return _csv_response(
        'location-reconcile.csv',
        ['仓库', '商品编号', '商品名称', '账面库存', '库位合计', '差异', '状态', '负库存库位'],
        [
            [
                item['warehouse_name'],
                item['goods_number'],
                item['goods_name'],
                _fmt_num(item['inventory_quantity']),
                _fmt_num(item['location_quantity']),
                _fmt_num(item['diff_quantity']),
                label.get(item['status'], item['status']),
                ','.join(item['negative_locations']),
            ]
            for item in items
        ],
    )


def _batch_reconcile_qs(warehouse_id: Optional[str] = None, keyword: Optional[str] = None):
    from django.db.models import Q

    amount_field = DecimalField(max_digits=18, decimal_places=4)
    batch_qs = Batch.objects.filter(
        is_deleted=False,
        warehouse_id=OuterRef('warehouse_id'),
        goods_id=OuterRef('goods_id'),
    )
    batch_sum = batch_qs.values('goods_id').annotate(total=Sum('remain_quantity')).values('total')

    qs = Inventory.objects.filter(is_deleted=False).select_related('warehouse', 'goods')
    qs = qs.filter(Exists(batch_qs))
    qs = qs.annotate(
        batch_quantity=Coalesce(
            Subquery(batch_sum, output_field=amount_field),
            Value(Decimal('0'), output_field=amount_field),
        )
    ).annotate(diff_quantity=F('total_quantity') - F('batch_quantity'))

    if warehouse_id:
        qs = qs.filter(warehouse_id=warehouse_id)
    if keyword:
        qs = qs.filter(
            Q(goods__number__icontains=keyword) | Q(goods__name__icontains=keyword)
        )
    return qs


def _batch_reconcile_items(rows: list) -> list:
    items = []
    for row in rows:
        diff = row.diff_quantity
        items.append(
            {
                'warehouse_id': str(row.warehouse_id),
                'warehouse_name': row.warehouse.name,
                'goods_id': str(row.goods_id),
                'goods_number': row.goods.number,
                'goods_name': row.goods.name,
                'inventory_quantity': str(row.total_quantity),
                'batch_quantity': str(row.batch_quantity),
                'diff_quantity': str(diff),
                'status': 'gap' if diff > 0 else ('extra' if diff < 0 else 'ok'),
            }
        )
    return items


@router.get("/batch-stock/reconcile", summary="批次库存对账（批次余量 vs 仓级库存）")
def reconcile_batch_stock(
    request,
    warehouse_id: Optional[str] = None,
    keyword: Optional[str] = None,
    only_diff: bool = True,
    page: int = 1,
    page_size: int = 50,
):
    """S38：批次余量 Σ 与仓级 Inventory 对账。

    只比对**存在批次行**的「仓库+商品」：批次管理商品若某次出入库未带批次，
    Σ remain_quantity 会少于账面，形成「批次缺口」，与库位未分位同理。
    """
    base = _batch_reconcile_qs(warehouse_id, keyword)
    total_rows = base.count()
    diff_rows = base.exclude(diff_quantity=0).count()
    gap = base.filter(diff_quantity__gt=0).aggregate(s=Sum('diff_quantity'))['s'] or Decimal('0')
    extra = base.filter(diff_quantity__lt=0).aggregate(s=Sum('diff_quantity'))['s'] or Decimal('0')

    page = max(1, page)
    page_size = max(1, min(page_size, 200))
    rows_qs = base.exclude(diff_quantity=0) if only_diff else base
    rows = list(
        rows_qs.order_by('-diff_quantity', 'warehouse_id', 'goods__number')[
            (page - 1) * page_size : page * page_size
        ]
    )

    items = _batch_reconcile_items(rows)

    return response_success(
        data={
            'items': items,
            'total': diff_rows if only_diff else total_rows,
            'page': page,
            'page_size': page_size,
            'summary': {
                'total_rows': total_rows,
                'diff_rows': diff_rows,
                'gap_total': str(gap),
                'extra_total': str(extra),
            },
        }
    )


@router.get("/batch-stock/reconcile/export", summary="批次库存对账导出 CSV")
def export_batch_reconcile(
    request,
    warehouse_id: Optional[str] = None,
    keyword: Optional[str] = None,
    only_diff: bool = True,
):
    """S39：批次对账导出（与列表同口径）。"""
    base = _batch_reconcile_qs(warehouse_id, keyword)
    rows_qs = base.exclude(diff_quantity=0) if only_diff else base
    rows = list(
        rows_qs.order_by('-diff_quantity', 'warehouse_id', 'goods__number')[
            :RECONCILE_EXPORT_LIMIT
        ]
    )
    items = _batch_reconcile_items(rows)
    label = {'gap': '批次缺口', 'extra': '批次多出', 'ok': '一致'}
    return _csv_response(
        'batch-reconcile.csv',
        ['仓库', '商品编号', '商品名称', '账面库存', '批次合计', '差异', '状态'],
        [
            [
                item['warehouse_name'],
                item['goods_number'],
                item['goods_name'],
                _fmt_num(item['inventory_quantity']),
                _fmt_num(item['batch_quantity']),
                _fmt_num(item['diff_quantity']),
                label.get(item['status'], item['status']),
            ]
            for item in items
        ],
    )


def _negative_stock_data(warehouse_id: Optional[str] = None, limit: int = 200) -> dict:
    inv_qs = Inventory.objects.filter(is_deleted=False, total_quantity__lt=0)
    batch_qs = Batch.objects.filter(is_deleted=False, remain_quantity__lt=0)
    if warehouse_id:
        inv_qs = inv_qs.filter(warehouse_id=warehouse_id)
        batch_qs = batch_qs.filter(warehouse_id=warehouse_id)

    inventory_rows = [
        {
            'warehouse_id': str(inv.warehouse_id),
            'warehouse_name': inv.warehouse.name,
            'goods_id': str(inv.goods_id),
            'goods_number': inv.goods.number,
            'goods_name': inv.goods.name,
            'quantity': str(inv.total_quantity),
        }
        for inv in inv_qs.select_related('warehouse', 'goods').order_by('total_quantity')[:limit]
    ]
    batch_rows = [
        {
            'warehouse_id': str(b.warehouse_id),
            'warehouse_name': b.warehouse.name,
            'goods_id': str(b.goods_id),
            'goods_number': b.goods.number,
            'goods_name': b.goods.name,
            'batch_number': b.number,
            'quantity': str(b.remain_quantity),
        }
        for b in batch_qs.select_related('warehouse', 'goods').order_by('remain_quantity')[:limit]
    ]
    return {
        'inventory': inventory_rows,
        'batches': batch_rows,
        'summary': {
            'inventory_count': inv_qs.count(),
            'batch_count': batch_qs.count(),
        },
    }


@router.get("/inventory/negative", summary="负库存巡检（主库存 / 批次）")
def list_negative_stock(request, warehouse_id: Optional[str] = None, limit: int = 200):
    """S38：主库存或批次余量为负的清单。

    主库存有强校验，正常应为空；一旦出现说明有绕过校验的写入路径。
    批次负数是批次扣减与主库存扣减顺序不一致的信号。
    """
    return response_success(data=_negative_stock_data(warehouse_id, limit))


@router.get("/inventory/negative/export", summary="负库存巡检导出 CSV")
def export_negative_stock(request, warehouse_id: Optional[str] = None):
    """S39：负库存导出（主库存与批次合并为一张表，用「类型」区分）。"""
    data = _negative_stock_data(warehouse_id, RECONCILE_EXPORT_LIMIT)
    rows = [
        [
            '主库存',
            r['warehouse_name'],
            r['goods_number'],
            r['goods_name'],
            '',
            _fmt_num(r['quantity']),
        ]
        for r in data['inventory']
    ] + [
        [
            '批次',
            r['warehouse_name'],
            r['goods_number'],
            r['goods_name'],
            r['batch_number'],
            _fmt_num(r['quantity']),
        ]
        for r in data['batches']
    ]
    return _csv_response(
        'negative-stock.csv',
        ['类型', '仓库', '商品编号', '商品名称', '批次', '数量'],
        rows,
    )


# ---------- S40：对账快照 ----------


class SnapshotIn(Schema):
    scope: str = 'location'
    warehouse_id: Optional[str] = None
    note: Optional[str] = None


@router.post("/reconcile/snapshots", summary="采集对账快照")
def create_reconcile_snapshot(request, data: SnapshotIn):
    from core.erp.reconcile_snapshot_service import capture_snapshot

    user = getattr(request, 'auth', None)
    return response_success(
        data=capture_snapshot(data.scope, data.warehouse_id, user, data.note)
    )


@router.get("/reconcile/snapshots", summary="对账快照列表")
def list_reconcile_snapshots(
    request,
    scope: Optional[str] = None,
    warehouse_id: Optional[str] = None,
    limit: int = 50,
):
    from core.erp.reconcile_snapshot_service import list_snapshots

    return response_success(data={'items': list_snapshots(scope, warehouse_id, limit)})


@router.get("/reconcile/snapshots/trend", summary="对账差异趋势")
def reconcile_snapshot_trend(
    request,
    scope: str = 'location',
    warehouse_id: Optional[str] = None,
    limit: int = 12,
):
    from core.erp.reconcile_snapshot_service import snapshot_trend

    return response_success(data=snapshot_trend(scope, warehouse_id, limit))
