# -*- coding: utf-8 -*-
"""往来核销 Schema（FIN-P1-01）"""
from datetime import date
from decimal import Decimal
from typing import Optional

from ninja import ModelSchema, Schema

from core.erp.writeoff_model import WriteOff


class WriteOffSchemaOut(ModelSchema):
    id: Optional[str] = None
    client_id: Optional[str] = None
    supplier_id: Optional[str] = None
    receipt_id: Optional[str] = None
    payment_id: Optional[str] = None
    client_name: Optional[str] = None
    supplier_name: Optional[str] = None
    status_display: Optional[str] = None
    target_type_display: Optional[str] = None

    class Meta:
        model = WriteOff
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_client_id(obj):
        return str(obj.client_id) if obj.client_id else None

    @staticmethod
    def resolve_supplier_id(obj):
        return str(obj.supplier_id) if obj.supplier_id else None

    @staticmethod
    def resolve_receipt_id(obj):
        return str(obj.receipt_id) if obj.receipt_id else None

    @staticmethod
    def resolve_payment_id(obj):
        return str(obj.payment_id) if obj.payment_id else None

    @staticmethod
    def resolve_client_name(obj):
        return getattr(obj.client, 'name', None) if obj.client_id else None

    @staticmethod
    def resolve_supplier_name(obj):
        return getattr(obj.supplier, 'name', None) if obj.supplier_id else None

    @staticmethod
    def resolve_status_display(obj):
        return obj.get_status_display()

    @staticmethod
    def resolve_target_type_display(obj):
        return obj.get_target_type_display()


class AutoWriteOffIn(Schema):
    direction: str  # receivable | payable
    amount: Decimal
    writeoff_date: date
    client_id: Optional[str] = None
    supplier_id: Optional[str] = None
    receipt_id: Optional[str] = None
    payment_id: Optional[str] = None
    remark: Optional[str] = None


class UnsettledRowOut(Schema):
    target_type: str
    target_id: str
    target_number: str = ''
    doc_date: Optional[date] = None
    total_amount: Decimal
    settled_amount: Decimal
    open_amount: Decimal
