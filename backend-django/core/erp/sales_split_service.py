# -*- coding: utf-8 -*-
"""
@Desc: S32 销售拆单 — 从母单按行拆出子单，母单减量继续履约
@Ref:  docs/erp-domain-roadmap-2026-11.md §8 S32

语义：
- 每次调用从母单拆出一个子单：allocations = [{item_id, quantity}]，quantity ≤ 行剩余数量。
- 子单继承客户/仓库/单价/折扣/税率，金额按行重算；子单直接进入 approved（独立履约），
  parent_order 指向母单。
- 母单行减量；母单所有行剩余为 0 时自动 cancelled（无可履约）。
- 需求一致性：拆完调用 sync_sales_order_demands 全量重算（§9.2：单一入口重算，禁散点更新），
  保证净量 = Σ子单 + 母单剩余，不重不漏。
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


def split_sales_order(order_id, allocations: list[dict], *, operator=None) -> dict:
    """
    allocations: [{'item_id': str, 'quantity': num}, ...] —— 本子单承接的行与数量。
    返回 {'child_id','child_number','lines':[{item_id, quantity}], 'parent_status'}。
    """
    with transaction.atomic():
        order = (
            SalesOrder.objects.select_for_update()
            .filter(id=order_id, is_deleted=False)
            .first()
        )
        if not order:
            raise_business_error(ErrorCode.COMMON_NOT_FOUND, '销售订单不存在', status_code=404)
        if order.status not in ('approved', 'processing'):
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR, '仅已审核/处理中订单可拆单'
            )
        if not allocations:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '拆单明细不能为空')

        item_map = {
            str(i.id): i for i in order.items.filter(is_deleted=False).select_related('goods')
        }

        child = SalesOrder.objects.create(
            number=SalesOrder.get_number(),
            client_id=order.client_id,
            warehouse_id=order.warehouse_id,
            handler=order.handler,
            dept_id=order.dept_id,
            project_id=order.project_id,
            project_name=order.project_name,
            contact=order.contact,
            phone=order.phone,
            order_date=order.order_date,
            delivery_date=order.delivery_date,
            status='approved',
            parent_order=order,
            remark=f'拆自 {order.number}',
            sys_creator=operator,
        )

        child_lines = []
        for alloc in allocations:
            item_id = str(alloc.get('item_id') or '')
            qty = _qty(alloc.get('quantity'))
            src = item_map.get(item_id)
            if not src:
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR, f'行 {item_id} 不在母单中'
                )
            remaining = _qty(src.quantity)
            if qty <= 0:
                raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '拆出数量必须大于 0')
            if qty > remaining:
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    f'行 {src.goods.number if src.goods else item_id} 可拆数量不足（剩余 {remaining}）',
                )
            _disc, _tax, total_amount = calc_line_amounts(
                price=src.price,
                quantity=qty,
                discount_rate=src.discount_rate,
                tax_rate=src.tax_rate,
            )
            SalesOrderItem.objects.create(
                sales_order=child,
                goods_id=src.goods_id,
                unit_id=src.unit_id,
                quantity=qty,
                price=src.price,
                discount_rate=src.discount_rate,
                discount_amount=_disc,
                tax_rate=src.tax_rate,
                tax_profile_id=src.tax_profile_id,
                tax_amount=_tax,
                total_amount=total_amount,
                remark=src.remark,
                sys_creator=operator,
            )
            child_lines.append({'item_id': item_id, 'quantity': float(qty)})

            # 母单行减量
            src.quantity = remaining - qty
            src.discount_amount, _, _ = calc_line_amounts(
                price=src.price,
                quantity=src.quantity,
                discount_rate=src.discount_rate,
                tax_rate=src.tax_rate,
            )
            src.save(update_fields=['quantity', 'discount_amount', 'sys_update_datetime'])

        # 子单金额汇总
        child.total_amount = sum(
            _qty(i.total_amount) for i in child.items.filter(is_deleted=False)
        )
        child.save(update_fields=['total_amount', 'sys_update_datetime'])

        # 母单剩余为 0 的行删需求语义由 sync 收敛；全部行清零则母单关闭
        remaining_any = any(
            _qty(i.quantity) > 0 for i in order.items.filter(is_deleted=False)
        )
        old_status = order.status
        if not remaining_any:
            order.status = 'cancelled'
            order.remark = (
                f'{order.remark}｜已全部拆出至 {child.number}'
                if order.remark
                else f'已全部拆出至 {child.number}'
            )
            order.sys_modifier = operator
            order.save(update_fields=['status', 'remark', 'sys_modifier', 'sys_update_datetime'])
        else:
            order.total_amount = sum(
                _qty(i.total_amount) for i in order.items.filter(is_deleted=False)
            )
            order.sys_modifier = operator
            order.save(update_fields=['total_amount', 'sys_modifier', 'sys_update_datetime'])

        # 单一入口重算需求（含孤儿清理），保证净量不重不漏
        sync_sales_order_demands(only_open=False)
        sync_sales_order_fulfillment_status(str(order.id))

    return {
        'child_id': str(child.id),
        'child_number': child.number,
        'lines': child_lines,
        'parent_status': order.status,
        'parent_old_status': old_status,
    }


def child_orders_tree(order_id) -> dict:
    """母单 + 子单概览（给前端拆单追溯）。"""
    order = SalesOrder.objects.filter(id=order_id, is_deleted=False).first()
    if not order:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '销售订单不存在', status_code=404)
    children = order.child_orders.filter(is_deleted=False).order_by('sys_create_datetime')
    return {
        'order': {'id': str(order.id), 'number': order.number, 'status': order.status},
        'children': [
            {'id': str(c.id), 'number': c.number, 'status': c.status, 'total_amount': str(c.total_amount)}
            for c in children
        ],
    }
