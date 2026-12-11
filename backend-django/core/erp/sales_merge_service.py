# -*- coding: utf-8 -*-
"""
@Desc: S75 销售订单合并 — 多张同客户同仓订单并入目标单
@Ref:  docs/erp-domain-roadmap-2026-11.md §8 S75

语义：
- 目标单 + 若干来源单：同 client、同 warehouse；状态均为 approved/processing。
- 来源单不得有未取消的出库单（已履约不可并回，避免数量与出库脱节）。
- 行合并键：goods + unit + price + discount_rate + tax_rate；命中则加量，否则新建行。
- 来源单 cancelled；再走 sync_sales_order_demands 单一入口重算净量。
"""
from decimal import Decimal

from django.db import transaction

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.fulfillment_service import sync_sales_order_fulfillment_status
from core.erp.mrp_service import sync_sales_order_demands
from core.erp.money_utils import calc_line_amounts
from core.erp.sales_model import SalesOrder, SalesOrderItem


def _qty(v) -> Decimal:
    return Decimal(str(v or 0)).quantize(Decimal('0.0001'))


def _line_key(item) -> tuple:
    return (
        str(item.goods_id),
        str(item.unit_id),
        str(item.price),
        str(item.discount_rate or 0),
        str(item.tax_rate or 0),
    )


def _assert_no_active_outs(order: SalesOrder):
    active = order.sales_outs.filter(is_deleted=False).exclude(status='cancelled').exists()
    if active:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'订单 {order.number} 已有出库单，不可合并',
        )


@transaction.atomic
def merge_sales_orders(target_id, source_ids: list, *, operator=None) -> dict:
    """
    将来源订单并入目标订单。
    返回 {'target_id','target_number','merged':[{id,number}], 'lines_added': int}
    """
    source_ids = [str(x) for x in (source_ids or []) if str(x) and str(x) != str(target_id)]
    if not source_ids:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请选择至少一张来源订单')

    target = (
        SalesOrder.objects.select_for_update()
        .filter(id=target_id, is_deleted=False)
        .first()
    )
    if not target:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '目标销售订单不存在', status_code=404)
    if target.status not in ('approved', 'processing'):
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR, '仅已审核/处理中订单可作为合并目标'
        )

    sources = list(
        SalesOrder.objects.select_for_update()
        .filter(id__in=source_ids, is_deleted=False)
        .order_by('sys_create_datetime')
    )
    if len(sources) != len(set(source_ids)):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '部分来源订单不存在')

    for src in sources:
        if src.status not in ('approved', 'processing'):
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f'订单 {src.number} 状态不可合并（需已审核/处理中）',
            )
        if str(src.client_id) != str(target.client_id) or str(src.warehouse_id) != str(
            target.warehouse_id
        ):
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f'订单 {src.number} 与目标客户/仓库不一致',
            )
        _assert_no_active_outs(src)

    target_items = {
        _line_key(i): i
        for i in target.items.filter(is_deleted=False)
    }
    lines_added = 0
    merged = []

    for src in sources:
        for item in src.items.filter(is_deleted=False).select_related('goods'):
            qty = _qty(item.quantity)
            if qty <= 0:
                continue
            key = _line_key(item)
            hit = target_items.get(key)
            if hit:
                new_qty = _qty(hit.quantity) + qty
                disc, tax, total = calc_line_amounts(
                    price=hit.price,
                    quantity=new_qty,
                    discount_rate=hit.discount_rate,
                    tax_rate=hit.tax_rate,
                )
                hit.quantity = new_qty
                hit.discount_amount = disc
                hit.tax_amount = tax
                hit.total_amount = total
                hit.save(
                    update_fields=[
                        'quantity',
                        'discount_amount',
                        'tax_amount',
                        'total_amount',
                        'sys_update_datetime',
                    ]
                )
            else:
                disc, tax, total = calc_line_amounts(
                    price=item.price,
                    quantity=qty,
                    discount_rate=item.discount_rate,
                    tax_rate=item.tax_rate,
                )
                created = SalesOrderItem.objects.create(
                    sales_order=target,
                    goods_id=item.goods_id,
                    unit_id=item.unit_id,
                    quantity=qty,
                    price=item.price,
                    discount_rate=item.discount_rate,
                    discount_amount=disc,
                    tax_rate=item.tax_rate,
                    tax_profile_id=item.tax_profile_id,
                    tax_amount=tax,
                    total_amount=total,
                    remark=item.remark,
                    sys_creator=operator,
                )
                target_items[key] = created
                lines_added += 1

        note = f'已合并入 {target.number}'
        src.status = 'cancelled'
        src.remark = f'{src.remark}｜{note}' if src.remark else note
        if operator is not None:
            src.sys_modifier = operator
        src.save(update_fields=['status', 'remark', 'sys_modifier', 'sys_update_datetime'])
        merged.append({'id': str(src.id), 'number': src.number})

    target.total_amount = sum(
        _qty(i.total_amount) for i in target.items.filter(is_deleted=False)
    )
    if operator is not None:
        target.sys_modifier = operator
    merge_note = '合并自 ' + '、'.join(m['number'] for m in merged)
    target.remark = f'{target.remark}｜{merge_note}' if target.remark else merge_note
    target.save(
        update_fields=['total_amount', 'remark', 'sys_modifier', 'sys_update_datetime']
    )

    sync_sales_order_demands(only_open=False)
    sync_sales_order_fulfillment_status(str(target.id))

    return {
        'target_id': str(target.id),
        'target_number': target.number,
        'merged': merged,
        'lines_added': lines_added,
    }


def list_merge_candidates(order_id) -> dict:
    """同客户同仓、可合并的候选单（排除自身与已有出库的）。"""
    order = SalesOrder.objects.filter(id=order_id, is_deleted=False).first()
    if not order:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '销售订单不存在', status_code=404)
    qs = (
        SalesOrder.objects.filter(
            is_deleted=False,
            client_id=order.client_id,
            warehouse_id=order.warehouse_id,
            status__in=('approved', 'processing'),
        )
        .exclude(id=order.id)
        .order_by('-order_date', '-sys_create_datetime')
    )
    candidates = []
    for o in qs[:80]:
        if o.sales_outs.filter(is_deleted=False).exclude(status='cancelled').exists():
            continue
        candidates.append({
            'id': str(o.id),
            'number': o.number,
            'status': o.status,
            'total_amount': str(o.total_amount),
            'order_date': o.order_date,
        })
        if len(candidates) >= 50:
            break
    return {
        'order': {'id': str(order.id), 'number': order.number, 'status': order.status},
        'candidates': candidates,
    }
