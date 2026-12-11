# -*- coding: utf-8 -*-
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from ninja import Schema
from pydantic import Field


class PortalLoginIn(Schema):
    username: Optional[str] = None
    mobile: Optional[str] = None
    password: str = Field(..., min_length=6)


class PortalLoginOut(Schema):
    id: str
    accessToken: str
    refreshToken: str
    expireTime: int
    username: str
    realName: Optional[str] = None
    supplier_id: str
    supplier_name: str


class PortalMeOut(Schema):
    id: str
    username: str
    name: Optional[str] = None
    supplier_id: str
    supplier_name: str
    coop_status: str
    grade: Optional[str] = None


class PortalAccountCreateIn(Schema):
    supplier_id: str
    username: str
    password: str = Field(..., min_length=6)
    name: Optional[str] = None
    mobile: Optional[str] = None
    email: Optional[str] = None


class PortalAccountOut(Schema):
    id: str
    supplier_id: str
    supplier_name: str
    user_id: str
    username: str
    name: Optional[str] = None
    mobile: Optional[str] = None
    is_active: bool
    sys_create_datetime: Optional[datetime] = None


class PortalAccountActiveIn(Schema):
    is_active: bool


class PortalPasswordIn(Schema):
    password: str = Field(..., min_length=6)


class PortalQuoteIn(Schema):
    line_id: str
    price: Decimal
    tax_rate: Decimal = Decimal('0')
    lead_time_days: Optional[int] = None
    remark: Optional[str] = None


class PortalPoAckIn(Schema):
    action: str = Field(..., description='confirmed | rejected')
    remark: Optional[str] = None


class PortalAsnLineIn(Schema):
    purchase_order_item_id: str
    quantity: Decimal
    remark: Optional[str] = None


class PortalAsnCreateIn(Schema):
    purchase_order_id: str
    expected_date: Optional[date] = None
    remark: Optional[str] = None
    lines: List[PortalAsnLineIn]


class PortalAsnRejectIn(Schema):
    reason: Optional[str] = None


class PortalInvoiceCreateIn(Schema):
    invoice_no: str
    invoice_date: date
    amount: Decimal
    tax_amount: Decimal = Decimal('0')
    total_amount: Optional[Decimal] = None
    tax_rate: Decimal = Decimal('0')
    invoice_code: Optional[str] = None
    purchase_in_id: Optional[str] = None
    remark: Optional[str] = None
