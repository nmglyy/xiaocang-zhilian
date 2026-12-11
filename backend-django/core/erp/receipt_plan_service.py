# -*- coding: utf-8 -*-
"""收款计划 ↔ 收款单联动：按销售订单/项目回写已收金额。"""
from __future__ import annotations

from decimal import Decimal

from django.db import models
from django.db.models import Sum

from core.erp.money_utils import to_money
from core.erp.project_model import BusinessProject, ProjectReceiptPlan


SETTLED_RECEIPT_STATUSES = frozenset({'approved', 'completed'})


def _money(v) -> Decimal:
    return to_money(v or 0)


def _refresh_plan_status(plan: ProjectReceiptPlan):
    plan_amt = _money(plan.plan_amount)
    recv = _money(plan.received_amount)
    if plan.status == 'cancelled':
        return
    if plan_amt > 0 and recv >= plan_amt:
        plan.status = 'received'
    elif recv > 0:
        plan.status = 'partial'
    else:
        plan.status = 'pending'


def refresh_receipt_plans_for_sales_order(sales_order_id: str):
    """按销售订单明细收款额回写所有关联收款计划。"""
    if not sales_order_id:
        return
    from core.erp.finance_model import ReceiptItem

    total = _money(
        ReceiptItem.objects.filter(
            is_deleted=False,
            sales_order_id=sales_order_id,
            receipt__is_deleted=False,
            receipt__status__in=SETTLED_RECEIPT_STATUSES,
        ).aggregate(s=Sum('amount'))['s']
    )
    plans = list(
        ProjectReceiptPlan.objects.filter(
            sales_order_id=str(sales_order_id), is_deleted=False
        ).exclude(status='cancelled')
    )
    if not plans:
        return
    # 多期次：FIFO 分配已收总额
    remain = total
    for plan in sorted(plans, key=lambda p: (p.sort or 0, p.plan_date or '', str(p.id))):
        take = min(_money(plan.plan_amount), remain)
        plan.received_amount = take
        _refresh_plan_status(plan)
        plan.save(update_fields=['received_amount', 'status', 'sys_update_datetime'])
        remain = _money(remain - take)


def refresh_receipt_plans_for_project(accounting_project_id: str):
    """无销售订单期次：按项目收款单总额 FIFO 回写。"""
    if not accounting_project_id:
        return
    from core.erp.finance_model import Receipt, ReceiptItem

    ap_id = str(accounting_project_id)
    # 已通过订单明细回写的金额，避免重复计入无订单期次
    so_attributed = _money(
        ReceiptItem.objects.filter(
            is_deleted=False,
            sales_order_id__isnull=False,
            receipt__is_deleted=False,
            receipt__project_id=ap_id,
            receipt__status__in=SETTLED_RECEIPT_STATUSES,
        ).aggregate(s=Sum('amount'))['s']
    )
    total_receipts = _money(
        Receipt.objects.filter(
            is_deleted=False,
            project_id=ap_id,
            status__in=SETTLED_RECEIPT_STATUSES,
        ).aggregate(s=Sum('total_amount'))['s']
    )
    remain = _money(max(Decimal('0'), total_receipts - so_attributed))

    proj_ids = BusinessProject.objects.filter(
        accounting_project_id=ap_id, is_deleted=False
    ).values_list('id', flat=True)
    plans = list(
        ProjectReceiptPlan.objects.filter(project_id__in=proj_ids, is_deleted=False)
        .filter(models.Q(sales_order_id__isnull=True) | models.Q(sales_order_id=''))
        .exclude(status='cancelled')
        .order_by('sort', 'plan_date', 'sys_create_datetime')
    )
    for plan in plans:
        take = min(_money(plan.plan_amount), remain)
        plan.received_amount = take
        _refresh_plan_status(plan)
        plan.save(update_fields=['received_amount', 'status', 'sys_update_datetime'])
        remain = _money(remain - take)


def sync_receipt_plans_from_receipt(receipt):
    """收款单状态变更后刷新相关收款计划。"""
    from core.erp.finance_model import ReceiptItem

    so_ids = set(
        str(x)
        for x in ReceiptItem.objects.filter(
            receipt=receipt, is_deleted=False, sales_order_id__isnull=False
        ).values_list('sales_order_id', flat=True)
        if x
    )
    for so_id in so_ids:
        refresh_receipt_plans_for_sales_order(so_id)
    if getattr(receipt, 'project_id', None):
        refresh_receipt_plans_for_project(str(receipt.project_id))
