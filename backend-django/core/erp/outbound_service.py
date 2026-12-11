# -*- coding: utf-8 -*-
"""出库扣库存统一逻辑：服务跳过；套餐按 BOM 展开物料出库。"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Callable, List, Optional, Tuple

from django.shortcuts import get_object_or_404

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.bom_service import get_active_bom_for_product
from core.erp.cost_service import apply_inbound_cost, get_outbound_unit_cost
from core.erp.goods_model import Goods, Inventory
from core.erp.stock_flow_model import StockFlow
from core.erp.manufacture_model import Bom, BomItem
from core.erp.money_utils import to_money
from core.erp.stock_flow_service import StockFlowService


def _qty(value) -> Decimal:
    return to_money(value, '0.0001')


def _with_loss(qty_per: Decimal, loss_rate: Decimal) -> Decimal:
    rate = to_money(loss_rate or 0, '0.01')
    return _qty(qty_per * (Decimal('1') + rate / Decimal('100')))


@dataclass
class OutboundAllocation:
    """
    出库实际占用的一个批次（未启用批次管理时 batch_* 全为 None）。

    调拨等业务必须把它带到入库侧：出库侧按 FEFO 拆成了 TB-001/-4、TB-002/-3，
    入库侧若只按整行数量入库，目标仓就只剩一个汇总批次，批次号、生产日期、
    效期全部丢失，追溯链就此断裂。
    """

    goods: Goods
    quantity: Decimal
    unit_price: Decimal = Decimal('0')
    batch_id: Optional[str] = None
    batch_number: Optional[str] = None
    production_date: Optional[date] = None
    expiration_date: Optional[date] = None
    supplier_batch_no: Optional[str] = None


@dataclass
class OutboundApplyResult:
    """单行出库结果。"""

    skipped: bool = False
    cost_total: Decimal = Decimal('0')
    qty_total: Decimal = Decimal('0')
    allocations: List[OutboundAllocation] = field(default_factory=list)

    @property
    def unit_cost(self) -> Optional[Decimal]:
        if self.skipped or self.qty_total <= 0:
            return None
        return (self.cost_total / self.qty_total).quantize(Decimal('0.0001'))


def get_goods_type(goods: Goods) -> str:
    return getattr(goods, 'goods_type', None) or Goods.GoodsType.PHYSICAL


def expand_outbound_requirements(
    goods: Goods,
    quantity,
    *,
    preferred_batch_id: Optional[str] = None,
    _depth: int = 0,
) -> List[Tuple[Goods, Decimal, Optional[str]]]:
    """
    将单据行展开为实际需要扣库存的物料清单。
    - service: 返回空（不出库）
    - package: 按启用 BOM 展开子件（含损耗）
    - physical: 原商品本身
    """
    if _depth > 5:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'套餐 {goods.name} BOM 嵌套过深，请检查配置',
        )

    qty = _qty(quantity)
    if qty <= 0:
        return []

    gtype = get_goods_type(goods)
    if gtype == Goods.GoodsType.SERVICE:
        return []

    if gtype == Goods.GoodsType.PACKAGE:
        # S30：套餐展开按生命周期解析（已发布且在生效期内）
        bom = get_active_bom_for_product(str(goods.id))
        if not bom:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f'套餐「{goods.name}」未配置启用 BOM，无法出库',
            )
        items = list(
            BomItem.objects.filter(bom=bom).select_related('material').order_by('sort')
        )
        if not items:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f'套餐「{goods.name}」的 BOM 无明细，无法出库',
            )

        expanded: List[Tuple[Goods, Decimal, Optional[str]]] = []
        for item in items:
            material = item.material
            need = _qty(_with_loss(_qty(item.qty_per), _qty(item.loss_rate)) * qty)
            if need <= 0:
                continue
            mat_type = get_goods_type(material)
            if mat_type == Goods.GoodsType.SERVICE:
                continue
            if mat_type == Goods.GoodsType.PACKAGE:
                expanded.extend(
                    expand_outbound_requirements(material, need, _depth=_depth + 1)
                )
            else:
                expanded.append((material, need, None))
        return _merge_requirements(expanded)

    return [(goods, qty, preferred_batch_id)]


def _merge_requirements(
    rows: List[Tuple[Goods, Decimal, Optional[str]]],
) -> List[Tuple[Goods, Decimal, Optional[str]]]:
    merged: dict[str, Tuple[Goods, Decimal, Optional[str]]] = {}
    for goods, qty, batch_id in rows:
        key = str(goods.id)
        if key in merged:
            g, prev_qty, prev_batch = merged[key]
            merged[key] = (g, prev_qty + qty, prev_batch or batch_id)
        else:
            merged[key] = (goods, qty, batch_id)
    return list(merged.values())


def apply_outbound_line(
    *,
    warehouse_id,
    goods: Goods,
    quantity,
    business_type: str,
    order_type: str,
    order_id: str,
    order_number: str,
    flow_date: datetime,
    price=None,
    preferred_batch_id: Optional[str] = None,
    use_cost_as_price: bool = False,
    allocation_hook: Optional[Callable[[OutboundAllocation], None]] = None,
    location_id: Optional[str] = None,
    flow_key: Optional[str] = None,
) -> OutboundApplyResult:
    """
    按商品类型执行出库扣库存并写流水。
    use_cost_as_price=True 时流水单价用出库成本（销售出库）；否则用传入 price（其他出库）。

    flow_key：S118/审计#05 跨系统幂等键。传入时先查已有流水，命中即整行
    跳过（不扣库存不写流水）——必须在扣库存**之前**判定，否则重试仍双扣。

    allocation_hook：每占用一个批次并写完流水后回调，供调拨这类「出库后要按同一批次
    立刻入库」的场景逐批配对，避免先出完再入导致流水无法按批次一一对应。
    """
    # S118：幂等判定在扣库存之前（键已在库 → 整行回放跳过）
    if flow_key and StockFlow.objects.filter(flow_key=flow_key, is_deleted=False).exists():
        return OutboundApplyResult(skipped=True)

    requirements = expand_outbound_requirements(
        goods, quantity, preferred_batch_id=preferred_batch_id
    )
    if not requirements:
        return OutboundApplyResult(skipped=True)

    line_cost_total = Decimal('0')
    line_qty_total = Decimal('0')
    line_allocations: List[OutboundAllocation] = []
    parent_qty = _qty(quantity)

    for mat, need_qty, batch_id in requirements:
        inventory = get_object_or_404(
            Inventory,
            warehouse_id=warehouse_id,
            goods_id=mat.id,
        )
        inventory.total_quantity = _qty(inventory.total_quantity) - need_qty
        if inventory.total_quantity < 0:
            raise_business_error(
                ErrorCode.ERP_STOCK_INSUFFICIENT,
                f'商品 {mat.name} 库存不足',
            )
        inventory.has_stock = inventory.total_quantity > 0
        inventory.save()

        allocations = []
        if mat.enable_batch_control:
            try:
                allocations = StockFlowService.ensure_out_batches(
                    warehouse_id=warehouse_id,
                    goods=mat,
                    quantity=float(need_qty),
                    batch_id=batch_id,
                )
            except ValueError as e:
                if str(e) == 'NO_BATCH_WITH_ENOUGH_STOCK':
                    raise_business_error(
                        ErrorCode.ERP_BATCH_NOT_ENOUGH,
                        f'商品 {mat.name} 未找到库存足够的批次，请手动选择批次或拆分出库数量',
                    )
                raise

            for batch, allocated_quantity in allocations:
                batch.quantity_out = _qty(batch.quantity_out) + _qty(allocated_quantity)
                if _qty(batch.total_quantity) - _qty(batch.quantity_out) < 0:
                    raise_business_error(
                        ErrorCode.ERP_BATCH_STOCK_INSUFFICIENT,
                        f'批次 {batch.number} 库存不足',
                    )
                batch.save()

                unit_cost = get_outbound_unit_cost(inventory, batch)
                flow_price = unit_cost if use_cost_as_price else (price if price is not None else unit_cost)
                line_cost_total += unit_cost * _qty(allocated_quantity)
                line_qty_total += _qty(allocated_quantity)

                remark = None
                if get_goods_type(goods) == Goods.GoodsType.PACKAGE and str(mat.id) != str(goods.id):
                    remark = f'套餐出库展开自 {goods.number} {goods.name}'

                StockFlowService.create_flow(
                    warehouse_id=warehouse_id,
                    goods_id=str(mat.id),
                    business_type=business_type,
                    order_type=order_type,
                    order_id=str(order_id),
                    order_number=order_number,
                    change_quantity=-float(allocated_quantity),
                    price=flow_price,
                    batch_id=str(batch.id),
                    flow_date=flow_date,
                    remark=remark,
                    location_id=location_id,
                    flow_key=f'{flow_key}:b{batch.id}' if flow_key else None,
                )
                line_allocations.append(
                    OutboundAllocation(
                        goods=mat,
                        quantity=_qty(allocated_quantity),
                        unit_price=flow_price,
                        batch_id=str(batch.id),
                        batch_number=batch.number,
                        production_date=batch.production_date,
                        expiration_date=batch.expiration_date,
                        supplier_batch_no=batch.supplier_batch_no,
                    )
                )
                if allocation_hook:
                    allocation_hook(line_allocations[-1])
        else:
            unit_cost = get_outbound_unit_cost(inventory)
            flow_price = unit_cost if use_cost_as_price else (price if price is not None else unit_cost)
            line_cost_total += unit_cost * need_qty
            line_qty_total += need_qty

            remark = None
            if get_goods_type(goods) == Goods.GoodsType.PACKAGE and str(mat.id) != str(goods.id):
                remark = f'套餐出库展开自 {goods.number} {goods.name}'

            StockFlowService.create_flow(
                warehouse_id=warehouse_id,
                goods_id=str(mat.id),
                business_type=business_type,
                order_type=order_type,
                order_id=str(order_id),
                order_number=order_number,
                change_quantity=-float(need_qty),
                price=flow_price,
                batch_id=None,
                flow_date=flow_date,
                remark=remark,
                location_id=location_id,
                flow_key=flow_key,
            )
            line_allocations.append(
                OutboundAllocation(
                    goods=mat,
                    quantity=_qty(need_qty),
                    unit_price=flow_price,
                )
            )
            if allocation_hook:
                allocation_hook(line_allocations[-1])

    # 成本按套餐/原商品行数量分摊，便于回写行成本
    return OutboundApplyResult(
        skipped=False,
        cost_total=line_cost_total,
        qty_total=parent_qty if parent_qty > 0 else line_qty_total,
        allocations=line_allocations,
    )


@dataclass
class InboundApplyResult:
    """单行入库结果。"""

    skipped: bool = False
    cost_total: Decimal = Decimal('0')
    qty_total: Decimal = Decimal('0')


def _allocate_inbound_prices(
    *,
    warehouse_id,
    requirements: List[Tuple[Goods, Decimal, Optional[str]]],
    total_amount: Decimal,
) -> List[Tuple[Goods, Decimal, Optional[str], Decimal]]:
    """
    将套餐行金额分摊到 BOM 物料：优先按「数量 × 当前库存成本」加权，成本为 0 时按数量。
    返回 (goods, qty, batch_id, unit_price)。
    """
    if not requirements:
        return []

    weights: List[Decimal] = []
    for mat, need, _batch in requirements:
        inv = Inventory.objects.filter(
            warehouse_id=warehouse_id, goods_id=mat.id, is_deleted=False
        ).first()
        unit_cost = to_money(getattr(inv, 'unit_cost', 0) or 0, '0.0001') if inv else Decimal('0')
        weight_unit = unit_cost if unit_cost > 0 else Decimal('1')
        weights.append(_qty(need) * weight_unit)

    weight_sum = sum(weights) or Decimal('1')
    priced: List[Tuple[Goods, Decimal, Optional[str], Decimal]] = []
    for (mat, need, batch_id), weight in zip(requirements, weights):
        allocated = (total_amount * weight / weight_sum) if total_amount else Decimal('0')
        unit_price = (allocated / need) if need > 0 else Decimal('0')
        priced.append((mat, need, batch_id, to_money(unit_price, '0.0001')))
    return priced


def apply_inbound_line(
    *,
    warehouse_id,
    goods: Goods,
    quantity,
    business_type: str,
    order_type: str,
    order_id: str,
    order_number: str,
    flow_date: datetime,
    unit_price=None,
    preferred_batch_id: Optional[str] = None,
    production_date=None,
    batch_number: Optional[str] = None,
    supplier_batch_no: Optional[str] = None,
    expiration_date=None,
    sync_item_batch=None,
    location_id: Optional[str] = None,
    flow_key: Optional[str] = None,
) -> InboundApplyResult:
    """
    按商品类型执行入库加库存并写流水。
    - service: 跳过
    - package: 按启用 BOM 展开子件入库（金额分摊到物料）
    - physical: 原商品本身
    flow_key：S118/审计#05 跨系统幂等键（同 apply_outbound_line，在加库存前判定）。
    sync_item_batch: 可选回调 (batch) -> None，用于回写单据行 batch（仅非套餐展开时有意义）
    """
    if flow_key and StockFlow.objects.filter(flow_key=flow_key, is_deleted=False).exists():
        return InboundApplyResult(skipped=True)

    requirements = expand_outbound_requirements(
        goods, quantity, preferred_batch_id=preferred_batch_id
    )
    if not requirements:
        return InboundApplyResult(skipped=True)

    parent_qty = _qty(quantity)
    line_price = to_money(unit_price or 0, '0.0001')
    total_amount = to_money(line_price * parent_qty, '0.01') if parent_qty > 0 else Decimal('0')
    priced_rows = _allocate_inbound_prices(
        warehouse_id=warehouse_id,
        requirements=requirements,
        total_amount=total_amount,
    )

    is_package = get_goods_type(goods) == Goods.GoodsType.PACKAGE
    cost_total = Decimal('0')
    qty_total = Decimal('0')

    for mat, need_qty, batch_hint, mat_price in priced_rows:
        inventory, _ = Inventory.objects.get_or_create(
            warehouse_id=warehouse_id,
            goods_id=mat.id,
            defaults={'total_quantity': 0, 'initial_quantity': 0},
        )
        qty_before = float(inventory.total_quantity or 0)
        inventory.total_quantity = _qty(inventory.total_quantity) + need_qty
        inventory.has_stock = inventory.total_quantity > 0
        inventory.save()

        batch = None
        batch_qty_before = None
        if mat.enable_batch_control:
            if batch_hint:
                from core.erp.goods_model import Batch

                existing = Batch.objects.filter(id=batch_hint).first()
                batch_qty_before = float(existing.remain_quantity or 0) if existing else 0.0
            batch = StockFlowService.ensure_in_batch(
                warehouse_id=warehouse_id,
                goods=mat,
                inventory=inventory,
                quantity=float(need_qty),
                order_number=order_number,
                production_date=production_date,
                batch_number=batch_number if (not is_package and batch_hint is None) else (
                    batch_number if not is_package else None
                ),
                supplier_batch_no=supplier_batch_no if not is_package else None,
                expiration_date=expiration_date if not is_package else None,
                batch_id=batch_hint,
            )
            if batch and batch_hint and batch_qty_before is not None:
                # ensure_in_batch 传入 batch_id 时不累加数量，这里补齐
                batch.total_quantity = float(batch.total_quantity or 0) + float(need_qty)
                batch.initial_quantity = float(batch.initial_quantity or 0) + float(need_qty)
                batch.save()
            if (
                not is_package
                and sync_item_batch
                and batch
                and (not batch_hint or str(batch_hint) != str(batch.id))
            ):
                sync_item_batch(batch)

        apply_inbound_cost(
            inventory=inventory,
            inbound_qty=float(need_qty),
            unit_price=mat_price,
            qty_before=qty_before,
            batch=batch,
            batch_qty_before=batch_qty_before if batch_qty_before is not None else (
                float(batch.remain_quantity or 0) - float(need_qty) if batch else None
            ),
        )

        remark = None
        if is_package and str(mat.id) != str(goods.id):
            remark = f'套餐入库展开自 {goods.number} {goods.name}'

        StockFlowService.create_flow(
            warehouse_id=warehouse_id,
            goods_id=str(mat.id),
            business_type=business_type,
            order_type=order_type,
            order_id=str(order_id),
            order_number=order_number,
            change_quantity=float(need_qty),
            price=mat_price,
            batch_id=str(batch.id) if batch else None,
            flow_date=flow_date,
            remark=remark,
            location_id=location_id,
            flow_key=f'{flow_key}:b{batch.id}' if (flow_key and batch) else flow_key,
        )
        cost_total += mat_price * need_qty
        qty_total += need_qty

    return InboundApplyResult(
        skipped=False,
        cost_total=cost_total,
        qty_total=parent_qty if parent_qty > 0 else qty_total,
    )
