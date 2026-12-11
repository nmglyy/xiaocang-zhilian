# -*- coding: utf-8 -*-
"""
客户/供应商信用额度校验
"""
from decimal import Decimal

from django.db.models import Sum

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.base_model import Client, Supplier
from core.erp.finance_model import Payment, Receipt
from core.erp.purchase_model import PurchaseOrder
from core.erp.sales_model import SalesOrder

# 计入信用占用的订单状态
CREDIT_EXPOSURE_STATUSES = ('approved', 'processing', 'completed')


def get_client_outstanding(client: Client, *, exclude_order_id: str | None = None) -> Decimal:
    """当前信用占用 = 期初欠款 + 已审核销售订单 - 已完成收款。

    S115 审计#13 勘误：这是**信用预占口径**（下单时点订单尚未出库，
    出库口径此刻恒为 0，用订单总额做保守校验是有意为之），
    ≠ AR/AP 子账的往来余额口径（出入库+退货贷项+预收核销）。
    二者用途不同、数字不同属正常——首页/dashboard 的欠款展示已统一
    复用子账口径（dashboard_api._get_client_receivable_amount），
    本函数只做信用额度校验，不要拿它与子账对账。
    """
    so_qs = SalesOrder.objects.filter(
        client_id=client.id,
        status__in=CREDIT_EXPOSURE_STATUSES,
        is_deleted=False,
    )
    if exclude_order_id:
        so_qs = so_qs.exclude(id=exclude_order_id)
    business_amount = so_qs.aggregate(total=Sum('total_amount'))['total'] or Decimal('0')
    received_amount = Receipt.objects.filter(
        client_id=client.id,
        status='completed',
        is_deleted=False,
    ).aggregate(total=Sum('received_amount'))['total'] or Decimal('0')
    return Decimal(client.initial_arrears_amount or 0) + Decimal(business_amount) - Decimal(received_amount)


def assert_client_credit(
    client_id,
    *,
    additional_amount=0,
    exclude_order_id: str | None = None,
) -> None:
    """校验客户信用额度。credit_limit <= 0 表示不限制。"""
    client = Client.objects.filter(id=client_id).first()
    if not client:
        raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '客户不存在', status_code=404)

    limit = Decimal(client.credit_limit or 0)
    if limit <= 0:
        return

    outstanding = get_client_outstanding(client, exclude_order_id=exclude_order_id)
    projected = outstanding + Decimal(str(additional_amount or 0))
    if projected > limit:
        raise_business_error(
            ErrorCode.ERP_CREDIT_EXCEEDED,
            f'超出客户信用额度：额度 {limit}，当前占用 {outstanding}，本单后将达 {projected}',
            data={
                'credit_limit': str(limit),
                'outstanding': str(outstanding),
                'projected': str(projected),
                'client_id': str(client.id),
                'client_name': client.name,
            },
        )


def get_supplier_outstanding(supplier: Supplier, *, exclude_order_id: str | None = None) -> Decimal:
    """当前应付占用 = 期初欠款 + 已审核采购订单 - 已完成付款。"""
    po_qs = PurchaseOrder.objects.filter(
        supplier_id=supplier.id,
        status__in=CREDIT_EXPOSURE_STATUSES,
        is_deleted=False,
    )
    if exclude_order_id:
        po_qs = po_qs.exclude(id=exclude_order_id)
    business_amount = po_qs.aggregate(total=Sum('total_amount'))['total'] or Decimal('0')
    paid_amount = Payment.objects.filter(
        supplier_id=supplier.id,
        status='completed',
        is_deleted=False,
    ).aggregate(total=Sum('paid_amount'))['total'] or Decimal('0')
    return Decimal(supplier.initial_arrears_amount or 0) + Decimal(business_amount) - Decimal(paid_amount)


def assert_supplier_credit(
    supplier_id,
    *,
    additional_amount=0,
    exclude_order_id: str | None = None,
) -> None:
    """校验供应商信用额度（应付上限）。credit_limit <= 0 表示不限制。"""
    supplier = Supplier.objects.filter(id=supplier_id).first()
    if not supplier:
        raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '供应商不存在', status_code=404)

    limit = Decimal(getattr(supplier, 'credit_limit', 0) or 0)
    if limit <= 0:
        return

    outstanding = get_supplier_outstanding(supplier, exclude_order_id=exclude_order_id)
    projected = outstanding + Decimal(str(additional_amount or 0))
    if projected > limit:
        raise_business_error(
            ErrorCode.ERP_SUPPLIER_CREDIT_EXCEEDED,
            f'超出供应商信用额度：额度 {limit}，当前占用 {outstanding}，本单后将达 {projected}',
            data={
                'credit_limit': str(limit),
                'outstanding': str(outstanding),
                'projected': str(projected),
                'supplier_id': str(supplier.id),
                'supplier_name': supplier.name,
            },
        )
