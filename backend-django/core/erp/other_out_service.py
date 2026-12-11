# -*- coding: utf-8 -*-
"""其他出库单状态变更：库存扣减 + 领料成本凭证。"""
from __future__ import annotations

from datetime import datetime

from django.db import transaction

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.outbound_service import apply_outbound_line
from core.erp.status_service import (
    APPROVAL_TRANSITIONS,
    revert_stock_side_effects,
    validate_status_transition,
)
from core.erp.stock_operation_model import OtherOut


@transaction.atomic
def apply_other_out_status_change(
    out_instance: OtherOut,
    new_status: str,
    *,
    modifier=None,
    reason: str | None = None,
) -> OtherOut:
    """审核/回退其他出库单：approved 扣库存并同步凭证，回退则冲销库存与凭证。"""
    valid_statuses = [s[0] for s in OtherOut.STATUS_CHOICES]
    if new_status not in valid_statuses:
        raise_business_error(
            ErrorCode.ERP_INVALID_STATUS,
            f'无效的状态，可选值: {", ".join(valid_statuses)}',
            data={'valid_statuses': valid_statuses},
        )

    old_status = out_instance.status
    validate_status_transition(old_status, new_status, APPROVAL_TRANSITIONS, '其他出库单')
    out_instance.status = new_status
    if modifier is not None:
        out_instance.sys_modifier = modifier
    out_instance.save()

    if new_status == 'approved' and old_status != 'approved':
        for item in out_instance.items.select_related('goods').all():
            result = apply_outbound_line(
                warehouse_id=out_instance.warehouse_id,
                goods=item.goods,
                quantity=item.quantity,
                business_type='other_out',
                order_type='other_out',
                order_id=str(out_instance.id),
                order_number=out_instance.number,
                flow_date=datetime.combine(out_instance.out_date, datetime.now().time()),
                price=item.price,
                preferred_batch_id=str(item.batch_id) if item.batch_id else None,
                use_cost_as_price=False,
                location_id=str(item.location_id) if item.location_id else None,
            )
            unit_cost = getattr(result, 'unit_cost', None)
            if unit_cost is not None:
                item.cost_price = unit_cost
                item.save(update_fields=['cost_price', 'sys_update_datetime'])
    elif old_status in {'approved', 'completed'} and new_status not in {'approved', 'completed'}:
        revert_stock_side_effects(
            order_type='other_out',
            order_id=str(out_instance.id),
            remark=reason or f'其他出库单状态从 {old_status} 回退到 {new_status}',
        )

    from core.erp.ledger_service import sync_other_out_voucher

    sync_other_out_voucher(out_instance, old_status, new_status)
    return out_instance
