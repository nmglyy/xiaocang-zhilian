#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: finance_schema.py
@Desc: ERP财务管理模块 Schema 定义
"""
"""
ERP财务管理模块 Schema 定义
"""
from typing import Optional, List
from datetime import date, datetime
from decimal import Decimal

from ninja import ModelSchema, Field, Schema
from pydantic import field_validator, model_validator

from common.fu_model import exclude_fields
from common.fu_schema import FuFilters
from core.erp.finance_model import (
    Payment, PaymentItem, Receipt, ReceiptItem, Charge, AccountTransfer
)
from core.erp.scope_utils import fill_dept_from_handler


# ==================== 付款单 Schema ====================

class PaymentFilters(FuFilters):
    """付款单过滤器"""
    number: Optional[str] = Field(None, q="number__contains", alias="number")
    supplier_id: Optional[str] = Field(None, q="supplier_id", alias="supplier_id")
    account_id: Optional[str] = Field(None, q="account_id", alias="account_id")
    status: Optional[str] = Field(None, q="status", alias="status")
    payment_date_start: Optional[date] = Field(None, q="payment_date__gte", alias="payment_date_start")
    payment_date_end: Optional[date] = Field(None, q="payment_date__lte", alias="payment_date_end")


class PaymentSchemaIn(Schema):
    """付款单输入模式"""
    number: str
    supplier_id: str
    account_id: str
    charge_item_id: Optional[str] = None
    payment_date: date
    handler: Optional[str] = None
    dept_id: Optional[str] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    items: List['PaymentItemSchemaIn'] = Field(..., description="付款明细")
    remark: Optional[str] = None

    @model_validator(mode='before')
    @classmethod
    def _fill_dept(cls, values):
        return fill_dept_from_handler(values)


class PaymentItemSchemaIn(Schema):
    """付款单明细输入模式"""
    purchase_order_id: Optional[str] = None
    purchase_order_number: Optional[str] = None
    purchase_in_id: Optional[str] = None
    purchase_in_number: Optional[str] = None
    settle_type: Optional[str] = None  # purchase_in | opening | advance
    amount: Decimal
    remark: Optional[str] = None

    @field_validator('amount')
    @classmethod
    def validate_amount(cls, v):
        if v <= 0:
            raise ValueError('金额必须大于0')
        return v


class PaymentSchemaOut(ModelSchema):
    """付款单输出模式"""
    id: Optional[str] = None
    supplier_id: Optional[str] = None
    supplier_name: Optional[str] = Field(None, alias="supplier.name")
    account_id: Optional[str] = None
    account_name: Optional[str] = Field(None, alias="account.name")
    charge_item_id: Optional[str] = None
    charge_item_name: Optional[str] = Field(None, alias="charge_item.name")
    status_display: Optional[str] = None
    items_count: Optional[int] = None

    class Meta:
        model = Payment
        fields = "__all__"

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_supplier_id(obj):
        return str(obj.supplier_id) if obj.supplier_id else None

    @staticmethod
    def resolve_account_id(obj):
        return str(obj.account_id) if obj.account_id else None

    @staticmethod
    def resolve_charge_item_id(obj):
        return str(obj.charge_item_id) if obj.charge_item_id else None

    @staticmethod
    def resolve_status_display(obj):
        status_map = dict(Payment.STATUS_CHOICES)
        return status_map.get(obj.status, 'UNKNOWN')

    @staticmethod
    def resolve_items_count(obj):
        return obj.items.count()


class PaymentDetailSchema(PaymentSchemaOut):
    """付款单详细信息（包含明细）"""
    items: List['PaymentItemSchemaOut'] = []


class PaymentItemSchemaOut(ModelSchema):
    """付款单明细输出模式"""
    id: Optional[str] = None
    payment_id: Optional[str] = None
    purchase_order_id: Optional[str] = None
    purchase_order_number: Optional[str] = Field(None, alias="purchase_order.number")
    purchase_in_id: Optional[str] = None
    purchase_in_number: Optional[str] = Field(None, alias="purchase_in.number")

    class Meta:
        model = PaymentItem
        fields = "__all__"

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_payment_id(obj):
        return str(obj.payment_id) if obj.payment_id else None

    @staticmethod
    def resolve_purchase_order_id(obj):
        return str(obj.purchase_order_id) if obj.purchase_order_id else None

    @staticmethod
    def resolve_purchase_in_id(obj):
        return str(obj.purchase_in_id) if obj.purchase_in_id else None


# ==================== 收款单 Schema ====================

class ReceiptFilters(FuFilters):
    """收款单过滤器"""
    number: Optional[str] = Field(None, q="number__contains", alias="number")
    client_id: Optional[str] = Field(None, q="client_id", alias="client_id")
    account_id: Optional[str] = Field(None, q="account_id", alias="account_id")
    status: Optional[str] = Field(None, q="status", alias="status")
    receipt_date_start: Optional[date] = Field(None, q="receipt_date__gte", alias="receipt_date_start")
    receipt_date_end: Optional[date] = Field(None, q="receipt_date__lte", alias="receipt_date_end")


class ReceiptSchemaIn(Schema):
    """收款单输入模式"""
    number: str
    client_id: str
    account_id: str
    charge_item_id: Optional[str] = None
    receipt_date: date
    handler: Optional[str] = None
    dept_id: Optional[str] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    items: List['ReceiptItemSchemaIn'] = Field(..., description="收款明细")
    remark: Optional[str] = None

    @model_validator(mode='before')
    @classmethod
    def _fill_dept(cls, values):
        return fill_dept_from_handler(values)


class ReceiptItemSchemaIn(Schema):
    """收款单明细输入模式"""
    sales_order_id: Optional[str] = None
    sales_order_number: Optional[str] = None
    sales_out_id: Optional[str] = None
    sales_out_number: Optional[str] = None
    settle_type: Optional[str] = None  # sales_out | opening | advance
    amount: Decimal
    remark: Optional[str] = None

    @field_validator('amount')
    @classmethod
    def validate_amount(cls, v):
        if v <= 0:
            raise ValueError('金额必须大于0')
        return v


class ReceiptSchemaOut(ModelSchema):
    """收款单输出模式"""
    id: Optional[str] = None
    client_id: Optional[str] = None
    client_name: Optional[str] = Field(None, alias="client.name")
    account_id: Optional[str] = None
    account_name: Optional[str] = Field(None, alias="account.name")
    charge_item_id: Optional[str] = None
    charge_item_name: Optional[str] = Field(None, alias="charge_item.name")
    status_display: Optional[str] = None
    items_count: Optional[int] = None

    class Meta:
        model = Receipt
        fields = "__all__"

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_client_id(obj):
        return str(obj.client_id) if obj.client_id else None

    @staticmethod
    def resolve_account_id(obj):
        return str(obj.account_id) if obj.account_id else None

    @staticmethod
    def resolve_charge_item_id(obj):
        return str(obj.charge_item_id) if obj.charge_item_id else None

    @staticmethod
    def resolve_status_display(obj):
        status_map = dict(Receipt.STATUS_CHOICES)
        return status_map.get(obj.status, 'UNKNOWN')

    @staticmethod
    def resolve_items_count(obj):
        return obj.items.count()


class ReceiptDetailSchema(ReceiptSchemaOut):
    """收款单详细信息（包含明细）"""
    items: List['ReceiptItemSchemaOut'] = []


class ReceiptItemSchemaOut(ModelSchema):
    """收款单明细输出模式"""
    id: Optional[str] = None
    receipt_id: Optional[str] = None
    sales_order_id: Optional[str] = None
    sales_order_number: Optional[str] = Field(None, alias="sales_order.number")
    sales_out_id: Optional[str] = None
    sales_out_number: Optional[str] = Field(None, alias="sales_out.number")

    class Meta:
        model = ReceiptItem
        fields = "__all__"

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_receipt_id(obj):
        return str(obj.receipt_id) if obj.receipt_id else None

    @staticmethod
    def resolve_sales_order_id(obj):
        return str(obj.sales_order_id) if obj.sales_order_id else None

    @staticmethod
    def resolve_sales_out_id(obj):
        return str(obj.sales_out_id) if obj.sales_out_id else None


# ==================== 收支记录 Schema ====================

class ChargeFilters(FuFilters):
    """收支记录过滤器"""
    number: Optional[str] = Field(None, q="number__contains", alias="number")
    type: Optional[str] = Field(None, q="type", alias="type")
    account_id: Optional[str] = Field(None, q="account_id", alias="account_id")
    charge_item_id: Optional[str] = Field(None, q="charge_item_id", alias="charge_item_id")
    status: Optional[str] = Field(None, q="status", alias="status")
    charge_date_start: Optional[date] = Field(None, q="charge_date__gte", alias="charge_date_start")
    charge_date_end: Optional[date] = Field(None, q="charge_date__lte", alias="charge_date_end")


class ChargeSchemaIn(Schema):
    """收支记录输入模式"""
    number: str
    type: str
    account_id: str
    charge_item_id: str
    charge_date: date
    amount: Decimal
    dept_id: Optional[str] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    remark: Optional[str] = None

    @field_validator('amount')
    @classmethod
    def validate_amount(cls, v):
        if v <= 0:
            raise ValueError('金额必须大于0')
        return v


class ChargeSchemaOut(ModelSchema):
    """收支记录输出模式"""
    id: Optional[str] = None
    account_id: Optional[str] = None
    account_name: Optional[str] = Field(None, alias="account.name")
    charge_item_id: Optional[str] = None
    charge_item_name: Optional[str] = Field(None, alias="charge_item.name")
    dept_id: Optional[str] = None
    dept_name: Optional[str] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    type_display: Optional[str] = None
    status_display: Optional[str] = None

    class Meta:
        model = Charge
        fields = "__all__"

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
    def resolve_account_id(obj):
        return str(obj.account_id) if obj.account_id else None

    @staticmethod
    def resolve_charge_item_id(obj):
        return str(obj.charge_item_id) if obj.charge_item_id else None

    @staticmethod
    def resolve_type_display(obj):
        type_map = dict(Charge.TYPE_CHOICES)
        return type_map.get(obj.type, 'UNKNOWN')

    @staticmethod
    def resolve_status_display(obj):
        status_map = dict(Charge.STATUS_CHOICES)
        return status_map.get(obj.status, 'UNKNOWN')


class AccountTransferFilters(FuFilters):
    """账户转账过滤器"""
    number: Optional[str] = Field(None, q="number__contains", alias="number")
    out_account_id: Optional[str] = Field(None, q="out_account_id", alias="out_account_id")
    in_account_id: Optional[str] = Field(None, q="in_account_id", alias="in_account_id")
    start_date: Optional[date] = Field(None, q="transfer_date__gte", alias="start_date")
    end_date: Optional[date] = Field(None, q="transfer_date__lte", alias="end_date")


class AccountTransferSchemaIn(Schema):
    """账户转账输入模式"""
    number: str
    out_account_id: str
    in_account_id: str
    transfer_amount: Decimal
    service_charge: Decimal = Decimal('0')
    transfer_date: date
    remark: Optional[str] = None

    @field_validator('transfer_amount')
    @classmethod
    def validate_transfer_amount(cls, v):
        if v <= 0:
            raise ValueError('转账金额必须大于0')
        return v

    @field_validator('service_charge')
    @classmethod
    def validate_service_charge(cls, v):
        if v < 0:
            raise ValueError('手续费不能为负数')
        return v


class AccountTransferSchemaOut(ModelSchema):
    id: Optional[str] = None
    out_account_id: Optional[str] = None
    out_account_name: Optional[str] = Field(None, alias="out_account.name")
    in_account_id: Optional[str] = None
    in_account_name: Optional[str] = Field(None, alias="in_account.name")

    class Meta:
        model = AccountTransfer
        fields = "__all__"

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_out_account_id(obj):
        return str(obj.out_account_id) if obj.out_account_id else None

    @staticmethod
    def resolve_in_account_id(obj):
        return str(obj.in_account_id) if obj.in_account_id else None


class ReceivablePayableSchema(Schema):
    partner_id: str
    partner_number: Optional[str] = None
    partner_name: str
    initial_arrears_amount: Decimal = Decimal('0')
    opening_open_amount: Decimal = Decimal('0')
    total_business_amount: Decimal = Decimal('0')
    total_paid_amount: Decimal = Decimal('0')
    document_open_amount: Decimal = Decimal('0')
    return_credit_amount: Decimal = Decimal('0')
    advance_amount: Decimal = Decimal('0')
    arrears_amount: Decimal = Decimal('0')
    has_arrears: bool = False
    overdue_count: int = 0


class OpenItemSchema(Schema):
    item_type: str
    item_id: str
    partner_id: Optional[str] = None
    partner_number: Optional[str] = None
    partner_name: Optional[str] = None
    number: Optional[str] = None
    biz_date: Optional[date] = None
    original_amount: Decimal = Decimal('0')
    settled_amount: Decimal = Decimal('0')
    open_amount: Decimal = Decimal('0')
    return_credit_amount: Optional[Decimal] = None
    age_days: Optional[int] = None
    is_advance: bool = False
    is_credit: bool = False


class AdvanceApplyIn(Schema):
    direction: str
    apply_date: date
    client_id: Optional[str] = None
    supplier_id: Optional[str] = None
    advance_id: Optional[str] = None
    applications: List[dict]


class AutoWriteOffPreviewIn(Schema):
    direction: str
    amount: Decimal
    client_id: Optional[str] = None
    supplier_id: Optional[str] = None


# 更新引用
PaymentSchemaIn.model_rebuild()
PaymentDetailSchema.model_rebuild()
ReceiptSchemaIn.model_rebuild()
ReceiptDetailSchema.model_rebuild()
