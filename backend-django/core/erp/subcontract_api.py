# -*- coding: utf-8 -*-
"""S11：整单委外 API"""
from datetime import date
from decimal import Decimal
from typing import List, Optional

from django.shortcuts import get_object_or_404
from ninja import Router, Schema

from common.fu_schema import response_success
from core.erp.subcontract_model import (
    SubcontractIssue,
    SubcontractOrder,
    SubcontractReceipt,
)
from core.erp.subcontract_service import (
    cancel_subcontract_order,
    close_subcontract_order,
    confirm_subcontract_order,
    convert_subcontract_to_purchase_order,
    create_subcontract_order,
    issue_subcontract_materials,
    list_payable_statement,
    receive_subcontract,
    register_subcontract_byproduct,
    register_subcontract_loss,
)

router = Router()


class SubcontractOrderIn(Schema):
    number: Optional[str] = None
    supplier_id: str
    product_id: str
    warehouse_id: str
    plan_qty: Decimal
    process_unit_price: Decimal = Decimal('0')
    due_date: Optional[date] = None
    work_order_id: Optional[str] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    remark: Optional[str] = None


class IssueLineIn(Schema):
    material_id: str
    unit_id: Optional[str] = None
    quantity: Decimal


class IssueIn(Schema):
    lines: List[IssueLineIn]
    issue_date: Optional[date] = None
    remark: Optional[str] = None


class ReceiveIn(Schema):
    good_qty: Decimal = Decimal('0')
    scrap_qty: Decimal = Decimal('0')
    process_unit_price: Optional[Decimal] = None
    receipt_date: Optional[date] = None
    remark: Optional[str] = None


class CloseIn(Schema):
    remark: Optional[str] = None


def _order_out(order: SubcontractOrder) -> dict:
    return {
        'id': str(order.id),
        'number': order.number,
        'work_order_id': str(order.work_order_id) if order.work_order_id else None,
        'work_order_number': order.work_order.number if order.work_order_id else None,
        'work_order_op_id': str(order.work_order_op_id) if order.work_order_op_id else None,
        'work_order_op_name': (
            f'{order.work_order_op.seq}-{order.work_order_op.name}'
            if order.work_order_op_id
            else None
        ),
        'is_op_subcontract': bool(order.work_order_op_id),
        'purchase_order_id': str(order.purchase_order_id) if order.purchase_order_id else None,
        'purchase_order_number': (
            order.purchase_order.number if order.purchase_order_id else None
        ),
        'supplier_id': str(order.supplier_id),
        'supplier_name': order.supplier.name if order.supplier_id else None,
        'product_id': str(order.product_id),
        'product_number': order.product.number if order.product_id else None,
        'product_name': order.product.name if order.product_id else None,
        'warehouse_id': str(order.warehouse_id),
        'warehouse_name': order.warehouse.name if order.warehouse_id else None,
        'plan_qty': order.plan_qty,
        'received_qty': order.received_qty,
        'scrap_qty': order.scrap_qty,
        'process_unit_price': order.process_unit_price,
        'process_amount': order.process_amount,
        'material_cost': order.material_cost,
        'payable_amount': order.payable_amount,
        'settled_amount': order.settled_amount,
        'due_date': order.due_date,
        'status': order.status,
        'status_display': order.get_status_display(),
        'project_id': order.project_id,
        'project_name': order.project_name,
        'remark': order.remark,
    }


def _issue_out(issue: SubcontractIssue) -> dict:
    return {
        'id': str(issue.id),
        'number': issue.number,
        'order_id': str(issue.order_id),
        'issue_date': issue.issue_date,
        'total_quantity': issue.total_quantity,
        'total_amount': issue.total_amount,
        'other_out_number': issue.other_out.number if issue.other_out_id else None,
        'remark': issue.remark,
        'lines': [
            {
                'material_id': str(line.material_id),
                'material_number': line.material.number if line.material_id else None,
                'material_name': line.material.name if line.material_id else None,
                'unit_id': str(line.unit_id),
                'quantity': line.quantity,
                'unit_cost': line.unit_cost,
                'amount': line.amount,
            }
            for line in issue.lines.select_related('material').all()
        ],
    }


def _receipt_out(receipt: SubcontractReceipt) -> dict:
    return {
        'id': str(receipt.id),
        'number': receipt.number,
        'order_id': str(receipt.order_id),
        'receipt_date': receipt.receipt_date,
        'good_qty': receipt.good_qty,
        'scrap_qty': receipt.scrap_qty,
        'process_unit_price': receipt.process_unit_price,
        'process_amount': receipt.process_amount,
        'material_cost': receipt.material_cost,
        'unit_cost': receipt.unit_cost,
        'remark': receipt.remark,
    }


@router.get('/subcontract', summary='委外单列表')
def list_subcontracts(request, status: Optional[str] = None, supplier_id: Optional[str] = None):
    qs = SubcontractOrder.objects.select_related(
        'supplier', 'product', 'warehouse', 'work_order', 'purchase_order'
    ).filter(is_deleted=False)
    if status:
        qs = qs.filter(status=status)
    if supplier_id:
        qs = qs.filter(supplier_id=supplier_id)
    return [_order_out(o) for o in qs[:200]]


@router.get('/subcontract/number/next', summary='下一委外单号')
def next_subcontract_number(request):
    return {'number': SubcontractOrder.get_number()}


@router.get('/subcontract/payable-statement', summary='委外加工费对账')
def api_payable_statement(request, supplier_id: Optional[str] = None):
    return list_payable_statement(supplier_id)


@router.get('/subcontract/{order_id}', summary='委外单详情')
def get_subcontract(request, order_id: str):
    order = get_object_or_404(
        SubcontractOrder.objects.select_related(
            'supplier', 'product', 'warehouse', 'work_order'
        ),
        id=order_id,
        is_deleted=False,
    )
    data = _order_out(order)
    data['issues'] = [_issue_out(i) for i in order.issues.select_related('other_out').all()]
    data['receipts'] = [_receipt_out(r) for r in order.receipts.all()]
    data['losses'] = [
        {
            'id': str(x.id),
            'number': x.number,
            'loss_qty': x.loss_qty,
            'loss_rate': x.loss_rate,
            'over_threshold': x.over_threshold,
            'amount': x.amount,
            'remark': x.remark,
        }
        for x in order.losses.all()
    ]
    data['byproducts'] = [
        {
            'id': str(x.id),
            'number': x.number,
            'goods_id': str(x.goods_id),
            'quantity': x.quantity,
            'amount': x.amount,
            'remark': x.remark,
        }
        for x in order.byproducts.all()
    ]
    return data


@router.post('/subcontract', summary='创建委外单')
def api_create_subcontract(request, data: SubcontractOrderIn):
    order = create_subcontract_order(
        supplier_id=data.supplier_id,
        product_id=data.product_id,
        warehouse_id=data.warehouse_id,
        plan_qty=data.plan_qty,
        process_unit_price=data.process_unit_price,
        due_date=data.due_date,
        work_order_id=data.work_order_id,
        project_id=data.project_id,
        project_name=data.project_name,
        remark=data.remark,
        number=data.number,
        user=getattr(request, 'auth', None),
    )
    order = SubcontractOrder.objects.select_related(
        'supplier', 'product', 'warehouse', 'work_order'
    ).get(id=order.id)
    return _order_out(order)


@router.post('/subcontract/{order_id}/confirm', summary='确认委外单')
def api_confirm_subcontract(request, order_id: str):
    order = get_object_or_404(SubcontractOrder, id=order_id, is_deleted=False)
    order = confirm_subcontract_order(order)
    order.refresh_from_db()
    order = SubcontractOrder.objects.select_related(
        'supplier', 'product', 'warehouse', 'work_order'
    ).get(id=order.id)
    return _order_out(order)


@router.post('/subcontract/{order_id}/cancel', summary='取消委外单')
def api_cancel_subcontract(request, order_id: str):
    order = get_object_or_404(SubcontractOrder, id=order_id, is_deleted=False)
    order = cancel_subcontract_order(order)
    return response_success(msg='已取消')


@router.post('/subcontract/{order_id}/issue', summary='委外发料')
def api_issue_subcontract(request, order_id: str, data: IssueIn):
    order = get_object_or_404(SubcontractOrder, id=order_id, is_deleted=False)
    issue = issue_subcontract_materials(
        order,
        [line.dict() for line in data.lines],
        issue_date=data.issue_date,
        remark=data.remark,
    )
    return _issue_out(SubcontractIssue.objects.select_related('other_out').get(id=issue.id))


@router.post('/subcontract/{order_id}/receive', summary='委外收货')
def api_receive_subcontract(request, order_id: str, data: ReceiveIn):
    order = get_object_or_404(SubcontractOrder, id=order_id, is_deleted=False)
    receipt = receive_subcontract(
        order,
        good_qty=data.good_qty,
        scrap_qty=data.scrap_qty,
        process_unit_price=data.process_unit_price,
        receipt_date=data.receipt_date,
        remark=data.remark,
    )
    return _receipt_out(receipt)


@router.post('/subcontract/{order_id}/close', summary='关闭委外单')
def api_close_subcontract(request, order_id: str, data: CloseIn = CloseIn()):
    order = get_object_or_404(SubcontractOrder, id=order_id, is_deleted=False)
    order = close_subcontract_order(order, remark=data.remark)
    order = SubcontractOrder.objects.select_related(
        'supplier', 'product', 'warehouse', 'work_order', 'purchase_order'
    ).get(id=order.id)
    return _order_out(order)


@router.post('/subcontract/{order_id}/to-purchase', summary='委外转采购订单')
def api_subcontract_to_purchase(request, order_id: str):
    order = get_object_or_404(SubcontractOrder, id=order_id, is_deleted=False)
    po = convert_subcontract_to_purchase_order(
        order, user=getattr(request, 'auth', None)
    )
    order = SubcontractOrder.objects.select_related(
        'supplier', 'product', 'warehouse', 'work_order', 'purchase_order'
    ).get(id=order.id)
    data = _order_out(order)
    data['purchase_order'] = {
        'id': str(po.id),
        'number': po.number,
        'total_amount': po.total_amount,
        'status': po.status,
    }
    return data


class LossIn(Schema):
    loss_qty: Decimal
    material_id: Optional[str] = None
    threshold_rate: Decimal = Decimal('5')
    loss_date: Optional[date] = None
    remark: Optional[str] = None


class ByproductIn(Schema):
    goods_id: str
    quantity: Decimal
    warehouse_id: Optional[str] = None
    unit_cost: Decimal = Decimal('0')
    recovery_date: Optional[date] = None
    remark: Optional[str] = None


@router.post('/subcontract/{order_id}/loss', summary='登记委外损耗')
def api_subcontract_loss(request, order_id: str, data: LossIn):
    order = get_object_or_404(SubcontractOrder, id=order_id, is_deleted=False)
    loss = register_subcontract_loss(
        order,
        loss_qty=data.loss_qty,
        material_id=data.material_id,
        threshold_rate=data.threshold_rate,
        loss_date=data.loss_date,
        remark=data.remark,
    )
    return {
        'id': str(loss.id),
        'number': loss.number,
        'loss_qty': loss.loss_qty,
        'loss_rate': loss.loss_rate,
        'threshold_rate': loss.threshold_rate,
        'over_threshold': loss.over_threshold,
        'amount': loss.amount,
        'remark': loss.remark,
    }


@router.post('/subcontract/{order_id}/byproduct', summary='委外副料回收')
def api_subcontract_byproduct(request, order_id: str, data: ByproductIn):
    order = get_object_or_404(SubcontractOrder, id=order_id, is_deleted=False)
    bp = register_subcontract_byproduct(
        order,
        goods_id=data.goods_id,
        quantity=data.quantity,
        warehouse_id=data.warehouse_id,
        unit_cost=data.unit_cost,
        recovery_date=data.recovery_date,
        remark=data.remark,
    )
    return {
        'id': str(bp.id),
        'number': bp.number,
        'goods_id': str(bp.goods_id),
        'warehouse_id': str(bp.warehouse_id),
        'quantity': bp.quantity,
        'unit_cost': bp.unit_cost,
        'amount': bp.amount,
        'other_in_id': str(bp.other_in_id) if bp.other_in_id else None,
    }
