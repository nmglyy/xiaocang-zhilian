#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: purchase_api.py
@Desc: ERP采购管理模块 API - 采购订单、入库单、退货单等接口
"""
"""
ERP采购管理模块 API
"""
import logging
from typing import List
from datetime import date, datetime
from decimal import Decimal

from ninja import Router, Query
from ninja.pagination import paginate
from django.shortcuts import get_object_or_404
from django.db import transaction
from django.db.models import DecimalField, OuterRef, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from common.business_exceptions import raise_business_error
from common.data_scope import apply_data_scope, assert_object_in_scope
from common.error_codes import ErrorCode
from common.fu_crud import create, retrieve, delete, update
from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.erp.scope_utils import apply_owner_defaults
from core.erp.srm_service import assert_supplier_purchasable
from core.erp.budget_control import check_budget_allows
from core.erp.common_schema import StatusUpdateSchema
from core.erp.project_policy import assert_doc_project_required
from core.erp.status_service import (
    APPROVAL_TRANSITIONS,
    ORDER_TRANSITIONS,
    revert_stock_side_effects,
    validate_status_transition,
)
from core.erp.purchase_model import (
    PurchaseOrder, PurchaseOrderItem,
    PurchaseIn, PurchaseInItem,
    PurchaseReturn, PurchaseReturnItem
)
from core.erp.purchase_schema import (
    PurchaseOrderSchemaOut, PurchaseOrderSchemaIn, PurchaseOrderFilters,
    PurchaseOrderDetailSchema, PurchaseOrderItemSchemaOut,
    PurchaseInSchemaOut, PurchaseInSchemaIn, PurchaseInFilters,
    PurchaseInDetailSchema, PurchaseInItemSchemaOut,
    PurchaseReturnSchemaOut, PurchaseReturnSchemaIn, PurchaseReturnFilters,
    PurchaseReturnDetailSchema, PurchaseReturnItemSchemaOut,
)
from core.erp.stock_flow_service import StockFlowService
from core.erp.fulfillment_service import (
    FULFILLED_IN_STATUSES,
    get_purchase_order_fulfillment,
    maybe_auto_stock_after_order_approved,
    sync_purchase_order_fulfillment_status,
    validate_purchase_in_against_order,
)
from core.erp.credit_service import CREDIT_EXPOSURE_STATUSES, assert_supplier_credit
from core.erp.money_utils import calc_line_amounts, to_decimal
from core.erp.outbound_service import apply_outbound_line

logger = logging.getLogger(__name__)
router = Router()


def _inherit_purchase_dims(in_data: dict, purchase_order_id=None):
    """入库未填部门/项目时，从采购订单继承。"""
    if not purchase_order_id:
        return in_data
    if in_data.get('dept_id') and in_data.get('project_id'):
        return in_data
    order = (
        PurchaseOrder.objects.filter(id=purchase_order_id)
        .only('dept_id', 'project_id', 'project_name')
        .first()
    )
    if not order:
        return in_data
    if not in_data.get('dept_id') and order.dept_id:
        in_data['dept_id'] = str(order.dept_id)
    if not in_data.get('project_id') and order.project_id:
        in_data['project_id'] = order.project_id
        in_data['project_name'] = order.project_name
    return in_data


def _inherit_purchase_return_dims(return_data: dict, purchase_in_id=None):
    """退货未填部门/项目时，从采购入库单继承。"""
    if not purchase_in_id:
        return return_data
    if return_data.get('dept_id') and return_data.get('project_id'):
        return return_data
    pin = (
        PurchaseIn.objects.filter(id=purchase_in_id)
        .only('dept_id', 'project_id', 'project_name')
        .first()
    )
    if not pin:
        return return_data
    if not return_data.get('dept_id') and pin.dept_id:
        return_data['dept_id'] = str(pin.dept_id)
    if not return_data.get('project_id') and pin.project_id:
        return_data['project_id'] = pin.project_id
        return_data['project_name'] = pin.project_name
    return return_data


def _purchase_in_item_payload(item_data):
    payload = item_data.dict() if hasattr(item_data, "dict") else dict(item_data)
    return {
        "goods_id": payload["goods_id"],
        "purchase_order_item_id": payload.get("purchase_order_item_id"),
        "batch_id": payload.get("batch_id"),
        "batch_number": payload.get("batch_number"),
        "supplier_batch_no": payload.get("supplier_batch_no"),
        "production_date": payload.get("production_date"),
        "expiration_date": payload.get("expiration_date"),
        "quantity": payload["quantity"],
        "unit_id": payload["unit_id"],
        "price": payload["price"],
        "discount_rate": payload.get("discount_rate", 0),
        "tax_rate": payload.get("tax_rate", 0),
        "tax_profile_id": payload.get("tax_profile_id") or None,
        "remark": payload.get("remark"),
    }


# ==================== 采购订单 API ====================

@router.post("/purchase-order", response=PurchaseOrderDetailSchema, summary="创建采购订单")
def create_purchase_order(request, data: PurchaseOrderSchemaIn):
    """
    创建采购订单
    请求体包含订单基本信息和订单明细列表
    """
    with transaction.atomic():
        # S27：供应商准入校验（未激活/冻结/黑名单禁止下单）
        assert_supplier_purchasable(data.supplier_id)
        # 创建采购订单
        order_data = apply_owner_defaults(data.dict(exclude={'items'}), request.auth)
        order = PurchaseOrder(**order_data)
        order.sys_creator = request.auth
        order.save()

        # 创建订单明细
        total_amount = Decimal('0')
        for item_data in data.items:
            item = PurchaseOrderItem(
                purchase_order=order,
                **item_data.dict()
            )
            item.discount_amount, item.tax_amount, item.total_amount = calc_line_amounts(
                item.price, item.quantity, item.discount_rate, item.tax_rate,
            )
            item.save()
            total_amount += item.total_amount

        # 更新订单总金额
        order.total_amount = total_amount + to_decimal(order.other_amount)
        order.save()

        if order.status in CREDIT_EXPOSURE_STATUSES:
            assert_supplier_credit(order.supplier_id, additional_amount=order.total_amount)

    return order


@router.delete("/purchase-order/{order_id}", response=PurchaseOrderSchemaOut, summary="删除采购订单")
def delete_purchase_order(request, order_id: str):
    """删除采购订单"""
    order = get_object_or_404(PurchaseOrder, id=order_id)
    assert_object_in_scope(order, request.auth, "purchase_order")
    if order.status not in ['draft', 'cancelled']:
        raise_business_error(ErrorCode.ERP_DELETE_STATUS_FORBIDDEN, "只能删除草稿或已取消状态的订单")
    instance = delete(order_id, PurchaseOrder)
    return instance


@router.put("/purchase-order/{order_id}", response=PurchaseOrderDetailSchema, summary="更新采购订单")
def update_purchase_order(request, order_id: str, data: PurchaseOrderSchemaIn):
    """更新采购订单"""
    with transaction.atomic():
        order = get_object_or_404(PurchaseOrder, id=order_id)
        assert_object_in_scope(order, request.auth, "purchase_order")
        if order.status not in ['draft', 'pending']:
            raise_business_error(ErrorCode.ERP_UPDATE_STATUS_FORBIDDEN, "只能修改草稿或待审核状态的订单")

        # S27：更换供应商时校验新供应商准入（同供应商编辑其他字段不受影响）
        if str(data.supplier_id) != str(order.supplier_id):
            assert_supplier_purchasable(data.supplier_id)

        # 更新订单基本信息
        for field, value in data.dict(exclude={'items'}).items():
            setattr(order, field, value)
        order.sys_modifier = request.auth
        order.save()

        # 删除旧明细
        order.items.all().delete()

        # 创建新明细
        total_amount = Decimal('0')
        for item_data in data.items:
            item = PurchaseOrderItem(
                purchase_order=order,
                **item_data.dict()
            )
            item.discount_amount, item.tax_amount, item.total_amount = calc_line_amounts(
                item.price, item.quantity, item.discount_rate, item.tax_rate,
            )
            item.save()
            total_amount += item.total_amount

        order.total_amount = total_amount + to_decimal(order.other_amount)
        order.save()

        if order.status in CREDIT_EXPOSURE_STATUSES:
            assert_supplier_credit(
                order.supplier_id,
                additional_amount=order.total_amount,
                exclude_order_id=str(order.id),
            )

    return order


@router.get("/purchase-order", response=List[PurchaseOrderSchemaOut], summary="获取采购订单列表")
@paginate(MyPagination)
def list_purchase_order(request, filters: PurchaseOrderFilters = Query(...)):
    """获取采购订单列表 (分页)"""
    query_set = retrieve(request, PurchaseOrder, filters)
    query_set = apply_data_scope(query_set, request.auth, "purchase_order")
    query_set = query_set.select_related('supplier', 'warehouse', 'dept')

    ordered_sub = (
        PurchaseOrderItem.objects.filter(purchase_order_id=OuterRef('pk'), is_deleted=False)
        .values('purchase_order_id')
        .annotate(total=Sum('quantity'))
        .values('total')[:1]
    )
    received_sub = (
        PurchaseInItem.objects.filter(
            purchase_in__purchase_order_id=OuterRef('pk'),
            purchase_in__status__in=FULFILLED_IN_STATUSES,
            purchase_in__is_deleted=False,
            is_deleted=False,
        )
        .values('purchase_in__purchase_order_id')
        .annotate(total=Sum('quantity'))
        .values('total')[:1]
    )
    returned_sub = (
        PurchaseReturnItem.objects.filter(
            purchase_return__purchase_in__purchase_order_id=OuterRef('pk'),
            purchase_return__status__in=FULFILLED_IN_STATUSES,
            purchase_return__is_deleted=False,
            purchase_return__purchase_in__is_deleted=False,
            is_deleted=False,
        )
        .values('purchase_return__purchase_in__purchase_order_id')
        .annotate(total=Sum('quantity'))
        .values('total')[:1]
    )
    qty_field = DecimalField(max_digits=18, decimal_places=4)
    query_set = query_set.annotate(
        _ordered_qty=Coalesce(
            Subquery(ordered_sub),
            Value(0, output_field=qty_field),
            output_field=qty_field,
        ),
        _received_qty=Coalesce(
            Subquery(received_sub),
            Value(0, output_field=qty_field),
            output_field=qty_field,
        ),
        _returned_qty=Coalesce(
            Subquery(returned_sub),
            Value(0, output_field=qty_field),
            output_field=qty_field,
        ),
    )
    return query_set


@router.get("/purchase-order/{order_id}", response=PurchaseOrderDetailSchema, summary="获取采购订单详情")
def get_purchase_order(request, order_id: str):
    """获取采购订单详情（包含明细）"""
    order = get_object_or_404(
        PurchaseOrder.objects.select_related('supplier', 'warehouse', 'dept').prefetch_related('items__goods', 'items__unit'),
        id=order_id
    )
    assert_object_in_scope(order, request.auth, "purchase_order")
    return order


@router.get("/purchase-order/{order_id}/fulfillment", summary="获取采购订单履约进度")
def get_purchase_order_fulfillment_api(request, order_id: str, exclude_purchase_in_id: str = None):
    """各订单行已入/可入数量（可排除当前编辑中的入库单）"""
    order = get_object_or_404(PurchaseOrder, id=order_id)
    assert_object_in_scope(order, request.auth, "purchase_order")
    return get_purchase_order_fulfillment(order_id, exclude_purchase_in_id)


@router.put("/purchase-order/{order_id}/status", summary="更新采购订单状态")
def update_purchase_order_status(request, order_id: str, data: StatusUpdateSchema):
    """
    更新采购订单状态
    状态: draft, pending, approved, processing, completed, cancelled
    """
    valid_statuses = [s[0] for s in PurchaseOrder.STATUS_CHOICES]
    if data.status not in valid_statuses:
        raise_business_error(
            ErrorCode.ERP_INVALID_STATUS,
            f"无效的状态，可选值: {', '.join(valid_statuses)}",
            data={"valid_statuses": valid_statuses},
        )

    order = get_object_or_404(PurchaseOrder, id=order_id)
    assert_object_in_scope(order, request.auth, "purchase_order")
    old_status = order.status
    validate_status_transition(old_status, data.status, ORDER_TRANSITIONS, '采购订单')
    assert_doc_project_required(order, doc_label='采购订单', new_status=data.status)
    budget_warn = check_budget_allows(
        accounting_project_id=order.project_id,
        doc_label='采购订单',
        new_status=data.status,
        old_status=old_status,
        occupy_kind='purchase_order',
        doc=order,
    )
    if data.status in CREDIT_EXPOSURE_STATUSES and old_status not in CREDIT_EXPOSURE_STATUSES:
        # S27：订单生效前再校验一次（防建单后供应商被冻结/拉黑）
        assert_supplier_purchasable(order.supplier_id)
        assert_supplier_credit(order.supplier_id, additional_amount=order.total_amount)
    with transaction.atomic():
        order.status = data.status
        order.sys_modifier = request.auth
        order.save()
        if data.status == 'approved' and old_status != 'approved':
            maybe_auto_stock_after_order_approved(order, operator=request.auth)

    msg = f"订单状态已更新为: {order.get_status_display()}"
    if budget_warn:
        msg = f"{msg}；{budget_warn}"
    return response_success(msg)


# ==================== 采购入库单 API ====================

@router.post("/purchase-in", response=PurchaseInDetailSchema, summary="创建采购入库单")
def create_purchase_in(request, data: PurchaseInSchemaIn):
    """
    创建采购入库单
    请求体包含入库单基本信息和入库明细列表
    注意：创建时只保存单据，不更新库存，审核通过时才更新库存并记录流水
    """
    with transaction.atomic():
        item_payloads = [_purchase_in_item_payload(item_data) for item_data in data.items]
        if data.purchase_order_id:
            validate_purchase_in_against_order(str(data.purchase_order_id), item_payloads)

        # 创建采购入库单（部门/项目可从来源采购单继承）
        in_data = _inherit_purchase_dims(data.dict(exclude={'items'}), data.purchase_order_id)
        in_instance = PurchaseIn(**in_data)
        in_instance.sys_creator = request.auth
        in_instance.save()

        # 创建入库明细（不更新库存）
        total_amount = Decimal('0')
        for payload in item_payloads:
            item = PurchaseInItem(
                purchase_in=in_instance,
                **payload
            )
            item.discount_amount, item.tax_amount, item.total_amount = calc_line_amounts(
                item.price, item.quantity, item.discount_rate, item.tax_rate,
            )
            item.save()
            total_amount += item.total_amount

        # 更新入库单总金额
        in_instance.total_amount = total_amount
        in_instance.save()

    return in_instance


@router.put("/purchase-in/{in_id}", response=PurchaseInDetailSchema, summary="更新采购入库单")
def update_purchase_in(request, in_id: str, data: PurchaseInSchemaIn):
    """更新采购入库单（仅草稿或待审核状态可修改）"""
    in_instance = get_object_or_404(PurchaseIn, id=in_id)
    assert_object_in_scope(in_instance, request.auth, "purchase_in")
    if in_instance.status not in ['draft', 'pending']:
        raise_business_error(ErrorCode.ERP_UPDATE_STATUS_FORBIDDEN, "只能修改草稿或待审核状态的入库单")

    with transaction.atomic():
        item_payloads = [_purchase_in_item_payload(item_data) for item_data in data.items]
        order_id = data.purchase_order_id or in_instance.purchase_order_id
        if order_id:
            validate_purchase_in_against_order(str(order_id), item_payloads, exclude_purchase_in_id=str(in_instance.id))

        in_data = _inherit_purchase_dims(
            data.dict(exclude={'items'}),
            data.purchase_order_id or in_instance.purchase_order_id,
        )
        for key, value in in_data.items():
            setattr(in_instance, key, value)
        in_instance.save()

        in_instance.items.all().delete()

        total_amount = Decimal('0')
        for payload in item_payloads:
            item = PurchaseInItem(
                purchase_in=in_instance,
                **payload
            )
            item.discount_amount, item.tax_amount, item.total_amount = calc_line_amounts(
                item.price, item.quantity, item.discount_rate, item.tax_rate,
            )
            item.save()
            total_amount += item.total_amount

        in_instance.total_amount = total_amount
        in_instance.save()

    return in_instance


@router.delete("/purchase-in/{in_id}", response=PurchaseInSchemaOut, summary="删除采购入库单")
def delete_purchase_in(request, in_id: str):
    """删除采购入库单"""
    in_instance = get_object_or_404(PurchaseIn, id=in_id)
    assert_object_in_scope(in_instance, request.auth, "purchase_in")
    if in_instance.status not in ['draft', 'cancelled']:
        raise_business_error(ErrorCode.ERP_DELETE_STATUS_FORBIDDEN, "只能删除草稿或已取消状态的入库单")
    instance = delete(in_id, PurchaseIn)
    return instance


@router.get("/purchase-in", response=List[PurchaseInSchemaOut], summary="获取采购入库单列表")
@paginate(MyPagination)
def list_purchase_in(request, filters: PurchaseInFilters = Query(...)):
    """获取采购入库单列表 (分页)"""
    query_set = retrieve(request, PurchaseIn, filters)
    query_set = apply_data_scope(query_set, request.auth, "purchase_in")
    query_set = query_set.select_related('supplier', 'warehouse', 'purchase_order')
    return query_set


@router.get("/purchase-in/{in_id}", response=PurchaseInDetailSchema, summary="获取采购入库单详情")
def get_purchase_in(request, in_id: str):
    """获取采购入库单详情（包含明细）"""
    in_instance = get_object_or_404(
        PurchaseIn.objects.select_related('supplier', 'warehouse', 'purchase_order').prefetch_related('items__goods', 'items__unit', 'items__batch'),
        id=in_id
    )
    assert_object_in_scope(in_instance, request.auth, "purchase_in")
    return in_instance


@router.put("/purchase-in/{in_id}/status", summary="更新采购入库单状态")
def update_purchase_in_status(request, in_id: str, data: StatusUpdateSchema):
    """
    更新采购入库单状态
    状态: draft, pending, approved, completed, cancelled

    注意：审核通过(approved)时更新库存并记录流水
    """
    valid_statuses = [s[0] for s in PurchaseIn.STATUS_CHOICES]
    if data.status not in valid_statuses:
        raise_business_error(
            ErrorCode.ERP_INVALID_STATUS,
            f"无效的状态，可选值: {', '.join(valid_statuses)}",
            data={"valid_statuses": valid_statuses},
        )

    with transaction.atomic():
        in_instance = get_object_or_404(PurchaseIn, id=in_id)
        assert_object_in_scope(in_instance, request.auth, "purchase_in")
        old_status = in_instance.status
        validate_status_transition(old_status, data.status, APPROVAL_TRANSITIONS, '采购入库单')
        assert_doc_project_required(in_instance, doc_label='采购入库单', new_status=data.status)
        budget_warn = check_budget_allows(
            accounting_project_id=in_instance.project_id,
            doc_label='采购入库单',
            new_status=data.status,
            old_status=old_status,
            occupy_kind='purchase_in',
            doc=in_instance,
        )

        # 审核前再次校验超收（含并发）
        if data.status == 'approved' and old_status != 'approved' and in_instance.purchase_order_id:
            validate_purchase_in_against_order(
                str(in_instance.purchase_order_id),
                list(in_instance.items.all()),
                exclude_purchase_in_id=str(in_instance.id),
            )

        in_instance.status = data.status
        in_instance.sys_modifier = request.auth
        in_instance.save()

        # 审核通过时更新库存并记录流水
        # 服务跳过；套餐按 BOM 展开子件入库
        if data.status == 'approved' and old_status != 'approved':
            from core.erp.outbound_service import apply_inbound_line

            for item in in_instance.items.select_related('goods').all():
                goods = item.goods

                def _sync_batch(batch, _item=item):
                    if _item.batch_id != batch.id:
                        _item.batch = batch
                        _item.save(update_fields=["batch"])

                apply_inbound_line(
                    warehouse_id=in_instance.warehouse_id,
                    goods=goods,
                    quantity=item.quantity,
                    business_type='purchase_in',
                    order_type='purchase_in',
                    order_id=str(in_instance.id),
                    order_number=in_instance.number,
                    flow_date=datetime.combine(in_instance.in_date, datetime.now().time()),
                    unit_price=item.price,
                    preferred_batch_id=str(item.batch_id) if item.batch_id else None,
                    production_date=getattr(item, 'production_date', None) or in_instance.in_date,
                    batch_number=getattr(item, 'batch_number', None),
                    supplier_batch_no=getattr(item, 'supplier_batch_no', None),
                    expiration_date=getattr(item, 'expiration_date', None),
                    sync_item_batch=_sync_batch,
                )
            sync_purchase_order_fulfillment_status(str(in_instance.purchase_order_id) if in_instance.purchase_order_id else None)
        elif old_status in {'approved', 'completed'} and data.status not in {'approved', 'completed'}:
            revert_stock_side_effects(
                order_type='purchase_in',
                order_id=str(in_instance.id),
                remark=data.reason or data.remark or f'采购入库单状态从 {old_status} 回退到 {data.status}',
            )
            sync_purchase_order_fulfillment_status(str(in_instance.purchase_order_id) if in_instance.purchase_order_id else None)

        from core.erp.ledger_service import sync_purchase_in_voucher
        sync_purchase_in_voucher(in_instance, old_status, data.status)

    msg = f"入库单状态已更新为: {in_instance.get_status_display()}"
    if budget_warn:
        msg = f"{msg}；{budget_warn}"
    return response_success(msg)


# ==================== 采购退货单 API ====================

@router.post("/purchase-return", response=PurchaseReturnDetailSchema, summary="创建采购退货单")
def create_purchase_return(request, data: PurchaseReturnSchemaIn):
    """
    创建采购退货单
    请求体包含退货单基本信息和退货明细列表
    注意：创建时只保存单据，不更新库存，审核通过时才更新库存并记录流水
    """
    with transaction.atomic():
        # 创建采购退货单（未填项目时从入库单继承）
        return_data = _inherit_purchase_return_dims(
            data.dict(exclude={'items'}), data.purchase_in_id
        )
        from core.erp.return_source_service import validate_purchase_return_payload

        validate_purchase_return_payload(
            purchase_in_id=data.purchase_in_id,
            supplier_id=data.supplier_id,
            orphan_allowed=bool(data.orphan_allowed),
            orphan_reason=data.orphan_reason,
            items=[i.dict() for i in data.items],
        )
        return_instance = PurchaseReturn(**return_data)
        return_instance.sys_creator = request.auth
        return_instance.save()

        # 创建退货明细（不更新库存）
        total_amount = Decimal('0')
        for item_data in data.items:
            item = PurchaseReturnItem(
                purchase_return=return_instance,
                **item_data.dict()
            )
            item.discount_amount, item.tax_amount, item.total_amount = calc_line_amounts(
                item.price, item.quantity, item.discount_rate, item.tax_rate,
            )
            item.save()
            total_amount += item.total_amount

        # 更新退货单总金额
        return_instance.total_amount = total_amount
        return_instance.save()

    return return_instance


@router.put("/purchase-return/{return_id}", response=PurchaseReturnDetailSchema, summary="更新采购退货单")
def update_purchase_return(request, return_id: str, data: PurchaseReturnSchemaIn):
    """更新采购退货单"""
    with transaction.atomic():
        return_instance = get_object_or_404(PurchaseReturn.objects.select_for_update(), id=return_id)
        assert_object_in_scope(return_instance, request.auth, "purchase_return")
        if return_instance.status not in ['draft', 'pending']:
            raise_business_error(ErrorCode.ERP_UPDATE_STATUS_FORBIDDEN, "只能修改草稿或待审核状态的退货单")

        from core.erp.return_source_service import validate_purchase_return_payload

        validate_purchase_return_payload(
            purchase_in_id=data.purchase_in_id,
            supplier_id=data.supplier_id,
            orphan_allowed=bool(data.orphan_allowed),
            orphan_reason=data.orphan_reason,
            items=[i.dict() for i in data.items],
            exclude_return_id=str(return_instance.id),
        )
        return_data = _inherit_purchase_return_dims(
            data.dict(exclude={'items'}), data.purchase_in_id
        )
        for field, value in return_data.items():
            setattr(return_instance, field, value)
        return_instance.sys_modifier = request.auth
        return_instance.save()

        return_instance.items.all().delete()

        total_amount = Decimal('0')
        for item_data in data.items:
            item = PurchaseReturnItem(
                purchase_return=return_instance,
                **item_data.dict()
            )
            item.discount_amount, item.tax_amount, item.total_amount = calc_line_amounts(
                item.price, item.quantity, item.discount_rate, item.tax_rate,
            )
            item.save()
            total_amount += item.total_amount

        return_instance.total_amount = total_amount
        return_instance.save()

    return return_instance


@router.delete("/purchase-return/{return_id}", response=PurchaseReturnSchemaOut, summary="删除采购退货单")
def delete_purchase_return(request, return_id: str):
    """删除采购退货单"""
    return_instance = get_object_or_404(PurchaseReturn, id=return_id)
    assert_object_in_scope(return_instance, request.auth, "purchase_return")
    if return_instance.status not in ['draft', 'cancelled']:
        raise_business_error(ErrorCode.ERP_DELETE_STATUS_FORBIDDEN, "只能删除草稿或已取消状态的退货单")
    instance = delete(return_id, PurchaseReturn)
    return instance


@router.get("/purchase-return", response=List[PurchaseReturnSchemaOut], summary="获取采购退货单列表")
@paginate(MyPagination)
def list_purchase_return(request, filters: PurchaseReturnFilters = Query(...)):
    """获取采购退货单列表 (分页)"""
    query_set = retrieve(request, PurchaseReturn, filters)
    query_set = apply_data_scope(query_set, request.auth, "purchase_return")
    query_set = query_set.select_related('supplier', 'warehouse', 'purchase_in')
    return query_set


@router.get("/purchase-return/{return_id}", response=PurchaseReturnDetailSchema, summary="获取采购退货单详情")
def get_purchase_return(request, return_id: str):
    """获取采购退货单详情（包含明细）"""
    return_instance = get_object_or_404(
        PurchaseReturn.objects.select_related('supplier', 'warehouse', 'purchase_in').prefetch_related('items__goods', 'items__unit', 'items__batch'),
        id=return_id
    )
    assert_object_in_scope(return_instance, request.auth, "purchase_return")
    return return_instance


@router.put("/purchase-return/{return_id}/status", summary="更新采购退货单状态")
def update_purchase_return_status(request, return_id: str, data: StatusUpdateSchema):
    """
    更新采购退货单状态
    状态: draft, pending, approved, completed, cancelled

    注意：审核通过(approved)时更新库存并记录流水（出库）
    """
    valid_statuses = [s[0] for s in PurchaseReturn.STATUS_CHOICES]
    if data.status not in valid_statuses:
        raise_business_error(
            ErrorCode.ERP_INVALID_STATUS,
            f"无效的状态，可选值: {', '.join(valid_statuses)}",
            data={"valid_statuses": valid_statuses},
        )

    with transaction.atomic():
        return_instance = get_object_or_404(PurchaseReturn.objects.select_for_update(), id=return_id)
        assert_object_in_scope(return_instance, request.auth, "purchase_return")
        old_status = return_instance.status
        validate_status_transition(old_status, data.status, APPROVAL_TRANSITIONS, '采购退货单')
        if old_status in {'approved', 'completed'} and data.status not in {'approved', 'completed'}:
            from core.erp.finance_model import ReturnRefund
            # S119/审计#08：原实现只拦 completed——草稿退款单会悬空：
            # 退货单撤销后，草稿退款仍可完成付款，钱出去了单已撤销。
            # 拦截所有未取消（draft/completed）退款单。
            refund_draft = ReturnRefund.objects.filter(
                purchase_return=return_instance,
                is_deleted=False,
            ).exclude(status='cancelled').first()
            if refund_draft:
                label = '已完成' if refund_draft.status == 'completed' else '草稿（进行中）'
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    f'该采购退货单存在{label}退款单（{refund_draft.number}），'
                    '请先取消退款单再撤销退货单',
                )
        assert_doc_project_required(return_instance, doc_label='采购退货单', new_status=data.status)
        if data.status == 'approved' and old_status != 'approved':
            from core.erp.return_source_service import assert_purchase_return_approvable

            assert_purchase_return_approvable(return_instance)
        return_instance.status = data.status
        return_instance.sys_modifier = request.auth
        return_instance.save()

        # 审核通过时更新库存并记录流水（出库）
        # 服务类商品跳过扣库存；套餐按 BOM 展开子件出库
        if data.status == 'approved' and old_status != 'approved':
            for item in return_instance.items.select_related('goods').all():
                apply_outbound_line(
                    warehouse_id=return_instance.warehouse_id,
                    goods=item.goods,
                    quantity=item.quantity,
                    business_type='purchase_return',
                    order_type='purchase_return',
                    order_id=str(return_instance.id),
                    order_number=return_instance.number,
                    flow_date=datetime.combine(return_instance.return_date, datetime.now().time()),
                    preferred_batch_id=str(item.batch_id) if item.batch_id else None,
                    use_cost_as_price=True,
                )
        elif old_status in {'approved', 'completed'} and data.status not in {'approved', 'completed'}:
            revert_stock_side_effects(
                order_type='purchase_return',
                order_id=str(return_instance.id),
                remark=data.reason or data.remark or f'采购退货单状态从 {old_status} 回退到 {data.status}',
            )

        from core.erp.ledger_service import sync_purchase_return_voucher
        sync_purchase_return_voucher(return_instance, old_status, data.status)

    return response_success(f"退货单状态已更新为: {return_instance.get_status_display()}")
