#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Author: zq
@Time: 2025-01-01
@File: statistic_schema.py
@Desc: ERP报表模块 Schema - 定义报表接口的请求和响应模式
"""
"""
ERP报表模块 Schema
"""
from pydantic import ConfigDict
from ninja import Schema, Query
from ninja import Field
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID


# ==================== 销售报表 Schema ====================

class SalesReportStatisticsSchema(Schema):
    """销售报表统计"""
    sales_count: int = Field(0, description="销售次数")
    sales_quantity: float = Field(0, description="销售数量")
    sales_amount: Decimal = Field(0, description="销售金额")


class SalesReportDetailSchema(Schema):
    """销售报表明细"""
    id: UUID
    order_number: str
    order_date: date
    goods_number: str
    goods_name: str
    goods_spec: Optional[str] = None
    category_name: Optional[str] = None
    unit_name: Optional[str] = None
    quantity: float
    price: Decimal
    amount: Decimal
    client_name: Optional[str] = None
    warehouse_name: Optional[str] = None
    creator_name: Optional[str] = None
    create_time: Optional[datetime] = None


class SalesReportGoodsSummarySchema(Schema):
    """销售商品汇总"""
    goods_number: str
    goods_name: str
    goods_spec: Optional[str]
    category_name: Optional[str]
    unit_name: Optional[str]
    total_quantity: float = Field(description="销售总数量")
    total_amount: Decimal = Field(description="销售总金额")
    min_price: Decimal = Field(description="最低单价")
    avg_price: Decimal = Field(description="平均单价")
    max_price: Decimal = Field(description="最高单价")


class SalesReportFilters(Schema):
    """销售报表查询参数"""
    start_date: Optional[date] = Field(None, description="开始日期")
    end_date: Optional[date] = Field(None, description="结束日期")
    category_id: Optional[str] = Field(None, description="商品分类ID")


# ==================== 采购报表 Schema ====================

class PurchaseReportStatisticsSchema(Schema):
    """采购报表统计"""
    purchase_count: int = Field(0, description="采购次数")
    purchase_quantity: float = Field(0, description="采购数量")
    purchase_amount: Decimal = Field(0, description="采购金额")


class PurchaseReportDetailSchema(Schema):
    """采购报表明细"""
    id: UUID
    order_number: str
    order_date: date
    goods_number: str
    goods_name: str
    goods_spec: Optional[str] = None
    category_name: Optional[str] = None
    unit_name: Optional[str] = None
    quantity: float
    price: Decimal
    amount: Decimal
    supplier_name: Optional[str] = None
    warehouse_name: Optional[str] = None
    creator_name: Optional[str] = None
    create_time: Optional[datetime] = None


class PurchaseReportGoodsSummarySchema(Schema):
    """采购商品汇总"""
    goods_number: str
    goods_name: str
    goods_spec: Optional[str]
    category_name: Optional[str]
    unit_name: Optional[str]
    total_quantity: float = Field(description="采购总数量")
    total_amount: Decimal = Field(description="采购总金额")
    min_price: Decimal = Field(description="最低单价")
    avg_price: Decimal = Field(description="平均单价")
    max_price: Decimal = Field(description="最高单价")


class PurchaseReportFilters(Schema):
    """采购报表查询参数"""
    start_date: Optional[date] = Field(None, description="开始日期")
    end_date: Optional[date] = Field(None, description="结束日期")
    category_id: Optional[str] = Field(None, description="商品分类ID")


# ==================== 库存报表 Schema ====================

class StockReportSchema(Schema):
    """库存报表"""
    id: str
    warehouse_name: str = Field(None, alias="warehouse__name")
    goods_number: str = Field(None, alias="goods__number")
    goods_name: str = Field(None, alias="goods__name")
    goods_spec: Optional[str] = Field(None, alias="goods__spec")
    category_name: Optional[str] = Field(None, alias="goods__category__name")
    unit_name: Optional[str] = Field(None, alias="goods__unit__name")
    quantity: int = Field(None, alias="total_quantity")
    has_stock: bool

    model_config = ConfigDict(populate_by_name=True)


class StockReportFilters(Schema):
    """库存报表查询参数"""
    warehouse_id: Optional[str] = Field(None, description="仓库ID")
    goods_id: Optional[str] = Field(None, description="商品ID")
    has_stock: Optional[bool] = Field(None, description="是否有库存")


# ==================== 财务统计 Schema ====================

class FinanceStatisticsSchema(Schema):
    """财务统计"""
    sales_amount: Decimal = Field(0, description="销售总金额")
    purchase_amount: Decimal = Field(0, description="采购总金额")
    received_amount: Decimal = Field(0, description="现收金额")
    paid_amount: Decimal = Field(0, description="现付金额")


class ReceiptRecordSchema(Schema):
    """收款记录"""
    id: str
    number: str
    client_name: Optional[str] = Field(None, alias="client__name")
    handler_name: Optional[str] = Field(None, alias="sys_creator__name")
    receipt_date: date
    amount: Decimal = Field(0, alias="received_amount")
    remark: Optional[str]

    @staticmethod
    def resolve_client_name(obj):
        if isinstance(obj, dict):
            return obj.get("client_name") or obj.get("client__name")
        client = getattr(obj, "client", None)
        return getattr(client, "name", None)

    @staticmethod
    def resolve_handler_name(obj):
        if isinstance(obj, dict):
            return obj.get("handler_name") or obj.get("sys_creator__name")
        creator = getattr(obj, "sys_creator", None)
        if creator and getattr(creator, "name", None):
            return creator.name
        modifier = getattr(obj, "sys_modifier", None)
        return getattr(modifier, "name", None)

    @staticmethod
    def resolve_amount(obj):
        if isinstance(obj, dict):
            return obj.get("amount", obj.get("received_amount", 0))
        return getattr(obj, "received_amount", 0)

    model_config = ConfigDict(populate_by_name=True)


class PaymentRecordSchema(Schema):
    """付款记录"""
    id: str
    number: str
    supplier_name: Optional[str] = Field(None, alias="supplier__name")
    handler_name: Optional[str] = Field(None, alias="sys_creator__name")
    payment_date: date
    amount: Decimal = Field(0, alias="paid_amount")
    remark: Optional[str]

    @staticmethod
    def resolve_supplier_name(obj):
        if isinstance(obj, dict):
            return obj.get("supplier_name") or obj.get("supplier__name")
        supplier = getattr(obj, "supplier", None)
        return getattr(supplier, "name", None)

    @staticmethod
    def resolve_handler_name(obj):
        if isinstance(obj, dict):
            return obj.get("handler_name") or obj.get("sys_creator__name")
        creator = getattr(obj, "sys_creator", None)
        if creator and getattr(creator, "name", None):
            return creator.name
        modifier = getattr(obj, "sys_modifier", None)
        return getattr(modifier, "name", None)

    @staticmethod
    def resolve_amount(obj):
        if isinstance(obj, dict):
            return obj.get("amount", obj.get("paid_amount", 0))
        return getattr(obj, "paid_amount", 0)

    model_config = ConfigDict(populate_by_name=True)


class FinanceStatisticsFilters(Schema):
    """财务统计查询参数"""
    start_date: Optional[date] = Field(None, description="开始日期")
    end_date: Optional[date] = Field(None, description="结束日期")


# ==================== 批次报表 Schema ====================

class BatchReportSchema(Schema):
    """批次报表"""
    id: str
    number: str
    goods_number: Optional[str] = Field(None, alias="goods__number")
    goods_name: Optional[str] = Field(None, alias="goods__name")
    warehouse_name: Optional[str] = Field(None, alias="warehouse__name")
    initial_quantity: int
    remain_quantity: int
    has_stock: bool
    production_date: Optional[date]
    expiry_date: Optional[date] = None
    status: str = "active"

    @staticmethod
    def resolve_expiry_date(obj):
        if isinstance(obj, dict):
            return obj.get("expiration_date") or obj.get("expiry_date")
        return getattr(obj, "expiration_date", None)

    @staticmethod
    def resolve_goods_number(obj):
        if isinstance(obj, dict):
            return obj.get("goods_number") or obj.get("goods__number")
        goods = getattr(obj, "goods", None)
        return getattr(goods, "number", None)

    @staticmethod
    def resolve_goods_name(obj):
        if isinstance(obj, dict):
            return obj.get("goods_name") or obj.get("goods__name")
        goods = getattr(obj, "goods", None)
        return getattr(goods, "name", None)

    @staticmethod
    def resolve_warehouse_name(obj):
        if isinstance(obj, dict):
            return obj.get("warehouse_name") or obj.get("warehouse__name")
        warehouse = getattr(obj, "warehouse", None)
        return getattr(warehouse, "name", None)

    @staticmethod
    def resolve_status(obj):
        if isinstance(obj, dict):
            expiration_date = obj.get("expiration_date") or obj.get("expiry_date")
            has_stock = obj.get("has_stock")
        else:
            expiration_date = getattr(obj, "expiration_date", None)
            has_stock = getattr(obj, "has_stock", None)

        if expiration_date and expiration_date < date.today():
            return "expired"
        if has_stock is False:
            return "frozen"
        return "active"

    model_config = ConfigDict(populate_by_name=True)


class BatchReportFilters(Schema):
    """批次报表查询参数"""
    warehouse_id: Optional[str] = Field(None, description="仓库ID")
    goods_id: Optional[str] = Field(None, description="商品ID")
    has_stock: Optional[bool] = Field(None, description="是否有库存")
    status: Optional[str] = Field(None, description="批次状态")


# ==================== 毛利报表 Schema ====================

class GrossMarginStatisticsSchema(Schema):
    """毛利统计"""
    sales_count: int = Field(0, description="出库单数")
    sales_quantity: float = Field(0, description="销售数量")
    sales_amount: Decimal = Field(0, description="销售收入")
    cost_amount: Decimal = Field(0, description="销售成本")
    gross_profit: Decimal = Field(0, description="毛利")
    gross_margin_rate: float = Field(0, description="毛利率(%)")


class GrossMarginDetailSchema(Schema):
    """毛利明细（按出库行）"""
    id: str
    order_number: str
    out_date: date
    goods_number: Optional[str] = None
    goods_name: Optional[str] = None
    client_name: Optional[str] = None
    warehouse_name: Optional[str] = None
    quantity: float
    sell_price: Decimal
    cost_price: Decimal
    sales_amount: Decimal
    cost_amount: Decimal
    gross_profit: Decimal
    gross_margin_rate: float


class GrossMarginGoodsSummarySchema(Schema):
    """毛利按商品汇总"""
    goods_id: str
    goods_number: Optional[str] = None
    goods_name: Optional[str] = None
    quantity: float
    sales_amount: Decimal
    cost_amount: Decimal
    gross_profit: Decimal
    gross_margin_rate: float


class GrossMarginFilters(Schema):
    """毛利报表查询参数"""
    start_date: Optional[date] = Field(None, description="开始日期")
    end_date: Optional[date] = Field(None, description="结束日期")
    category_id: Optional[str] = Field(None, description="商品分类ID")
    client_id: Optional[str] = Field(None, description="客户ID")
    warehouse_id: Optional[str] = Field(None, description="仓库ID")


# ==================== 账龄分析 Schema ====================

class AgingFilters(Schema):
    """账龄分析查询参数"""
    as_of_date: Optional[date] = Field(None, description="截止日期，默认今天")
    partner_id: Optional[str] = Field(None, description="客户/供应商ID")
    only_with_balance: bool = Field(True, description="仅显示有余额")


class AgingPartnerSchema(Schema):
    """往来单位账龄汇总"""
    partner_id: str
    partner_number: Optional[str] = None
    partner_name: Optional[str] = None
    opening_amount: Decimal = Field(0, description="期初欠款未核")
    within_30: Decimal = Field(0, description="0-30天")
    within_60: Decimal = Field(0, description="31-60天")
    within_90: Decimal = Field(0, description="61-90天")
    over_90: Decimal = Field(0, description="90天以上")
    advance_amount: Decimal = Field(0, description="预收/预付余额")
    total_amount: Decimal = Field(0, description="应收/应付合计(不含预收付)")
    net_amount: Decimal = Field(0, description="净额=合计-预收付")


class AgingSummarySchema(Schema):
    """账龄合计"""
    partner_count: int = 0
    opening_amount: Decimal = Decimal('0')
    within_30: Decimal = Decimal('0')
    within_60: Decimal = Decimal('0')
    within_90: Decimal = Decimal('0')
    over_90: Decimal = Decimal('0')
    advance_amount: Decimal = Decimal('0')
    total_amount: Decimal = Decimal('0')
    net_amount: Decimal = Decimal('0')


class AgingDetailFilters(Schema):
    """账龄单据明细查询"""
    as_of_date: Optional[date] = Field(None, description="截止日期，默认今天")
    partner_id: str = Field(..., description="客户/供应商ID")
    bucket: Optional[str] = Field(
        None,
        description="账龄区间: opening/within_30/within_60/within_90/over_90，空为全部",
    )


class AgingDocumentSchema(Schema):
    """账龄单据明细"""
    doc_type: str = Field(..., description="opening/sales_out/purchase_in")
    doc_id: Optional[str] = None
    doc_number: Optional[str] = None
    doc_date: Optional[date] = None
    partner_id: str
    partner_name: Optional[str] = None
    total_amount: Decimal = Decimal('0')
    settled_amount: Decimal = Decimal('0')
    balance_amount: Decimal = Decimal('0')
    age_days: int = 0
    bucket: str = Field(..., description="opening/within_30/within_60/within_90/over_90")
    bucket_label: str = ''
    status: Optional[str] = None
