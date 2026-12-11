#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
ERP 单据状态与副作用服务
"""
from decimal import Decimal

from django.shortcuts import get_object_or_404

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.goods_model import Batch, Inventory
from core.erp.stock_flow_model import StockFlow
from core.erp.stock_flow_service import StockFlowService


APPROVAL_TRANSITIONS = {
    'draft': {'pending', 'cancelled'},
    'pending': {'draft', 'approved', 'cancelled'},
    'approved': {'completed', 'cancelled'},
    'completed': {'cancelled'},
    'cancelled': set(),
}

ORDER_TRANSITIONS = {
    'draft': {'pending', 'cancelled'},
    'pending': {'draft', 'approved', 'cancelled'},
    'approved': {'processing', 'completed', 'cancelled'},
    'processing': {'completed', 'cancelled'},
    'completed': {'cancelled'},
    'cancelled': set(),
}

TRANSFER_TRANSITIONS = {
    'draft': {'pending', 'cancelled'},
    'pending': {'draft', 'approved', 'cancelled'},
    'approved': {'transferring', 'completed', 'cancelled'},
    'transferring': {'completed', 'cancelled'},
    'completed': {'cancelled'},
    'cancelled': set(),
}

CHECK_TRANSITIONS = {
    'draft': {'checking', 'cancelled'},
    'checking': {'draft', 'checked', 'cancelled'},
    'checked': {'checking', 'approved', 'cancelled'},
    'approved': {'completed', 'cancelled'},
    'completed': {'cancelled'},
    'cancelled': set(),
}


def validate_status_transition(current_status: str, target_status: str, transitions: dict, label: str = '单据'):
    if current_status == target_status:
        return

    allowed_statuses = transitions.get(current_status, set())
    if target_status not in allowed_statuses:
        allowed_text = '、'.join(sorted(allowed_statuses)) or '无'
        raise_business_error(
            ErrorCode.ERP_STATUS_TRANSITION_FORBIDDEN,
            f"{label}当前状态为 {current_status}，不允许流转到 {target_status}。允许流转: {allowed_text}",
            data={
                "current_status": current_status,
                "target_status": target_status,
                "allowed_statuses": sorted(allowed_statuses),
            },
        )


def revert_stock_side_effects(order_type: str, order_id: str, remark: str | None = None):
    flows = list(
        StockFlow.objects.filter(
            order_type=order_type,
            order_id=str(order_id),
            reverse_flow__isnull=True,
            is_reversed=False,
        ).select_related('batch', 'goods', 'warehouse')
    )

    if not flows:
        return

    for flow in reversed(flows):
        inventory = get_object_or_404(
            Inventory,
            warehouse_id=flow.warehouse_id,
            goods_id=flow.goods_id,
        )
        inventory.total_quantity -= flow.change_quantity
        if inventory.total_quantity < 0:
            raise_business_error(ErrorCode.ERP_ROLLBACK_CONFLICT, f"商品 {flow.goods.name} 回滚后库存将小于 0，无法撤销状态")
        inventory.has_stock = inventory.total_quantity > 0
        inventory.save()

        if flow.batch_id:
            batch = get_object_or_404(Batch, id=flow.batch_id)
            qty = abs(flow.change_quantity)
            if flow.change_quantity > 0:
                batch.total_quantity -= qty
                if batch.total_quantity < 0:
                    raise_business_error(ErrorCode.ERP_ROLLBACK_CONFLICT, f"批次 {batch.number} 回滚后库存将小于 0，无法撤销状态")
                if batch.total_quantity < batch.quantity_out:
                    raise_business_error(ErrorCode.ERP_ROLLBACK_CONFLICT, f"批次 {batch.number} 已被后续单据消耗，无法撤销状态")
            else:
                batch.quantity_out -= qty
                if batch.quantity_out < 0:
                    raise_business_error(ErrorCode.ERP_ROLLBACK_CONFLICT, f"批次 {batch.number} 回滚后已出库数量将小于 0，无法撤销状态")
            batch.save()

        try:
            StockFlowService.reverse_flow(str(flow.id), remark=remark)
        except ValueError as exc:
            raise_business_error(ErrorCode.ERP_ROLLBACK_CONFLICT, str(exc))


def sync_accounting_status_effect(
    instance,
    old_status: str,
    new_status: str,
    amount_field: str,
    account_field: str = 'account_id',
    settled_field: str | None = None,
    direction: str = 'out',
):
    amount = Decimal(getattr(instance, amount_field) or 0)
    account_id = getattr(instance, account_field)
    is_incoming = direction == 'in'

    if old_status != 'completed' and new_status == 'completed':
        delta = amount if is_incoming else -amount
        if settled_field:
            setattr(instance, settled_field, amount)
        _update_account_balance(account_id, delta)
    elif old_status == 'completed' and new_status != 'completed':
        delta = -amount if is_incoming else amount
        if settled_field:
            setattr(instance, settled_field, Decimal('0'))
        _update_account_balance(account_id, delta)

    update_fields = ['status', 'sys_modifier', 'sys_update_datetime']
    if settled_field:
        update_fields.append(settled_field)
    instance.save(update_fields=update_fields)


def _update_account_balance(account_id: str, delta: Decimal):
    from core.erp.base_model import Account

    account = get_object_or_404(Account, id=account_id)
    account.balance_amount = Decimal(account.balance_amount or 0) + Decimal(delta or 0)
    account.has_balance = account.balance_amount > 0
    account.save(update_fields=['balance_amount', 'has_balance', 'sys_update_datetime'])
