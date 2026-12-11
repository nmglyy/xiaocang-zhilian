# -*- coding: utf-8 -*-
from datetime import date
from typing import List, Optional
from uuid import UUID

from ninja import Field, FilterSchema, ModelSchema, Schema

from core.erp.invoice_model import TaxInvoice, TaxInvoiceAttachment, TaxInvoiceItem


class TaxInvoiceItemIn(Schema):
    goods_name: str
    goods_id: Optional[UUID] = None
    spec: Optional[str] = None
    unit_name: Optional[str] = None
    quantity: float = 0
    price: float = 0
    amount: float = 0
    tax_rate: float = 0
    tax_amount: float = 0
    remark: Optional[str] = None


class TaxInvoiceSchemaIn(Schema):
    direction: str
    invoice_type: str = 'normal'
    invoice_code: Optional[str] = None
    invoice_no: str
    invoice_date: date
    buyer_name: str
    buyer_tax_no: Optional[str] = None
    seller_name: str
    seller_tax_no: Optional[str] = None
    client_id: Optional[UUID] = None
    supplier_id: Optional[UUID] = None
    sales_out_id: Optional[UUID] = None
    purchase_in_id: Optional[UUID] = None
    is_red: bool = False
    original_invoice_id: Optional[UUID] = None
    sales_return_id: Optional[UUID] = None
    purchase_return_id: Optional[UUID] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    amount: float = 0
    tax_amount: float = 0
    total_amount: float = 0
    tax_rate: float = 0
    remark: Optional[str] = None
    items: List[TaxInvoiceItemIn] = []
    attachment_ids: List[str] = []


class TaxInvoiceAttachmentOut(Schema):
    id: str
    file: str
    name: str
    file_ext: Optional[str] = None
    mime_type: Optional[str] = None
    sort: int = 0


class TaxInvoiceAttachmentIn(Schema):
    file_id: str
    name: Optional[str] = None
    sort: int = 0


class TaxInvoiceItemOut(ModelSchema):
    id: str = ''
    goods_id: Optional[str] = None

    class Meta:
        model = TaxInvoiceItem
        fields = [
            'id', 'goods_name', 'spec', 'unit_name', 'quantity', 'price',
            'amount', 'tax_rate', 'tax_amount', 'remark',
        ]

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id is not None else ''

    @staticmethod
    def resolve_goods_id(obj):
        return str(obj.goods_id) if obj.goods_id else None


class TaxInvoiceSchemaOut(ModelSchema):
    id: str = ''
    client_id: Optional[str] = None
    supplier_id: Optional[str] = None
    sales_out_id: Optional[str] = None
    purchase_in_id: Optional[str] = None
    original_invoice_id: Optional[str] = None
    sales_return_id: Optional[str] = None
    purchase_return_id: Optional[str] = None
    is_red: bool = False
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    certify_voucher_id: Optional[str] = None
    direction_display: str = ''
    invoice_type_display: str = ''
    status_display: str = ''
    items: List[TaxInvoiceItemOut] = []
    attachments: List[TaxInvoiceAttachmentOut] = []

    class Meta:
        model = TaxInvoice
        fields = [
            'id', 'number', 'direction', 'invoice_type', 'invoice_code', 'invoice_no',
            'invoice_date', 'status', 'buyer_name', 'buyer_tax_no', 'seller_name',
            'seller_tax_no', 'project_id', 'project_name', 'is_red',
            'amount', 'tax_amount', 'total_amount', 'tax_rate', 'remark',
            'match_status', 'match_diff_amount', 'match_message', 'deductible',
            'certified_at', 'certify_period', 'sys_create_datetime',
        ]

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id is not None else ''

    @staticmethod
    def resolve_client_id(obj):
        return str(obj.client_id) if obj.client_id else None

    @staticmethod
    def resolve_supplier_id(obj):
        return str(obj.supplier_id) if obj.supplier_id else None

    @staticmethod
    def resolve_sales_out_id(obj):
        return str(obj.sales_out_id) if obj.sales_out_id else None

    @staticmethod
    def resolve_purchase_in_id(obj):
        return str(obj.purchase_in_id) if obj.purchase_in_id else None

    @staticmethod
    def resolve_original_invoice_id(obj):
        return str(obj.original_invoice_id) if getattr(obj, 'original_invoice_id', None) else None

    @staticmethod
    def resolve_sales_return_id(obj):
        return str(obj.sales_return_id) if getattr(obj, 'sales_return_id', None) else None

    @staticmethod
    def resolve_purchase_return_id(obj):
        return str(obj.purchase_return_id) if getattr(obj, 'purchase_return_id', None) else None

    @staticmethod
    def resolve_certify_voucher_id(obj):
        return str(obj.certify_voucher_id) if getattr(obj, 'certify_voucher_id', None) else None

    @staticmethod
    def resolve_direction_display(obj):
        return obj.get_direction_display()

    @staticmethod
    def resolve_invoice_type_display(obj):
        return obj.get_invoice_type_display()

    @staticmethod
    def resolve_status_display(obj):
        return obj.get_status_display()

    @staticmethod
    def resolve_items(obj):
        return list(obj.items.all())

    @staticmethod
    def resolve_attachments(obj):
        rows = []
        for att in obj.attachments.all():
            rows.append(
                TaxInvoiceAttachmentOut(
                    id=str(att.id),
                    file=str(att.file),
                    name=att.name,
                    file_ext=att.file_ext,
                    mime_type=att.mime_type,
                    sort=att.sort or 0,
                )
            )
        return rows


class TaxInvoiceFilters(FilterSchema):
    number: Optional[str] = Field(None, q='number__icontains')
    invoice_no: Optional[str] = Field(None, q='invoice_no__icontains')
    direction: Optional[str] = None
    status: Optional[str] = None
    client_id: Optional[UUID] = None
    supplier_id: Optional[UUID] = None
    project_id: Optional[str] = None


class TaxInvoiceStatusIn(Schema):
    status: str
    remark: Optional[str] = None


class TaxInvoiceMatchIn(Schema):
    force: bool = False


class TaxInvoiceCertifyIn(Schema):
    certify_period: str


class InvoiceOcrRecognizeIn(Schema):
    file_id: str


class InvoiceOcrRecognizeOut(Schema):
    file_id: str
    file_name: Optional[str] = None
    engine: str = ''
    raw_text: str = ''
    lines: List[str] = []
    fields: dict = {}
