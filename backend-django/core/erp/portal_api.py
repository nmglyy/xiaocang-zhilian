# -*- coding: utf-8 -*-
"""供应商门户 API：/api/portal/*"""
from __future__ import annotations

from ninja import Router
from ninja.errors import HttpError

from common.utils.request_util import get_request_ip
from core.auth.auth_service import AuthService
from core.erp.portal_auth import PortalBearerAuth
from core.erp.portal_model import SupplierPortalUser
from core.erp.portal_schema import (
    PortalAsnCreateIn,
    PortalInvoiceCreateIn,
    PortalLoginIn,
    PortalLoginOut,
    PortalMeOut,
    PortalPoAckIn,
    PortalQuoteIn,
)
from core.erp import portal_service as svc
from saas.tenant_context import assert_tenant_allows_login

router = Router(auth=PortalBearerAuth())


@router.post('/auth/login', response=PortalLoginOut, auth=None, summary='供应商门户登录')
def portal_login(request, data: PortalLoginIn):
    assert_tenant_allows_login(request)
    ip_address = get_request_ip(request)
    user_agent = request.META.get('HTTP_USER_AGENT', '')
    user = AuthService.authenticate_user(
        data.username,
        data.mobile,
        data.password,
        ip_address,
        user_agent=user_agent,
    )
    if user.user_type != 2:
        raise HttpError(403, '非供应商门户账号')
    binding = (
        SupplierPortalUser.objects.filter(user=user, is_deleted=False, is_active=True)
        .select_related('supplier')
        .first()
    )
    if not binding:
        raise HttpError(403, '未绑定供应商或账号未启用')

    access_token, refresh_token, expire_time = AuthService.create_token_response(
        user, request=request
    )
    AuthService.record_login_session(
        user, data.username or data.mobile or user.username, ip_address, user_agent
    )
    return PortalLoginOut(
        id=str(user.pk),
        accessToken=access_token,
        refreshToken=refresh_token,
        expireTime=expire_time,
        username=user.username,
        realName=user.name,
        supplier_id=str(binding.supplier_id),
        supplier_name=binding.supplier.name,
    )


@router.get('/me', response=PortalMeOut, summary='当前门户身份')
def portal_me(request):
    binding = request.portal_binding
    return PortalMeOut(
        id=str(request.auth.pk),
        username=request.auth.username,
        name=request.auth.name,
        supplier_id=str(binding.supplier_id),
        supplier_name=binding.supplier.name,
        coop_status=binding.supplier.coop_status,
        grade=binding.supplier.grade,
    )


# ---------- RFQ ----------


@router.get('/rfq', summary='我的询价单')
def portal_rfq_list(request):
    sid = svc._portal_supplier_id(request)
    rows = []
    for r in svc.list_portal_rfqs(sid)[:100]:
        rows.append({
            'id': str(r.id),
            'number': r.number,
            'name': r.name,
            'status': r.status,
            'order_date': r.order_date,
            'expected_date': r.expected_date,
        })
    return rows


@router.get('/rfq/{rfq_id}', summary='询价详情')
def portal_rfq_detail(request, rfq_id: str):
    return svc.get_portal_rfq_detail(svc._portal_supplier_id(request), rfq_id)


@router.post('/rfq/{rfq_id}/quote', summary='提交/覆盖报价')
def portal_rfq_quote(request, rfq_id: str, data: PortalQuoteIn):
    q = svc.portal_record_quote(
        svc._portal_supplier_id(request),
        rfq_id,
        line_id=data.line_id,
        price=data.price,
        tax_rate=data.tax_rate,
        lead_time_days=data.lead_time_days,
        remark=data.remark,
        operator=request.auth,
    )
    return {
        'id': str(q.id),
        'line_id': str(q.line_id),
        'price': q.price,
        'tax_rate': q.tax_rate,
        'lead_time_days': q.lead_time_days,
        'selected': q.selected,
    }


# ---------- PO ----------


@router.get('/po', summary='我的采购订单')
def portal_po_list(request):
    sid = svc._portal_supplier_id(request)
    rows = []
    for po in svc.list_portal_pos(sid)[:100]:
        rows.append({
            'id': str(po.id),
            'number': po.number,
            'status': po.status,
            'order_date': po.order_date,
            'delivery_date': po.delivery_date,
            'total_amount': po.total_amount,
            'supplier_ack_status': po.supplier_ack_status,
            'supplier_ack_at': po.supplier_ack_at,
            'warehouse_name': getattr(po.warehouse, 'name', ''),
        })
    return rows


@router.get('/po/{po_id}', summary='采购订单详情')
def portal_po_detail(request, po_id: str):
    po = svc.get_portal_po(svc._portal_supplier_id(request), po_id)
    items = [
        {
            'id': str(i.id),
            'goods_id': str(i.goods_id),
            'goods_name': getattr(i.goods, 'name', ''),
            'quantity': i.quantity,
            'price': i.price,
            'unit_id': str(i.unit_id),
        }
        for i in po.items.filter(is_deleted=False).select_related('goods')
    ]
    return {
        'id': str(po.id),
        'number': po.number,
        'status': po.status,
        'order_date': po.order_date,
        'delivery_date': po.delivery_date,
        'total_amount': po.total_amount,
        'supplier_ack_status': po.supplier_ack_status,
        'supplier_ack_remark': po.supplier_ack_remark,
        'remark': po.remark,
        'items': items,
    }


@router.post('/po/{po_id}/ack', summary='确认/拒绝采购订单')
def portal_po_ack(request, po_id: str, data: PortalPoAckIn):
    po = svc.ack_portal_po(
        svc._portal_supplier_id(request),
        po_id,
        action=data.action,
        remark=data.remark,
        operator=request.auth,
    )
    return {
        'id': str(po.id),
        'supplier_ack_status': po.supplier_ack_status,
        'supplier_ack_at': po.supplier_ack_at,
        'supplier_ack_remark': po.supplier_ack_remark,
    }


# ---------- ASN ----------


def _asn_out(asn):
    return {
        'id': str(asn.id),
        'number': asn.number,
        'status': asn.status,
        'purchase_order_id': str(asn.purchase_order_id),
        'purchase_order_number': getattr(asn.purchase_order, 'number', ''),
        'expected_date': asn.expected_date,
        'reject_reason': asn.reject_reason,
        'purchase_in_id': str(asn.purchase_in_id) if asn.purchase_in_id else None,
        'remark': asn.remark,
        'lines': [
            {
                'id': str(l.id),
                'purchase_order_item_id': str(l.purchase_order_item_id),
                'goods_id': str(l.goods_id),
                'quantity': l.quantity,
            }
            for l in asn.lines.filter(is_deleted=False)
        ]
        if hasattr(asn, '_prefetched_objects_cache') or True
        else [],
    }


@router.get('/asn', summary='我的到货预报')
def portal_asn_list(request):
    return [
        {
            'id': str(a.id),
            'number': a.number,
            'status': a.status,
            'purchase_order_number': getattr(a.purchase_order, 'number', ''),
            'expected_date': a.expected_date,
        }
        for a in svc.list_portal_asns(svc._portal_supplier_id(request))[:100]
    ]


@router.post('/asn', summary='创建到货预报')
def portal_asn_create(request, data: PortalAsnCreateIn):
    asn = svc.create_asn(
        svc._portal_supplier_id(request),
        purchase_order_id=data.purchase_order_id,
        expected_date=data.expected_date,
        remark=data.remark,
        lines=[x.dict() for x in data.lines],
        operator=request.auth,
    )
    return _asn_out(svc.get_asn(str(asn.id), supplier_id=svc._portal_supplier_id(request)))


@router.post('/asn/{asn_id}/submit', summary='提交到货预报')
def portal_asn_submit(request, asn_id: str):
    asn = svc.submit_asn(svc._portal_supplier_id(request), asn_id, operator=request.auth)
    return {'id': str(asn.id), 'status': asn.status}


# ---------- Payable / Invoice ----------


@router.get('/payable', summary='未结应付（只读）')
def portal_payable(request):
    return svc.list_portal_payables(svc._portal_supplier_id(request))


@router.get('/invoice', summary='我提交的进项发票')
def portal_invoice_list(request):
    rows = []
    for inv in svc.list_portal_invoices(svc._portal_supplier_id(request))[:100]:
        rows.append({
            'id': str(inv.id),
            'number': inv.number,
            'invoice_no': inv.invoice_no,
            'invoice_date': inv.invoice_date,
            'status': inv.status,
            'total_amount': inv.total_amount,
        })
    return rows


@router.post('/invoice', summary='登记进项发票草稿')
def portal_invoice_create(request, data: PortalInvoiceCreateIn):
    inv = svc.create_portal_invoice(
        svc._portal_supplier_id(request),
        invoice_no=data.invoice_no,
        invoice_date=data.invoice_date,
        amount=data.amount,
        tax_amount=data.tax_amount,
        total_amount=data.total_amount,
        tax_rate=data.tax_rate,
        invoice_code=data.invoice_code,
        purchase_in_id=data.purchase_in_id,
        remark=data.remark,
        operator=request.auth,
    )
    return {
        'id': str(inv.id),
        'number': inv.number,
        'status': inv.status,
        'invoice_no': inv.invoice_no,
    }
