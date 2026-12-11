#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: sales_schema.py
@Desc: ERP销售管理模块 Schema 定义
"""
"""
ERP销售管理模块 Schema 定义
"""
from typing import Annotated, Optional, List
from datetime import date, datetime
from decimal import Decimal

from ninja import ModelSchema, Field, Schema
from pydantic import BeforeValidator, field_validator, model_validator


def _blank_fk(value):
    if value in ('', None):
        return None
    return value


TaxProfileId = Annotated[Optional[str], BeforeValidator(_blank_fk)]


class TaxProfileOutMixin(Schema):
    tax_profile_id: Optional[str] = None
    tax_profile_name: Optional[str] = None
    price_includes_tax: Optional[bool] = None

    @staticmethod
    def resolve_tax_profile_id(obj):
        value = getattr(obj, 'tax_profile_id', None)
        return str(value) if value else None

    @staticmethod
    def resolve_tax_profile_name(obj):
        tax = getattr(obj, 'tax_profile', None)
        if not tax:
            return None
        flag = '含税' if tax.price_includes_tax else '不含税'
        return f'{tax.name} {tax.rate}% {flag}'

    @staticmethod
    def resolve_price_includes_tax(obj):
        tax = getattr(obj, 'tax_profile', None)
        return bool(tax.price_includes_tax) if tax else False

from common.fu_model import exclude_fields
from common.fu_schema import FuFilters
from core.erp.scope_utils import fill_dept_from_handler
from core.erp.sales_model import (
    SalesOrder, SalesOrderItem,
    SalesOut, SalesOutItem,
    SalesReturn, SalesReturnItem
)


# ==================== 销售订单 Schema ====================

class SalesOrderFilters(FuFilters):
    """销售订单过滤器"""
    number: Optional[str] = Field(None, q="number__contains", alias="number")
    client_id: Optional[str] = Field(None, q="client_id", alias="client_id")
    warehouse_id: Optional[str] = Field(None, q="warehouse_id", alias="warehouse_id")
    status: Optional[str] = Field(None, q="status", alias="status")
    order_date_start: Optional[date] = Field(None, q="order_date__gte", alias="order_date_start")
    order_date_end: Optional[date] = Field(None, q="order_date__lte", alias="order_date_end")


class SalesOrderSchemaIn(Schema):
    """销售订单输入模式"""
    number: Optional[str] = None
    client_id: str
    warehouse_id: str
    handler: Optional[str] = None
    dept_id: Optional[str] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    contact: Optional[str] = None
    phone: Optional[str] = None
    order_date: date
    delivery_date: Optional[date] = None
    items: List['SalesOrderItemSchemaIn'] = Field(..., description="订单明细")
    remark: Optional[str] = None

    @model_validator(mode='before')
    @classmethod
    def _fill_dept(cls, values):
        return fill_dept_from_handler(values)


class SalesOrderItemSchemaIn(Schema):
    """销售订单明细输入模式"""
    goods_id: str
    quantity: float
    unit_id: str
    price: Decimal
    discount_rate: float = 0
    tax_rate: float = 0
    tax_profile_id: TaxProfileId = None
    remark: Optional[str] = None

    @field_validator('quantity')
    @classmethod
    def validate_quantity(cls, v):
        if v <= 0:
            raise ValueError('数量必须大于0')
        return v

    @field_validator('price')
    @classmethod
    def validate_price(cls, v):
        if v < 0:
            raise ValueError('单价不能为负数')
        return v


class SalesOrderSchemaOut(ModelSchema):
    """销售订单输出模式"""
    id: Optional[str] = None
    client_id: Optional[str] = None
    client_name: Optional[str] = Field(None, alias="client.name")
    warehouse_id: Optional[str] = None
    warehouse_name: Optional[str] = Field(None, alias="warehouse.name")
    dept_id: Optional[str] = None
    dept_name: Optional[str] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    status_display: Optional[str] = None
    items_count: Optional[int] = None
    out_status: Optional[str] = None
    out_status_label: Optional[str] = None
    return_status: Optional[str] = None
    return_status_label: Optional[str] = None
    ordered_quantity: Optional[float] = None
    shipped_quantity: Optional[float] = None
    returned_quantity: Optional[float] = None

    class Meta:
        model = SalesOrder
        fields = "__all__"

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_client_id(obj):
        return str(obj.client_id) if obj.client_id else None

    @staticmethod
    def resolve_warehouse_id(obj):
        return str(obj.warehouse_id) if obj.warehouse_id else None

    @staticmethod
    def resolve_dept_id(obj):
        return str(obj.dept_id) if getattr(obj, 'dept_id', None) else None

    @staticmethod
    def resolve_dept_name(obj):
        dept = getattr(obj, 'dept', None)
        return dept.name if dept else None

    @staticmethod
    def resolve_status_display(obj):
        status_map = dict(SalesOrder.STATUS_CHOICES)
        return status_map.get(obj.status, 'UNKNOWN')

    @staticmethod
    def resolve_items_count(obj):
        return obj.items.count()

    @staticmethod
    def _ship_return_summary(obj):
        cached = getattr(obj, '_ship_return_cache', None)
        if cached is not None:
            return cached

        from core.erp.fulfillment_service import (
            get_sales_order_fulfillment,
            summarize_sales_order_ship_return,
        )

        ordered = getattr(obj, '_ordered_qty', None)
        shipped = getattr(obj, '_shipped_qty', None)
        returned = getattr(obj, '_returned_qty', None)
        if ordered is not None or shipped is not None or returned is not None:
            summary = summarize_sales_order_ship_return(ordered, shipped, returned)
        else:
            try:
                summary = get_sales_order_fulfillment(str(obj.id))
            except Exception:
                summary = summarize_sales_order_ship_return(0, 0, 0)
        setattr(obj, '_ship_return_cache', summary)
        return summary

    @staticmethod
    def resolve_out_status(obj):
        return SalesOrderSchemaOut._ship_return_summary(obj).get('out_status')

    @staticmethod
    def resolve_out_status_label(obj):
        return SalesOrderSchemaOut._ship_return_summary(obj).get('out_status_label')

    @staticmethod
    def resolve_return_status(obj):
        return SalesOrderSchemaOut._ship_return_summary(obj).get('return_status')

    @staticmethod
    def resolve_return_status_label(obj):
        return SalesOrderSchemaOut._ship_return_summary(obj).get('return_status_label')

    @staticmethod
    def resolve_ordered_quantity(obj):
        return SalesOrderSchemaOut._ship_return_summary(obj).get('ordered_quantity')

    @staticmethod
    def resolve_shipped_quantity(obj):
        return SalesOrderSchemaOut._ship_return_summary(obj).get('shipped_quantity')

    @staticmethod
    def resolve_returned_quantity(obj):
        return SalesOrderSchemaOut._ship_return_summary(obj).get('returned_quantity')


class SalesOrderDetailSchema(SalesOrderSchemaOut):
    """销售订单详细信息（包含明细）"""
    items: List['SalesOrderItemSchemaOut'] = []


class SalesOrderItemSchemaOut(TaxProfileOutMixin, ModelSchema):
    """销售订单明细输出模式"""
    id: Optional[str] = None
    sales_order_id: Optional[str] = None
    goods_id: Optional[str] = None
    goods_name: Optional[str] = Field(None, alias="goods.name")
    goods_number: Optional[str] = Field(None, alias="goods.number")
    unit_id: Optional[str] = None
    unit_name: Optional[str] = Field(None, alias="unit.name")

    class Meta:
        model = SalesOrderItem
        fields = "__all__"

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_sales_order_id(obj):
        return str(obj.sales_order_id) if obj.sales_order_id else None

    @staticmethod
    def resolve_goods_id(obj):
        return str(obj.goods_id) if obj.goods_id else None

    @staticmethod
    def resolve_unit_id(obj):
        return str(obj.unit_id) if obj.unit_id else None


# ==================== 销售出库单 Schema ====================

class SalesOutFilters(FuFilters):
    """销售出库单过滤器"""
    number: Optional[str] = Field(None, q="number__contains", alias="number")
    sales_order_id: Optional[str] = Field(None, q="sales_order_id", alias="sales_order_id")
    client_id: Optional[str] = Field(None, q="client_id", alias="client_id")
    warehouse_id: Optional[str] = Field(None, q="warehouse_id", alias="warehouse_id")
    status: Optional[str] = Field(None, q="status", alias="status")
    out_date_start: Optional[date] = Field(None, q="out_date__gte", alias="out_date_start")
    out_date_end: Optional[date] = Field(None, q="out_date__lte", alias="out_date_end")


class SalesOutSchemaIn(Schema):
    """销售出库单输入模式"""
    number: Optional[str] = None
    sales_order_id: Optional[str] = None
    client_id: str
    warehouse_id: str
    dept_id: Optional[str] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    out_date: date
    items: List['SalesOutItemSchemaIn'] = Field(..., description="出库明细")
    remark: Optional[str] = None


class SalesOutItemSchemaIn(Schema):
    """销售出库单明细输入模式"""
    goods_id: str
    sales_order_item_id: Optional[str] = None
    batch_id: Optional[str] = None
    quantity: float
    unit_id: str
    price: Decimal
    discount_rate: float = 0
    tax_rate: float = 0
    tax_profile_id: TaxProfileId = None
    remark: Optional[str] = None

    @field_validator('quantity')
    @classmethod
    def validate_quantity(cls, v):
        if v <= 0:
            raise ValueError('数量必须大于0')
        return v

    @field_validator('price')
    @classmethod
    def validate_price(cls, v):
        if v < 0:
            raise ValueError('单价不能为负数')
        return v


class SalesOutSchemaOut(ModelSchema):
    """销售出库单输出模式"""
    id: Optional[str] = None
    sales_order_id: Optional[str] = None
    sales_order_number: Optional[str] = Field(None, alias="sales_order.number")
    # S66：最近一个未取消波次的编号（annotate_wave_number 注入，不在模型上）
    wave_number: Optional[str] = None
    client_id: Optional[str] = None
    client_name: Optional[str] = Field(None, alias="client.name")
    warehouse_id: Optional[str] = None
    warehouse_name: Optional[str] = Field(None, alias="warehouse.name")
    dept_id: Optional[str] = None
    dept_name: Optional[str] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    status_display: Optional[str] = None
    items_count: Optional[int] = None

    return_credit_amount: Optional[Decimal] = None
    open_amount: Optional[Decimal] = None

    class Meta:
        model = SalesOut
        fields = "__all__"

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_sales_order_id(obj):
        return str(obj.sales_order_id) if obj.sales_order_id else None

    @staticmethod
    def resolve_client_id(obj):
        return str(obj.client_id) if obj.client_id else None

    @staticmethod
    def resolve_warehouse_id(obj):
        return str(obj.warehouse_id) if obj.warehouse_id else None

    @staticmethod
    def resolve_dept_id(obj):
        return str(obj.dept_id) if getattr(obj, 'dept_id', None) else None

    @staticmethod
    def resolve_dept_name(obj):
        dept = getattr(obj, 'dept', None)
        return dept.name if dept else None

    @staticmethod
    def resolve_status_display(obj):
        status_map = dict(SalesOut.STATUS_CHOICES)
        return status_map.get(obj.status, 'UNKNOWN')

    @staticmethod
    def resolve_items_count(obj):
        return obj.items.count()

    @staticmethod
    def resolve_return_credit_amount(obj):
        from core.erp.arap_service import sales_out_return_credit
        return sales_out_return_credit(str(obj.id))

    @staticmethod
    def resolve_open_amount(obj):
        from core.erp.arap_service import sales_out_open_amount
        return sales_out_open_amount(obj)


class SalesOutDetailSchema(SalesOutSchemaOut):
    """销售出库单详细信息（包含明细）"""
    items: List['SalesOutItemSchemaOut'] = []


class SalesOutItemSchemaOut(TaxProfileOutMixin, ModelSchema):
    """销售出库单明细输出模式"""
    id: Optional[str] = None
    sales_out_id: Optional[str] = None
    sales_order_item_id: Optional[str] = None
    goods_id: Optional[str] = None
    goods_name: Optional[str] = Field(None, alias="goods.name")
    goods_number: Optional[str] = Field(None, alias="goods.number")
    batch_id: Optional[str] = None
    batch_number: Optional[str] = Field(None, alias="batch.number")
    unit_id: Optional[str] = None
    unit_name: Optional[str] = Field(None, alias="unit.name")

    class Meta:
        model = SalesOutItem
        fields = "__all__"

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_sales_out_id(obj):
        return str(obj.sales_out_id) if obj.sales_out_id else None

    @staticmethod
    def resolve_sales_order_item_id(obj):
        return str(obj.sales_order_item_id) if getattr(obj, 'sales_order_item_id', None) else None

    @staticmethod
    def resolve_goods_id(obj):
        return str(obj.goods_id) if obj.goods_id else None

    @staticmethod
    def resolve_batch_id(obj):
        return str(obj.batch_id) if obj.batch_id else None

    @staticmethod
    def resolve_unit_id(obj):
        return str(obj.unit_id) if obj.unit_id else None


# ==================== 销售退货单 Schema ====================

class SalesReturnFilters(FuFilters):
    """销售退货单过滤器"""
    number: Optional[str] = Field(None, q="number__contains", alias="number")
    sales_out_id: Optional[str] = Field(None, q="sales_out_id", alias="sales_out_id")
    client_id: Optional[str] = Field(None, q="client_id", alias="client_id")
    warehouse_id: Optional[str] = Field(None, q="warehouse_id", alias="warehouse_id")
    status: Optional[str] = Field(None, q="status", alias="status")
    return_date_start: Optional[date] = Field(None, q="return_date__gte", alias="return_date_start")
    return_date_end: Optional[date] = Field(None, q="return_date__lte", alias="return_date_end")


class SalesReturnSchemaIn(Schema):
    """销售退货单输入模式"""
    number: Optional[str] = None
    sales_out_id: Optional[str] = None
    client_id: str
    warehouse_id: str
    dept_id: Optional[str] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    return_date: date
    orphan_allowed: bool = False
    orphan_reason: Optional[str] = None
    items: List['SalesReturnItemSchemaIn'] = Field(..., description="退货明细")
    remark: Optional[str] = None


class SalesReturnItemSchemaIn(Schema):
    """销售退货单明细输入模式"""
    sales_out_item_id: Optional[str] = None
    goods_id: str
    batch_id: Optional[str] = None
    quantity: float
    unit_id: str
    price: Decimal
    discount_rate: float = 0
    tax_rate: float = 0
    tax_profile_id: TaxProfileId = None
    remark: Optional[str] = None

    @field_validator('quantity')
    @classmethod
    def validate_quantity(cls, v):
        if v <= 0:
            raise ValueError('数量必须大于0')
        return v

    @field_validator('price')
    @classmethod
    def validate_price(cls, v):
        if v < 0:
            raise ValueError('单价不能为负数')
        return v


class SalesReturnSchemaOut(ModelSchema):
    """销售退货单输出模式"""
    id: Optional[str] = None
    sales_out_id: Optional[str] = None
    sales_out_number: Optional[str] = Field(None, alias="sales_out.number")
    client_id: Optional[str] = None
    client_name: Optional[str] = Field(None, alias="client.name")
    warehouse_id: Optional[str] = None
    warehouse_name: Optional[str] = Field(None, alias="warehouse.name")
    dept_id: Optional[str] = None
    dept_name: Optional[str] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    status_display: Optional[str] = None
    items_count: Optional[int] = None

    class Meta:
        model = SalesReturn
        fields = "__all__"

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_sales_out_id(obj):
        return str(obj.sales_out_id) if obj.sales_out_id else None

    @staticmethod
    def resolve_client_id(obj):
        return str(obj.client_id) if obj.client_id else None

    @staticmethod
    def resolve_dept_id(obj):
        return str(obj.dept_id) if getattr(obj, 'dept_id', None) else None

    @staticmethod
    def resolve_dept_name(obj):
        dept = getattr(obj, 'dept', None)
        return dept.name if dept else None

    @staticmethod
    def resolve_warehouse_id(obj):
        return str(obj.warehouse_id) if obj.warehouse_id else None

    @staticmethod
    def resolve_status_display(obj):
        status_map = dict(SalesReturn.STATUS_CHOICES)
        return status_map.get(obj.status, 'UNKNOWN')

    @staticmethod
    def resolve_items_count(obj):
        return obj.items.count()


class SalesReturnDetailSchema(SalesReturnSchemaOut):
    """销售退货单详细信息（包含明细）"""
    items: List['SalesReturnItemSchemaOut'] = []


class SalesReturnItemSchemaOut(TaxProfileOutMixin, ModelSchema):
    """销售退货单明细输出模式"""
    id: Optional[str] = None
    sales_return_id: Optional[str] = None
    sales_out_item_id: Optional[str] = None
    goods_id: Optional[str] = None
    goods_name: Optional[str] = Field(None, alias="goods.name")
    goods_number: Optional[str] = Field(None, alias="goods.number")
    batch_id: Optional[str] = None
    batch_number: Optional[str] = Field(None, alias="batch.number")
    unit_id: Optional[str] = None
    unit_name: Optional[str] = Field(None, alias="unit.name")

    class Meta:
        model = SalesReturnItem
        fields = "__all__"

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_sales_return_id(obj):
        return str(obj.sales_return_id) if obj.sales_return_id else None

    @staticmethod
    def resolve_sales_out_item_id(obj):
        return str(obj.sales_out_item_id) if getattr(obj, 'sales_out_item_id', None) else None

    @staticmethod
    def resolve_goods_id(obj):
        return str(obj.goods_id) if obj.goods_id else None

    @staticmethod
    def resolve_batch_id(obj):
        return str(obj.batch_id) if obj.batch_id else None

    @staticmethod
    def resolve_unit_id(obj):
        return str(obj.unit_id) if obj.unit_id else None


# 更新引用
SalesOrderSchemaIn.model_rebuild()
SalesOrderDetailSchema.model_rebuild()
SalesOutDetailSchema.model_rebuild()
SalesReturnDetailSchema.model_rebuild()
