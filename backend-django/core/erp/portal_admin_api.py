# -*- coding: utf-8 -*-
"""内部 SRM：门户账号管理 + ASN 接受/拒绝。"""
from __future__ import annotations

from typing import List, Optional

from ninja import Query, Router

from core.erp.portal_schema import (
    PortalAccountActiveIn,
    PortalAccountCreateIn,
    PortalAccountOut,
    PortalAsnRejectIn,
    PortalPasswordIn,
)
from core.erp import portal_service as svc

router = Router()


def _binding_out(b) -> dict:
    return {
        'id': str(b.id),
        'supplier_id': str(b.supplier_id),
        'supplier_name': getattr(b.supplier, 'name', ''),
        'user_id': str(b.user_id),
        'username': b.user.username,
        'name': b.user.name,
        'mobile': b.user.mobile,
        'is_active': b.is_active,
        'sys_create_datetime': b.sys_create_datetime,
    }


@router.get('/srm/portal-account', response=List[PortalAccountOut], summary='门户账号列表')
def list_portal_accounts(request, supplier_id: Optional[str] = Query(None)):
    return [_binding_out(b) for b in svc.list_portal_accounts(supplier_id=supplier_id)[:200]]


@router.post('/srm/portal-account', response=PortalAccountOut, summary='创建门户账号')
def create_portal_account(request, data: PortalAccountCreateIn):
    b = svc.create_portal_account(
        supplier_id=data.supplier_id,
        username=data.username,
        password=data.password,
        name=data.name or '',
        mobile=data.mobile,
        email=data.email,
        operator=request.auth,
    )
    b = svc.list_portal_accounts().filter(id=b.id).select_related('user', 'supplier').first()
    return _binding_out(b)


@router.post('/srm/portal-account/{binding_id}/active', response=PortalAccountOut, summary='启用/停用门户账号')
def set_portal_active(request, binding_id: str, data: PortalAccountActiveIn):
    b = svc.set_portal_account_active(binding_id, data.is_active, operator=request.auth)
    b = svc.list_portal_accounts().filter(id=b.id).select_related('user', 'supplier').first()
    return _binding_out(b)


@router.post('/srm/portal-account/{binding_id}/reset-password', response=PortalAccountOut, summary='重置门户密码')
def reset_portal_password(request, binding_id: str, data: PortalPasswordIn):
    b = svc.reset_portal_password(binding_id, data.password, operator=request.auth)
    b = svc.list_portal_accounts().filter(id=b.id).select_related('user', 'supplier').first()
    return _binding_out(b)


@router.get('/srm/asn', summary='到货预报列表（采购）')
def list_asns(request, status: Optional[str] = Query(None)):
    from core.erp.portal_model import SupplierAsn

    qs = SupplierAsn.objects.filter(is_deleted=False).select_related(
        'supplier', 'purchase_order', 'warehouse'
    )
    if status:
        qs = qs.filter(status=status)
    return [
        {
            'id': str(a.id),
            'number': a.number,
            'status': a.status,
            'supplier_id': str(a.supplier_id),
            'supplier_name': a.supplier.name,
            'purchase_order_number': a.purchase_order.number,
            'expected_date': a.expected_date,
            'purchase_in_id': str(a.purchase_in_id) if a.purchase_in_id else None,
        }
        for a in qs.order_by('-sys_create_datetime')[:200]
    ]


@router.post('/srm/asn/{asn_id}/accept', summary='接受到货预报并生成入库草稿')
def accept_asn(request, asn_id: str):
    asn = svc.accept_asn(asn_id, operator=request.auth)
    return {
        'id': str(asn.id),
        'status': asn.status,
        'purchase_in_id': str(asn.purchase_in_id) if asn.purchase_in_id else None,
        'purchase_in_number': getattr(asn.purchase_in, 'number', None),
    }


@router.post('/srm/asn/{asn_id}/reject', summary='拒绝到货预报')
def reject_asn(request, asn_id: str, data: PortalAsnRejectIn):
    asn = svc.reject_asn(asn_id, reason=data.reason, operator=request.auth)
    return {'id': str(asn.id), 'status': asn.status, 'reject_reason': asn.reject_reason}
