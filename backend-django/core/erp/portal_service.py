# -*- coding: utf-8 -*-
"""供应商门户业务：账号管理、RFQ/PO/ASN/应付/进项票。"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.portal_model import SupplierAsn, SupplierAsnLine, SupplierPortalUser
from core.erp.purchase_model import PurchaseIn, PurchaseInItem, PurchaseOrder, PurchaseOrderItem
from core.erp.rfq_model import RfqOrder, RfqQuoteLine
from core.erp.rfq_service import record_quote
from core.erp.srm_service import assert_supplier_purchasable
from core.user.user_model import User


def _portal_supplier_id(request) -> str:
    sid = getattr(request, 'portal_supplier_id', None)
    if not sid:
        raise_business_error(ErrorCode.COMMON_FORBIDDEN, '缺少门户供应商上下文', status_code=403)
    return str(sid)


# ---------- S69 账号管理（内部） ----------


@transaction.atomic
def create_portal_account(
    *,
    supplier_id: str,
    username: str,
    password: str,
    name: str = '',
    mobile: str = None,
    email: str = None,
    operator=None,
) -> SupplierPortalUser:
    supplier = assert_supplier_purchasable(supplier_id)
    username = (username or '').strip()
    if not username or len(password or '') < 6:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '用户名与密码（至少6位）必填')
    if User.objects.filter(username=username).exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'用户名已存在：{username}')

    user = User(
        username=username,
        name=name or username,
        mobile=mobile or None,
        email=email or None,
        user_type=2,
        is_active=True,
        user_status=1,
    )
    user.set_password(password)
    if operator is not None:
        user.sys_creator = operator
    user.save()

    binding = SupplierPortalUser(user=user, supplier=supplier, is_active=True)
    if operator is not None:
        binding.sys_creator = operator
    binding.save()
    return binding


@transaction.atomic
def set_portal_account_active(binding_id: str, is_active: bool, operator=None) -> SupplierPortalUser:
    binding = SupplierPortalUser.objects.filter(id=binding_id, is_deleted=False).select_related('user').first()
    if not binding:
        raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '门户账号不存在', status_code=404)
    binding.is_active = bool(is_active)
    if operator is not None:
        binding.sys_modifier = operator
    binding.save(update_fields=['is_active', 'sys_modifier', 'sys_update_datetime'])
    binding.user.is_active = bool(is_active)
    binding.user.user_status = 1 if is_active else 0
    binding.user.save(update_fields=['is_active', 'user_status', 'sys_update_datetime'])
    return binding


@transaction.atomic
def reset_portal_password(binding_id: str, password: str, operator=None) -> SupplierPortalUser:
    if len(password or '') < 6:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '密码至少6位')
    binding = SupplierPortalUser.objects.filter(id=binding_id, is_deleted=False).select_related('user').first()
    if not binding:
        raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '门户账号不存在', status_code=404)
    binding.user.set_password(password)
    if operator is not None:
        binding.user.sys_modifier = operator
    binding.user.save()
    return binding


def list_portal_accounts(*, supplier_id: str = None):
    qs = SupplierPortalUser.objects.filter(is_deleted=False).select_related('user', 'supplier')
    if supplier_id:
        qs = qs.filter(supplier_id=supplier_id)
    return qs.order_by('-sys_create_datetime')


# ---------- S70 RFQ ----------


def list_portal_rfqs(supplier_id: str):
    """开放询价 + 本供应商已报过价的询价。"""
    quoted_ids = RfqQuoteLine.objects.filter(
        supplier_id=supplier_id, is_deleted=False
    ).values_list('rfq_id', flat=True)
    return (
        RfqOrder.objects.filter(is_deleted=False)
        .filter(Q(status__in=('sent', 'quoted')) | Q(id__in=quoted_ids))
        .exclude(status='void')
        .order_by('-sys_create_datetime')
    )


def get_portal_rfq_detail(supplier_id: str, rfq_id: str) -> dict:
    rfq = RfqOrder.objects.filter(id=rfq_id, is_deleted=False).first()
    if not rfq:
        raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '询价单不存在', status_code=404)
    if rfq.status not in ('sent', 'quoted', 'closed') and not RfqQuoteLine.objects.filter(
        rfq=rfq, supplier_id=supplier_id, is_deleted=False
    ).exists():
        raise_business_error(ErrorCode.COMMON_FORBIDDEN, '无权查看该询价单', status_code=403)

    lines = []
    for line in rfq.lines.filter(is_deleted=False).select_related('goods', 'unit'):
        my_quote = (
            RfqQuoteLine.objects.filter(line=line, supplier_id=supplier_id, is_deleted=False).first()
        )
        lines.append({
            'id': str(line.id),
            'goods_id': str(line.goods_id),
            'goods_number': getattr(line.goods, 'number', ''),
            'goods_name': getattr(line.goods, 'name', ''),
            'unit_id': str(line.unit_id),
            'unit_name': getattr(line.unit, 'name', ''),
            'quantity': line.quantity,
            'due_date': line.due_date,
            'my_quote': None
            if not my_quote
            else {
                'id': str(my_quote.id),
                'price': my_quote.price,
                'tax_rate': my_quote.tax_rate,
                'lead_time_days': my_quote.lead_time_days,
                'remark': my_quote.remark,
                'selected': my_quote.selected,
            },
        })
    return {
        'id': str(rfq.id),
        'number': rfq.number,
        'name': rfq.name,
        'status': rfq.status,
        'order_date': rfq.order_date,
        'expected_date': rfq.expected_date,
        'remark': rfq.remark,
        'lines': lines,
    }


def portal_record_quote(supplier_id: str, rfq_id: str, *, line_id, price, tax_rate=0, lead_time_days=None, remark=None, operator=None):
    assert_supplier_purchasable(supplier_id)
    return record_quote(
        rfq_id,
        line_id=line_id,
        supplier_id=supplier_id,
        price=price,
        tax_rate=tax_rate,
        lead_time_days=lead_time_days,
        remark=remark,
        operator=operator,
    )


# ---------- S71 PO ack ----------


def list_portal_pos(supplier_id: str):
    return (
        PurchaseOrder.objects.filter(
            supplier_id=supplier_id,
            is_deleted=False,
            status__in=('approved', 'processing', 'completed'),
        )
        .select_related('warehouse')
        .order_by('-order_date', '-sys_create_datetime')
    )


def get_portal_po(supplier_id: str, po_id: str) -> PurchaseOrder:
    po = (
        PurchaseOrder.objects.filter(id=po_id, supplier_id=supplier_id, is_deleted=False)
        .prefetch_related('items')
        .first()
    )
    if not po:
        raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '采购订单不存在', status_code=404)
    return po


@transaction.atomic
def ack_portal_po(supplier_id: str, po_id: str, *, action: str, remark: str = None, operator=None) -> PurchaseOrder:
    assert_supplier_purchasable(supplier_id)
    if action not in ('confirmed', 'rejected'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'action 须为 confirmed 或 rejected')
    po = get_portal_po(supplier_id, po_id)
    if po.status not in ('approved', 'processing'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '仅已审核/处理中的订单可确认')
    po.supplier_ack_status = action
    po.supplier_ack_at = timezone.now()
    po.supplier_ack_remark = remark
    if operator is not None:
        po.sys_modifier = operator
    po.save(
        update_fields=[
            'supplier_ack_status',
            'supplier_ack_at',
            'supplier_ack_remark',
            'sys_modifier',
            'sys_update_datetime',
        ]
    )
    return po


# ---------- S72 ASN ----------


@transaction.atomic
def create_asn(
    supplier_id: str,
    *,
    purchase_order_id: str,
    expected_date=None,
    remark=None,
    lines=None,
    operator=None,
) -> SupplierAsn:
    assert_supplier_purchasable(supplier_id)
    po = get_portal_po(supplier_id, purchase_order_id)
    if po.status not in ('approved', 'processing'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '订单状态不可建预报')
    if not lines:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '预报至少一行')

    asn = SupplierAsn(
        number=SupplierAsn.get_number(),
        supplier_id=supplier_id,
        purchase_order=po,
        warehouse_id=po.warehouse_id,
        expected_date=expected_date,
        status='draft',
        remark=remark,
    )
    if operator is not None:
        asn.sys_creator = operator
    asn.save()

    po_items = {str(i.id): i for i in po.items.filter(is_deleted=False)}
    for row in lines:
        item = po_items.get(str(row['purchase_order_item_id']))
        if not item:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '采购订单行不存在或不属于本单')
        qty = Decimal(str(row['quantity']))
        if qty <= 0:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '预报数量必须大于0')
        SupplierAsnLine.objects.create(
            asn=asn,
            purchase_order_item=item,
            goods_id=item.goods_id,
            unit_id=item.unit_id,
            quantity=qty,
            remark=row.get('remark'),
        )
    return asn


def list_portal_asns(supplier_id: str):
    return (
        SupplierAsn.objects.filter(supplier_id=supplier_id, is_deleted=False)
        .select_related('purchase_order', 'warehouse')
        .order_by('-sys_create_datetime')
    )


def get_asn(asn_id: str, supplier_id: str = None) -> SupplierAsn:
    qs = SupplierAsn.objects.filter(id=asn_id, is_deleted=False).prefetch_related('lines')
    if supplier_id:
        qs = qs.filter(supplier_id=supplier_id)
    asn = qs.first()
    if not asn:
        raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '到货预报不存在', status_code=404)
    return asn


@transaction.atomic
def submit_asn(supplier_id: str, asn_id: str, operator=None) -> SupplierAsn:
    assert_supplier_purchasable(supplier_id)
    asn = get_asn(asn_id, supplier_id=supplier_id)
    if asn.status != 'draft':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '仅草稿可提交')
    if not asn.lines.filter(is_deleted=False).exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '预报无明细行')
    asn.status = 'submitted'
    if operator is not None:
        asn.sys_modifier = operator
    asn.save(update_fields=['status', 'sys_modifier', 'sys_update_datetime'])
    return asn


@transaction.atomic
def accept_asn(asn_id: str, operator=None) -> SupplierAsn:
    """采购接受 → 生成 PurchaseIn 草稿（不过账）。"""
    asn = get_asn(asn_id)
    if asn.status != 'submitted':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '仅已提交预报可接受')
    assert_supplier_purchasable(str(asn.supplier_id))

    pin = PurchaseIn(
        number=PurchaseIn.get_number(),
        purchase_order=asn.purchase_order,
        supplier_id=asn.supplier_id,
        warehouse_id=asn.warehouse_id,
        in_date=asn.expected_date or date.today(),
        status='draft',
        remark=f'来源ASN {asn.number}',
    )
    if operator is not None:
        pin.sys_creator = operator
    pin.save()

    total = Decimal('0')
    po_items = {
        str(i.id): i
        for i in PurchaseOrderItem.objects.filter(purchase_order=asn.purchase_order, is_deleted=False)
    }
    for line in asn.lines.filter(is_deleted=False):
        poi = po_items.get(str(line.purchase_order_item_id))
        price = getattr(poi, 'price', None) or Decimal('0')
        amount = (line.quantity * price).quantize(Decimal('0.01'))
        total += amount
        PurchaseInItem.objects.create(
            purchase_in=pin,
            goods_id=line.goods_id,
            unit_id=line.unit_id,
            quantity=line.quantity,
            price=price,
            total_amount=amount,
            purchase_order_item_id=line.purchase_order_item_id,
        )
    pin.total_amount = total
    pin.save(update_fields=['total_amount', 'sys_update_datetime'])

    asn.status = 'accepted'
    asn.purchase_in = pin
    if operator is not None:
        asn.sys_modifier = operator
    asn.save(update_fields=['status', 'purchase_in', 'sys_modifier', 'sys_update_datetime'])
    return asn


@transaction.atomic
def reject_asn(asn_id: str, reason: str = None, operator=None) -> SupplierAsn:
    asn = get_asn(asn_id)
    if asn.status != 'submitted':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '仅已提交预报可拒绝')
    asn.status = 'rejected'
    asn.reject_reason = reason
    if operator is not None:
        asn.sys_modifier = operator
    asn.save(update_fields=['status', 'reject_reason', 'sys_modifier', 'sys_update_datetime'])
    return asn


# ---------- S73 应付 / 进项票 ----------


def list_portal_payables(supplier_id: str, user=None) -> list:
    from core.erp.arap_service import list_open_items

    return list_open_items(direction='payable', supplier_id=str(supplier_id), user=None)


@transaction.atomic
def create_portal_invoice(
    supplier_id: str,
    *,
    invoice_no: str,
    invoice_date: date,
    amount,
    tax_amount=0,
    total_amount=None,
    tax_rate=0,
    invoice_code=None,
    purchase_in_id=None,
    remark=None,
    operator=None,
):
    from core.erp.base_model import Supplier
    from core.erp.invoice_service import create_invoice

    assert_supplier_purchasable(supplier_id)
    supplier = Supplier.objects.get(id=supplier_id)
    if purchase_in_id:
        pin = PurchaseIn.objects.filter(
            id=purchase_in_id, supplier_id=supplier_id, is_deleted=False
        ).first()
        if not pin:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '入库单不存在或不属于本供应商')

    amount = Decimal(str(amount))
    tax_amount = Decimal(str(tax_amount or 0))
    if total_amount is None:
        total_amount = amount + tax_amount
    else:
        total_amount = Decimal(str(total_amount))

    payload = {
        'direction': 'input',
        'invoice_type': 'electronic',
        'invoice_code': invoice_code,
        'invoice_no': invoice_no,
        'invoice_date': invoice_date,
        'buyer_name': '待补全',
        'seller_name': supplier.name,
        'supplier_id': str(supplier_id),
        'purchase_in_id': purchase_in_id,
        'amount': amount,
        'tax_amount': tax_amount,
        'total_amount': total_amount,
        'tax_rate': Decimal(str(tax_rate or 0)),
        'remark': remark,
    }
    return create_invoice(payload, creator=operator)


def list_portal_invoices(supplier_id: str):
    from core.erp.invoice_model import TaxInvoice

    return (
        TaxInvoice.objects.filter(
            supplier_id=supplier_id, direction='input', is_deleted=False
        )
        .exclude(status='void')
        .order_by('-invoice_date', '-sys_create_datetime')
    )
