# -*- coding: utf-8 -*-
"""
ERP 存货成本服务 - 移动加权平均
"""
from decimal import Decimal

from core.erp.goods_model import Batch, Inventory
from core.erp.money_utils import to_money


def _money(value, places: str = '0.0001') -> Decimal:
    return to_money(value, places)


def get_outbound_unit_cost(inventory: Inventory, batch: Batch | None = None) -> Decimal:
    """出库取成本：优先批次成本，否则库存移动平均成本。"""
    if batch is not None and batch.unit_cost is not None:
        return _money(batch.unit_cost)
    return _money(getattr(inventory, 'unit_cost', 0))


def resolve_sales_return_unit_cost(
    *,
    inventory: Inventory,
    goods_id,
    batch: Batch | None = None,
    sales_out=None,
) -> Decimal:
    """
    销售退货入库成本：优先原出库行 cost_price，否则当前库存/批次成本。
    """
    if sales_out is not None:
        from core.erp.sales_model import SalesOutItem

        sales_out_id = sales_out.id if hasattr(sales_out, 'id') else sales_out
        qs = SalesOutItem.objects.filter(
            sales_out_id=sales_out_id,
            goods_id=goods_id,
            is_deleted=False,
        )
        if batch is not None:
            matched = qs.filter(batch_id=batch.id, cost_price__isnull=False).first()
            if matched:
                return _money(matched.cost_price)
        matched = qs.filter(cost_price__isnull=False).order_by('-sys_create_datetime').first()
        if matched:
            return _money(matched.cost_price)
    return get_outbound_unit_cost(inventory, batch)


def apply_inbound_cost(
    *,
    inventory: Inventory,
    inbound_qty: float,
    unit_price,
    qty_before: float | None = None,
    batch: Batch | None = None,
    batch_qty_before: float | None = None,
) -> Decimal:
    """
    入库后按移动加权平均更新库存/批次成本。
    qty_before: 入库前库存数量；若库存已先加量，请显式传入入库前数量。
    """
    inbound = float(inbound_qty or 0)
    price = _money(unit_price)
    if inbound <= 0:
        return _money(getattr(inventory, 'unit_cost', 0))

    before = float(qty_before) if qty_before is not None else max(
        float(inventory.total_quantity or 0) - inbound,
        0.0,
    )
    old_cost = _money(getattr(inventory, 'unit_cost', 0))

    if before <= 0:
        new_cost = price
    else:
        new_cost = (
            old_cost * Decimal(str(before)) + price * Decimal(str(inbound))
        ) / Decimal(str(before + inbound))
        new_cost = _money(new_cost)

    inventory.unit_cost = new_cost
    inventory.save(update_fields=['unit_cost', 'sys_update_datetime'])

    if batch is not None:
        b_before = float(batch_qty_before) if batch_qty_before is not None else max(
            float(batch.remain_quantity or 0) - inbound,
            0.0,
        )
        b_old = _money(getattr(batch, 'unit_cost', 0))
        if b_before <= 0:
            b_new = price
        else:
            b_new = (
                b_old * Decimal(str(b_before)) + price * Decimal(str(inbound))
            ) / Decimal(str(b_before + inbound))
            b_new = _money(b_new)
        batch.unit_cost = b_new
        batch.save(update_fields=['unit_cost', 'sys_update_datetime'])

    return new_cost
