#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: stock_operation_api.py
@Desc: ERP库存操作模块 API - 入库、出库、调拨、盘点等接口
"""
"""
ERP库存操作模块 API
"""
import logging
from typing import List
from datetime import date, datetime
from decimal import Decimal

from ninja import Router, Query
from ninja.pagination import paginate
from django.shortcuts import get_object_or_404
from django.db import transaction

from common.business_exceptions import raise_business_error
from common.data_scope import apply_data_scope, assert_object_in_scope
from common.error_codes import ErrorCode
from common.fu_crud import create, retrieve, delete, update
from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.erp.scope_utils import apply_owner_defaults
from core.erp.common_schema import StatusUpdateSchema
from core.erp.status_service import (
    APPROVAL_TRANSITIONS,
    CHECK_TRANSITIONS,
    TRANSFER_TRANSITIONS,
    revert_stock_side_effects,
    validate_status_transition,
)
from core.erp.stock_operation_model import (
    OtherIn, OtherInItem,
    OtherOut, OtherOutItem,
    TransferOrder, TransferOrderItem,
    StockCheckOrder, StockCheckOrderItem
)
from core.erp.stock_operation_schema import (
    OtherInSchemaOut, OtherInSchemaIn, OtherInFilters,
    OtherInDetailSchema,
    OtherOutSchemaOut, OtherOutSchemaIn, OtherOutFilters,
    OtherOutDetailSchema,
    TransferOrderSchemaOut, TransferOrderSchemaIn, TransferOrderFilters,
    TransferOrderDetailSchema,
    StockCheckOrderSchemaOut, StockCheckOrderSchemaIn, StockCheckOrderFilters,
    StockCheckOrderDetailSchema, ReconcileCheckDraftSchemaIn,
)
from core.erp.stock_flow_service import StockFlowService
from core.erp.outbound_service import apply_outbound_line

logger = logging.getLogger(__name__)
router = Router()


def _other_in_item_payload(item_data):
    payload = item_data.dict() if hasattr(item_data, "dict") else dict(item_data)
    return {
        "goods_id": payload["goods_id"],
        "batch_id": payload.get("batch_id"),
        "batch_number": payload.get("batch_number"),
        "supplier_batch_no": payload.get("supplier_batch_no"),
        "production_date": payload.get("production_date"),
        "expiration_date": payload.get("expiration_date"),
        "quantity": payload["quantity"],
        "unit_id": payload["unit_id"],
        "price": payload.get("price"),
        "location_id": payload.get("location_id"),
        "remark": payload.get("remark"),
    }


def _resolve_book_quantity(warehouse_id, goods_id, location_id):
    """S35：盘点账面数量默认口径——有库位取库位存量，无库位取仓级库存。"""
    from core.erp.goods_model import Inventory
    from core.erp.wms_model import StockLocationQty

    if not (warehouse_id and goods_id):
        return 0
    if location_id:
        row = StockLocationQty.objects.filter(
            warehouse_id=warehouse_id, goods_id=goods_id, location_id=location_id, is_deleted=False
        ).first()
        return float(row.quantity) if row else 0
    row = Inventory.objects.filter(warehouse_id=warehouse_id, goods_id=goods_id).first()
    return float(row.total_quantity) if row else 0


def _stock_check_item_payload(item_data, warehouse_id=None):
    payload = item_data.dict() if hasattr(item_data, "dict") else dict(item_data)
    book_quantity = payload.get("book_quantity")
    if book_quantity is None:
        # S35：前端未传账面数量时按库位/仓级口径自动取数
        book_quantity = _resolve_book_quantity(
            warehouse_id, payload.get("goods_id"), payload.get("location_id")
        )
    return {
        "goods_id": payload["goods_id"],
        "batch_id": payload.get("batch_id"),
        "book_quantity": book_quantity,
        "check_quantity": payload["check_quantity"],
        "unit_id": payload["unit_id"],
        "price": payload.get("price"),
        "location_id": payload.get("location_id"),
        "remark": payload.get("remark"),
    }


# ==================== 其他入库单 API ====================

@router.post("/other-in", response=OtherInDetailSchema, summary="创建其他入库单")
@router.post("/stock-in", response=OtherInDetailSchema, summary="创建其他入库单", operation_id="core_erp_stock_operation_api_create_stock_in_alias")
def create_other_in(request, data: OtherInSchemaIn):
    """
    创建其他入库单
    请求体包含入库单基本信息和入库明细列表
    注意：创建时只保存单据，不更新库存，审核通过时才更新库存并记录流水
    """
    with transaction.atomic():
        # 创建入库单
        in_data = data.dict(exclude={'items'})
        in_instance = OtherIn(**in_data)
        in_instance.sys_creator = request.auth
        in_instance.save()

        # 创建入库明细（不更新库存）
        total_quantity = 0
        for item_data in data.items:
            item = OtherInItem(
                other_in=in_instance,
                **_other_in_item_payload(item_data)
            )
            item.amount = Decimal(str(item.price or 0)) * Decimal(str(item.quantity or 0))
            item.save()
            total_quantity += item.quantity

        # 更新入库单总数量
        in_instance.total_quantity = total_quantity
        in_instance.save()

    return in_instance


@router.delete("/other-in/{in_id}", response=OtherInSchemaOut, summary="删除其他入库单")
@router.delete("/stock-in/{in_id}", response=OtherInSchemaOut, summary="删除其他入库单", operation_id="core_erp_stock_operation_api_delete_stock_in_alias")
def delete_other_in(request, in_id: str):
    """删除其他入库单"""
    in_instance = get_object_or_404(OtherIn, id=in_id)
    if in_instance.status not in ['draft', 'cancelled']:
        raise_business_error(ErrorCode.ERP_DELETE_STATUS_FORBIDDEN, "只能删除草稿或已取消状态的入库单")
    instance = delete(in_id, OtherIn)
    return instance


@router.get("/other-in", response=List[OtherInSchemaOut], summary="获取其他入库单列表")
@router.get("/stock-in", response=List[OtherInSchemaOut], summary="获取其他入库单列表", operation_id="core_erp_stock_operation_api_list_stock_in_alias")
@paginate(MyPagination)
def list_other_in(request, filters: OtherInFilters = Query(...)):
    """获取其他入库单列表 (分页)"""
    query_set = retrieve(request, OtherIn, filters)
    query_set = query_set.select_related('warehouse')
    return query_set


@router.get("/other-in/{in_id}", response=OtherInDetailSchema, summary="获取其他入库单详情")
@router.get("/stock-in/{in_id}", response=OtherInDetailSchema, summary="获取其他入库单详情", operation_id="core_erp_stock_operation_api_get_stock_in_alias")
def get_other_in(request, in_id: str):
    """获取其他入库单详情（包含明细）"""
    in_instance = get_object_or_404(
        OtherIn.objects.select_related('warehouse').prefetch_related('items__goods', 'items__unit', 'items__batch'),
        id=in_id
    )
    return in_instance


@router.put("/other-in/{in_id}", response=OtherInDetailSchema, summary="更新其他入库单")
@router.put("/stock-in/{in_id}", response=OtherInDetailSchema, summary="更新其他入库单", operation_id="core_erp_stock_operation_api_update_stock_in_alias")
def update_other_in(request, in_id: str, data: OtherInSchemaIn):
    """更新其他入库单（仅草稿或待审核状态可修改）"""
    in_instance = get_object_or_404(OtherIn, id=in_id)
    if in_instance.status not in ['draft', 'pending']:
        raise_business_error(ErrorCode.ERP_UPDATE_STATUS_FORBIDDEN, "只能修改草稿或待审核状态的入库单")

    with transaction.atomic():
        in_data = data.dict(exclude={'items'})
        for key, value in in_data.items():
            setattr(in_instance, key, value)
        in_instance.save()

        in_instance.items.all().delete()

        total_quantity = 0
        for item_data in data.items:
            item = OtherInItem(
                other_in=in_instance,
                **_other_in_item_payload(item_data),
            )
            item.amount = Decimal(str(item.price or 0)) * Decimal(str(item.quantity or 0))
            item.save()
            total_quantity += item.quantity

        in_instance.total_quantity = total_quantity
        in_instance.save()

    return in_instance


@router.put("/other-in/{in_id}/status", summary="更新其他入库单状态")
@router.put("/stock-in/{in_id}/status", summary="更新其他入库单状态", operation_id="core_erp_stock_operation_api_update_stock_in_status_alias")
def update_other_in_status(request, in_id: str, data: StatusUpdateSchema):
    """
    更新其他入库单状态
    状态: draft, pending, approved, completed, cancelled

    注意：审核通过(approved)时更新库存并记录流水（入库）
    """
    valid_statuses = [s[0] for s in OtherIn.STATUS_CHOICES]
    if data.status not in valid_statuses:
        raise_business_error(
            ErrorCode.ERP_INVALID_STATUS,
            f"无效的状态，可选值: {', '.join(valid_statuses)}",
            data={"valid_statuses": valid_statuses},
        )

    with transaction.atomic():
        in_instance = get_object_or_404(OtherIn, id=in_id)
        old_status = in_instance.status
        validate_status_transition(old_status, data.status, APPROVAL_TRANSITIONS, '其他入库单')
        in_instance.status = data.status
        in_instance.sys_modifier = request.auth
        in_instance.save()

        # 审核通过时更新库存并记录流水（入库）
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
                    business_type='other_in',
                    order_type='other_in',
                    order_id=str(in_instance.id),
                    order_number=in_instance.number,
                    flow_date=datetime.combine(in_instance.in_date, datetime.now().time()),
                    unit_price=item.price,
                    preferred_batch_id=str(item.batch_id) if item.batch_id else None,
                    production_date=getattr(item, 'production_date', None) or in_instance.in_date,
                    batch_number=getattr(item, 'batch_number', None),
                    location_id=str(item.location_id) if item.location_id else None,
                    supplier_batch_no=getattr(item, 'supplier_batch_no', None),
                    expiration_date=getattr(item, 'expiration_date', None),
                    sync_item_batch=_sync_batch,
                )
        elif old_status in {'approved', 'completed'} and data.status not in {'approved', 'completed'}:
            revert_stock_side_effects(
                order_type='other_in',
                order_id=str(in_instance.id),
                remark=data.reason or data.remark or f'其他入库单状态从 {old_status} 回退到 {data.status}',
            )

    return response_success(f"入库单状态已更新为: {in_instance.get_status_display()}")


# ==================== 其他出库单 API ====================

@router.post("/other-out", response=OtherOutDetailSchema, summary="创建其他出库单")
@router.post("/stock-out", response=OtherOutDetailSchema, summary="创建其他出库单", operation_id="core_erp_stock_operation_api_create_stock_out_alias")
def create_other_out(request, data: OtherOutSchemaIn):
    """
    创建其他出库单
    请求体包含出库单基本信息和出库明细列表
    注意：创建时只保存单据，不更新库存，审核通过时才更新库存并记录流水
    """
    with transaction.atomic():
        # 创建出库单
        out_data = data.dict(exclude={'items'})
        out_instance = OtherOut(**out_data)
        out_instance.sys_creator = request.auth
        out_instance.save()

        # 创建出库明细（不更新库存）
        total_quantity = 0
        for item_data in data.items:
            item = OtherOutItem(
                other_out=out_instance,
                **item_data
            )
            item.amount = Decimal(str(item.price or 0)) * Decimal(str(item.quantity or 0))
            item.save()
            total_quantity += item.quantity

        # 更新出库单总数量
        out_instance.total_quantity = total_quantity
        out_instance.save()

    return out_instance


@router.delete("/other-out/{out_id}", response=OtherOutSchemaOut, summary="删除其他出库单")
@router.delete("/stock-out/{out_id}", response=OtherOutSchemaOut, summary="删除其他出库单", operation_id="core_erp_stock_operation_api_delete_stock_out_alias")
def delete_other_out(request, out_id: str):
    """删除其他出库单"""
    out_instance = get_object_or_404(OtherOut, id=out_id)
    if out_instance.status not in ['draft', 'cancelled']:
        raise_business_error(ErrorCode.ERP_DELETE_STATUS_FORBIDDEN, "只能删除草稿或已取消状态的出库单")
    instance = delete(out_id, OtherOut)
    return instance


@router.get("/other-out", response=List[OtherOutSchemaOut], summary="获取其他出库单列表")
@router.get("/stock-out", response=List[OtherOutSchemaOut], summary="获取其他出库单列表", operation_id="core_erp_stock_operation_api_list_stock_out_alias")
@paginate(MyPagination)
def list_other_out(request, filters: OtherOutFilters = Query(...)):
    """获取其他出库单列表 (分页)"""
    query_set = retrieve(request, OtherOut, filters)
    query_set = query_set.select_related('warehouse')
    return query_set


@router.get("/other-out/{out_id}", response=OtherOutDetailSchema, summary="获取其他出库单详情")
@router.get("/stock-out/{out_id}", response=OtherOutDetailSchema, summary="获取其他出库单详情", operation_id="core_erp_stock_operation_api_get_stock_out_alias")
def get_other_out(request, out_id: str):
    """获取其他出库单详情（包含明细）"""
    out_instance = get_object_or_404(
        OtherOut.objects.select_related('warehouse').prefetch_related('items__goods', 'items__unit', 'items__batch'),
        id=out_id
    )
    return out_instance


@router.put("/other-out/{out_id}", response=OtherOutDetailSchema, summary="更新其他出库单")
@router.put("/stock-out/{out_id}", response=OtherOutDetailSchema, summary="更新其他出库单", operation_id="core_erp_stock_operation_api_update_stock_out_alias")
def update_other_out(request, out_id: str, data: OtherOutSchemaIn):
    """更新其他出库单（仅草稿或待审核状态可修改）"""
    out_instance = get_object_or_404(OtherOut, id=out_id)
    if out_instance.status not in ['draft', 'pending']:
        raise_business_error(ErrorCode.ERP_UPDATE_STATUS_FORBIDDEN, "只能修改草稿或待审核状态的出库单")

    with transaction.atomic():
        out_data = data.dict(exclude={'items'})
        for key, value in out_data.items():
            setattr(out_instance, key, value)
        out_instance.save()

        out_instance.items.all().delete()

        total_quantity = 0
        for item_data in data.items:
            item = OtherOutItem(
                other_out=out_instance,
                **item_data.dict(),
            )
            item.amount = Decimal(str(item.price or 0)) * Decimal(str(item.quantity or 0))
            item.save()
            total_quantity += item.quantity

        out_instance.total_quantity = total_quantity
        out_instance.save()

    return out_instance


@router.put("/other-out/{out_id}/status", summary="更新其他出库单状态")
@router.put("/stock-out/{out_id}/status", summary="更新其他出库单状态", operation_id="core_erp_stock_operation_api_update_stock_out_status_alias")
def update_other_out_status(request, out_id: str, data: StatusUpdateSchema):
    """
    更新其他出库单状态
    状态: draft, pending, approved, completed, cancelled

    注意：审核通过(approved)时更新库存并记录流水（出库）；material 类型同步成本凭证
    """
    out_instance = get_object_or_404(OtherOut, id=out_id)
    from core.erp.other_out_service import apply_other_out_status_change

    apply_other_out_status_change(
        out_instance,
        data.status,
        modifier=request.auth,
        reason=data.reason or data.remark,
    )
    return response_success(f"出库单状态已更新为: {out_instance.get_status_display()}")


# ==================== 调拨单 API ====================

@router.post("/stock-transfer", response=TransferOrderSchemaOut, summary="创建调拨单")
def create_transfer_order(request, data: TransferOrderSchemaIn):
    """
    创建调拨单
    请求体包含调拨单基本信息和调拨明细列表
    """
    # 验证仓库不能相同
    if data.out_warehouse_id == data.in_warehouse_id:
        raise_business_error(ErrorCode.ERP_WAREHOUSE_CONFLICT, "调入仓库和调出仓库不能相同")

    with transaction.atomic():
        # 创建调拨单
        transfer_data = data.dict(exclude={'items'})
        transfer_instance = TransferOrder.objects.create(
            **transfer_data,
            sys_creator=request.auth
        )

        # 创建调拨明细
        total_quantity = 0
        items_to_create = []
        for item_data in data.items:
            item_dict = item_data.dict()
            items_to_create.append(TransferOrderItem(
                transfer_order=transfer_instance,
                **item_dict
            ))
            total_quantity += item_data.quantity
        
        TransferOrderItem.objects.bulk_create(items_to_create)

        # 更新调拨单总数量
        transfer_instance.total_quantity = total_quantity
        transfer_instance.save()

    return transfer_instance


@router.delete("/stock-transfer/{transfer_id}", response=TransferOrderSchemaOut, summary="删除调拨单")
def delete_transfer_order(request, transfer_id: str):
    """删除调拨单"""
    transfer_instance = get_object_or_404(TransferOrder, id=transfer_id)
    if transfer_instance.status not in ['draft', 'cancelled']:
        raise_business_error(ErrorCode.ERP_DELETE_STATUS_FORBIDDEN, "只能删除草稿或已取消状态的调拨单")
    instance = delete(transfer_id, TransferOrder)
    return instance


@router.get("/stock-transfer", response=List[TransferOrderSchemaOut], summary="获取调拨单列表")
@paginate(MyPagination)
def list_transfer_order(request, filters: TransferOrderFilters = Query(...)):
    """获取调拨单列表 (分页)"""
    query_set = retrieve(request, TransferOrder, filters)
    query_set = query_set.select_related('out_warehouse', 'in_warehouse')
    return query_set


@router.get("/stock-transfer/{transfer_id}", response=TransferOrderDetailSchema, summary="获取调拨单详情")
def get_transfer_order(request, transfer_id: str):
    """获取调拨单详情（包含明细）"""
    transfer_instance = get_object_or_404(
        TransferOrder.objects.select_related('out_warehouse', 'in_warehouse').prefetch_related('items__goods', 'items__unit', 'items__batch'),
        id=transfer_id
    )
    return transfer_instance


@router.put("/stock-transfer/{transfer_id}", response=TransferOrderSchemaOut, summary="更新调拨单")
def update_transfer_order(request, transfer_id: str, data: TransferOrderSchemaIn):
    """
    更新调拨单（仅草稿或待审核状态可修改）
    完全替换模式：先更新主表信息，再删除旧明细，重新创建新明细
    """
    transfer_instance = get_object_or_404(TransferOrder, id=transfer_id)
    
    # 只能修改草稿或待审核状态的调拨单
    if transfer_instance.status not in ['draft', 'pending']:
        raise_business_error(ErrorCode.ERP_UPDATE_STATUS_FORBIDDEN, "只能修改草稿或待审核状态的调拨单")

    # 验证仓库不能相同
    if data.out_warehouse_id == data.in_warehouse_id:
        raise_business_error(ErrorCode.ERP_WAREHOUSE_CONFLICT, "调入仓库和调出仓库不能相同")

    with transaction.atomic():
        # 更新主表信息
        transfer_data = data.dict(exclude={'items'})
        for key, value in transfer_data.items():
            setattr(transfer_instance, key, value)
        transfer_instance.save()

        # 删除旧明细
        transfer_instance.items.all().delete()

        # 创建新明细
        total_quantity = 0
        items_to_create = []
        for item_data in data.items:
            item_dict = item_data.dict()
            items_to_create.append(TransferOrderItem(
                transfer_order=transfer_instance,
                **item_dict
            ))
            total_quantity += item_data.quantity
        
        TransferOrderItem.objects.bulk_create(items_to_create)

        # 更新总数量
        transfer_instance.total_quantity = total_quantity
        transfer_instance.save()

    return transfer_instance



@router.put("/stock-transfer/{transfer_id}/status", summary="更新调拨单状态")
def update_transfer_order_status(request, transfer_id: str, data: StatusUpdateSchema):
    """
    更新调拨单状态
    状态: draft, pending, approved, transferring, completed, cancelled

    注意：当状态变为completed时，会自动处理库存调拨并记录流水（调拨出库+调拨入库）
    """
    status = data.status
    valid_statuses = [s[0] for s in TransferOrder.STATUS_CHOICES]
    if status not in valid_statuses:
        raise_business_error(
            ErrorCode.ERP_INVALID_STATUS,
            f"无效的状态，可选值: {', '.join(valid_statuses)}",
            data={"valid_statuses": valid_statuses},
        )

    with transaction.atomic():
        transfer_instance = get_object_or_404(TransferOrder, id=transfer_id)
        old_status = transfer_instance.status
        validate_status_transition(old_status, status, TRANSFER_TRANSITIONS, '调拨单')

        # 如果状态变为已完成，处理库存调拨并记录流水
        if status == 'completed' and old_status != 'completed':
            from core.erp.outbound_service import apply_inbound_line, apply_outbound_line

            flow_dt = datetime.combine(transfer_instance.transfer_date, datetime.now().time())
            for item in transfer_instance.items.select_related('goods').all():
                goods = item.goods

                def receive_allocation(allocation, _item=item):
                    """
                    调出占用了哪个批次，调入就在目标仓按同一个批次号承接。

                    出库侧按 FEFO 拆成 TB-001/-4、TB-002/-3 时，入库侧若只按整行
                    数量入库，目标仓只会剩下一个按单号命名的汇总批次，批次号、
                    生产日期、效期全部丢失，调拨后无法追溯。

                    另外这里不再传 preferred_batch_id=来源批次ID：那会让入库把数量
                    加回到**来源仓**的批次上（ensure_in_batch 按 id 直接取），
                    目标仓反而没有库存。
                    """
                    apply_inbound_line(
                        warehouse_id=transfer_instance.in_warehouse_id,
                        goods=allocation.goods,
                        quantity=allocation.quantity,
                        business_type='transfer_in',
                        order_type='transfer_order',
                        order_id=str(transfer_instance.id),
                        order_number=transfer_instance.number,
                        flow_date=flow_dt,
                        unit_price=getattr(_item, 'price', None),
                        batch_number=allocation.batch_number,
                        production_date=allocation.production_date,
                        expiration_date=allocation.expiration_date,
                        supplier_batch_no=allocation.supplier_batch_no,
                        location_id=str(item.to_location_id) if item.to_location_id else None,
                    )

                # 调出：服务跳过 / 套餐按 BOM 展开；每占用一个批次立刻回调入库，
                # 使流水按「出-入」逐批配对
                outbound = apply_outbound_line(
                    warehouse_id=transfer_instance.out_warehouse_id,
                    goods=goods,
                    quantity=item.quantity,
                    business_type='transfer_out',
                    order_type='transfer_order',
                    order_id=str(transfer_instance.id),
                    order_number=transfer_instance.number,
                    flow_date=flow_dt,
                    price=getattr(item, 'price', None),
                    preferred_batch_id=str(item.batch_id) if item.batch_id else None,
                    use_cost_as_price=False,
                    allocation_hook=receive_allocation,
                    location_id=str(item.from_location_id) if item.from_location_id else None,
                )

                if outbound.skipped:
                    # 服务类商品没有实物批次，回调不会触发，整体入库即可
                    apply_inbound_line(
                        warehouse_id=transfer_instance.in_warehouse_id,
                        goods=goods,
                        quantity=item.quantity,
                        business_type='transfer_in',
                        order_type='transfer_order',
                        order_id=str(transfer_instance.id),
                        order_number=transfer_instance.number,
                        flow_date=flow_dt,
                        unit_price=getattr(item, 'price', None),
                        location_id=str(item.to_location_id) if item.to_location_id else None,
                    )

        elif old_status == 'completed' and status != 'completed':
            revert_stock_side_effects(
                order_type='transfer_order',
                order_id=str(transfer_instance.id),
                remark=data.reason or data.remark or f'调拨单状态从 {old_status} 回退到 {status}',
            )

        transfer_instance.status = status
        transfer_instance.sys_modifier = request.auth
        transfer_instance.save()

    return response_success(f"调拨单状态已更新为: {transfer_instance.get_status_display()}")


# ==================== 盘点单 API ====================

@router.post("/stock-check/from-reconcile", summary="对账差异生成盘点单草稿")
def create_check_from_reconcile(request, data: ReconcileCheckDraftSchemaIn):
    """S57/S58：只生成**草稿**，不动库存。要走完既有盘点流程（审核/完成）才会调整。"""
    from core.erp.reconcile_check_service import build_check_draft

    return build_check_draft(
        data.warehouse_id,
        data.goods_ids,
        scope=data.scope,
        check_date=data.check_date,
        remark=data.remark,
        user=request.auth,
    )


@router.post("/stock-check", response=StockCheckOrderDetailSchema, summary="创建盘点单")
def create_stock_check(request, data: StockCheckOrderSchemaIn):
    """
    创建盘点单
    请求体包含盘点单基本信息和盘点明细列表
    """
    with transaction.atomic():
        # 创建盘点单
        check_data = apply_owner_defaults(data.dict(exclude={'items'}), request.auth)
        if not check_data.get('number'):
            check_data['number'] = StockCheckOrder.get_number()
        check_instance = StockCheckOrder(**check_data)
        check_instance.sys_creator = request.auth
        check_instance.save()

        # 创建盘点明细
        profit_quantity = 0
        profit_amount = Decimal('0')
        loss_quantity = 0
        loss_amount = Decimal('0')

        for item_data in data.items:
            payload = _stock_check_item_payload(item_data, check_instance.warehouse_id)
            # 计算差异数量和金额
            diff_quantity = payload['check_quantity'] - payload['book_quantity']
            diff_amount = Decimal(str(diff_quantity or 0)) * Decimal(str(payload['price'] or 0))

            # 确定盘点类型
            if diff_quantity > 0:
                item_type = 'profit'
                profit_quantity += diff_quantity
                profit_amount += diff_amount
            elif diff_quantity < 0:
                item_type = 'loss'
                loss_quantity += abs(diff_quantity)
                loss_amount += abs(diff_amount)
            else:
                item_type = 'normal'

            item = StockCheckOrderItem(
                stock_check_order=check_instance,
                book_quantity=payload['book_quantity'],
                check_quantity=payload['check_quantity'],
                diff_quantity=diff_quantity,
                type=item_type,
                price=payload['price'],
                amount=abs(diff_amount),
                goods_id=payload['goods_id'],
                batch_id=payload.get('batch_id'),
                unit_id=payload['unit_id'],
                location_id=payload.get('location_id'),
                remark=payload.get('remark')
            )
            item.save()

        # 更新盘点单汇总
        check_instance.profit_quantity = profit_quantity
        check_instance.profit_amount = profit_amount
        check_instance.loss_quantity = loss_quantity
        check_instance.loss_amount = loss_amount
        check_instance.save()

    return check_instance


@router.put("/stock-check/{check_id}", response=StockCheckOrderDetailSchema, summary="更新盘点单")
def update_stock_check(request, check_id: str, data: StockCheckOrderSchemaIn):
    """更新盘点单（仅草稿、盘点中、已盘点状态可修改）"""
    check_instance = get_object_or_404(StockCheckOrder, id=check_id)
    assert_object_in_scope(check_instance, request.auth, "stock_check_order")
    if check_instance.status not in ['draft', 'pending', 'checking', 'checked']:
        raise_business_error(ErrorCode.ERP_UPDATE_STATUS_FORBIDDEN, "只能修改草稿、待审核、盘点中或已盘点状态的盘点单")

    with transaction.atomic():
        check_data = data.dict(exclude={'items'})
        if not check_data.get('number'):
            check_data['number'] = check_instance.number
        for key, value in check_data.items():
            setattr(check_instance, key, value)
        check_instance.save()

        check_instance.items.all().delete()

        profit_quantity = 0
        profit_amount = Decimal('0')
        loss_quantity = 0
        loss_amount = Decimal('0')

        for item_data in data.items:
            payload = _stock_check_item_payload(item_data, check_instance.warehouse_id)
            diff_quantity = payload['check_quantity'] - payload['book_quantity']
            diff_amount = Decimal(str(diff_quantity or 0)) * Decimal(str(payload['price'] or 0))

            if diff_quantity > 0:
                item_type = 'profit'
                profit_quantity += diff_quantity
                profit_amount += diff_amount
            elif diff_quantity < 0:
                item_type = 'loss'
                loss_quantity += abs(diff_quantity)
                loss_amount += abs(diff_amount)
            else:
                item_type = 'normal'

            StockCheckOrderItem.objects.create(
                stock_check_order=check_instance,
                book_quantity=payload['book_quantity'],
                check_quantity=payload['check_quantity'],
                diff_quantity=diff_quantity,
                type=item_type,
                price=payload['price'],
                amount=abs(diff_amount),
                goods_id=payload['goods_id'],
                batch_id=payload.get('batch_id'),
                unit_id=payload['unit_id'],
                location_id=payload.get('location_id'),
                remark=payload.get('remark'),
            )

        check_instance.profit_quantity = profit_quantity
        check_instance.profit_amount = profit_amount
        check_instance.loss_quantity = loss_quantity
        check_instance.loss_amount = loss_amount
        check_instance.save()

    return check_instance


@router.delete("/stock-check/{check_id}", response=StockCheckOrderSchemaOut, summary="删除盘点单")
def delete_stock_check(request, check_id: str):
    """删除盘点单"""
    check_instance = get_object_or_404(StockCheckOrder, id=check_id)
    assert_object_in_scope(check_instance, request.auth, "stock_check_order")
    if check_instance.status not in ['draft', 'cancelled']:
        raise_business_error(ErrorCode.ERP_DELETE_STATUS_FORBIDDEN, "只能删除草稿或已取消状态的盘点单")
    instance = delete(check_id, StockCheckOrder)
    return instance


@router.get("/stock-check", response=List[StockCheckOrderSchemaOut], summary="获取盘点单列表")
@paginate(MyPagination)
def list_stock_check(request, filters: StockCheckOrderFilters = Query(...)):
    """获取盘点单列表 (分页)"""
    query_set = retrieve(request, StockCheckOrder, filters)
    query_set = apply_data_scope(query_set, request.auth, "stock_check_order")
    query_set = query_set.select_related('warehouse', 'dept')
    return query_set


@router.get("/stock-check/{check_id}", response=StockCheckOrderDetailSchema, summary="获取盘点单详情")
def get_stock_check(request, check_id: str):
    """获取盘点单详情（包含明细）"""
    check_instance = get_object_or_404(
        StockCheckOrder.objects.select_related('warehouse', 'dept').prefetch_related('items__goods', 'items__unit', 'items__batch'),
        id=check_id
    )
    assert_object_in_scope(check_instance, request.auth, "stock_check_order")
    return check_instance


@router.put("/stock-check/{check_id}/status", summary="更新盘点单状态")
def update_stock_check_status(request, check_id: str, data: StatusUpdateSchema):
    """
    更新盘点单状态
    状态: draft, checking, checked, approved, completed, cancelled

    注意：当状态变为completed时，会自动处理库存调整并记录流水（盘盈入库、盘亏出库）
    """
    valid_statuses = [s[0] for s in StockCheckOrder.STATUS_CHOICES]
    if data.status not in valid_statuses:
        raise_business_error(
            ErrorCode.ERP_INVALID_STATUS,
            f"无效的状态，可选值: {', '.join(valid_statuses)}",
            data={"valid_statuses": valid_statuses},
        )

    with transaction.atomic():
        check_instance = get_object_or_404(StockCheckOrder, id=check_id)
        assert_object_in_scope(check_instance, request.auth, "stock_check_order")
        old_status = check_instance.status
        validate_status_transition(old_status, data.status, CHECK_TRANSITIONS, '盘点单')

        # 如果状态变为已完成，处理库存调整并记录流水
        if data.status == 'completed' and old_status != 'completed':
            from core.erp.goods_model import Inventory

            for item in check_instance.items.all():
                if item.type == 'profit':
                    # 盘盈：增加库存
                    inventory, created = Inventory.objects.get_or_create(
                        warehouse_id=check_instance.warehouse_id,
                        goods_id=item.goods_id,
                        defaults={'total_quantity': 0, 'initial_quantity': 0}
                    )
                    inventory.total_quantity += item.diff_quantity
                    inventory.has_stock = inventory.total_quantity > 0
                    inventory.save()

                    # 记录库存流水 - 盘盈入库
                    StockFlowService.create_flow(
                        warehouse_id=check_instance.warehouse_id,
                        goods_id=item.goods_id,
                        business_type='check_profit',
                        order_type='stock_check',
                        order_id=str(check_instance.id),
                        order_number=check_instance.number,
                        change_quantity=item.diff_quantity,  # 正数表示入库
                        price=item.price,
                        batch_id=item.batch_id,
                        flow_date=datetime.combine(check_instance.check_date, datetime.now().time()),
                        location_id=str(item.location_id) if item.location_id else None,
                    )
                elif item.type == 'loss':
                    # 盘亏：减少库存
                    inventory = get_object_or_404(
                        Inventory,
                        warehouse_id=check_instance.warehouse_id,
                        goods_id=item.goods_id
                    )
                    inventory.total_quantity += item.diff_quantity  # diff_quantity是负数
                    if inventory.total_quantity < 0:
                        raise_business_error(ErrorCode.ERP_STOCK_INSUFFICIENT, f"商品 {inventory.goods.name} 库存不足，无法进行盘亏处理")
                    inventory.has_stock = inventory.total_quantity > 0
                    inventory.save()

                    # S35：指定库位且库位存量将被盘成负数时预警（辅助维度，不阻断）
                    if item.location_id:
                        from core.erp.wms_model import StockLocationQty

                        loc_row = StockLocationQty.objects.filter(
                            warehouse_id=check_instance.warehouse_id,
                            goods_id=item.goods_id,
                            location_id=item.location_id,
                            is_deleted=False,
                        ).first()
                        loc_qty = loc_row.quantity if loc_row else Decimal('0')
                        if loc_qty + item.diff_quantity < 0:
                            logger.warning(
                                "盘点盘亏导致库位负库存：单号=%s 商品=%s 库位=%s 库位现存=%s 盘亏=%s",
                                check_instance.number,
                                item.goods_id,
                                item.location_id,
                                loc_qty,
                                item.diff_quantity,
                            )

                    # 记录库存流水 - 盘亏出库
                    StockFlowService.create_flow(
                        warehouse_id=check_instance.warehouse_id,
                        goods_id=item.goods_id,
                        business_type='check_loss',
                        order_type='stock_check',
                        order_id=str(check_instance.id),
                        order_number=check_instance.number,
                        change_quantity=item.diff_quantity,  # 负数表示出库
                        price=item.price,
                        batch_id=item.batch_id,
                        flow_date=datetime.combine(check_instance.check_date, datetime.now().time()),
                        location_id=str(item.location_id) if item.location_id else None,
                    )

        elif old_status == 'completed' and data.status != 'completed':
            revert_stock_side_effects(
                order_type='stock_check',
                order_id=str(check_instance.id),
                remark=data.reason or data.remark or f'盘点单状态从 {old_status} 回退到 {data.status}',
            )

        check_instance.status = data.status
        check_instance.sys_modifier = request.auth
        check_instance.save()

    return response_success(f"盘点单状态已更新为: {check_instance.get_status_display()}")
