#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: purchase_schema.py
@Desc: ERP采购管理模块 Schema 定义
"""
"""
ERP采购管理模块 Schema 定义
"""
from typing import Annotated, Optional, List
from datetime import date, datetime
from decimal import Decimal
import re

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
from core.erp.purchase_model import (
    PurchaseOrder, PurchaseOrderItem,
    PurchaseIn, PurchaseInItem,
    PurchaseReturn, PurchaseReturnItem
)

_UUID_RE = re.compile(
    r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
    re.I,
)


def _dept_id_from_handler(handler: Optional[str]) -> Optional[str]:
    """经手人是用户 ID 时，取其所属部门。"""
    if not handler or not _UUID_RE.match(handler):
        return None
    try:
        from core.user.user_model import User
        user = User.objects.filter(id=handler).only('dept_id').first()
        if user and user.dept_id:
            return str(user.dept_id)
    except Exception:
        pass
    return None


def _resolve_handler_name(handler: Optional[str]) -> Optional[str]:
    """经手人若存的是用户 UUID，则解析为姓名。"""
    if not handler or not _UUID_RE.match(handler):
        return handler
    try:
        from core.user.user_model import User
        user = User.objects.filter(id=handler).only('name', 'username').first()
        if user:
            return user.name or user.username or handler
    except Exception:
        pass
    return handler



# ==================== 采购订单 Schema ====================

class PurchaseOrderFilters(FuFilters):
    """采购订单过滤器"""
    number: Optional[str] = Field(None, q="number__contains", alias="number")
    supplier_id: Optional[str] = Field(None, q="supplier_id", alias="supplier_id")
    warehouse_id: Optional[str] = Field(None, q="warehouse_id", alias="warehouse_id")
    status: Optional[str] = Field(None, q="status", alias="status")
    handler: Optional[str] = Field(None, q="handler__contains", alias="handler")
    order_date_start: Optional[date] = Field(None, q="order_date__gte", alias="order_date_start")
    order_date_end: Optional[date] = Field(None, q="order_date__lte", alias="order_date_end")
    start_date: Optional[date] = Field(None, q="order_date__gte", alias="start_date")
    end_date: Optional[date] = Field(None, q="order_date__lte", alias="end_date")


class PurchaseOrderSchemaIn(Schema):
    """采购订单输入模式"""
    number: Optional[str] = None
    supplier_id: str
    warehouse_id: str
    handler: Optional[str] = None
    dept_id: Optional[str] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    handle_time: Optional[date] = None
    contact: Optional[str] = None
    phone: Optional[str] = None
    order_date: Optional[date] = None
    delivery_date: Optional[date] = None
    other_amount: Decimal = Decimal("0")
    items: List['PurchaseOrderItemSchemaIn'] = Field(..., description="订单明细")
    remark: Optional[str] = None

    @field_validator('handle_time', 'delivery_date', 'order_date', mode='before')
    @classmethod
    def empty_str_to_none(cls, v):
        if v == '' or v is None:
            return None
        return v

    @field_validator('order_date', mode='after')
    @classmethod
    def default_order_date(cls, v):
        return v or date.today()

    @model_validator(mode='before')
    @classmethod
    def fill_dept_from_handler(cls, values):
        if not isinstance(values, dict):
            return values
        dept_id = values.get('dept_id')
        if dept_id in ('', None):
            resolved = _dept_id_from_handler(values.get('handler'))
            if resolved:
                values['dept_id'] = resolved
            else:
                values['dept_id'] = None
        return values

    @field_validator('handler', mode='before')
    @classmethod
    def normalize_handler(cls, v):
        if isinstance(v, str):
            return _resolve_handler_name(v.strip()) or None
        return v


class PurchaseOrderItemSchemaIn(Schema):
    """采购订单明细输入模式"""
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


class PurchaseOrderSchemaOut(ModelSchema):
    """采购订单输出模式"""
    id: Optional[str] = None
    supplier_id: Optional[str] = None
    supplier_name: Optional[str] = Field(None, alias="supplier.name")
    warehouse_id: Optional[str] = None
    warehouse_name: Optional[str] = Field(None, alias="warehouse.name")
    status_display: Optional[str] = None
    items_count: Optional[int] = None
    number: Optional[str] = None
    handler: Optional[str] = None
    dept_id: Optional[str] = None
    dept_name: Optional[str] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    handle_time: Optional[date] = None
    contact: Optional[str] = None
    phone: Optional[str] = None
    order_date: Optional[date] = None
    delivery_date: Optional[date] = None
    other_amount: Optional[Decimal] = None
    total_amount: Optional[Decimal] = None
    paid_amount: Optional[Decimal] = None
    status: Optional[str] = None
    supplier_ack_status: Optional[str] = None
    supplier_ack_at: Optional[datetime] = None
    supplier_ack_remark: Optional[str] = None
    remark: Optional[str] = None
    sys_create_datetime: Optional[datetime] = None
    in_status: Optional[str] = None
    in_status_label: Optional[str] = None
    return_status: Optional[str] = None
    return_status_label: Optional[str] = None
    ordered_quantity: Optional[float] = None
    received_quantity: Optional[float] = None
    returned_quantity: Optional[float] = None

    class Meta:
        model = PurchaseOrder
        fields = [
            "supplier",
            "warehouse",
            "number",
            "handler",
            "dept",
            "project_id",
            "project_name",
            "handle_time",
            "contact",
            "phone", 
            "order_date",
            "delivery_date",
            "other_amount",
            "total_amount",
            "paid_amount",
            "status",
            "supplier_ack_status",
            "supplier_ack_at",
            "supplier_ack_remark",
            "remark",
            "sys_create_datetime"
        ]

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_supplier_id(obj):
        return str(obj.supplier.id) if obj.supplier else None

    @staticmethod
    def resolve_warehouse_id(obj):
        return str(obj.warehouse.id) if obj.warehouse else None

    @staticmethod
    def resolve_status_display(obj):
        status_map = dict(PurchaseOrder.STATUS_CHOICES)
        return status_map.get(obj.status, 'UNKNOWN')

    @staticmethod
    def resolve_handler(obj):
        return _resolve_handler_name(obj.handler)

    @staticmethod
    def resolve_dept_id(obj):
        dept_id = getattr(obj, 'dept_id', None)
        return str(dept_id) if dept_id else None

    @staticmethod
    def resolve_dept_name(obj):
        dept = getattr(obj, 'dept', None)
        return dept.name if dept else None

    @staticmethod
    def resolve_items_count(obj):
        return obj.items.count()

    @staticmethod
    def _receive_return_summary(obj):
        cached = getattr(obj, '_receive_return_cache', None)
        if cached is not None:
            return cached

        from core.erp.fulfillment_service import (
            get_purchase_order_fulfillment,
            summarize_purchase_order_receive_return,
        )

        ordered = getattr(obj, '_ordered_qty', None)
        received = getattr(obj, '_received_qty', None)
        returned = getattr(obj, '_returned_qty', None)
        if ordered is not None or received is not None or returned is not None:
            summary = summarize_purchase_order_receive_return(ordered, received, returned)
        else:
            try:
                summary = get_purchase_order_fulfillment(str(obj.id))
            except Exception:
                summary = summarize_purchase_order_receive_return(0, 0, 0)
        setattr(obj, '_receive_return_cache', summary)
        return summary

    @staticmethod
    def resolve_in_status(obj):
        return PurchaseOrderSchemaOut._receive_return_summary(obj).get('in_status')

    @staticmethod
    def resolve_in_status_label(obj):
        return PurchaseOrderSchemaOut._receive_return_summary(obj).get('in_status_label')

    @staticmethod
    def resolve_return_status(obj):
        return PurchaseOrderSchemaOut._receive_return_summary(obj).get('return_status')

    @staticmethod
    def resolve_return_status_label(obj):
        return PurchaseOrderSchemaOut._receive_return_summary(obj).get('return_status_label')

    @staticmethod
    def resolve_ordered_quantity(obj):
        return PurchaseOrderSchemaOut._receive_return_summary(obj).get('ordered_quantity')

    @staticmethod
    def resolve_received_quantity(obj):
        return PurchaseOrderSchemaOut._receive_return_summary(obj).get('received_quantity')

    @staticmethod
    def resolve_returned_quantity(obj):
        return PurchaseOrderSchemaOut._receive_return_summary(obj).get('returned_quantity')


class PurchaseOrderDetailSchema(PurchaseOrderSchemaOut):
    """采购订单详细信息（包含明细）"""
    items: List['PurchaseOrderItemSchemaOut'] = []


class PurchaseOrderItemSchemaOut(TaxProfileOutMixin, ModelSchema):
    """采购订单明细输出模式"""
    id: Optional[str] = None
    purchase_order_id: Optional[str] = None
    goods_id: Optional[str] = None
    goods_name: Optional[str] = Field(None, alias="goods.name")
    goods_number: Optional[str] = Field(None, alias="goods.number")
    unit_id: Optional[str] = None
    unit_name: Optional[str] = Field(None, alias="unit.name")
    quantity: Optional[float] = None
    price: Optional[Decimal] = None
    discount_rate: Optional[float] = None
    discount_amount: Optional[Decimal] = None
    tax_rate: Optional[float] = None
    tax_amount: Optional[Decimal] = None
    total_amount: Optional[Decimal] = None
    remark: Optional[str] = None

    class Meta:
        model = PurchaseOrderItem
        fields = [
            "purchase_order",
            "goods", 
            "unit",
            "quantity",
            "price", 
            "discount_rate",
            "discount_amount",
            "tax_rate", 
            "tax_amount",
            "total_amount",
            "remark"
        ]

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_purchase_order_id(obj):
        return str(obj.purchase_order.id) if obj.purchase_order else None

    @staticmethod
    def resolve_goods_id(obj):
        return str(obj.goods.id) if obj.goods else None

    @staticmethod
    def resolve_unit_id(obj):
        return str(obj.unit.id) if obj.unit else None


# ==================== 采购入库单 Schema ====================

class PurchaseInFilters(FuFilters):
    """采购入库单过滤器"""
    number: Optional[str] = Field(None, q="number__contains", alias="number")
    purchase_order_id: Optional[str] = Field(None, q="purchase_order_id", alias="purchase_order_id")
    supplier_id: Optional[str] = Field(None, q="supplier_id", alias="supplier_id")
    warehouse_id: Optional[str] = Field(None, q="warehouse_id", alias="warehouse_id")
    status: Optional[str] = Field(None, q="status", alias="status")
    in_date_start: Optional[date] = Field(None, q="in_date__gte", alias="in_date_start")
    in_date_end: Optional[date] = Field(None, q="in_date__lte", alias="in_date_end")


class PurchaseInSchemaIn(Schema):
    """采购入库单输入模式"""
    number: Optional[str] = None
    purchase_order_id: Optional[str] = None
    supplier_id: str
    warehouse_id: str
    dept_id: Optional[str] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    in_date: date
    items: List['PurchaseInItemSchemaIn'] = Field(..., description="入库明细")
    remark: Optional[str] = None


class PurchaseInItemSchemaIn(Schema):
    """采购入库单明细输入模式"""
    goods_id: str
    purchase_order_item_id: Optional[str] = None
    batch_id: Optional[str] = None
    batch_number: Optional[str] = None
    supplier_batch_no: Optional[str] = None
    production_date: Optional[date] = None
    expiration_date: Optional[date] = None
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


class PurchaseInSchemaOut(ModelSchema):
    """采购入库单输出模式"""
    id: Optional[str] = None
    purchase_order_id: Optional[str] = None
    purchase_order_number: Optional[str] = Field(None, alias="purchase_order.number")
    supplier_id: Optional[str] = None
    supplier_name: Optional[str] = Field(None, alias="supplier.name")
    warehouse_id: Optional[str] = None
    warehouse_name: Optional[str] = Field(None, alias="warehouse.name")
    dept_id: Optional[str] = None
    dept_name: Optional[str] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    status_display: Optional[str] = None
    items_count: Optional[int] = None
    number: Optional[str] = None
    in_date: Optional[date] = None
    total_amount: Optional[Decimal] = None
    paid_amount: Optional[Decimal] = None
    return_credit_amount: Optional[Decimal] = None
    open_amount: Optional[Decimal] = None
    status: Optional[str] = None
    remark: Optional[str] = None

    class Meta:
        model = PurchaseIn
        fields = [
            "purchase_order",
            "supplier",
            "warehouse",
            "dept",
            "project_id",
            "project_name",
            "number",
            "in_date",
            "total_amount",
            "paid_amount",
            "status",
            "remark"
        ]

    @staticmethod
    def resolve_return_credit_amount(obj):
        from core.erp.arap_service import purchase_in_return_credit
        return purchase_in_return_credit(str(obj.id))

    @staticmethod
    def resolve_open_amount(obj):
        from core.erp.arap_service import purchase_in_open_amount
        return purchase_in_open_amount(obj)

    @staticmethod
    def resolve_dept_id(obj):
        return str(obj.dept_id) if getattr(obj, 'dept_id', None) else None

    @staticmethod
    def resolve_dept_name(obj):
        dept = getattr(obj, 'dept', None)
        return dept.name if dept else None

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_purchase_order_id(obj):
        return str(obj.purchase_order.id) if obj.purchase_order else None

    @staticmethod
    def resolve_supplier_id(obj):
        return str(obj.supplier.id) if obj.supplier else None

    @staticmethod
    def resolve_warehouse_id(obj):
        return str(obj.warehouse.id) if obj.warehouse else None

    @staticmethod
    def resolve_status_display(obj):
        status_map = dict(PurchaseIn.STATUS_CHOICES)
        return status_map.get(obj.status, 'UNKNOWN')

    @staticmethod
    def resolve_items_count(obj):
        return obj.items.count()


class PurchaseInDetailSchema(PurchaseInSchemaOut):
    """采购入库单详细信息（包含明细）"""
    items: List['PurchaseInItemSchemaOut'] = []


class PurchaseInItemSchemaOut(TaxProfileOutMixin, ModelSchema):
    """采购入库单明细输出模式"""
    purchase_in_id: Optional[str] = None
    purchase_order_item_id: Optional[str] = None
    goods_id: Optional[str] = None
    goods_name: Optional[str] = Field(None, alias="goods.name")
    goods_number: Optional[str] = Field(None, alias="goods.number")
    goods_specification: Optional[str] = Field(None, alias="goods.spec")
    batch_id: Optional[str] = None
    batch_number: Optional[str] = None
    supplier_batch_no: Optional[str] = None
    production_date: Optional[date] = None
    expiration_date: Optional[date] = None
    unit_id: Optional[str] = None
    unit_name: Optional[str] = Field(None, alias="unit.name")
    quantity: Optional[float] = None
    price: Optional[Decimal] = None
    discount_rate: Optional[float] = None
    discount_amount: Optional[Decimal] = None
    tax_rate: Optional[float] = None
    tax_amount: Optional[Decimal] = None
    total_amount: Optional[Decimal] = None
    remark: Optional[str] = None

    class Meta:
        model = PurchaseInItem
        fields = [
            "purchase_in",
            "purchase_order_item",
            "goods",
            "batch",
            "batch_number",
            "supplier_batch_no",
            "production_date",
            "expiration_date",
            "unit",
            "quantity",
            "price",
            "discount_rate",
            "discount_amount",
            "tax_rate",
            "tax_amount",
            "total_amount",
            "remark"
        ]

    @staticmethod
    def resolve_purchase_in_id(obj):
        return str(obj.purchase_in.id) if obj.purchase_in else None

    @staticmethod
    def resolve_purchase_order_item_id(obj):
        return str(obj.purchase_order_item_id) if getattr(obj, 'purchase_order_item_id', None) else None

    @staticmethod
    def resolve_goods_id(obj):
        return str(obj.goods.id) if obj.goods else None

    @staticmethod
    def resolve_batch_id(obj):
        return str(obj.batch.id) if obj.batch else None

    @staticmethod
    def resolve_batch_number(obj):
        return obj.batch.number if obj.batch else obj.batch_number

    @staticmethod
    def resolve_supplier_batch_no(obj):
        return obj.batch.supplier_batch_no if obj.batch else obj.supplier_batch_no

    @staticmethod
    def resolve_production_date(obj):
        return obj.batch.production_date if obj.batch else obj.production_date

    @staticmethod
    def resolve_expiration_date(obj):
        return obj.batch.expiration_date if obj.batch else obj.expiration_date

    @staticmethod
    def resolve_unit_id(obj):
        return str(obj.unit.id) if obj.unit else None


# ==================== 采购退货单 Schema ====================

class PurchaseReturnFilters(FuFilters):
    """采购退货单过滤器"""
    number: Optional[str] = Field(None, q="number__contains", alias="number")
    purchase_in_id: Optional[str] = Field(None, q="purchase_in_id", alias="purchase_in_id")
    supplier_id: Optional[str] = Field(None, q="supplier_id", alias="supplier_id")
    warehouse_id: Optional[str] = Field(None, q="warehouse_id", alias="warehouse_id")
    status: Optional[str] = Field(None, q="status", alias="status")
    return_date_start: Optional[date] = Field(None, q="return_date__gte", alias="return_date_start")
    return_date_end: Optional[date] = Field(None, q="return_date__lte", alias="return_date_end")


class PurchaseReturnSchemaIn(Schema):
    """采购退货单输入模式"""
    number: Optional[str] = None
    purchase_in_id: Optional[str] = None
    supplier_id: str
    warehouse_id: str
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    return_date: date
    orphan_allowed: bool = False
    orphan_reason: Optional[str] = None
    items: List['PurchaseReturnItemSchemaIn'] = Field(..., description="退货明细")
    remark: Optional[str] = None


class PurchaseReturnItemSchemaIn(Schema):
    """采购退货单明细输入模式"""
    purchase_in_item_id: Optional[str] = None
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


class PurchaseReturnSchemaOut(ModelSchema):
    """采购退货单输出模式"""
    id: Optional[str] = None
    purchase_in_id: Optional[str] = None
    purchase_in_number: Optional[str] = Field(None, alias="purchase_in.number")
    supplier_id: Optional[str] = None
    supplier_name: Optional[str] = Field(None, alias="supplier.name")
    warehouse_id: Optional[str] = None
    warehouse_name: Optional[str] = Field(None, alias="warehouse.name")
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    status_display: Optional[str] = None
    items_count: Optional[int] = None
    number: Optional[str] = None
    return_date: Optional[date] = None
    total_amount: Optional[Decimal] = None
    refund_amount: Optional[Decimal] = None
    status: Optional[str] = None
    remark: Optional[str] = None

    class Meta:
        model = PurchaseReturn
        fields = [
            "id",
            "purchase_in",
            "supplier",
            "warehouse",
            "project_id",
            "project_name",
            "number",
            "return_date",
            "total_amount",
            "refund_amount",
            "status",
            "remark"
        ]

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_purchase_in_id(obj):
        return str(obj.purchase_in.id) if obj.purchase_in else None

    @staticmethod
    def resolve_supplier_id(obj):
        return str(obj.supplier.id) if obj.supplier else None

    @staticmethod
    def resolve_warehouse_id(obj):
        return str(obj.warehouse.id) if obj.warehouse else None

    @staticmethod
    def resolve_status_display(obj):
        status_map = dict(PurchaseReturn.STATUS_CHOICES)
        return status_map.get(obj.status, 'UNKNOWN')

    @staticmethod
    def resolve_items_count(obj):
        return obj.items.count()


class PurchaseReturnDetailSchema(PurchaseReturnSchemaOut):
    """采购退货单详细信息（包含明细）"""
    items: List['PurchaseReturnItemSchemaOut'] = []


class PurchaseReturnItemSchemaOut(TaxProfileOutMixin, ModelSchema):
    """采购退货单明细输出模式"""
    purchase_return_id: Optional[str] = None
    purchase_in_item_id: Optional[str] = None
    goods_id: Optional[str] = None
    goods_name: Optional[str] = Field(None, alias="goods.name")
    goods_number: Optional[str] = Field(None, alias="goods.number")
    batch_id: Optional[str] = None
    batch_number: Optional[str] = Field(None, alias="batch.number")
    unit_id: Optional[str] = None
    unit_name: Optional[str] = Field(None, alias="unit.name")
    quantity: Optional[float] = None
    price: Optional[Decimal] = None
    discount_rate: Optional[float] = None
    discount_amount: Optional[Decimal] = None
    tax_rate: Optional[float] = None
    tax_amount: Optional[Decimal] = None
    total_amount: Optional[Decimal] = None
    remark: Optional[str] = None

    class Meta:
        model = PurchaseReturnItem
        fields = [
            "purchase_return",
            "purchase_in_item",
            "goods",
            "batch",
            "unit",
            "quantity",
            "price",
            "discount_rate",
            "discount_amount",
            "tax_rate",
            "tax_amount",
            "total_amount",
            "remark"
        ]

    @staticmethod
    def resolve_purchase_return_id(obj):
        return str(obj.purchase_return.id) if obj.purchase_return else None

    @staticmethod
    def resolve_purchase_in_item_id(obj):
        return str(obj.purchase_in_item_id) if getattr(obj, 'purchase_in_item_id', None) else None

    @staticmethod
    def resolve_goods_id(obj):
        return str(obj.goods.id) if obj.goods else None

    @staticmethod
    def resolve_batch_id(obj):
        return str(obj.batch.id) if obj.batch else None

    @staticmethod
    def resolve_unit_id(obj):
        return str(obj.unit.id) if obj.unit else None


# 更新引用
PurchaseOrderSchemaIn.model_rebuild()
PurchaseOrderDetailSchema.model_rebuild()
PurchaseInDetailSchema.model_rebuild()
PurchaseReturnDetailSchema.model_rebuild()
