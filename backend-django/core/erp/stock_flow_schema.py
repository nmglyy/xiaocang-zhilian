#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: stock_flow_schema.py
@Desc: ERP库存流水跟踪 Schema 定义
"""
"""
ERP库存流水跟踪 Schema 定义
"""
from typing import Optional, List
from datetime import date, datetime
from decimal import Decimal

from ninja import ModelSchema, Field, Schema
from pydantic import field_validator

from common.fu_model import exclude_fields
from common.fu_schema import FuFilters
from core.erp.stock_flow_model import StockFlow, StockFlowSummary


# ==================== 库存流水 Schema ====================

class StockFlowFilters(FuFilters):
    """库存流水过滤器"""
    business_type: Optional[str] = Field(None, q="business_type", alias="business_type")
    order_type: Optional[str] = Field(None, q="order_type", alias="order_type")
    warehouse_id: Optional[str] = Field(None, q="warehouse_id", alias="warehouse_id")
    goods_id: Optional[str] = Field(None, q="goods_id", alias="goods_id")
    order_number: Optional[str] = Field(None, q="order_number__contains", alias="order_number")
    is_reversed: Optional[bool] = Field(None, q="is_reversed", alias="is_reversed")
    flow_date_start: Optional[datetime] = Field(None, q="flow_date__gte", alias="flow_date_start")
    flow_date_end: Optional[datetime] = Field(None, q="flow_date__lte", alias="flow_date_end")


class StockFlowSchemaOut(ModelSchema):
    """库存流水输出模式"""
    warehouse_id: Optional[str] = None
    warehouse_name: Optional[str] = Field(None, alias="warehouse.name")
    goods_id: Optional[str] = None
    goods_name: Optional[str] = Field(None, alias="goods.name")
    goods_number: Optional[str] = Field(None, alias="goods.number")
    goods_barcode: Optional[str] = Field(None, alias="goods.barcode")
    batch_id: Optional[str] = None
    batch_number: Optional[str] = Field(None, alias="batch.number")
    business_type_display: Optional[str] = None
    order_type_display: Optional[str] = None
    change_type: Optional[str] = Field(None, description="变动类型（入库/出库）")

    class Meta:
        model = StockFlow
        fields = "__all__"

    @staticmethod
    def resolve_warehouse_id(obj):
        return str(obj.warehouse_id) if obj.warehouse_id else None

    @staticmethod
    def resolve_goods_id(obj):
        return str(obj.goods_id) if obj.goods_id else None

    @staticmethod
    def resolve_batch_id(obj):
        return str(obj.batch_id) if obj.batch_id else None

    @staticmethod
    def resolve_business_type_display(obj):
        return obj.get_business_type_display()

    @staticmethod
    def resolve_order_type_display(obj):
        return obj.get_order_type_display()

    @staticmethod
    def resolve_change_type(obj):
        return "入库" if obj.change_quantity > 0 else "出库"


class StockFlowReverseIn(Schema):
    """流水红冲输入模式"""
    remark: Optional[str] = Field(None, description="红冲备注")


class StockFlowReverseOut(Schema):
    """流水红冲输出模式"""
    original_flow_id: str
    original_flow_number: str
    reverse_flow_id: str
    message: str


# ==================== 库存台账 Schema ====================

class StockLedgerFilters(Schema):
    """库存台账过滤器"""
    warehouse_id: Optional[str] = Field(None, description="仓库ID")
    goods_id: Optional[str] = Field(None, description="商品ID")
    start_date: date = Field(..., description="统计开始日期")
    end_date: date = Field(..., description="统计结束日期")


class StockLedgerItem(Schema):
    """库存台账明细"""
    flow_date: datetime
    business_type_display: str
    order_type_display: str
    order_number: str
    before_quantity: float
    change_quantity: float
    after_quantity: float
    price: Optional[Decimal]
    amount: Optional[Decimal]
    is_reversed: bool
    remark: Optional[str]


class StockLedgerSchema(Schema):
    """库存台账"""
    warehouse_id: str
    warehouse_name: str
    goods_id: str
    goods_number: str
    goods_name: str
    goods_barcode: Optional[str]
    goods_unit: Optional[str]

    # 期初
    opening_quantity: float
    opening_amount: Decimal

    # 本期入库
    period_in_quantity: float
    period_in_amount: Decimal

    # 本期出库
    period_out_quantity: float
    period_out_amount: Decimal

    # 期末
    closing_quantity: float
    closing_amount: Decimal

    # 明细流水
    flows: List[StockLedgerItem]


class StockLedgerSummarySchema(ModelSchema):
    """库存台账汇总"""

    class Meta:
        model = StockFlowSummary
        fields = "__all__"


# ==================== 商品流水汇总 Schema ====================

class GoodsStockFlowSummary(Schema):
    """商品库存流水汇总"""
    goods_id: str
    goods_number: str
    goods_name: str
    goods_barcode: Optional[str]

    # 期初
    opening_quantity: float
    opening_amount: Decimal

    # 本期入库
    period_in_quantity: float
    period_in_count: int  # 入库笔数

    # 本期出库
    period_out_quantity: float
    period_out_count: int  # 出库笔数

    # 期末
    closing_quantity: float
    closing_amount: Decimal


class WarehouseStockFlowSummary(Schema):
    """仓库库存流水汇总"""
    warehouse_id: str
    warehouse_name: str

    # 商品数量
    goods_count: int

    # 期初
    opening_quantity: float
    opening_amount: Decimal

    # 本期入库
    period_in_quantity: float
    period_in_amount: Decimal

    # 本期出库
    period_out_quantity: float
    period_out_amount: Decimal

    # 期末
    closing_quantity: float
    closing_amount: Decimal
