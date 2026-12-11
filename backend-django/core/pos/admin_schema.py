#!/usr/bin/env python
# -*- coding: utf-8 -*-

from datetime import datetime
from typing import List, Optional

from ninja import Field, Schema

from common.fu_schema import FuFilters
from .pos_constants import (
    COUPON_TYPE_CHOICES,
    ORDER_STATUS_CHOICES,
    ORDER_TYPE_CHOICES,
    PAYMENT_METHOD_CHOICES,
    PAYMENT_STATUS_CHOICES,
    REFUND_STATUS_CHOICES,
)


class PosAdminOrderFilters(FuFilters):
    number: Optional[str] = Field(None, q="number__contains", alias="number")
    client_id: Optional[str] = Field(None, q="client_id", alias="client_id")
    cashier_id: Optional[str] = Field(None, q="cashier_id", alias="cashier_id")
    store_id: Optional[str] = Field(None, q="store_id", alias="store_id")
    warehouse_id: Optional[str] = Field(None, q="warehouse_id", alias="warehouse_id")
    order_status: Optional[str] = Field(None, q="order_status", alias="order_status")
    order_type: Optional[str] = Field(None, q="order_type", alias="order_type")


class PosAdminRefundFilters(FuFilters):
    refund_number: Optional[str] = Field(None, q="refund_number__contains", alias="refund_number")
    pos_order_number: Optional[str] = Field(None, q="pos_order__number__contains", alias="order_number")
    client_id: Optional[str] = Field(None, q="pos_order__client_id", alias="client_id")
    refunded_by_id: Optional[str] = Field(None, q="refunded_by_id", alias="refunded_by_id")
    refund_status: Optional[str] = Field(None, q="refund_status", alias="refund_status")


class PosAdminPaymentFilters(FuFilters):
    pos_order_number: Optional[str] = Field(None, q="pos_order__number__contains", alias="order_number")
    client_id: Optional[str] = Field(None, q="pos_order__client_id", alias="client_id")
    cashier_id: Optional[str] = Field(None, q="pos_order__cashier_id", alias="cashier_id")
    payment_method: Optional[str] = Field(None, q="payment_method", alias="payment_method")
    payment_status: Optional[str] = Field(None, q="payment_status", alias="payment_status")
    transaction_id: Optional[str] = Field(None, q="transaction_id__contains", alias="transaction_id")


ORDER_STATUS_MAP = dict(ORDER_STATUS_CHOICES)
ORDER_TYPE_MAP = dict(ORDER_TYPE_CHOICES)
PAYMENT_METHOD_MAP = dict(PAYMENT_METHOD_CHOICES)
PAYMENT_STATUS_MAP = dict(PAYMENT_STATUS_CHOICES)
REFUND_STATUS_MAP = dict(REFUND_STATUS_CHOICES)


class PosAdminOrderItemSchema(Schema):
    id: str
    goods_id: Optional[str] = None
    goods_number: Optional[str] = None
    goods_name: str = "-"
    goods_spec: str = "-"
    unit_name: str = "-"
    quantity: float = 0
    unit_price: float = 0
    total_amount: float = 0
    discount_rate: float = 0
    discount_amount: float = 0
    remark: str = ""

    @staticmethod
    def resolve_id(obj):
        return str(obj.id)

    @staticmethod
    def resolve_goods_id(obj):
        return str(obj.goods_id) if obj.goods_id else None

    @staticmethod
    def resolve_goods_number(obj):
        return getattr(obj.goods, "number", None)

    @staticmethod
    def resolve_goods_name(obj):
        return getattr(obj.goods, "name", "-")

    @staticmethod
    def resolve_goods_spec(obj):
        return getattr(obj.goods, "specification", None) or getattr(obj.goods, "spec", None) or "-"

    @staticmethod
    def resolve_unit_name(obj):
        goods = getattr(obj, "goods", None)
        return getattr(getattr(goods, "unit", None), "name", "-")

    @staticmethod
    def resolve_quantity(obj):
        return float(obj.quantity or 0)

    @staticmethod
    def resolve_unit_price(obj):
        return float(obj.unit_price or 0)

    @staticmethod
    def resolve_total_amount(obj):
        return float(obj.total_amount or 0)

    @staticmethod
    def resolve_discount_rate(obj):
        return float(obj.discount_rate or 0)

    @staticmethod
    def resolve_discount_amount(obj):
        return float(obj.discount_amount or 0)

    @staticmethod
    def resolve_remark(obj):
        return obj.remark or ""


class PosAdminPaymentSimpleSchema(Schema):
    id: str
    payment_method: str
    payment_method_display: str
    payment_amount: float
    payment_status: str
    payment_status_display: str
    transaction_id: str = ""
    payment_time: str
    remark: str = ""

    @staticmethod
    def resolve_id(obj):
        return str(obj.id)

    @staticmethod
    def resolve_payment_method_display(obj):
        return PAYMENT_METHOD_MAP.get(obj.payment_method, obj.payment_method)

    @staticmethod
    def resolve_payment_amount(obj):
        return float(obj.payment_amount or 0)

    @staticmethod
    def resolve_payment_status_display(obj):
        return PAYMENT_STATUS_MAP.get(obj.payment_status, obj.payment_status)

    @staticmethod
    def resolve_transaction_id(obj):
        return obj.transaction_id or ""

    @staticmethod
    def resolve_payment_time(obj):
        return obj.payment_time.strftime("%Y-%m-%d %H:%M:%S") if obj.payment_time else ""

    @staticmethod
    def resolve_remark(obj):
        return obj.remark or ""


class PosAdminRefundSimpleSchema(Schema):
    id: str
    refund_number: str
    refund_amount: float
    refund_status: str
    refund_status_display: str
    refund_time: str
    refund_reason: str
    refunded_by_name: str = ""
    remark: str = ""

    @staticmethod
    def resolve_id(obj):
        return str(obj.id)

    @staticmethod
    def resolve_refund_amount(obj):
        return float(obj.refund_amount or 0)

    @staticmethod
    def resolve_refund_status_display(obj):
        return REFUND_STATUS_MAP.get(obj.refund_status, obj.refund_status)

    @staticmethod
    def resolve_refund_time(obj):
        return obj.refund_time.strftime("%Y-%m-%d %H:%M:%S") if obj.refund_time else ""

    @staticmethod
    def resolve_refunded_by_name(obj):
        return getattr(obj.refunded_by, "name", None) or getattr(obj.refunded_by, "username", None) or ""

    @staticmethod
    def resolve_remark(obj):
        return obj.remark or ""


class PosAdminOrderSchema(Schema):
    id: str
    number: str
    order_type: str
    order_type_display: str
    order_status: str
    order_status_display: str
    client_id: Optional[str] = None
    client_name: str = "-"
    cashier_id: Optional[str] = None
    cashier_name: str = "-"
    store_id: Optional[str] = None
    store_name: str = "-"
    warehouse_id: Optional[str] = None
    warehouse_name: str = "-"
    coupon_name: str = "-"
    total_amount: float = 0
    received_amount: float = 0
    discount_amount: float = 0
    points_deducted: int = 0
    points_earned: int = 0
    payment_amount: float = 0
    refunded_amount: float = 0
    item_count: int = 0
    payment_methods: str = "-"
    remark: str = ""
    order_date: str
    sys_create_datetime: str = ""
    items: List[PosAdminOrderItemSchema] = []
    payments: List[PosAdminPaymentSimpleSchema] = []
    refunds: List[PosAdminRefundSimpleSchema] = []

    @staticmethod
    def resolve_id(obj):
        return str(obj.id)

    @staticmethod
    def resolve_order_type_display(obj):
        return ORDER_TYPE_MAP.get(obj.order_type, obj.order_type)

    @staticmethod
    def resolve_order_status_display(obj):
        return ORDER_STATUS_MAP.get(obj.order_status, obj.order_status)

    @staticmethod
    def resolve_client_id(obj):
        return str(obj.client_id) if obj.client_id else None

    @staticmethod
    def resolve_client_name(obj):
        return getattr(obj.client, "name", None) or "-"

    @staticmethod
    def resolve_cashier_id(obj):
        return str(obj.cashier_id) if obj.cashier_id else None

    @staticmethod
    def resolve_cashier_name(obj):
        return getattr(obj.cashier, "name", None) or getattr(obj.cashier, "username", None) or "-"

    @staticmethod
    def resolve_store_id(obj):
        return str(obj.store_id) if getattr(obj, "store_id", None) else None

    @staticmethod
    def resolve_store_name(obj):
        return getattr(getattr(obj, "store", None), "name", None) or "-"

    @staticmethod
    def resolve_warehouse_id(obj):
        return str(obj.warehouse_id) if obj.warehouse_id else None

    @staticmethod
    def resolve_warehouse_name(obj):
        return getattr(obj.warehouse, "name", None) or "-"

    @staticmethod
    def resolve_coupon_name(obj):
        return getattr(obj.coupon, "name", None) or "-"

    @staticmethod
    def resolve_total_amount(obj):
        return float(obj.total_amount or 0)

    @staticmethod
    def resolve_received_amount(obj):
        return float(obj.received_amount or 0)

    @staticmethod
    def resolve_discount_amount(obj):
        return float(obj.discount_amount or 0)

    @staticmethod
    def resolve_payment_amount(obj):
        return float(sum((payment.payment_amount or 0) for payment in obj.payments.all()))

    @staticmethod
    def resolve_refunded_amount(obj):
        return float(sum((refund.refund_amount or 0) for refund in obj.refunds.filter(is_deleted=False)))

    @staticmethod
    def resolve_item_count(obj):
        return obj.items.count()

    @staticmethod
    def resolve_payment_methods(obj):
        labels = []
        for payment in obj.payments.all():
            label = PAYMENT_METHOD_MAP.get(payment.payment_method, payment.payment_method)
            if label not in labels:
                labels.append(label)
        return " / ".join(labels) if labels else "-"

    @staticmethod
    def resolve_remark(obj):
        return obj.remark or ""

    @staticmethod
    def resolve_order_date(obj):
        return obj.order_date.strftime("%Y-%m-%d %H:%M:%S") if obj.order_date else ""

    @staticmethod
    def resolve_sys_create_datetime(obj):
        return obj.sys_create_datetime.strftime("%Y-%m-%d %H:%M:%S") if obj.sys_create_datetime else ""

    @staticmethod
    def resolve_items(obj):
        return list(obj.items.all())

    @staticmethod
    def resolve_payments(obj):
        return list(obj.payments.all())

    @staticmethod
    def resolve_refunds(obj):
        return list(obj.refunds.filter(is_deleted=False))


class PosAdminRefundSchema(Schema):
    id: str
    refund_number: str
    refund_reason: str
    refund_amount: float
    refund_status: str
    refund_status_display: str
    refund_time: str
    order_id: str
    order_number: str
    client_id: Optional[str] = None
    client_name: str = "-"
    cashier_name: str = "-"
    refunded_by_id: Optional[str] = None
    refunded_by_name: str = "-"
    order_total_amount: float = 0
    remark: str = ""
    items: List[PosAdminOrderItemSchema] = []

    @staticmethod
    def resolve_id(obj):
        return str(obj.id)

    @staticmethod
    def resolve_refund_amount(obj):
        return float(obj.refund_amount or 0)

    @staticmethod
    def resolve_refund_status_display(obj):
        return REFUND_STATUS_MAP.get(obj.refund_status, obj.refund_status)

    @staticmethod
    def resolve_refund_time(obj):
        return obj.refund_time.strftime("%Y-%m-%d %H:%M:%S") if obj.refund_time else ""

    @staticmethod
    def resolve_order_id(obj):
        return str(obj.pos_order_id)

    @staticmethod
    def resolve_order_number(obj):
        return getattr(obj.pos_order, "number", "")

    @staticmethod
    def resolve_client_id(obj):
        order = getattr(obj, "pos_order", None)
        return str(order.client_id) if order and order.client_id else None

    @staticmethod
    def resolve_client_name(obj):
        order = getattr(obj, "pos_order", None)
        return getattr(getattr(order, "client", None), "name", None) or "-"

    @staticmethod
    def resolve_cashier_name(obj):
        order = getattr(obj, "pos_order", None)
        cashier = getattr(order, "cashier", None)
        return getattr(cashier, "name", None) or getattr(cashier, "username", None) or "-"

    @staticmethod
    def resolve_refunded_by_id(obj):
        return str(obj.refunded_by_id) if obj.refunded_by_id else None

    @staticmethod
    def resolve_refunded_by_name(obj):
        return getattr(obj.refunded_by, "name", None) or getattr(obj.refunded_by, "username", None) or "-"

    @staticmethod
    def resolve_order_total_amount(obj):
        return float(getattr(obj.pos_order, "total_amount", 0) or 0)

    @staticmethod
    def resolve_remark(obj):
        return obj.remark or ""

    @staticmethod
    def resolve_items(obj):
        order = getattr(obj, "pos_order", None)
        return list(order.items.all()) if order else []


class PosAdminPaymentSchema(Schema):
    id: str
    pos_order_id: str
    order_number: str
    client_id: Optional[str] = None
    client_name: str = "-"
    cashier_id: Optional[str] = None
    cashier_name: str = "-"
    payment_method: str
    payment_method_display: str
    payment_amount: float
    payment_status: str
    payment_status_display: str
    transaction_id: str = ""
    payment_time: str
    order_total_amount: float = 0
    remark: str = ""

    @staticmethod
    def resolve_id(obj):
        return str(obj.id)

    @staticmethod
    def resolve_pos_order_id(obj):
        return str(obj.pos_order_id)

    @staticmethod
    def resolve_order_number(obj):
        return getattr(obj.pos_order, "number", "")

    @staticmethod
    def resolve_client_id(obj):
        order = getattr(obj, "pos_order", None)
        return str(order.client_id) if order and order.client_id else None

    @staticmethod
    def resolve_client_name(obj):
        order = getattr(obj, "pos_order", None)
        return getattr(getattr(order, "client", None), "name", None) or "-"

    @staticmethod
    def resolve_cashier_id(obj):
        order = getattr(obj, "pos_order", None)
        return str(order.cashier_id) if order and order.cashier_id else None

    @staticmethod
    def resolve_cashier_name(obj):
        order = getattr(obj, "pos_order", None)
        cashier = getattr(order, "cashier", None)
        return getattr(cashier, "name", None) or getattr(cashier, "username", None) or "-"

    @staticmethod
    def resolve_payment_method_display(obj):
        return PAYMENT_METHOD_MAP.get(obj.payment_method, obj.payment_method)

    @staticmethod
    def resolve_payment_amount(obj):
        return float(obj.payment_amount or 0)

    @staticmethod
    def resolve_payment_status_display(obj):
        return PAYMENT_STATUS_MAP.get(obj.payment_status, obj.payment_status)

    @staticmethod
    def resolve_transaction_id(obj):
        return obj.transaction_id or ""

    @staticmethod
    def resolve_payment_time(obj):
        return obj.payment_time.strftime("%Y-%m-%d %H:%M:%S") if obj.payment_time else ""

    @staticmethod
    def resolve_order_total_amount(obj):
        return float(getattr(obj.pos_order, "total_amount", 0) or 0)

    @staticmethod
    def resolve_remark(obj):
        return obj.remark or ""


COUPON_TYPE_MAP = dict(COUPON_TYPE_CHOICES)


class PosAdminCouponFilters(FuFilters):
    name: Optional[str] = Field(None, q="name__contains", alias="name")
    client_id: Optional[str] = Field(None, q="client_id", alias="client_id")
    coupon_type: Optional[str] = Field(None, q="coupon_type", alias="coupon_type")
    is_active: Optional[bool] = Field(None, q="is_active", alias="is_active")


class PosAdminCouponSchemaIn(Schema):
    name: str
    coupon_type: str = "cash"
    discount_value: float
    min_amount: float = 0
    client_id: Optional[str] = None
    start_date: datetime
    end_date: datetime
    max_usage: int = 1
    is_active: bool = True


class PosAdminCouponUpdateSchema(Schema):
    name: Optional[str] = None
    coupon_type: Optional[str] = None
    discount_value: Optional[float] = None
    min_amount: Optional[float] = None
    client_id: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    max_usage: Optional[int] = None
    is_active: Optional[bool] = None


class PosAdminCouponBatchIssueSchema(Schema):
    name: str
    coupon_type: str = "cash"
    discount_value: float
    min_amount: float = 0
    client_ids: List[str]
    start_date: datetime
    end_date: datetime
    max_usage: int = 1
    is_active: bool = True


class PosAdminCouponSchema(Schema):
    id: str
    name: str
    coupon_type: str
    coupon_type_display: str = ""
    discount_value: float = 0
    min_amount: float = 0
    client_id: Optional[str] = None
    client_name: Optional[str] = None
    start_date: str = ""
    end_date: str = ""
    usage_count: int = 0
    max_usage: int = 1
    is_active: bool = True
    is_valid: bool = False
    status_display: str = ""
    sys_create_datetime: Optional[str] = None

    @staticmethod
    def resolve_id(obj):
        return str(obj.id)

    @staticmethod
    def resolve_coupon_type_display(obj):
        return COUPON_TYPE_MAP.get(obj.coupon_type, obj.coupon_type)

    @staticmethod
    def resolve_discount_value(obj):
        return float(obj.discount_value or 0)

    @staticmethod
    def resolve_min_amount(obj):
        return float(obj.min_amount or 0)

    @staticmethod
    def resolve_client_id(obj):
        return str(obj.client_id) if obj.client_id else None

    @staticmethod
    def resolve_client_name(obj):
        return getattr(obj.client, "name", None) if obj.client_id else None

    @staticmethod
    def resolve_start_date(obj):
        return obj.start_date.strftime("%Y-%m-%d %H:%M:%S") if obj.start_date else ""

    @staticmethod
    def resolve_end_date(obj):
        return obj.end_date.strftime("%Y-%m-%d %H:%M:%S") if obj.end_date else ""

    @staticmethod
    def resolve_usage_count(obj):
        return int(obj.usage_count or 0)

    @staticmethod
    def resolve_max_usage(obj):
        return int(obj.max_usage or 1)

    @staticmethod
    def resolve_is_valid(obj):
        return bool(obj.is_valid())

    @staticmethod
    def resolve_status_display(obj):
        from django.utils import timezone as dj_timezone

        if not obj.is_active:
            return "已停用"
        if int(obj.usage_count or 0) >= int(obj.max_usage or 1):
            return "已用完"
        end = obj.end_date
        now = dj_timezone.now()
        if end is not None:
            if dj_timezone.is_aware(now) and dj_timezone.is_naive(end):
                end = dj_timezone.make_aware(end, dj_timezone.get_current_timezone())
            if end < now:
                return "已过期"
        if obj.is_valid():
            return "可用"
        return "未生效"

    @staticmethod
    def resolve_sys_create_datetime(obj):
        value = getattr(obj, "sys_create_datetime", None)
        return value.strftime("%Y-%m-%d %H:%M:%S") if value else None
