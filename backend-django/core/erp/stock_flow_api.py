#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: stock_flow_api.py
@Desc: ERP库存流水跟踪 API - 流水查询、红冲、台账等接口
"""
"""
ERP库存流水跟踪 API
"""
import logging
from typing import List, Optional
from datetime import date, datetime

from ninja import Router, Query
from ninja.pagination import paginate
from django.shortcuts import get_object_or_404
from django.db import transaction

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from common.fu_crud import retrieve
from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.erp.stock_flow_model import StockFlow
from core.erp.stock_flow_schema import (
    StockFlowFilters,
    StockFlowSchemaOut,
    StockFlowReverseIn,
    StockFlowReverseOut,
    StockLedgerFilters,
    StockLedgerSchema,
    GoodsStockFlowSummary,
    WarehouseStockFlowSummary,
)
from core.erp.stock_flow_service import StockFlowService

logger = logging.getLogger(__name__)
router = Router()


# ==================== 库存流水查询 API ====================

@router.get("/stock-flow", response=List[StockFlowSchemaOut], summary="获取库存流水列表")
@paginate(MyPagination)
def list_stock_flow(request, filters: StockFlowFilters = Query(...)):
    """
    获取库存流水列表 (分页)

    支持按以下条件过滤：
    - business_type: 业务类型
    - order_type: 单据类型
    - warehouse_id: 仓库ID
    - goods_id: 商品ID
    - order_number: 单据编号（模糊查询）
    - is_reversed: 是否已红冲
    - flow_date_start/flow_date_end: 流水日期范围
    """
    query_set = retrieve(request, StockFlow, filters)
    query_set = query_set.select_related('warehouse', 'goods', 'batch')
    return query_set


@router.get("/stock-flow/ledger", response=StockLedgerSchema, summary="获取库存台账")
def get_stock_ledger(request, filters: StockLedgerFilters = Query(...)):
    """
    获取库存台账

    库存台账包含：
    - 期初数量和金额
    - 本期入库数量和金额
    - 本期出库数量和金额
    - 期末数量和金额
    - 明细流水列表

    必须指定：warehouse_id、goods_id、start_date、end_date
    """
    if not all([filters.warehouse_id, filters.goods_id]):
        raise_business_error(ErrorCode.COMMON_BAD_REQUEST, "必须指定仓库和商品")

    # 将日期转换为datetime
    start_datetime = datetime.combine(filters.start_date, datetime.min.time())
    end_datetime = datetime.combine(filters.end_date, datetime.max.time())

    ledger = StockFlowService.get_stock_ledger(
        warehouse_id=filters.warehouse_id,
        goods_id=filters.goods_id,
        start_date=start_datetime,
        end_date=end_datetime
    )

    return ledger


# ==================== 商品流水汇总 API ====================

@router.get("/stock-flow/goods/{goods_id}/summary", response=GoodsStockFlowSummary, summary="获取商品库存流水汇总")
def get_goods_flow_summary(
    request,
    goods_id: str,
    start_date: date,
    end_date: date
):
    """
    获取商品库存流水汇总

    包含该商品在所有仓库的：
    - 期初数量和金额
    - 本期入库数量和笔数
    - 本期出库数量和笔数
    - 期末数量和金额
    """
    start_datetime = datetime.combine(start_date, datetime.min.time())
    end_datetime = datetime.combine(end_date, datetime.max.time())

    summary = StockFlowService.get_goods_flow_summary(
        goods_id=goods_id,
        start_date=start_datetime,
        end_date=end_datetime
    )

    return summary


@router.get("/stock-flow/{flow_id}", response=StockFlowSchemaOut, summary="获取库存流水详情")
def get_stock_flow(request, flow_id: str):
    """获取库存流水详情"""
    flow = get_object_or_404(
        StockFlow.objects.select_related('warehouse', 'goods', 'batch', 'reverse_flow'),
        id=flow_id
    )
    return flow


@router.post("/stock-flow/{flow_id}/reverse", response=StockFlowReverseOut, summary="红冲库存流水")
def reverse_stock_flow(request, flow_id: str, data: StockFlowReverseIn):
    """
    红冲库存流水

    红冲会创建一条新的流水记录，数量与原流水相反，
    用于冲抵错误的流水记录。

    注意：已红冲的流水无法再次红冲
    """
    try:
        reverse_flow = StockFlowService.reverse_flow(
            flow_id=flow_id,
            remark=data.remark
        )

        return StockFlowReverseOut(
            original_flow_id=str(flow_id),
            original_flow_number=reverse_flow.order_number.replace('-红冲', ''),
            reverse_flow_id=str(reverse_flow.id),
            message=f"流水已成功红冲，红冲流水编号: {reverse_flow.order_number}"
        )
    except ValueError as e:
        raise_business_error(ErrorCode.ERP_ROLLBACK_CONFLICT, str(e))


# ==================== 仓库流水汇总 API ====================

@router.get("/stock-flow/warehouse/{warehouse_id}/summary", response=WarehouseStockFlowSummary, summary="获取仓库库存流水汇总")
def get_warehouse_flow_summary(
    request,
    warehouse_id: str,
    start_date: date,
    end_date: date
):
    """
    获取仓库库存流水汇总

    包含该仓库下所有商品的：
    - 商品数量
    - 期初数量和金额
    - 本期入库数量和金额
    - 本期出库数量和金额
    - 期末数量和金额
    """
    start_datetime = datetime.combine(start_date, datetime.min.time())
    end_datetime = datetime.combine(end_date, datetime.max.time())

    summary = StockFlowService.get_warehouse_flow_summary(
        warehouse_id=warehouse_id,
        start_date=start_datetime,
        end_date=end_datetime
    )

    return summary


@router.get("/stock-flow/location-reconcile", summary="S122/审计#01 库位账对账自检")
def get_location_reconcile(request, warehouse_id: Optional[str] = None):
    from core.erp.stock_flow_service import reconcile_location_qty

    return reconcile_location_qty(warehouse_id)
