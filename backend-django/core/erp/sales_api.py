#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: sales_api.py
@Desc: ERP销售管理模块 API - 销售订单、出库单、退货单等接口
"""
"""
ERP销售管理模块 API
"""
import logging
from typing import List, Optional
from datetime import date, datetime
from decimal import Decimal

from ninja import Router, Query, Schema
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
from common.fu_schema import FuFilters, response_success
from core.erp.scope_utils import apply_owner_defaults
from core.erp.common_schema import StatusUpdateSchema
from core.erp.project_policy import assert_doc_project_required
from core.erp.status_service import (
    APPROVAL_TRANSITIONS,
    ORDER_TRANSITIONS,
    revert_stock_side_effects,
    validate_status_transition,
)
from core.erp.sales_model import (
    SalesOrder, SalesOrderItem,
    SalesOut, SalesOutItem,
    SalesReturn, SalesReturnItem
)
from core.erp.fulfillment_service import (
    FULFILLED_IN_STATUSES,
    get_sales_order_fulfillment,
    maybe_auto_stock_after_order_approved,
    validate_sales_out_against_order,
)
from core.erp.credit_service import CREDIT_EXPOSURE_STATUSES, assert_client_credit
from core.erp.event_bus_service import replay_event
from core.erp.event_model import EventLog
from core.erp.money_utils import calc_line_amounts
from core.erp.sales_split_service import child_orders_tree, split_sales_order
from core.erp.sales_merge_service import list_merge_candidates, merge_sales_orders
from core.erp.sales_schema import (
    SalesOrderSchemaOut, SalesOrderSchemaIn, SalesOrderFilters,
    SalesOrderDetailSchema, SalesOrderItemSchemaOut,
    SalesOutSchemaOut, SalesOutSchemaIn, SalesOutFilters,
    SalesOutDetailSchema, SalesOutItemSchemaOut,
    SalesReturnSchemaOut, SalesReturnSchemaIn, SalesReturnFilters,
    SalesReturnDetailSchema, SalesReturnItemSchemaOut,
)
from core.erp.stock_flow_service import StockFlowService

logger = logging.getLogger(__name__)
router = Router()


def _calc_line_amounts(price, quantity, discount_rate=0, tax_rate=0):
    return calc_line_amounts(price, quantity, discount_rate, tax_rate)


# ==================== 销售订单 API ====================

@router.post("/sales-order", response=SalesOrderDetailSchema, summary="创建销售订单")
def create_sales_order(request, data: SalesOrderSchemaIn):
    """
    创建销售订单
    请求体包含订单基本信息和订单明细列表
    """
    with transaction.atomic():
        # 创建销售订单
        order_data = apply_owner_defaults(data.model_dump(exclude={'items'}), request.auth)
        order = SalesOrder(**order_data)
        order.sys_creator = request.auth
        order.save()

        # 创建订单明细
        total_amount = Decimal('0')
        for item_data in data.items:
            item_payload = item_data.model_dump()
            item = SalesOrderItem(
                sales_order=order,
                **item_payload
            )
            item.discount_amount, item.tax_amount, item.total_amount = _calc_line_amounts(
                item.price,
                item.quantity,
                item.discount_rate,
                item.tax_rate,
            )
            item.save()
            total_amount += item.total_amount

        # 更新订单总金额
        order.total_amount = total_amount
        order.save()

        if order.status in CREDIT_EXPOSURE_STATUSES:
            assert_client_credit(order.client_id, additional_amount=total_amount)

    return order


@router.get("/sales-order", response=List[SalesOrderSchemaOut], summary="获取销售订单列表")
@paginate(MyPagination)
def list_sales_order(request, filters: SalesOrderFilters = Query(...)):
    """获取销售订单列表 (分页)"""
    query_set = retrieve(request, SalesOrder, filters)
    query_set = apply_data_scope(query_set, request.auth, "sales_order")
    query_set = query_set.select_related('client', 'warehouse', 'dept')

    ordered_sub = (
        SalesOrderItem.objects.filter(sales_order_id=OuterRef('pk'), is_deleted=False)
        .values('sales_order_id')
        .annotate(total=Sum('quantity'))
        .values('total')[:1]
    )
    shipped_sub = (
        SalesOutItem.objects.filter(
            sales_out__sales_order_id=OuterRef('pk'),
            sales_out__status__in=FULFILLED_IN_STATUSES,
            sales_out__is_deleted=False,
            is_deleted=False,
        )
        .values('sales_out__sales_order_id')
        .annotate(total=Sum('quantity'))
        .values('total')[:1]
    )
    returned_sub = (
        SalesReturnItem.objects.filter(
            sales_return__sales_out__sales_order_id=OuterRef('pk'),
            sales_return__status__in=FULFILLED_IN_STATUSES,
            sales_return__is_deleted=False,
            sales_return__sales_out__is_deleted=False,
            is_deleted=False,
        )
        .values('sales_return__sales_out__sales_order_id')
        .annotate(total=Sum('quantity'))
        .values('total')[:1]
    )
    query_set = query_set.annotate(
        _ordered_qty=Coalesce(
            Subquery(ordered_sub),
            Value(0, output_field=DecimalField(max_digits=18, decimal_places=4)),
            output_field=DecimalField(max_digits=18, decimal_places=4),
        ),
        _shipped_qty=Coalesce(
            Subquery(shipped_sub),
            Value(0, output_field=DecimalField(max_digits=18, decimal_places=4)),
            output_field=DecimalField(max_digits=18, decimal_places=4),
        ),
        _returned_qty=Coalesce(
            Subquery(returned_sub),
            Value(0, output_field=DecimalField(max_digits=18, decimal_places=4)),
            output_field=DecimalField(max_digits=18, decimal_places=4),
        ),
    )
    return query_set


@router.delete("/sales-order/{order_id}", response=SalesOrderSchemaOut, summary="删除销售订单")
def delete_sales_order(request, order_id: str):
    """删除销售订单"""
    order = get_object_or_404(SalesOrder, id=order_id)
    assert_object_in_scope(order, request.auth, "sales_order")
    if order.status not in ['draft', 'cancelled']:
        raise_business_error(ErrorCode.ERP_DELETE_STATUS_FORBIDDEN, "只能删除草稿或已取消状态的订单")
    instance = delete(order_id, SalesOrder)
    return instance


@router.put("/sales-order/{order_id}", response=SalesOrderDetailSchema, summary="更新销售订单")
def update_sales_order(request, order_id: str, data: SalesOrderSchemaIn):
    """更新销售订单"""
    with transaction.atomic():
        order = get_object_or_404(SalesOrder, id=order_id)
        assert_object_in_scope(order, request.auth, "sales_order")
        if order.status not in ['draft', 'pending']:
            raise_business_error(ErrorCode.ERP_UPDATE_STATUS_FORBIDDEN, "只能修改草稿或待审核状态的订单")

        # 更新订单基本信息
        for field, value in data.model_dump(exclude={'items'}).items():
            setattr(order, field, value)
        order.sys_modifier = request.auth
        order.save()

        # 删除旧明细
        order.items.all().delete()

        # 创建新明细
        total_amount = Decimal('0')
        for item_data in data.items:
            item_payload = item_data.model_dump()
            item = SalesOrderItem(
                sales_order=order,
                **item_payload
            )
            item.discount_amount, item.tax_amount, item.total_amount = _calc_line_amounts(
                item.price,
                item.quantity,
                item.discount_rate,
                item.tax_rate,
            )
            item.save()
            total_amount += item.total_amount

        order.total_amount = total_amount
        order.save()

        if order.status in CREDIT_EXPOSURE_STATUSES:
            assert_client_credit(
                order.client_id,
                additional_amount=total_amount,
                exclude_order_id=str(order.id),
            )

    return order


@router.get("/sales-order/{order_id}", response=SalesOrderDetailSchema, summary="获取销售订单详情")
def get_sales_order(request, order_id: str):
    """获取销售订单详情（包含明细）"""
    order = get_object_or_404(
        SalesOrder.objects.select_related('client', 'warehouse', 'dept').prefetch_related('items__goods', 'items__unit'),
        id=order_id
    )
    assert_object_in_scope(order, request.auth, "sales_order")
    return order


@router.get("/sales-order/{order_id}/fulfillment", summary="获取销售订单履约进度")
def get_sales_order_fulfillment_api(request, order_id: str, exclude_sales_out_id: str = None):
    """各订单行已出/可出数量（可排除当前编辑中的出库单）"""
    order = get_object_or_404(SalesOrder, id=order_id)
    assert_object_in_scope(order, request.auth, "sales_order")
    return get_sales_order_fulfillment(order_id, exclude_sales_out_id)


@router.put("/sales-order/{order_id}/status", summary="更新销售订单状态")
def update_sales_order_status(request, order_id: str, data: StatusUpdateSchema):
    """
    更新销售订单状态
    状态: draft, pending, approved, processing, completed, cancelled
    """
    valid_statuses = [s[0] for s in SalesOrder.STATUS_CHOICES]
    if data.status not in valid_statuses:
        raise_business_error(
            ErrorCode.ERP_INVALID_STATUS,
            f"无效的状态，可选值: {', '.join(valid_statuses)}",
            data={"valid_statuses": valid_statuses},
        )

    order = get_object_or_404(SalesOrder, id=order_id)
    assert_object_in_scope(order, request.auth, "sales_order")
    old_status = order.status
    validate_status_transition(old_status, data.status, ORDER_TRANSITIONS, '销售订单')
    assert_doc_project_required(order, doc_label='销售订单', new_status=data.status)
    if data.status in CREDIT_EXPOSURE_STATUSES and old_status not in CREDIT_EXPOSURE_STATUSES:
        assert_client_credit(order.client_id, additional_amount=order.total_amount)
    with transaction.atomic():
        order.status = data.status
        order.sys_modifier = request.auth
        order.save()
        if data.status == 'approved' and old_status != 'approved':
            maybe_auto_stock_after_order_approved(order, operator=request.auth)

    return response_success(f"订单状态已更新为: {order.get_status_display()}")


# ==================== 销售出库单 API ====================

def _inherit_sales_dims(out_data: dict, sales_order_id: Optional[str] = None, sales_out_id: Optional[str] = None):
    """出库/退货未填部门项目时，从来源单继承（对齐用友：来源单维度下推）。"""
    if sales_order_id and (not out_data.get('dept_id') or not out_data.get('project_id')):
        order = (
            SalesOrder.objects.filter(id=sales_order_id)
            .only('dept_id', 'project_id', 'project_name')
            .first()
        )
        if order:
            if not out_data.get('dept_id') and order.dept_id:
                out_data['dept_id'] = str(order.dept_id)
            if not out_data.get('project_id') and order.project_id:
                out_data['project_id'] = order.project_id
                out_data['project_name'] = order.project_name
    if sales_out_id and (not out_data.get('dept_id') or not out_data.get('project_id')):
        src = (
            SalesOut.objects.filter(id=sales_out_id)
            .only('dept_id', 'project_id', 'project_name', 'sales_order_id')
            .first()
        )
        if src:
            if not out_data.get('dept_id') and src.dept_id:
                out_data['dept_id'] = str(src.dept_id)
            if not out_data.get('project_id') and src.project_id:
                out_data['project_id'] = src.project_id
                out_data['project_name'] = src.project_name
            elif not out_data.get('project_id') and src.sales_order_id:
                _inherit_sales_dims(out_data, sales_order_id=str(src.sales_order_id))
    if out_data.get('project_id') and not out_data.get('project_name'):
        try:
            from core.erp.ledger_model import AccountingProject

            p = AccountingProject.objects.filter(
                id=out_data['project_id'], is_deleted=False
            ).first()
            if p:
                out_data['project_name'] = p.name
        except Exception:
            pass
    return out_data


@router.post("/sales-out", response=SalesOutDetailSchema, summary="创建销售出库单")
def create_sales_out(request, data: SalesOutSchemaIn):
    """
    创建销售出库单
    请求体包含出库单基本信息和出库明细列表
    注意：创建时只保存单据，不更新库存，审核通过时才更新库存并记录流水
    """
    with transaction.atomic():
        if data.sales_order_id:
            validate_sales_out_against_order(str(data.sales_order_id), data.items)

        # 创建销售出库单
        out_data = data.model_dump(exclude={'items'})
        _inherit_sales_dims(out_data, sales_order_id=data.sales_order_id)
        out_instance = SalesOut(**out_data)
        out_instance.sys_creator = request.auth
        out_instance.save()

        # 创建出库明细（不更新库存）
        total_amount = Decimal('0')
        for item_data in data.items:
            item_payload = item_data.model_dump()
            item = SalesOutItem(
                sales_out=out_instance,
                **item_payload
            )
            item.discount_amount, item.tax_amount, item.total_amount = _calc_line_amounts(
                item.price,
                item.quantity,
                item.discount_rate,
                item.tax_rate,
            )
            item.save()
            total_amount += item.total_amount

        # 更新出库单总金额
        out_instance.total_amount = total_amount
        out_instance.save()

    return out_instance


@router.delete("/sales-out/{out_id}", response=SalesOutSchemaOut, summary="删除销售出库单")
def delete_sales_out(request, out_id: str):
    """删除销售出库单"""
    out_instance = get_object_or_404(SalesOut, id=out_id)
    assert_object_in_scope(out_instance, request.auth, "sales_out")
    if out_instance.status not in ['draft', 'cancelled']:
        raise_business_error(ErrorCode.ERP_DELETE_STATUS_FORBIDDEN, "只能删除草稿或已取消状态的出库单")
    instance = delete(out_id, SalesOut)
    return instance


@router.get("/sales-out", response=List[SalesOutSchemaOut], summary="获取销售出库单列表")
@paginate(MyPagination)
def list_sales_out(request, filters: SalesOutFilters = Query(...)):
    """获取销售出库单列表 (分页)"""
    query_set = retrieve(request, SalesOut, filters)
    query_set = apply_data_scope(query_set, request.auth, "sales_out")
    query_set = query_set.select_related('client', 'warehouse', 'sales_order', 'dept')
    # S66：波次归属列（最近未取消波次），审核页能看到单据在不在波次里
    from core.erp.wave_pick_service import annotate_wave_number

    query_set = annotate_wave_number(query_set)
    return query_set


@router.get("/sales-out/{out_id}", response=SalesOutDetailSchema, summary="获取销售出库单详情")
def get_sales_out(request, out_id: str):
    """获取销售出库单详情（包含明细）"""
    from core.erp.wave_pick_service import annotate_wave_number

    out_instance = get_object_or_404(
        annotate_wave_number(
            SalesOut.objects.select_related('client', 'warehouse', 'sales_order', 'dept').prefetch_related('items__goods', 'items__unit', 'items__batch')
        ),
        id=out_id
    )
    assert_object_in_scope(out_instance, request.auth, "sales_out")
    return out_instance


@router.put("/sales-out/{out_id}", response=SalesOutDetailSchema, summary="更新销售出库单")
def update_sales_out(request, out_id: str, data: SalesOutSchemaIn):
    """更新销售出库单"""
    with transaction.atomic():
        out_instance = get_object_or_404(SalesOut, id=out_id)
        assert_object_in_scope(out_instance, request.auth, "sales_out")
        if out_instance.status not in ['draft', 'pending']:
            raise_business_error(ErrorCode.ERP_UPDATE_STATUS_FORBIDDEN, "只能修改草稿或待审核状态的出库单")

        order_id = data.sales_order_id or out_instance.sales_order_id
        if order_id:
            validate_sales_out_against_order(
                str(order_id),
                data.items,
                exclude_sales_out_id=str(out_instance.id),
            )

        for field, value in data.model_dump(exclude={'items'}).items():
            setattr(out_instance, field, value)
        out_instance.sys_modifier = request.auth
        out_instance.save()

        out_instance.items.all().delete()

        total_amount = Decimal('0')
        for item_data in data.items:
            item_payload = item_data.model_dump()
            item = SalesOutItem(
                sales_out=out_instance,
                **item_payload
            )
            item.discount_amount, item.tax_amount, item.total_amount = _calc_line_amounts(
                item.price,
                item.quantity,
                item.discount_rate,
                item.tax_rate,
            )
            item.save()
            total_amount += item.total_amount

        out_instance.total_amount = total_amount
        out_instance.save()

    return out_instance


@router.put("/sales-out/{out_id}/status", summary="更新销售出库单状态")
def update_sales_out_status(request, out_id: str, data: StatusUpdateSchema):
    """
    更新销售出库单状态
    状态: draft, pending, approved, completed, cancelled

    注意：审核通过(approved)时更新库存并记录流水（出库）。
    S65：副作用逻辑抽到 sales_out_service.transition_sales_out，
    与波次推审核共用同一条路径。
    """
    valid_statuses = [s[0] for s in SalesOut.STATUS_CHOICES]
    if data.status not in valid_statuses:
        raise_business_error(
            ErrorCode.ERP_INVALID_STATUS,
            f"无效的状态，可选值: {', '.join(valid_statuses)}",
            data={"valid_statuses": valid_statuses},
        )

    out_instance = get_object_or_404(SalesOut, id=out_id)
    assert_object_in_scope(out_instance, request.auth, "sales_out")

    from core.erp.sales_out_service import transition_sales_out

    out_instance = transition_sales_out(
        out=out_instance,
        target_status=data.status,
        user=request.auth,
        reason=data.reason or data.remark,
    )

    return response_success(f"出库单状态已更新为: {out_instance.get_status_display()}")


# ==================== S32 拆单 + 事件日志 ====================


class SplitLineIn(Schema):
    item_id: str
    quantity: float


class SplitOrderIn(Schema):
    allocations: List[SplitLineIn]


@router.post("/sales-order/{order_id}/split", summary="拆单（拆出子单，母单减量）")
def api_split_sales_order(request, order_id: str, data: SplitOrderIn):
    result = split_sales_order(
        order_id,
        [a.dict() for a in data.allocations],
        operator=request.auth,
    )
    return response_success(
        f"已拆出子单 {result['child_number']}，母单状态：{result['parent_status']}",
        data=result,
    )


@router.get("/sales-order/{order_id}/split-tree", summary="拆单树（母单+子单）")
def api_split_tree(request, order_id: str):
    return child_orders_tree(order_id)


class MergeOrderIn(Schema):
    source_ids: List[str]


@router.get("/sales-order/{order_id}/merge-candidates", summary="可合并候选订单")
def api_merge_candidates(request, order_id: str):
    return list_merge_candidates(order_id)


@router.post("/sales-order/{order_id}/merge", summary="合并订单（来源并入本单）")
def api_merge_sales_orders(request, order_id: str, data: MergeOrderIn):
    result = merge_sales_orders(
        order_id,
        data.source_ids,
        operator=request.auth,
    )
    return response_success(
        f"已合并 {len(result['merged'])} 张订单至 {result['target_number']}",
        data=result,
    )


class EventLogOut(Schema):
    id: str
    event_type: str
    payload: Optional[dict] = None
    status: str
    handlers_result: Optional[list] = None
    error: Optional[str] = None
    replay_count: int = 0
    sys_create_datetime: Optional[datetime] = None


@router.get("/event-logs", response=List[EventLogOut], summary="事件日志列表")
@paginate(MyPagination)
def api_list_event_logs(request, filters: FuFilters = Query(...)):
    qs = EventLog.objects.filter(is_deleted=False).order_by('-sys_create_datetime')
    event_type = request.GET.get('event_type')
    status = request.GET.get('status')
    if event_type:
        qs = qs.filter(event_type=event_type)
    if status:
        qs = qs.filter(status=status)
    return qs


class ReplayEventIn(Schema):
    event_log_id: str


@router.post("/event-logs/replay", summary="重放失败事件")
def api_replay_event(request, data: ReplayEventIn):
    log = replay_event(data.event_log_id, operator=request.auth)
    return response_success(
        f"事件 {log.event_type} 重放完成：{log.status}",
        data={'id': str(log.id), 'status': log.status, 'replay_count': log.replay_count},
    )


# ==================== S33 物流轨迹 ====================


class ShipmentCreateIn(Schema):
    sales_out_id: str
    carrier: str
    tracking_no: str
    ship_date: str
    receiver: Optional[str] = None
    receiver_phone: Optional[str] = None
    notify_recipients: Optional[List[str]] = None
    remark: Optional[str] = None


class ShipmentTraceIn(Schema):
    node: str
    detail: Optional[str] = None
    happened_at: Optional[str] = None


class CustomerConfirmIn(Schema):
    confirmed_by: str


@router.post("/shipment", summary="录入运单（发货）")
def api_create_shipment(request, data: ShipmentCreateIn):
    from django.utils.dateparse import parse_datetime

    from core.erp.shipment_service import create_shipment

    shipment = create_shipment(
        data.sales_out_id,
        carrier=data.carrier,
        tracking_no=data.tracking_no,
        ship_date=parse_date(data.ship_date),
        receiver=data.receiver,
        receiver_phone=data.receiver_phone,
        notify_recipients=data.notify_recipients,
        remark=data.remark,
        operator=request.auth,
    )
    return response_success(f"运单 {shipment.number} 已录入", data={'id': str(shipment.id)})


@router.get("/shipment", summary="按出库单查运单列表")
def api_list_shipments(request, sales_out_id: str):
    from core.erp.shipment_service import list_by_sales_out

    return response_success(data={'items': list_by_sales_out(sales_out_id)})


# S81：静态路径必须在 /shipment/{id} 之前注册
@router.get("/shipment/carrier-provider", summary="承运商轨迹对接状态（S81）")
def api_carrier_provider_info(request):
    from core.erp.carrier_adapter import carrier_provider_info

    return response_success(data=carrier_provider_info())


@router.post("/shipment/sync-carrier-batch", summary="批量同步未签收运单轨迹（S81）")
def api_sync_carrier_batch(request, limit: int = 50):
    from core.erp.shipment_service import sync_open_shipments

    result = sync_open_shipments(limit=limit, operator=request.auth)
    return response_success(
        f"批量同步：成功 {result['synced']} / 失败 {result['failed']}，新增轨迹 {result['created_total']}",
        data=result,
    )


@router.get("/shipment/{shipment_id}", summary="运单详情（含轨迹时间线）")
def api_shipment_detail(request, shipment_id: str):
    from core.erp.shipment_service import shipment_detail

    return response_success(data=shipment_detail(shipment_id))


@router.post("/shipment/{shipment_id}/trace", summary="追加轨迹节点")
def api_add_trace(request, shipment_id: str, data: ShipmentTraceIn):
    from django.utils.dateparse import parse_datetime

    from core.erp.shipment_service import add_trace

    trace = add_trace(
        shipment_id,
        node=data.node,
        detail=data.detail,
        happened_at=parse_datetime(data.happened_at) if data.happened_at else None,
        operator=request.auth,
    )
    return response_success("轨迹已追加", data={'id': str(trace.id), 'node': trace.node})


@router.post("/shipment/{shipment_id}/sync-carrier", summary="从承运商同步轨迹（S77）")
def api_sync_carrier_traces(request, shipment_id: str):
    from core.erp.shipment_service import sync_traces_from_carrier

    result = sync_traces_from_carrier(shipment_id, operator=request.auth)
    return response_success(
        f"已拉取 {result['fetched']} 条，新增 {result['created']} 条",
        data=result,
    )


@router.post("/shipment/{shipment_id}/customer-confirm", summary="客户回传确认收货")
def api_customer_confirm(request, shipment_id: str, data: CustomerConfirmIn):
    from core.erp.shipment_service import confirm_customer_received

    shipment = confirm_customer_received(
        shipment_id, confirmed_by=data.confirmed_by, operator=request.auth
    )
    return response_success(
        "客户已确认收货",
        data={
            'id': str(shipment.id),
            'customer_confirmed_at': shipment.customer_confirmed_at.isoformat(),
        },
    )


# ==================== 销售退货单 API ====================

@router.post("/sales-return", response=SalesReturnDetailSchema, summary="创建销售退货单")
def create_sales_return(request, data: SalesReturnSchemaIn):
    """
    创建销售退货单
    请求体包含退货单基本信息和退货明细列表
    注意：创建时只保存单据，不更新库存，审核通过时才更新库存并记录流水
    """
    with transaction.atomic():
        # 创建销售退货单
        return_data = data.model_dump(exclude={'items'})
        _inherit_sales_dims(return_data, sales_out_id=data.sales_out_id)
        from core.erp.return_source_service import validate_sales_return_payload

        validate_sales_return_payload(
            sales_out_id=data.sales_out_id,
            client_id=data.client_id,
            orphan_allowed=bool(data.orphan_allowed),
            orphan_reason=data.orphan_reason,
            items=[i.model_dump() for i in data.items],
        )
        return_instance = SalesReturn(**return_data)
        return_instance.sys_creator = request.auth
        return_instance.save()

        # 创建退货明细（不更新库存）
        total_amount = Decimal('0')
        for item_data in data.items:
            item_payload = item_data.model_dump()
            item = SalesReturnItem(
                sales_return=return_instance,
                **item_payload
            )
            item.discount_amount, item.tax_amount, item.total_amount = _calc_line_amounts(
                item.price,
                item.quantity,
                item.discount_rate,
                item.tax_rate,
            )
            item.save()
            total_amount += item.total_amount

        # 更新退货单总金额
        return_instance.total_amount = total_amount
        return_instance.save()

    return return_instance


@router.delete("/sales-return/{return_id}", response=SalesReturnSchemaOut, summary="删除销售退货单")
def delete_sales_return(request, return_id: str):
    """删除销售退货单"""
    return_instance = get_object_or_404(SalesReturn, id=return_id)
    assert_object_in_scope(return_instance, request.auth, "sales_return")
    if return_instance.status not in ['draft', 'cancelled']:
        raise_business_error(ErrorCode.ERP_DELETE_STATUS_FORBIDDEN, "只能删除草稿或已取消状态的退货单")
    instance = delete(return_id, SalesReturn)
    return instance


@router.get("/sales-return", response=List[SalesReturnSchemaOut], summary="获取销售退货单列表")
@paginate(MyPagination)
def list_sales_return(request, filters: SalesReturnFilters = Query(...)):
    """获取销售退货单列表 (分页)"""
    query_set = retrieve(request, SalesReturn, filters)
    query_set = apply_data_scope(query_set, request.auth, "sales_return")
    query_set = query_set.select_related('client', 'warehouse', 'sales_out')
    return query_set


@router.get("/sales-return/{return_id}", response=SalesReturnDetailSchema, summary="获取销售退货单详情")
def get_sales_return(request, return_id: str):
    """获取销售退货单详情（包含明细）"""
    return_instance = get_object_or_404(
        SalesReturn.objects.select_related('client', 'warehouse', 'sales_out').prefetch_related('items__goods', 'items__unit', 'items__batch'),
        id=return_id
    )
    assert_object_in_scope(return_instance, request.auth, "sales_return")
    return return_instance


@router.put("/sales-return/{return_id}", response=SalesReturnDetailSchema, summary="更新销售退货单")
def update_sales_return(request, return_id: str, data: SalesReturnSchemaIn):
    """更新销售退货单"""
    with transaction.atomic():
        return_instance = get_object_or_404(SalesReturn.objects.select_for_update(), id=return_id)
        assert_object_in_scope(return_instance, request.auth, "sales_return")
        if return_instance.status not in ['draft', 'pending']:
            raise_business_error(ErrorCode.ERP_UPDATE_STATUS_FORBIDDEN, "只能修改草稿或待审核状态的退货单")

        from core.erp.return_source_service import validate_sales_return_payload

        validate_sales_return_payload(
            sales_out_id=data.sales_out_id,
            client_id=data.client_id,
            orphan_allowed=bool(data.orphan_allowed),
            orphan_reason=data.orphan_reason,
            items=[i.model_dump() for i in data.items],
            exclude_return_id=str(return_instance.id),
        )
        for field, value in data.model_dump(exclude={'items'}).items():
            setattr(return_instance, field, value)
        return_instance.sys_modifier = request.auth
        return_instance.save()

        return_instance.items.all().delete()

        total_amount = Decimal('0')
        for item_data in data.items:
            item_payload = item_data.model_dump()
            item = SalesReturnItem(
                sales_return=return_instance,
                **item_payload
            )
            item.discount_amount, item.tax_amount, item.total_amount = _calc_line_amounts(
                item.price,
                item.quantity,
                item.discount_rate,
                item.tax_rate,
            )
            item.save()
            total_amount += item.total_amount

        return_instance.total_amount = total_amount
        return_instance.save()

    return return_instance


@router.put("/sales-return/{return_id}/status", summary="更新销售退货单状态")
def update_sales_return_status(request, return_id: str, data: StatusUpdateSchema):
    """
    更新销售退货单状态
    状态: draft, pending, approved, completed, cancelled

    注意：审核通过(approved)时更新库存并记录流水（入库）
    """
    valid_statuses = [s[0] for s in SalesReturn.STATUS_CHOICES]
    if data.status not in valid_statuses:
        raise_business_error(
            ErrorCode.ERP_INVALID_STATUS,
            f"无效的状态，可选值: {', '.join(valid_statuses)}",
            data={"valid_statuses": valid_statuses},
        )

    with transaction.atomic():
        return_instance = get_object_or_404(SalesReturn.objects.select_for_update(), id=return_id)
        assert_object_in_scope(return_instance, request.auth, "sales_return")
        old_status = return_instance.status
        validate_status_transition(old_status, data.status, APPROVAL_TRANSITIONS, '销售退货单')
        if old_status in {'approved', 'completed'} and data.status not in {'approved', 'completed'}:
            from core.erp.finance_model import ReturnRefund
            # S119/审计#08：同采购侧——拦所有未取消（draft/completed）退款单，
            # 草稿退款悬空会让钱流向已撤销的退货单
            refund_draft = ReturnRefund.objects.filter(
                sales_return=return_instance,
                is_deleted=False,
            ).exclude(status='cancelled').first()
            if refund_draft:
                label = '已完成' if refund_draft.status == 'completed' else '草稿（进行中）'
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    f'该销售退货单存在{label}退款单（{refund_draft.number}），'
                    '请先取消退款单再撤销退货单',
                )
        assert_doc_project_required(return_instance, doc_label='销售退货单', new_status=data.status)
        if data.status == 'approved' and old_status != 'approved':
            from core.erp.return_source_service import assert_sales_return_approvable

            assert_sales_return_approvable(return_instance)
        return_instance.status = data.status
        return_instance.sys_modifier = request.auth
        return_instance.save()

        # 审核通过时更新库存并记录流水（入库）
        # 服务跳过；套餐按 BOM 展开子件入库
        if data.status == 'approved' and old_status != 'approved':
            from core.erp.cost_service import resolve_sales_return_unit_cost
            from core.erp.goods_model import Goods, Inventory
            from core.erp.outbound_service import apply_inbound_line, get_goods_type

            for item in return_instance.items.select_related('goods').all():
                goods = item.goods
                # 套餐退货：用行价/成本分摊；实物优先取原出库成本
                unit_cost = item.price
                if get_goods_type(goods) != Goods.GoodsType.PACKAGE:
                    inventory, _ = Inventory.objects.get_or_create(
                        warehouse_id=return_instance.warehouse_id,
                        goods_id=item.goods_id,
                        defaults={'total_quantity': 0, 'initial_quantity': 0},
                    )
                    unit_cost = resolve_sales_return_unit_cost(
                        inventory=inventory,
                        goods_id=item.goods_id,
                        batch=None,
                        sales_out=return_instance.sales_out,
                    )

                def _sync_batch(batch, _item=item):
                    if _item.batch_id != batch.id:
                        _item.batch = batch
                        _item.save(update_fields=["batch"])

                apply_inbound_line(
                    warehouse_id=return_instance.warehouse_id,
                    goods=goods,
                    quantity=item.quantity,
                    business_type='sales_return',
                    order_type='sales_return',
                    order_id=str(return_instance.id),
                    order_number=return_instance.number,
                    flow_date=datetime.combine(return_instance.return_date, datetime.now().time()),
                    unit_price=unit_cost,
                    preferred_batch_id=str(item.batch_id) if item.batch_id else None,
                    production_date=return_instance.return_date,
                    sync_item_batch=_sync_batch,
                )
        elif old_status in {'approved', 'completed'} and data.status not in {'approved', 'completed'}:
            revert_stock_side_effects(
                order_type='sales_return',
                order_id=str(return_instance.id),
                remark=data.reason or data.remark or f'销售退货单状态从 {old_status} 回退到 {data.status}',
            )

        from core.erp.ledger_service import sync_sales_return_voucher
        sync_sales_return_voucher(return_instance, old_status, data.status)

    return response_success(f"退货单状态已更新为: {return_instance.get_status_display()}")
