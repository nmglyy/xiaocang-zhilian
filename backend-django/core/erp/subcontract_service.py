# -*- coding: utf-8 -*-
"""S11：整单委外 — 确认 / 发料 / 收货 / 应付"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from django.db import transaction

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.cost_service import apply_inbound_cost
from core.erp.goods_model import Goods, Inventory
from core.erp.manufacture_model import WorkOrder
from core.erp.money_utils import to_money
from core.erp.other_out_service import apply_other_out_status_change
from core.erp.stock_flow_service import StockFlowService
from core.erp.stock_operation_model import OtherIn, OtherInItem, OtherOut, OtherOutItem
from core.erp.subcontract_model import (
    SubcontractByproduct,
    SubcontractIssue,
    SubcontractIssueLine,
    SubcontractLoss,
    SubcontractOrder,
    SubcontractReceipt,
)


def _qty(value) -> Decimal:
    return to_money(value or 0, '0.0001')


def _assert_order_operable(order: SubcontractOrder, action: str):
    if order.status in ('closed', 'cancelled'):
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, f'委外单已{order.get_status_display()}，不可{action}')


@transaction.atomic
def create_subcontract_order(
    *,
    supplier_id: str,
    product_id: str,
    warehouse_id: str,
    plan_qty,
    process_unit_price=0,
    due_date: date | None = None,
    work_order_id: str | None = None,
    project_id: str | None = None,
    project_name: str | None = None,
    remark: str | None = None,
    number: str | None = None,
    user=None,
) -> SubcontractOrder:
    qty = _qty(plan_qty)
    if qty <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '计划数量必须大于 0')

    wo = None
    if work_order_id:
        wo = WorkOrder.objects.select_related('product', 'warehouse').filter(id=work_order_id).first()
        if not wo:
            raise_business_error(ErrorCode.COMMON_NOT_FOUND, '工单不存在')
        if wo.status in ('cancelled', 'closed'):
            raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '工单已关闭或取消')
        if str(wo.product_id) != str(product_id):
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '委外产品须与工单产成品一致')
        project_id = project_id or wo.project_id
        project_name = project_name or wo.project_name
        warehouse_id = warehouse_id or str(wo.warehouse_id)

    order = SubcontractOrder(
        number=number or SubcontractOrder.get_number(),
        work_order=wo,
        supplier_id=supplier_id,
        product_id=product_id,
        warehouse_id=warehouse_id,
        plan_qty=qty,
        process_unit_price=to_money(process_unit_price or 0, '0.0001'),
        due_date=due_date,
        project_id=project_id,
        project_name=project_name,
        remark=remark,
        status='draft',
    )
    if user is not None:
        order.sys_creator = user
    order.save()
    return order


@transaction.atomic
def confirm_subcontract_order(order: SubcontractOrder) -> SubcontractOrder:
    _assert_order_operable(order, '确认')
    if order.status != 'draft':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '仅草稿可确认')
    order.status = 'confirmed'
    order.save(update_fields=['status', 'sys_update_datetime'])
    if order.work_order_id:
        wo = order.work_order
        if wo.status == 'draft':
            from core.erp.manufacture_service import release_work_order
            release_work_order(wo)
        elif wo.status == 'released':
            wo.status = 'processing'
            if not wo.start_date:
                wo.start_date = date.today()
            wo.save(update_fields=['status', 'start_date', 'sys_update_datetime'])
    return order


@transaction.atomic
def cancel_subcontract_order(order: SubcontractOrder) -> SubcontractOrder:
    if order.status not in ('draft', 'confirmed'):
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '已发料或收货后不可取消')
    order.status = 'cancelled'
    order.save(update_fields=['status', 'sys_update_datetime'])
    return order


@transaction.atomic
def issue_subcontract_materials(
    order: SubcontractOrder,
    lines: list[dict],
    *,
    issue_date: date | None = None,
    remark: str | None = None,
) -> SubcontractIssue:
    """
    委外发料：出库并记委托加工物资，不计入关联工单料费。
    lines: [{material_id, unit_id?, quantity}]
    """
    _assert_order_operable(order, '发料')
    if order.status not in ('confirmed', 'issued', 'partial_received'):
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '当前状态不可发料')
    if not lines:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请填写发料明细')

    biz_date = issue_date or date.today()
    prepared: list[dict] = []
    total_qty = Decimal('0')
    for raw in lines:
        material_id = raw.get('material_id')
        qty = _qty(raw.get('quantity'))
        if not material_id or qty <= 0:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '发料明细物料与数量无效')
        unit_id = raw.get('unit_id')
        if not unit_id:
            from core.erp.goods_model import Goods
            goods = Goods.objects.filter(id=material_id).first()
            if not goods or not goods.unit_id:
                raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '物料缺少单位')
            unit_id = str(goods.unit_id)
        prepared.append({'material_id': material_id, 'unit_id': unit_id, 'quantity': qty})
        total_qty += qty

    other_out = OtherOut(
        number=OtherOut.get_number(),
        type='subcontract',
        warehouse_id=order.warehouse_id,
        out_date=biz_date,
        project_id=order.project_id,
        project_name=order.project_name,
        total_quantity=total_qty,
        status='pending',
        remark=remark or f'委外发料 {order.number}',
    )
    if order.sys_creator_id:
        other_out.sys_creator_id = order.sys_creator_id
    other_out.save()

    for row in prepared:
        OtherOutItem.objects.create(
            other_out=other_out,
            goods_id=row['material_id'],
            unit_id=row['unit_id'],
            quantity=row['quantity'],
            price=Decimal('0'),
            amount=Decimal('0'),
            remark=f'委外 {order.number}',
        )

    apply_other_out_status_change(
        other_out, 'approved', modifier=None, reason=f'委外发料 {order.number}'
    )
    other_out.refresh_from_db()

    issue = SubcontractIssue(
        order=order,
        number=SubcontractIssue.get_number(),
        issue_date=biz_date,
        total_quantity=total_qty,
        total_amount=Decimal('0'),
        other_out=other_out,
        remark=remark or f'委外发料 {order.number}',
    )
    issue.save()

    total_cost = Decimal('0')
    cost_rows: list[tuple] = []
    for item in other_out.items.select_related('goods').all():
        qty = _qty(item.quantity)
        unit_cost = to_money(item.cost_price or 0, '0.0001')
        amount = to_money(qty * unit_cost)
        SubcontractIssueLine.objects.create(
            issue=issue,
            material_id=item.goods_id,
            unit_id=item.unit_id,
            quantity=qty,
            unit_cost=unit_cost,
            amount=amount,
            remark=f'委外 {order.number}',
        )
        total_cost += amount
        cost_rows.append((str(item.goods_id), item.goods, amount))

    issue.total_amount = to_money(total_cost)
    issue.save(update_fields=['total_amount', 'sys_update_datetime'])

    order.material_cost = to_money(_qty(order.material_cost) + total_cost)
    if order.status == 'confirmed':
        order.status = 'issued'
    order.save(update_fields=['material_cost', 'status', 'sys_update_datetime'])

    from core.erp.ledger_service import sync_subcontract_issue_voucher

    sync_subcontract_issue_voucher(issue, cost_rows)
    return issue


@transaction.atomic
def receive_subcontract(
    order: SubcontractOrder,
    *,
    good_qty,
    scrap_qty=0,
    process_unit_price=None,
    receipt_date: date | None = None,
    remark: str | None = None,
) -> SubcontractReceipt:
    """
    委外收货：合格入库；加工费入应付；发料成本从委托加工物资转入产成品。
    """
    _assert_order_operable(order, '收货')
    if order.status not in ('confirmed', 'issued', 'partial_received', 'received'):
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '当前状态不可收货')

    good = _qty(good_qty)
    scrap = _qty(scrap_qty)
    if good <= 0 and scrap <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '收货数量必须大于 0')

    remain = _qty(order.plan_qty) - _qty(order.received_qty) - _qty(order.scrap_qty)
    if good + scrap > remain:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'收货数量超出剩余可收 {remain}',
        )

    unit_price = to_money(
        process_unit_price if process_unit_price is not None else order.process_unit_price,
        '0.0001',
    )
    process_amount = to_money(good * unit_price)

    # 发料成本按本次收货占比分摊（含不合格，损耗由合格负担）
    total_recv_after = _qty(order.received_qty) + _qty(order.scrap_qty) + good + scrap
    plan = _qty(order.plan_qty)
    share = (good + scrap) / plan if plan > 0 else Decimal('0')
    # 用已发料总成本按份额分摊；若尚未发满计划，按本次数量/计划
    material_pool = to_money(order.material_cost)
    already_allocated = to_money(
        sum((r.material_cost for r in order.receipts.all()), Decimal('0'))
    )
    remain_mat = to_money(material_pool - already_allocated)
    if remain_mat < 0:
        remain_mat = Decimal('0')
    material_cost = to_money(remain_mat * share) if plan > 0 else Decimal('0')
    # 最后一批把剩余料费全部分摊
    if total_recv_after >= plan and remain_mat > 0:
        material_cost = remain_mat

    inbound_unit = Decimal('0')
    if good > 0:
        inbound_unit = to_money((material_cost + process_amount) / good, '0.0001')

    biz_date = receipt_date or date.today()
    receipt = SubcontractReceipt(
        order=order,
        number=SubcontractReceipt.get_number(),
        receipt_date=biz_date,
        good_qty=good,
        scrap_qty=scrap,
        process_unit_price=unit_price,
        process_amount=process_amount,
        material_cost=material_cost,
        unit_cost=inbound_unit,
        remark=remark,
    )
    receipt.save()

    is_op_sub = bool(order.work_order_op_id)

    # 工序委外：不入成品仓；整单委外才入库
    if good > 0 and not is_op_sub:
        inventory, _ = Inventory.objects.get_or_create(
            warehouse_id=order.warehouse_id,
            goods_id=order.product_id,
            defaults={'total_quantity': 0, 'initial_quantity': 0},
        )
        qty_before = float(inventory.total_quantity or 0)
        goods = order.product
        batch = None
        batch_qty_before = None
        if goods.enable_batch_control:
            batch = StockFlowService.ensure_in_batch(
                warehouse_id=str(order.warehouse_id),
                goods=goods,
                inventory=inventory,
                quantity=float(good),
                order_number=order.number,
                production_date=biz_date,
            )
            batch_qty_before = float(batch.remain_quantity or 0) - float(good)

        inventory.total_quantity = qty_before + float(good)
        inventory.has_stock = inventory.total_quantity > 0
        inventory.save(update_fields=['total_quantity', 'has_stock', 'sys_update_datetime'])

        apply_inbound_cost(
            inventory=inventory,
            inbound_qty=float(good),
            unit_price=inbound_unit,
            qty_before=qty_before,
            batch=batch,
            batch_qty_before=batch_qty_before,
        )
        StockFlowService.create_flow(
            warehouse_id=str(order.warehouse_id),
            goods_id=str(order.product_id),
            business_type='other_in',
            order_type='subcontract_receipt',
            order_id=str(receipt.id),
            order_number=receipt.number,
            change_quantity=float(good),
            price=inbound_unit,
            batch_id=str(batch.id) if batch else None,
            flow_date=datetime.combine(biz_date, datetime.now().time()),
            remark=f'委外收货 {order.number}',
        )

    order.received_qty = _qty(order.received_qty) + good
    order.scrap_qty = _qty(order.scrap_qty) + scrap
    order.process_amount = to_money(_qty(order.process_amount) + process_amount)
    order.payable_amount = to_money(_qty(order.payable_amount) + process_amount)
    done = _qty(order.received_qty) + _qty(order.scrap_qty)
    if done >= plan:
        order.status = 'received'
    else:
        order.status = 'partial_received'
    order.save(
        update_fields=[
            'received_qty',
            'scrap_qty',
            'process_amount',
            'payable_amount',
            'status',
            'sys_update_datetime',
        ]
    )

    # 工序委外：回写工序并投料下一道；整单委外：合格计入工单完工
    if is_op_sub:
        from django.utils import timezone
        from core.erp.routing_model import WorkOrderOp

        op = WorkOrderOp.objects.select_for_update().filter(id=order.work_order_op_id).first()
        if op:
            op.good_qty = _qty(op.good_qty) + good
            op.scrap_qty = _qty(op.scrap_qty) + scrap
            op.status = 'done'
            op.finished_at = timezone.now()
            if good > 0:
                next_op = (
                    WorkOrderOp.objects.filter(work_order_id=op.work_order_id, seq__gt=op.seq)
                    .order_by('seq')
                    .first()
                )
                if next_op:
                    next_op.input_qty = _qty(next_op.input_qty) + good
                    next_op.save(update_fields=['input_qty', 'sys_update_datetime'])
                    op.transferred_qty = _qty(op.transferred_qty) + good
            op.save(
                update_fields=[
                    'good_qty',
                    'scrap_qty',
                    'transferred_qty',
                    'status',
                    'finished_at',
                    'sys_update_datetime',
                ]
            )
        if order.work_order_id and process_amount > 0:
            wo = WorkOrder.objects.select_for_update().get(id=order.work_order_id)
            if wo.status in ('released', 'draft'):
                wo.status = 'processing'
                if not wo.start_date:
                    wo.start_date = biz_date
            wo.total_overhead_cost = to_money(_qty(wo.total_overhead_cost) + process_amount)
            wo.save(
                update_fields=[
                    'status',
                    'start_date',
                    'total_overhead_cost',
                    'sys_update_datetime',
                ]
            )
    elif order.work_order_id and good > 0:
        wo = WorkOrder.objects.select_for_update().get(id=order.work_order_id)
        wo.completed_qty = _qty(wo.completed_qty) + good
        if _qty(wo.completed_qty) >= _qty(wo.plan_qty):
            wo.status = 'completed'
            wo.finish_date = biz_date
        elif wo.status in ('released', 'draft'):
            wo.status = 'processing'
            if not wo.start_date:
                wo.start_date = biz_date
        else:
            wo.status = 'processing'
        # 委外加工费计入制造费用口径（不计入料费）
        wo.total_overhead_cost = to_money(_qty(wo.total_overhead_cost) + process_amount)
        wo.save(
            update_fields=[
                'completed_qty',
                'status',
                'finish_date',
                'start_date',
                'total_overhead_cost',
                'sys_update_datetime',
            ]
        )

    from core.erp.ledger_service import sync_subcontract_receipt_voucher

    sync_subcontract_receipt_voucher(receipt, order)
    return receipt


@transaction.atomic
def convert_subcontract_to_purchase_order(
    order: SubcontractOrder,
    *,
    user=None,
):
    """
    委外转采购订单（M4-07）：加工费作采购行，保留原委外单号引用。
    可重复调用时若已转则直接返回已有 PO。
    """
    from datetime import date as date_cls

    from core.erp.purchase_model import PurchaseOrder, PurchaseOrderItem

    if order.status == 'cancelled':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '已取消委外单不可转采购')
    if order.purchase_order_id:
        return order.purchase_order

    price = to_money(order.process_unit_price or 0, '0.0001')
    qty = _qty(order.plan_qty)
    if qty <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '计划数量无效')

    goods = order.product
    unit_id = goods.unit_id if goods and goods.unit_id else None
    if not unit_id:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '产成品缺少单位，无法转采购')

    line_amount = to_money(qty * price)
    po = PurchaseOrder(
        number=PurchaseOrder.get_number(),
        supplier_id=order.supplier_id,
        warehouse_id=order.warehouse_id,
        order_date=date_cls.today(),
        delivery_date=order.due_date,
        project_id=order.project_id,
        project_name=order.project_name,
        total_amount=line_amount,
        status='draft',
        remark=f'来源委外 {order.number}' + (f' | {order.remark}' if order.remark else ''),
    )
    if user is not None:
        po.sys_creator = user
    po.save()
    PurchaseOrderItem.objects.create(
        purchase_order=po,
        goods_id=order.product_id,
        quantity=qty,
        unit_id=unit_id,
        price=to_money(price),
        discount_rate=0,
        discount_amount=0,
        tax_rate=0,
        tax_amount=0,
        total_amount=line_amount,
        remark=f'委外加工 {order.number}',
    )
    order.purchase_order = po
    order.save(update_fields=['purchase_order_id', 'sys_update_datetime'])
    return po


@transaction.atomic
def close_subcontract_order(order: SubcontractOrder, remark: str | None = None) -> SubcontractOrder:
    _assert_order_operable(order, '关闭')
    if order.status not in ('received', 'partial_received', 'issued'):
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '当前状态不可关闭')
    order.status = 'closed'
    if remark:
        order.remark = ((order.remark or '') + f' | 关单:{remark}')[:512]
    order.save(update_fields=['status', 'remark', 'sys_update_datetime'])
    return order


def list_payable_statement(supplier_id: str | None = None) -> list[dict]:
    """委外加工费对账：按收货明细列出应付。"""
    qs = SubcontractReceipt.objects.select_related(
        'order', 'order__supplier', 'order__product'
    ).filter(process_amount__gt=0)
    if supplier_id:
        qs = qs.filter(order__supplier_id=supplier_id)
    rows = []
    for r in qs.order_by('receipt_date', 'number'):
        order = r.order
        rows.append(
            {
                'receipt_id': str(r.id),
                'receipt_number': r.number,
                'receipt_date': r.receipt_date,
                'order_id': str(order.id),
                'order_number': order.number,
                'supplier_id': str(order.supplier_id),
                'supplier_name': order.supplier.name if order.supplier_id else None,
                'product_number': order.product.number if order.product_id else None,
                'product_name': order.product.name if order.product_id else None,
                'good_qty': r.good_qty,
                'process_unit_price': r.process_unit_price,
                'process_amount': r.process_amount,
                'order_payable': order.payable_amount,
                'order_settled': order.settled_amount,
                'open_amount': to_money(_qty(order.payable_amount) - _qty(order.settled_amount)),
            }
        )
    return rows


@transaction.atomic
def register_subcontract_loss(
    order: SubcontractOrder,
    *,
    loss_qty,
    material_id: str | None = None,
    threshold_rate=5,
    loss_date: date | None = None,
    remark: str | None = None,
):
    """登记委外损耗；超阈值仅标记提示，不阻断。"""
    _assert_order_operable(order, '登记损耗')
    qty = _qty(loss_qty)
    if qty <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '损耗数量必须大于 0')
    plan = _qty(order.plan_qty)
    rate = to_money((qty / plan) * Decimal('100'), '0.01') if plan > 0 else Decimal('0')
    thr = to_money(threshold_rate or 5, '0.01')
    amount = Decimal('0')
    if material_id:
        for issue in order.issues.prefetch_related('lines').all():
            for line in issue.lines.all():
                if str(line.material_id) == str(material_id):
                    amount = to_money(qty * _qty(line.unit_cost))
                    break
    return SubcontractLoss.objects.create(
        order=order,
        number=SubcontractLoss.get_number(),
        loss_date=loss_date or date.today(),
        material_id=material_id,
        loss_qty=qty,
        loss_rate=rate,
        threshold_rate=thr,
        over_threshold=rate > thr,
        amount=amount,
        remark=remark,
    )


@transaction.atomic
def register_subcontract_byproduct(
    order: SubcontractOrder,
    *,
    goods_id: str,
    quantity,
    warehouse_id: str | None = None,
    unit_cost=0,
    recovery_date: date | None = None,
    remark: str | None = None,
):
    """副料回收入库（other_in + 库存流水）。"""
    _assert_order_operable(order, '副料回收')
    qty = _qty(quantity)
    if qty <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '回收数量必须大于 0')
    goods = Goods.objects.filter(id=goods_id).first()
    if not goods:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '副料不存在', status_code=404)
    if not goods.unit_id:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '副料未维护单位')
    wh_id = warehouse_id or str(order.warehouse_id)
    cost = to_money(unit_cost or 0, '0.0001')
    biz_date = recovery_date or date.today()
    amount = to_money(qty * cost)

    other_in = OtherIn.objects.create(
        number=OtherIn.get_number(),
        warehouse_id=wh_id,
        type='other',
        status='approved',
        in_date=biz_date,
        total_quantity=qty,
        remark=f'委外副料回收 {order.number}',
    )
    OtherInItem.objects.create(
        other_in=other_in,
        goods_id=goods_id,
        unit_id=goods.unit_id,
        quantity=qty,
        price=cost,
        amount=amount,
    )

    inventory, _ = Inventory.objects.get_or_create(
        warehouse_id=wh_id,
        goods_id=goods_id,
        defaults={'total_quantity': 0, 'initial_quantity': 0},
    )
    qty_before = float(inventory.total_quantity or 0)
    inventory.total_quantity = qty_before + float(qty)
    inventory.has_stock = inventory.total_quantity > 0
    inventory.save(update_fields=['total_quantity', 'has_stock', 'sys_update_datetime'])
    apply_inbound_cost(
        inventory=inventory,
        inbound_qty=float(qty),
        unit_price=cost,
        qty_before=qty_before,
    )
    StockFlowService.create_flow(
        warehouse_id=wh_id,
        goods_id=goods_id,
        business_type='other_in',
        order_type='other_in',
        order_id=str(other_in.id),
        order_number=other_in.number,
        change_quantity=float(qty),
        price=cost,
        flow_date=datetime.combine(biz_date, datetime.now().time()),
        remark=f'委外副料回收 {order.number}',
    )
    return SubcontractByproduct.objects.create(
        order=order,
        number=SubcontractByproduct.get_number(),
        recovery_date=biz_date,
        goods_id=goods_id,
        warehouse_id=wh_id,
        quantity=qty,
        unit_cost=cost,
        amount=amount,
        other_in=other_in,
        remark=remark,
    )
