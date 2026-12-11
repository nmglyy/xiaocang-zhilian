#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: stock_operation_schema.py
@Desc: ERP库存操作模块 Schema 定义
"""
"""
ERP库存操作模块 Schema 定义
"""
from typing import Optional, List, Literal
from datetime import date, datetime
from decimal import Decimal

from ninja import ModelSchema, Field, Schema
from pydantic import field_validator, model_validator

from common.fu_model import exclude_fields
from common.fu_schema import FuFilters
from core.erp.scope_utils import fill_dept_from_handler
from core.erp.stock_operation_model import (
    OtherIn, OtherInItem,
    OtherOut, OtherOutItem,
    TransferOrder, TransferOrderItem,
    StockCheckOrder, StockCheckOrderItem
)


# ==================== 其他入库单 Schema ====================

class OtherInFilters(FuFilters):
    """其他入库单过滤器"""
    number: Optional[str] = Field(None, q="number__contains", alias="number")
    type: Optional[str] = Field(None, q="type", alias="type")
    warehouse_id: Optional[str] = Field(None, q="warehouse_id", alias="warehouse_id")
    status: Optional[str] = Field(None, q="status", alias="status")
    in_date_start: Optional[date] = Field(None, q="in_date__gte", alias="in_date_start")
    in_date_end: Optional[date] = Field(None, q="in_date__lte", alias="in_date_end")


class OtherInItemSchemaIn(Schema):
    """其他入库单明细输入模式"""
    goods_id: str
    batch_id: Optional[str] = None
    batch_number: Optional[str] = None
    supplier_batch_no: Optional[str] = None
    production_date: Optional[date] = None
    expiration_date: Optional[date] = None
    quantity: float
    unit_id: str
    price: Optional[Decimal] = None
    location_id: Optional[str] = None
    remark: Optional[str] = None

    @field_validator('quantity')
    @classmethod
    def validate_quantity(cls, v):
        if v <= 0:
            raise ValueError('数量必须大于0')
        return v


class OtherInSchemaIn(Schema):
    """其他入库单输入模式"""
    number: str
    type: str
    warehouse_id: str
    in_date: date
    items: List[OtherInItemSchemaIn] = Field(..., description="入库明细")
    remark: Optional[str] = None

    @field_validator('type')
    @classmethod
    def validate_type(cls, v):
        valid_types = [t[0] for t in OtherIn.TYPE_CHOICES]
        if v not in valid_types:
            raise ValueError(f'入库类型必须是以下之一: {", ".join(valid_types)}')
        return v


class OtherInItemSchemaOut(ModelSchema):
    """其他入库单明细输出模式"""
    id: Optional[str] = None
    other_in_id: Optional[str] = None
    goods_id: Optional[str] = None
    goods_name: Optional[str] = Field(None, alias="goods.name")
    goods_number: Optional[str] = Field(None, alias="goods.number")
    goods_spec: Optional[str] = Field(None, alias="goods.spec")
    batch_id: Optional[str] = None
    batch_number: Optional[str] = None
    supplier_batch_no: Optional[str] = None
    production_date: Optional[date] = None
    expiration_date: Optional[date] = None
    unit_id: Optional[str] = None
    unit_name: Optional[str] = Field(None, alias="unit.name")
    location_id: Optional[str] = None
    location_code: Optional[str] = None

    class Meta:
        model = OtherInItem
        fields = "__all__"

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_other_in_id(obj):
        return str(obj.other_in_id) if obj.other_in_id else None

    @staticmethod
    def resolve_goods_id(obj):
        return str(obj.goods_id) if obj.goods_id else None

    @staticmethod
    def resolve_location_id(obj):
        return str(obj.location_id) if obj.location_id else None

    @staticmethod
    def resolve_location_code(obj):
        return obj.location.code if obj.location else None

    @staticmethod
    def resolve_batch_id(obj):
        return str(obj.batch_id) if obj.batch_id else None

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
        return str(obj.unit_id) if obj.unit_id else None


class OtherInSchemaOut(ModelSchema):
    """其他入库单输出模式"""
    id: Optional[str] = None
    warehouse_id: Optional[str] = None
    warehouse_name: Optional[str] = Field(None, alias="warehouse.name")
    type_display: Optional[str] = None
    status_display: Optional[str] = None
    items_count: Optional[int] = None

    class Meta:
        model = OtherIn
        fields = "__all__"

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_warehouse_id(obj):
        return str(obj.warehouse_id) if obj.warehouse_id else None

    @staticmethod
    def resolve_type_display(obj):
        type_map = dict(OtherIn.TYPE_CHOICES)
        return type_map.get(obj.type, 'UNKNOWN')

    @staticmethod
    def resolve_status_display(obj):
        status_map = dict(OtherIn.STATUS_CHOICES)
        return status_map.get(obj.status, 'UNKNOWN')

    @staticmethod
    def resolve_items_count(obj):
        return obj.items.count()


class OtherInDetailSchema(OtherInSchemaOut):
    """其他入库单详细信息（包含明细）"""
    items: List[OtherInItemSchemaOut] = []


# ==================== 其他出库单 Schema ====================

class OtherOutFilters(FuFilters):
    """其他出库单过滤器"""
    number: Optional[str] = Field(None, q="number__contains", alias="number")
    type: Optional[str] = Field(None, q="type", alias="type")
    warehouse_id: Optional[str] = Field(None, q="warehouse_id", alias="warehouse_id")
    status: Optional[str] = Field(None, q="status", alias="status")
    out_date_start: Optional[date] = Field(None, q="out_date__gte", alias="out_date_start")
    out_date_end: Optional[date] = Field(None, q="out_date__lte", alias="out_date_end")


class OtherOutItemSchemaIn(Schema):
    """其他出库单明细输入模式"""
    goods_id: str
    batch_id: Optional[str] = None
    quantity: float
    unit_id: str
    price: Optional[Decimal] = None
    location_id: Optional[str] = None
    remark: Optional[str] = None

    @field_validator('quantity')
    @classmethod
    def validate_quantity(cls, v):
        if v <= 0:
            raise ValueError('数量必须大于0')
        return v


class OtherOutSchemaIn(Schema):
    """其他出库单输入模式"""
    type: str
    warehouse_id: str
    out_date: date
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    items: List[OtherOutItemSchemaIn] = Field(..., description="出库明细")
    remark: Optional[str] = None

    @field_validator('type')
    @classmethod
    def validate_type(cls, v):
        valid_types = [t[0] for t in OtherOut.TYPE_CHOICES]
        if v not in valid_types:
            raise ValueError(f'出库类型必须是以下之一: {", ".join(valid_types)}')
        return v


class OtherOutItemSchemaOut(ModelSchema):
    """其他出库单明细输出模式"""
    id: Optional[str] = None
    other_out_id: Optional[str] = None
    goods_id: Optional[str] = None
    goods_name: Optional[str] = Field(None, alias="goods.name")
    goods_number: Optional[str] = Field(None, alias="goods.number")
    batch_id: Optional[str] = None
    batch_number: Optional[str] = Field(None, alias="batch.number")
    unit_id: Optional[str] = None
    unit_name: Optional[str] = Field(None, alias="unit.name")
    location_id: Optional[str] = None
    location_code: Optional[str] = None

    class Meta:
        model = OtherOutItem
        fields = "__all__"

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_other_out_id(obj):
        return str(obj.other_out_id) if obj.other_out_id else None

    @staticmethod
    def resolve_goods_id(obj):
        return str(obj.goods_id) if obj.goods_id else None

    @staticmethod
    def resolve_location_id(obj):
        return str(obj.location_id) if obj.location_id else None

    @staticmethod
    def resolve_location_code(obj):
        return obj.location.code if obj.location else None

    @staticmethod
    def resolve_batch_id(obj):
        return str(obj.batch_id) if obj.batch_id else None

    @staticmethod
    def resolve_unit_id(obj):
        return str(obj.unit_id) if obj.unit_id else None


class OtherOutSchemaOut(ModelSchema):
    """其他出库单输出模式"""
    id: Optional[str] = None
    warehouse_id: Optional[str] = None
    warehouse_name: Optional[str] = Field(None, alias="warehouse.name")
    type_display: Optional[str] = None
    status_display: Optional[str] = None
    items_count: Optional[int] = None

    class Meta:
        model = OtherOut
        fields = "__all__"

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_warehouse_id(obj):
        return str(obj.warehouse_id) if obj.warehouse_id else None

    @staticmethod
    def resolve_type_display(obj):
        type_map = dict(OtherOut.TYPE_CHOICES)
        return type_map.get(obj.type, 'UNKNOWN')

    @staticmethod
    def resolve_status_display(obj):
        status_map = dict(OtherOut.STATUS_CHOICES)
        return status_map.get(obj.status, 'UNKNOWN')

    @staticmethod
    def resolve_items_count(obj):
        return obj.items.count()


class OtherOutDetailSchema(OtherOutSchemaOut):
    """其他出库单详细信息（包含明细）"""
    items: List[OtherOutItemSchemaOut] = []


# ==================== 调拨单 Schema ====================

class TransferOrderFilters(FuFilters):
    """调拨单过滤器"""
    number: Optional[str] = Field(None, q="number__contains", alias="number")
    out_warehouse_id: Optional[str] = Field(None, q="out_warehouse_id", alias="out_warehouse_id")
    in_warehouse_id: Optional[str] = Field(None, q="in_warehouse_id", alias="in_warehouse_id")
    status: Optional[str] = Field(None, q="status", alias="status")
    transfer_date_start: Optional[date] = Field(None, q="transfer_date__gte", alias="transfer_date_start")
    transfer_date_end: Optional[date] = Field(None, q="transfer_date__lte", alias="transfer_date_end")


class TransferOrderItemSchemaIn(Schema):
    """调拨单明细输入模式"""
    goods_id: str
    batch_id: Optional[str] = None
    quantity: float
    unit_id: str
    from_location_id: Optional[str] = None
    to_location_id: Optional[str] = None
    remark: Optional[str] = None

    @field_validator('quantity')
    @classmethod
    def validate_quantity(cls, v):
        if v <= 0:
            raise ValueError('数量必须大于0')
        return v


class TransferOrderSchemaIn(Schema):
    """调拨单输入模式"""
    number: Optional[str] = None
    out_warehouse_id: str
    in_warehouse_id: str
    transfer_date: date
    items: List[TransferOrderItemSchemaIn] = Field(..., description="调拨明细")
    remark: Optional[str] = None

    @field_validator('in_warehouse_id')
    @classmethod
    def validate_warehouses(cls, v, info):
        if 'out_warehouse_id' in info.data and v == info.data['out_warehouse_id']:
            raise ValueError('调入仓库和调出仓库不能相同')
        return v

        
class StatusUpdateSchema(Schema):
    status: str

class TransferOrderItemSchemaOut(ModelSchema):
    """调拨单明细输出模式"""
    transfer_order_id: Optional[str] = None
    goods_id: Optional[str] = None
    goods_name: Optional[str] = Field(None, alias="goods.name")
    goods_number: Optional[str] = Field(None, alias="goods.number")
    batch_id: Optional[str] = None
    batch_number: Optional[str] = Field(None, alias="batch.number")
    unit_id: Optional[str] = None
    unit_name: Optional[str] = Field(None, alias="unit.name")
    from_location_id: Optional[str] = None
    from_location_code: Optional[str] = None
    to_location_id: Optional[str] = None
    to_location_code: Optional[str] = None

    class Meta:
        model = TransferOrderItem
        fields = "__all__"

    @staticmethod
    def resolve_transfer_order_id(obj):
        return str(obj.transfer_order_id) if obj.transfer_order_id else None

    @staticmethod
    def resolve_goods_id(obj):
        return str(obj.goods_id) if obj.goods_id else None

    @staticmethod
    def resolve_from_location_id(obj):
        return str(obj.from_location_id) if obj.from_location_id else None

    @staticmethod
    def resolve_from_location_code(obj):
        return obj.from_location.code if obj.from_location else None

    @staticmethod
    def resolve_to_location_id(obj):
        return str(obj.to_location_id) if obj.to_location_id else None

    @staticmethod
    def resolve_to_location_code(obj):
        return obj.to_location.code if obj.to_location else None

    @staticmethod
    def resolve_batch_id(obj):
        return str(obj.batch_id) if obj.batch_id else None

    @staticmethod
    def resolve_unit_id(obj):
        return str(obj.unit_id) if obj.unit_id else None


class TransferOrderSchemaOut(ModelSchema):
    """调拨单输出模式"""
    id: Optional[str] = None
    out_warehouse_id: Optional[str] = None
    out_warehouse_name: Optional[str] = Field(None, alias="out_warehouse.name")
    in_warehouse_id: Optional[str] = None
    in_warehouse_name: Optional[str] = Field(None, alias="in_warehouse.name")
    status_display: Optional[str] = None
    items_count: Optional[int] = None

    class Meta:
        model = TransferOrder
        fields = "__all__"

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_out_warehouse_id(obj):
        return str(obj.out_warehouse_id) if obj.out_warehouse_id else None

    @staticmethod
    def resolve_in_warehouse_id(obj):
        return str(obj.in_warehouse_id) if obj.in_warehouse_id else None

    @staticmethod
    def resolve_status_display(obj):
        status_map = dict(TransferOrder.STATUS_CHOICES)
        return status_map.get(obj.status, 'UNKNOWN')

    @staticmethod
    def resolve_items_count(obj):
        return obj.items.count()


class TransferOrderDetailSchema(TransferOrderSchemaOut):
    """调拨单详细信息（包含明细）"""
    items: List[TransferOrderItemSchemaOut] = []


# ==================== 盘点单 Schema ====================

class StockCheckOrderFilters(FuFilters):
    """盘点单过滤器"""
    number: Optional[str] = Field(None, q="number__contains", alias="number")
    warehouse_id: Optional[str] = Field(None, q="warehouse_id", alias="warehouse_id")
    status: Optional[str] = Field(None, q="status", alias="status")
    check_date_start: Optional[date] = Field(None, q="check_date__gte", alias="check_date_start")
    check_date_end: Optional[date] = Field(None, q="check_date__lte", alias="check_date_end")


class StockCheckOrderItemSchemaIn(Schema):
    """盘点单明细输入模式"""
    goods_id: str
    batch_id: Optional[str] = None
    book_quantity: Optional[float] = None  # S35：缺省按库位/仓级口径自动取
    check_quantity: float
    unit_id: str
    price: Decimal
    location_id: Optional[str] = None
    remark: Optional[str] = None

    @field_validator('book_quantity', 'check_quantity')
    @classmethod
    def validate_quantities(cls, v):
        if v is not None and v < 0:
            raise ValueError('数量不能为负数')
        return v


class StockCheckOrderSchemaIn(Schema):
    """盘点单输入模式"""
    number: Optional[str] = None
    warehouse_id: str
    handler: Optional[str] = None
    dept_id: Optional[str] = None
    check_date: date
    items: List[StockCheckOrderItemSchemaIn] = Field(..., description="盘点明细")
    remark: Optional[str] = None

    @model_validator(mode='before')
    @classmethod
    def _fill_dept(cls, values):
        return fill_dept_from_handler(values)


class ReconcileCheckDraftSchemaIn(Schema):
    """S57/S58：对账差异 → 盘点单草稿"""

    warehouse_id: str
    goods_ids: List[str] = Field(..., description="要开成盘点单的商品", min_length=1)
    scope: Literal['location', 'batch'] = 'location'
    check_date: Optional[date] = None
    remark: Optional[str] = None


class StockCheckOrderItemSchemaOut(ModelSchema):
    """盘点单明细输出模式"""
    id: Optional[str] = None
    stock_check_order_id: Optional[str] = None
    goods_id: Optional[str] = None
    goods_name: Optional[str] = Field(None, alias="goods.name")
    goods_number: Optional[str] = Field(None, alias="goods.number")
    goods_spec: Optional[str] = Field(None, alias="goods.spec")
    batch_id: Optional[str] = None
    batch_number: Optional[str] = Field(None, alias="batch.number")
    unit_id: Optional[str] = None
    unit_name: Optional[str] = Field(None, alias="unit.name")
    type_display: Optional[str] = None
    actual_quantity: Optional[float] = Field(None, alias="check_quantity")
    difference_quantity: Optional[float] = Field(None, alias="diff_quantity")
    location_id: Optional[str] = None
    location_code: Optional[str] = None

    class Meta:
        model = StockCheckOrderItem
        fields = "__all__"

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_stock_check_order_id(obj):
        return str(obj.stock_check_order_id) if obj.stock_check_order_id else None

    @staticmethod
    def resolve_goods_id(obj):
        return str(obj.goods_id) if obj.goods_id else None

    @staticmethod
    def resolve_location_id(obj):
        return str(obj.location_id) if obj.location_id else None

    @staticmethod
    def resolve_location_code(obj):
        return obj.location.code if obj.location else None

    @staticmethod
    def resolve_batch_id(obj):
        return str(obj.batch_id) if obj.batch_id else None

    @staticmethod
    def resolve_unit_id(obj):
        return str(obj.unit_id) if obj.unit_id else None

    @staticmethod
    def resolve_type_display(obj):
        type_map = dict(StockCheckOrderItem.TYPE_CHOICES)
        return type_map.get(obj.type, 'UNKNOWN')


class StockCheckOrderSchemaOut(ModelSchema):
    """盘点单输出模式"""
    id: Optional[str] = None
    warehouse_id: Optional[str] = None
    warehouse_name: Optional[str] = Field(None, alias="warehouse.name")
    status_display: Optional[str] = None
    items_count: Optional[int] = None
    total_difference: Optional[float] = None

    class Meta:
        model = StockCheckOrder
        fields = "__all__"

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_warehouse_id(obj):
        return str(obj.warehouse_id) if obj.warehouse_id else None

    @staticmethod
    def resolve_status_display(obj):
        status_map = dict(StockCheckOrder.STATUS_CHOICES)
        return status_map.get(obj.status, 'UNKNOWN')

    @staticmethod
    def resolve_items_count(obj):
        return obj.items.count()

    @staticmethod
    def resolve_total_difference(obj):
        return float((obj.profit_quantity or 0) - (obj.loss_quantity or 0))


class StockCheckOrderDetailSchema(StockCheckOrderSchemaOut):
    """盘点单详细信息（包含明细）"""
    items: List[StockCheckOrderItemSchemaOut] = []
