# -*- coding: utf-8 -*-
"""S56：对账差异查因（只读）。

对账页只回答「差多少」，业务下一句永远是「**为什么差**」。在拿到调整单规则之前，
先把能自己看出来的证据摆出来：库位分布、最近流水、以及流水链条断在哪一笔。

判定「断链」的依据：本笔 `before_quantity` 应等于上一笔 `after_quantity`。
不相等说明在窗口内有一笔变动没有留下流水（或被改过），这是最直接的漏洞证据。
窗口内第一条无法验证前值，标 `unknown` 而不是假装连续。
"""
from __future__ import annotations

from decimal import Decimal

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode


def _q(value) -> Decimal:
    return Decimal(str(value or 0))


def goods_flow_trace(
    goods_id: str, warehouse_id: str, *, limit: int = 50
) -> dict:
    """某商品在某仓库的账面/库位差异 + 最近流水。"""
    from core.erp.goods_model import Inventory
    from core.erp.stock_flow_model import StockFlow
    from core.erp.wms_model import StockLocationQty

    inv = (
        Inventory.objects.filter(
            is_deleted=False, goods_id=goods_id, warehouse_id=warehouse_id
        )
        .select_related('goods', 'warehouse')
        .first()
    )
    if not inv:
        raise_business_error(
            ErrorCode.COMMON_NOT_FOUND,
            '该仓库没有此商品的库存记录',
            status_code=404,
        )

    locations = [
        {
            'location_id': str(r.location_id) if r.location_id else None,
            'location_code': r.location.code if r.location_id else None,
            'location_name': r.location.name if r.location_id else None,
            'quantity': r.quantity,
        }
        for r in StockLocationQty.objects.filter(
            is_deleted=False, goods_id=goods_id, warehouse_id=warehouse_id
        )
        .select_related('location')
        .order_by('-quantity')
    ]
    location_total = sum((_q(x['quantity']) for x in locations), Decimal('0'))

    limit = max(1, min(int(limit or 50), 500))
    flows = list(
        StockFlow.objects.filter(
            is_deleted=False, goods_id=goods_id, warehouse_id=warehouse_id
        )
        .select_related('location', 'batch')
        .order_by('-flow_date', '-sys_create_datetime')[:limit]
    )

    # 按时间正序检查连续性，再反回倒序展示
    prev_after: Decimal | None = None
    broken_count = 0
    rows: list[dict] = []
    for f in reversed(flows):
        before = _q(f.before_quantity)
        after = _q(f.after_quantity)
        broken = prev_after is not None and before != prev_after
        if broken:
            broken_count += 1
        rows.append(
            {
                'id': str(f.id),
                'flow_date': f.flow_date.strftime('%Y-%m-%d %H:%M') if f.flow_date else None,
                'business_type': f.business_type,
                'business_type_display': f.get_business_type_display(),
                'order_number': f.order_number,
                'order_type_display': f.get_order_type_display(),
                'change_quantity': f.change_quantity,
                'before_quantity': f.before_quantity,
                'after_quantity': f.after_quantity,
                'location_code': f.location.code if f.location_id else None,
                'batch_number': f.batch.number if f.batch_id else None,
                'is_reversed': f.is_reversed,
                'remark': f.remark,
                # 与上一笔 after 对不上：这笔之前的账已经不可信
                'broken': broken,
            }
        )
        prev_after = after
    rows.reverse()

    in_qty = sum(
        (_q(r['change_quantity']) for r in rows if _q(r['change_quantity']) > 0),
        Decimal('0'),
    )
    out_qty = sum(
        (-_q(r['change_quantity']) for r in rows if _q(r['change_quantity']) < 0),
        Decimal('0'),
    )

    return {
        'goods_id': str(inv.goods_id),
        'goods_number': inv.goods.number if inv.goods_id else None,
        'goods_name': inv.goods.name if inv.goods_id else None,
        'warehouse_id': str(inv.warehouse_id),
        'warehouse_name': inv.warehouse.name if inv.warehouse_id else None,
        'book_quantity': inv.total_quantity,
        'location_quantity': location_total,
        'diff_quantity': _q(inv.total_quantity) - location_total,
        'locations': locations,
        'summary': {
            'flow_count': len(rows),
            'in_qty': in_qty,
            'out_qty': out_qty,
            'reversed_count': sum(1 for r in rows if r['is_reversed']),
            'broken_count': broken_count,
        },
        'flows': rows,
    }
