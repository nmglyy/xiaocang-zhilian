# -*- coding: utf-8 -*-
"""S65：销售出库单状态流转 service。

从 `sales_api.update_sales_out_status` 抽出的流转逻辑：API 端点与波次
推审核（`wave_pick_service.push_wave_orders`）共用同一条代码路径，
审核副作用（扣库存/流水/凭证/事件/履约）只维护一份，不会漂移。

口径不变：
- 扣库存只发生在 pending→approved（`apply_outbound_line`，FEFO 拆批）；
- 回退 approved/completed→更早状态走 `revert_stock_side_effects` 红冲；
- `sales_out.approved` 事件 handler 幂等，失败降级不阻塞主流程。
"""
from __future__ import annotations

from datetime import datetime

from django.db import transaction

from core.erp.outbound_service import apply_outbound_line
from core.erp.project_policy import assert_doc_project_required
from core.erp.sales_model import SalesOut
from core.erp.status_service import (
    APPROVAL_TRANSITIONS,
    revert_stock_side_effects,
    validate_status_transition,
)


@transaction.atomic
def transition_sales_out(
    *, out: SalesOut, target_status: str, user=None, reason: str | None = None
) -> SalesOut:
    """单条出库单状态流转（含审核副作用）。调用方负责权限与取数。"""
    old_status = out.status
    validate_status_transition(old_status, target_status, APPROVAL_TRANSITIONS, '销售出库单')
    assert_doc_project_required(out, doc_label='销售出库单', new_status=target_status)

    if target_status == 'approved' and old_status != 'approved' and out.sales_order_id:
        from core.erp.fulfillment_service import validate_sales_out_against_order

        validate_sales_out_against_order(
            str(out.sales_order_id),
            list(out.items.all()),
            exclude_sales_out_id=str(out.id),
        )

    out.status = target_status
    out.sys_modifier = user
    out.save()

    # 审核通过：扣库存 + 流水（出库），回写行成本
    if target_status == 'approved' and old_status != 'approved':
        for item in out.items.select_related('goods').all():
            result = apply_outbound_line(
                warehouse_id=out.warehouse_id,
                goods=item.goods,
                quantity=item.quantity,
                business_type='sales_out',
                order_type='sales_out',
                order_id=str(out.id),
                order_number=out.number,
                preferred_batch_id=str(item.batch_id) if item.batch_id else None,
                flow_date=datetime.combine(out.out_date, datetime.now().time()),
                use_cost_as_price=True,
            )
            if not result.skipped and result.unit_cost is not None:
                item.cost_price = result.unit_cost
                item.save(update_fields=['cost_price', 'sys_update_datetime'])
        _sync_fulfillment(out)

    # 回退：红冲库存副作用
    elif old_status in {'approved', 'completed'} and target_status not in {
        'approved',
        'completed',
    }:
        revert_stock_side_effects(
            order_type='sales_out',
            order_id=str(out.id),
            remark=reason
            or f'销售出库单状态从 {old_status} 回退到 {target_status}',
        )
        _sync_fulfillment(out)

    from core.erp.ledger_service import sync_sales_out_voucher

    sync_sales_out_voucher(out, old_status, target_status)

    # S32：出库审核事件（handler 幂等，失败降级）
    if target_status == 'approved' and old_status != 'approved':
        from core.erp.event_bus_service import SALES_OUT_APPROVED, publish

        publish(
            SALES_OUT_APPROVED,
            {
                'sales_out_id': str(out.id),
                'sales_out_number': out.number,
                'sales_order_id': str(out.sales_order_id) if out.sales_order_id else None,
            },
        )
    return out


def _sync_fulfillment(out: SalesOut) -> None:
    from core.erp.fulfillment_service import sync_sales_order_fulfillment_status

    sync_sales_order_fulfillment_status(
        str(out.sales_order_id) if out.sales_order_id else None
    )
