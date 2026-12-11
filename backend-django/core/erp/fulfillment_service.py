# -*- coding: utf-8 -*-
"""
ERP 采购/销售履约服务（分批入出库、超收超发拦截、订单自动关单）
"""
from collections import defaultdict
from decimal import Decimal
import logging

from django.db import transaction
from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.money_utils import calc_line_amounts, to_qty
from core.erp.purchase_model import (
    PurchaseIn,
    PurchaseInItem,
    PurchaseOrder,
    PurchaseReturnItem,
)
from core.erp.sales_model import SalesOrder, SalesOut, SalesOutItem, SalesReturnItem

logger = logging.getLogger(__name__)


FULFILLED_IN_STATUSES = ('approved', 'completed')
# 自动生成草稿/待审出入库时，需把未取消单据的数量也算作已占用，避免重复生成
RESERVED_STOCK_STATUSES = ('draft', 'pending', 'approved', 'completed')
QTY_EPS = 1e-9

OUT_STATUS_LABELS = {
    'none': '未出库',
    'partial': '部分出库',
    'full': '全部出库',
}
IN_STATUS_LABELS = {
    'none': '未入库',
    'partial': '部分入库',
    'full': '全部入库',
}
RETURN_STATUS_LABELS = {
    'none': '未退货',
    'partial': '部分退货',
    'full': '全部退货',
}


def _qty(value) -> float:
    return float(value or 0)


def _received_maps(
    order_id: str,
    exclude_purchase_in_id: str | None = None,
    *,
    statuses=FULFILLED_IN_STATUSES,
):
    """统计订单已入库数量：优先按订单行，兼容仅按商品汇总的历史数据。"""
    qs = PurchaseInItem.objects.filter(
        purchase_in__purchase_order_id=order_id,
        purchase_in__status__in=statuses,
        purchase_in__is_deleted=False,
        is_deleted=False,
    )
    if exclude_purchase_in_id:
        qs = qs.exclude(purchase_in_id=exclude_purchase_in_id)

    by_order_item: dict[str, float] = defaultdict(float)
    by_goods_legacy: dict[str, float] = defaultdict(float)

    for item in qs.only('quantity', 'goods_id', 'purchase_order_item_id'):
        qty = _qty(item.quantity)
        if item.purchase_order_item_id:
            by_order_item[str(item.purchase_order_item_id)] += qty
        else:
            by_goods_legacy[str(item.goods_id)] += qty

    return by_order_item, by_goods_legacy


def get_purchase_order_fulfillment(order_id: str, exclude_purchase_in_id: str | None = None) -> dict:
    order = PurchaseOrder.objects.prefetch_related('items__goods', 'items__unit').filter(id=order_id).first()
    if not order:
        raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, "未找到采购订单", status_code=404)

    by_order_item, by_goods_legacy = _received_maps(order_id, exclude_purchase_in_id)
    legacy_remaining = dict(by_goods_legacy)
    returned_by_goods = _purchase_returned_maps(order_id)
    returned_remaining = dict(returned_by_goods)

    lines = []
    for line in order.items.all():
        ordered = _qty(line.quantity)
        received = by_order_item.get(str(line.id), 0.0)
        # 历史入库未挂订单行时，按同商品顺序扣减
        if legacy_remaining.get(str(line.goods_id), 0) > 0:
            take = min(legacy_remaining[str(line.goods_id)], max(ordered - received, 0))
            received += take
            legacy_remaining[str(line.goods_id)] -= take

        returned = 0.0
        if returned_remaining.get(str(line.goods_id), 0) > 0 and received > QTY_EPS:
            take_ret = min(returned_remaining[str(line.goods_id)], received)
            returned = take_ret
            returned_remaining[str(line.goods_id)] -= take_ret

        remaining = max(ordered - received, 0.0)
        lines.append({
            'purchase_order_item_id': str(line.id),
            'goods_id': str(line.goods_id),
            'goods_name': line.goods.name if line.goods else None,
            'goods_number': line.goods.number if line.goods else None,
            'goods_specification': getattr(line.goods, 'spec', None) if line.goods else None,
            'unit_id': str(line.unit_id) if line.unit_id else None,
            'unit_name': line.unit.name if line.unit else None,
            'ordered_quantity': ordered,
            'received_quantity': received,
            'returned_quantity': returned,
            'remaining_quantity': remaining,
            'price': line.price,
            'discount_rate': line.discount_rate,
            'tax_rate': line.tax_rate,
            'tax_profile_id': str(line.tax_profile_id) if getattr(line, 'tax_profile_id', None) else None,
            'price_includes_tax': bool(line.tax_profile.price_includes_tax) if getattr(line, 'tax_profile_id', None) else False,
            'remark': line.remark,
        })

    ordered_total = sum(item['ordered_quantity'] for item in lines)
    received_total = sum(item['received_quantity'] for item in lines)
    returned_total = sum(item['returned_quantity'] for item in lines)
    returned_total += sum(returned_remaining.values())

    fully_received = all(item['remaining_quantity'] <= QTY_EPS for item in lines) and len(lines) > 0
    any_received = any(item['received_quantity'] > QTY_EPS for item in lines)
    summary = _receive_return_statuses(ordered_total, received_total, returned_total)
    if fully_received:
        summary['in_status'] = 'full'
    elif any_received:
        summary['in_status'] = 'partial'
    else:
        summary['in_status'] = 'none'
    summary['in_status_label'] = IN_STATUS_LABELS[summary['in_status']]

    return {
        'purchase_order_id': str(order.id),
        'number': order.number,
        'supplier_id': str(order.supplier_id) if order.supplier_id else None,
        'warehouse_id': str(order.warehouse_id) if order.warehouse_id else None,
        'status': order.status,
        'fully_received': fully_received,
        'any_received': any_received,
        'fully_returned': summary['return_status'] == 'full',
        'any_returned': summary['return_status'] != 'none',
        **summary,
        'items': lines,
    }


def validate_purchase_in_against_order(
    purchase_order_id: str,
    items,
    exclude_purchase_in_id: str | None = None,
):
    """校验入库数量不超过订单剩余可入数量。"""
    if not purchase_order_id:
        return

    fulfillment = get_purchase_order_fulfillment(purchase_order_id, exclude_purchase_in_id)
    remaining_by_item = {
        row['purchase_order_item_id']: row['remaining_quantity']
        for row in fulfillment['items']
    }
    remaining_by_goods = defaultdict(float)
    for row in fulfillment['items']:
        remaining_by_goods[row['goods_id']] += row['remaining_quantity']

    pending_by_item: dict[str, float] = defaultdict(float)
    pending_by_goods: dict[str, float] = defaultdict(float)

    for item in items:
        if hasattr(item, 'dict'):
            payload = item.dict()
        elif isinstance(item, dict):
            payload = item
        else:
            payload = {
                'purchase_order_item_id': getattr(item, 'purchase_order_item_id', None),
                'goods_id': str(getattr(item, 'goods_id', '')),
                'quantity': getattr(item, 'quantity', 0),
            }

        qty = _qty(payload.get('quantity'))
        order_item_id = payload.get('purchase_order_item_id')
        goods_id = str(payload.get('goods_id') or '')

        if order_item_id:
            order_item_id = str(order_item_id)
            if order_item_id not in remaining_by_item:
                raise_business_error(
                    ErrorCode.ERP_OVER_FULFILL,
                    f"入库明细关联的订单行不存在或不属于该采购订单",
                    data={"purchase_order_item_id": order_item_id},
                )
            pending_by_item[order_item_id] += qty
        else:
            pending_by_goods[goods_id] += qty

    for order_item_id, qty in pending_by_item.items():
        remain = remaining_by_item.get(order_item_id, 0)
        if qty > remain + QTY_EPS:
            line = next(x for x in fulfillment['items'] if x['purchase_order_item_id'] == order_item_id)
            raise_business_error(
                ErrorCode.ERP_OVER_FULFILL,
                f"商品 {line.get('goods_name') or order_item_id} 入库数量 {qty} 超过剩余可入 {remain}",
                data={
                    "purchase_order_item_id": order_item_id,
                    "quantity": qty,
                    "remaining_quantity": remain,
                },
            )

    for goods_id, qty in pending_by_goods.items():
        remain = remaining_by_goods.get(goods_id, 0)
        # 已按订单行占用的剩余要从商品剩余中扣掉
        for order_item_id, item_qty in pending_by_item.items():
            line = next(x for x in fulfillment['items'] if x['purchase_order_item_id'] == order_item_id)
            if line['goods_id'] == goods_id:
                remain = max(remain - item_qty, 0)
        if qty > remain + QTY_EPS:
            raise_business_error(
                ErrorCode.ERP_OVER_FULFILL,
                f"商品入库数量 {qty} 超过剩余可入 {remain}",
                data={"goods_id": goods_id, "quantity": qty, "remaining_quantity": remain},
            )


def sync_purchase_order_fulfillment_status(order_id: str | None):
    """根据已审核入库情况自动推进/回退采购订单状态。"""
    if not order_id:
        return

    order = PurchaseOrder.objects.select_for_update().filter(id=order_id).first()
    if not order or order.status in ('draft', 'pending', 'cancelled'):
        return

    fulfillment = get_purchase_order_fulfillment(str(order.id))
    target = order.status

    if fulfillment['fully_received']:
        target = 'completed'
    elif fulfillment['any_received']:
        target = 'processing'
    elif order.status in ('processing', 'completed'):
        target = 'approved'

    if target != order.status:
        order.status = target
        order.save(update_fields=['status', 'sys_update_datetime'])


def _shipped_maps(
    order_id: str,
    exclude_sales_out_id: str | None = None,
    *,
    statuses=FULFILLED_IN_STATUSES,
):
    """统计订单已出库数量：优先按订单行，兼容仅按商品汇总的历史数据。"""
    qs = SalesOutItem.objects.filter(
        sales_out__sales_order_id=order_id,
        sales_out__status__in=statuses,
        sales_out__is_deleted=False,
        is_deleted=False,
    )
    if exclude_sales_out_id:
        qs = qs.exclude(sales_out_id=exclude_sales_out_id)

    by_order_item: dict[str, float] = defaultdict(float)
    by_goods_legacy: dict[str, float] = defaultdict(float)

    for item in qs.only('quantity', 'goods_id', 'sales_order_item_id'):
        qty = _qty(item.quantity)
        if item.sales_order_item_id:
            by_order_item[str(item.sales_order_item_id)] += qty
        else:
            by_goods_legacy[str(item.goods_id)] += qty

    return by_order_item, by_goods_legacy


def _returned_maps(order_id: str):
    """统计订单关联出库单上的已审核退货数量（按商品）。"""
    qs = SalesReturnItem.objects.filter(
        sales_return__sales_out__sales_order_id=order_id,
        sales_return__status__in=FULFILLED_IN_STATUSES,
        sales_return__is_deleted=False,
        sales_return__sales_out__is_deleted=False,
        is_deleted=False,
    )
    by_goods: dict[str, float] = defaultdict(float)
    for item in qs.only('quantity', 'goods_id'):
        by_goods[str(item.goods_id)] += _qty(item.quantity)
    return by_goods


def _ship_return_statuses(ordered: float, shipped: float, returned: float) -> dict:
    if shipped <= QTY_EPS:
        out_status = 'none'
    elif ordered > QTY_EPS and shipped + QTY_EPS >= ordered:
        out_status = 'full'
    else:
        out_status = 'partial'

    if returned <= QTY_EPS or shipped <= QTY_EPS:
        return_status = 'none'
    elif returned + QTY_EPS >= shipped:
        return_status = 'full'
    else:
        return_status = 'partial'

    return {
        'out_status': out_status,
        'out_status_label': OUT_STATUS_LABELS[out_status],
        'return_status': return_status,
        'return_status_label': RETURN_STATUS_LABELS[return_status],
        'ordered_quantity': ordered,
        'shipped_quantity': shipped,
        'returned_quantity': returned,
    }


def _receive_return_statuses(ordered: float, received: float, returned: float) -> dict:
    if received <= QTY_EPS:
        in_status = 'none'
    elif ordered > QTY_EPS and received + QTY_EPS >= ordered:
        in_status = 'full'
    else:
        in_status = 'partial'

    if returned <= QTY_EPS or received <= QTY_EPS:
        return_status = 'none'
    elif returned + QTY_EPS >= received:
        return_status = 'full'
    else:
        return_status = 'partial'

    return {
        'in_status': in_status,
        'in_status_label': IN_STATUS_LABELS[in_status],
        'return_status': return_status,
        'return_status_label': RETURN_STATUS_LABELS[return_status],
        'ordered_quantity': ordered,
        'received_quantity': received,
        'returned_quantity': returned,
    }


def summarize_sales_order_ship_return(
    ordered_qty: float | None,
    shipped_qty: float | None,
    returned_qty: float | None,
) -> dict:
    """列表用轻量汇总（按总量判断部分/全部）。"""
    return _ship_return_statuses(
        _qty(ordered_qty),
        _qty(shipped_qty),
        _qty(returned_qty),
    )


def summarize_purchase_order_receive_return(
    ordered_qty: float | None,
    received_qty: float | None,
    returned_qty: float | None,
) -> dict:
    """采购订单列表用轻量汇总（按总量判断部分/全部）。"""
    return _receive_return_statuses(
        _qty(ordered_qty),
        _qty(received_qty),
        _qty(returned_qty),
    )


def _purchase_returned_maps(order_id: str):
    """统计订单关联入库单上的已审核退货数量（按商品）。"""
    qs = PurchaseReturnItem.objects.filter(
        purchase_return__purchase_in__purchase_order_id=order_id,
        purchase_return__status__in=FULFILLED_IN_STATUSES,
        purchase_return__is_deleted=False,
        purchase_return__purchase_in__is_deleted=False,
        is_deleted=False,
    )
    by_goods: dict[str, float] = defaultdict(float)
    for item in qs.only('quantity', 'goods_id'):
        by_goods[str(item.goods_id)] += _qty(item.quantity)
    return by_goods


def get_sales_order_fulfillment(order_id: str, exclude_sales_out_id: str | None = None) -> dict:
    order = SalesOrder.objects.prefetch_related('items__goods', 'items__unit').filter(id=order_id).first()
    if not order:
        raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, "未找到销售订单", status_code=404)

    by_order_item, by_goods_legacy = _shipped_maps(order_id, exclude_sales_out_id)
    legacy_remaining = dict(by_goods_legacy)
    returned_by_goods = _returned_maps(order_id)
    returned_remaining = dict(returned_by_goods)

    lines = []
    for line in order.items.all():
        ordered = _qty(line.quantity)
        shipped = by_order_item.get(str(line.id), 0.0)
        if legacy_remaining.get(str(line.goods_id), 0) > 0:
            take = min(legacy_remaining[str(line.goods_id)], max(ordered - shipped, 0))
            shipped += take
            legacy_remaining[str(line.goods_id)] -= take

        returned = 0.0
        if returned_remaining.get(str(line.goods_id), 0) > 0 and shipped > QTY_EPS:
            take_ret = min(returned_remaining[str(line.goods_id)], shipped)
            returned = take_ret
            returned_remaining[str(line.goods_id)] -= take_ret

        remaining = max(ordered - shipped, 0.0)
        lines.append({
            'sales_order_item_id': str(line.id),
            'goods_id': str(line.goods_id),
            'goods_name': line.goods.name if line.goods else None,
            'goods_number': line.goods.number if line.goods else None,
            'goods_specification': getattr(line.goods, 'spec', None) if line.goods else None,
            'unit_id': str(line.unit_id) if line.unit_id else None,
            'unit_name': line.unit.name if line.unit else None,
            'ordered_quantity': ordered,
            'shipped_quantity': shipped,
            'returned_quantity': returned,
            'remaining_quantity': remaining,
            'price': line.price,
            'discount_rate': line.discount_rate,
            'tax_rate': line.tax_rate,
            'tax_profile_id': str(line.tax_profile_id) if getattr(line, 'tax_profile_id', None) else None,
            'price_includes_tax': bool(line.tax_profile.price_includes_tax) if getattr(line, 'tax_profile_id', None) else False,
            'remark': line.remark,
        })

    ordered_total = sum(item['ordered_quantity'] for item in lines)
    shipped_total = sum(item['shipped_quantity'] for item in lines)
    returned_total = sum(item['returned_quantity'] for item in lines)
    # 未分摊到行的退货余量仍计入总额（兼容异常数据）
    returned_total += sum(returned_remaining.values())

    fully_shipped = all(item['remaining_quantity'] <= QTY_EPS for item in lines) and len(lines) > 0
    any_shipped = any(item['shipped_quantity'] > QTY_EPS for item in lines)
    summary = _ship_return_statuses(ordered_total, shipped_total, returned_total)
    # 出库状态与按行履约保持一致（避免总量误判）
    if fully_shipped:
        summary['out_status'] = 'full'
    elif any_shipped:
        summary['out_status'] = 'partial'
    else:
        summary['out_status'] = 'none'
    summary['out_status_label'] = OUT_STATUS_LABELS[summary['out_status']]

    return {
        'sales_order_id': str(order.id),
        'number': order.number,
        'client_id': str(order.client_id) if order.client_id else None,
        'warehouse_id': str(order.warehouse_id) if order.warehouse_id else None,
        'status': order.status,
        'fully_shipped': fully_shipped,
        'any_shipped': any_shipped,
        'fully_returned': summary['return_status'] == 'full',
        'any_returned': summary['return_status'] != 'none',
        **summary,
        'items': lines,
    }


def validate_sales_out_against_order(
    sales_order_id: str,
    items,
    exclude_sales_out_id: str | None = None,
):
    """校验出库数量不超过订单剩余可出数量。"""
    if not sales_order_id:
        return

    fulfillment = get_sales_order_fulfillment(sales_order_id, exclude_sales_out_id)
    remaining_by_item = {
        row['sales_order_item_id']: row['remaining_quantity']
        for row in fulfillment['items']
    }
    remaining_by_goods = defaultdict(float)
    for row in fulfillment['items']:
        remaining_by_goods[row['goods_id']] += row['remaining_quantity']

    pending_by_item: dict[str, float] = defaultdict(float)
    pending_by_goods: dict[str, float] = defaultdict(float)

    for item in items:
        if hasattr(item, 'model_dump'):
            payload = item.model_dump()
        elif hasattr(item, 'dict'):
            payload = item.dict()
        elif isinstance(item, dict):
            payload = item
        else:
            payload = {
                'sales_order_item_id': getattr(item, 'sales_order_item_id', None),
                'goods_id': str(getattr(item, 'goods_id', '')),
                'quantity': getattr(item, 'quantity', 0),
            }

        qty = _qty(payload.get('quantity'))
        order_item_id = payload.get('sales_order_item_id')
        goods_id = str(payload.get('goods_id') or '')

        if order_item_id:
            order_item_id = str(order_item_id)
            if order_item_id not in remaining_by_item:
                raise_business_error(
                    ErrorCode.ERP_OVER_FULFILL,
                    "出库明细关联的订单行不存在或不属于该销售订单",
                    data={"sales_order_item_id": order_item_id},
                )
            pending_by_item[order_item_id] += qty
        else:
            pending_by_goods[goods_id] += qty

    for order_item_id, qty in pending_by_item.items():
        remain = remaining_by_item.get(order_item_id, 0)
        if qty > remain + QTY_EPS:
            line = next(x for x in fulfillment['items'] if x['sales_order_item_id'] == order_item_id)
            raise_business_error(
                ErrorCode.ERP_OVER_FULFILL,
                f"商品 {line.get('goods_name') or order_item_id} 出库数量 {qty} 超过剩余可出 {remain}",
                data={
                    "sales_order_item_id": order_item_id,
                    "quantity": qty,
                    "remaining_quantity": remain,
                },
            )

    for goods_id, qty in pending_by_goods.items():
        remain = remaining_by_goods.get(goods_id, 0)
        for order_item_id, item_qty in pending_by_item.items():
            line = next(x for x in fulfillment['items'] if x['sales_order_item_id'] == order_item_id)
            if line['goods_id'] == goods_id:
                remain = max(remain - item_qty, 0)
        if qty > remain + QTY_EPS:
            raise_business_error(
                ErrorCode.ERP_OVER_FULFILL,
                f"商品出库数量 {qty} 超过剩余可出 {remain}",
                data={"goods_id": goods_id, "quantity": qty, "remaining_quantity": remain},
            )


def sync_sales_order_fulfillment_status(order_id: str | None):
    """根据已审核出库情况自动推进/回退销售订单状态。"""
    if not order_id:
        return

    order = SalesOrder.objects.select_for_update().filter(id=order_id).first()
    if not order or order.status in ('draft', 'pending', 'cancelled'):
        return

    fulfillment = get_sales_order_fulfillment(str(order.id))
    target = order.status

    if fulfillment['fully_shipped']:
        target = 'completed'
    elif fulfillment['any_shipped']:
        target = 'processing'
    elif order.status in ('processing', 'completed'):
        target = 'approved'

    if target != order.status:
        order.status = target
        order.save(update_fields=['status', 'sys_update_datetime'])


def is_auto_stock_on_order_approved() -> bool:
    """系统配置：销售/采购订单审核通过后是否自动生成草稿出入库单。"""
    from core.system_config.system_config_service import SystemConfigService

    value = SystemConfigService.get_value(
        "erp_inventory", "auto_stock_on_order_approved", "false"
    )
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def maybe_auto_stock_after_order_approved(order, *, operator=None):
    """
    订单刚进入 approved 时调用。
    开启配置后：按未占用剩余数量自动生成草稿出入库单（可编辑后提交审核，不改库存）。
    """
    if not is_auto_stock_on_order_approved():
        return None
    if order is None:
        return None

    model_name = order.__class__.__name__
    try:
        if model_name == "SalesOrder":
            return auto_create_sales_out(order, operator=operator)
        if model_name == "PurchaseOrder":
            return auto_create_purchase_in(order, operator=operator)
    except Exception:
        logger.exception(
            "自动出入库失败 order=%s id=%s",
            model_name,
            getattr(order, "id", None),
        )
        raise
    return None


def _auto_sales_out_pending_lines(order: SalesOrder) -> list[dict]:
    """剩余可出：订单数量 − 已占用（草稿/待审/已审/完成）。"""
    by_item, by_goods = _shipped_maps(str(order.id), statuses=RESERVED_STOCK_STATUSES)
    legacy = dict(by_goods)
    lines = []
    for line in order.items.all():
        ordered = _qty(line.quantity)
        reserved = by_item.get(str(line.id), 0.0)
        if legacy.get(str(line.goods_id), 0) > 0:
            take = min(legacy[str(line.goods_id)], max(ordered - reserved, 0))
            reserved += take
            legacy[str(line.goods_id)] -= take
        remaining = max(ordered - reserved, 0.0)
        if remaining <= QTY_EPS:
            continue
        lines.append(
            {
                "goods_id": line.goods_id,
                "sales_order_item_id": str(line.id),
                "unit_id": line.unit_id,
                "remaining_quantity": remaining,
                "price": line.price,
                "discount_rate": getattr(line, "discount_rate", 0),
                "tax_rate": getattr(line, "tax_rate", 0),
                "tax_profile_id": str(line.tax_profile_id) if getattr(line, "tax_profile_id", None) else None,
                "price_includes_tax": bool(line.tax_profile.price_includes_tax) if getattr(line, "tax_profile_id", None) else False,
                "remark": getattr(line, "remark", None),
            }
        )
    return lines


def _auto_purchase_in_pending_lines(order: PurchaseOrder) -> list[dict]:
    """剩余可入：订单数量 − 已占用（草稿/待审/已审/完成）。"""
    by_item, by_goods = _received_maps(str(order.id), statuses=RESERVED_STOCK_STATUSES)
    legacy = dict(by_goods)
    lines = []
    for line in order.items.all():
        ordered = _qty(line.quantity)
        reserved = by_item.get(str(line.id), 0.0)
        if legacy.get(str(line.goods_id), 0) > 0:
            take = min(legacy[str(line.goods_id)], max(ordered - reserved, 0))
            reserved += take
            legacy[str(line.goods_id)] -= take
        remaining = max(ordered - reserved, 0.0)
        if remaining <= QTY_EPS:
            continue
        lines.append(
            {
                "goods_id": line.goods_id,
                "purchase_order_item_id": str(line.id),
                "unit_id": line.unit_id,
                "remaining_quantity": remaining,
                "price": line.price,
                "discount_rate": getattr(line, "discount_rate", 0),
                "tax_rate": getattr(line, "tax_rate", 0),
                "tax_profile_id": str(line.tax_profile_id) if getattr(line, "tax_profile_id", None) else None,
                "price_includes_tax": bool(line.tax_profile.price_includes_tax) if getattr(line, "tax_profile_id", None) else False,
                "remark": getattr(line, "remark", None),
            }
        )
    return lines


@transaction.atomic
def auto_create_sales_out(order: SalesOrder, *, operator=None):
    """按销售订单未占用剩余数量生成草稿出库单（不扣库存，可再编辑）。"""
    order = SalesOrder.objects.prefetch_related("items").filter(id=order.id).first() or order
    pending_lines = _auto_sales_out_pending_lines(order)
    if not pending_lines:
        return None

    today = timezone.now().date()
    out_instance = SalesOut(
        number=SalesOut.get_number(),
        sales_order=order,
        client_id=order.client_id,
        warehouse_id=order.warehouse_id,
        out_date=today,
        status="draft",
        remark=f"订单 {order.number} 审核通过后自动生成草稿，可编辑后提交审核",
    )
    if operator is not None:
        out_instance.sys_creator = operator
        out_instance.sys_modifier = operator
    out_instance.save()

    total_amount = Decimal("0")
    created_items = []
    for row in pending_lines:
        qty = to_qty(row["remaining_quantity"])
        if qty <= 0:
            continue
        item = SalesOutItem(
            sales_out=out_instance,
            goods_id=row["goods_id"],
            sales_order_item_id=row["sales_order_item_id"],
            unit_id=row["unit_id"],
            quantity=qty,
            price=row["price"] or 0,
            discount_rate=row.get("discount_rate") or 0,
            tax_rate=row.get("tax_rate") or 0,
            tax_profile_id=row.get("tax_profile_id") or None,
            remark=row.get("remark"),
        )
        item.discount_amount, item.tax_amount, item.total_amount = calc_line_amounts(
            item.price, item.quantity, item.discount_rate, item.tax_rate
        )
        item.save()
        created_items.append(item)
        total_amount += item.total_amount

    if not created_items:
        out_instance.delete()
        return None

    out_instance.total_amount = total_amount
    out_instance.save(update_fields=["total_amount", "sys_update_datetime"])
    return out_instance


# 兼容旧名称
auto_create_and_approve_sales_out = auto_create_sales_out


@transaction.atomic
def auto_create_purchase_in(order: PurchaseOrder, *, operator=None):
    """按采购订单未占用剩余数量生成草稿入库单（不增库存，可再编辑）。"""
    order = PurchaseOrder.objects.prefetch_related("items").filter(id=order.id).first() or order
    pending_lines = _auto_purchase_in_pending_lines(order)
    if not pending_lines:
        return None

    today = timezone.now().date()
    in_instance = PurchaseIn(
        number=PurchaseIn.get_number(),
        purchase_order=order,
        supplier_id=order.supplier_id,
        warehouse_id=order.warehouse_id,
        in_date=today,
        status="draft",
        remark=f"订单 {order.number} 审核通过后自动生成草稿，可编辑后提交审核",
    )
    if operator is not None:
        in_instance.sys_creator = operator
        in_instance.sys_modifier = operator
    in_instance.save()

    total_amount = Decimal("0")
    created_items = []
    for row in pending_lines:
        qty = to_qty(row["remaining_quantity"])
        if qty <= 0:
            continue
        item = PurchaseInItem(
            purchase_in=in_instance,
            goods_id=row["goods_id"],
            purchase_order_item_id=row["purchase_order_item_id"],
            unit_id=row["unit_id"],
            quantity=qty,
            price=row["price"] or 0,
            discount_rate=row.get("discount_rate") or 0,
            tax_rate=row.get("tax_rate") or 0,
            tax_profile_id=row.get("tax_profile_id") or None,
            remark=row.get("remark"),
            production_date=today,
        )
        item.discount_amount, item.tax_amount, item.total_amount = calc_line_amounts(
            item.price, item.quantity, item.discount_rate, item.tax_rate
        )
        item.save()
        created_items.append(item)
        total_amount += item.total_amount

    if not created_items:
        in_instance.delete()
        return None

    in_instance.total_amount = total_amount
    in_instance.save(update_fields=["total_amount", "sys_update_datetime"])
    return in_instance


# 兼容旧名称
auto_create_and_approve_purchase_in = auto_create_purchase_in
