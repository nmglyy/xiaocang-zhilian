# -*- coding: utf-8 -*-
"""往来核销 / 预收预付冲抵 API"""
from datetime import date
from typing import List, Optional

from django.http import HttpResponse
from django.db.models import Q
from ninja import Router
from ninja.errors import HttpError

from core.erp.finance_schema import AdvanceApplyIn, AutoWriteOffPreviewIn
from core.erp.settle_service import auto_writeoff
from core.erp.writeoff_schema import AutoWriteOffIn, UnsettledRowOut, WriteOffSchemaOut
from core.erp.writeoff_service import list_writeoffs, unsettled_documents

router = Router()


def _operator(request) -> str:
    auth = getattr(request, 'auth', None)
    if not auth:
        return ''
    return getattr(auth, 'username', None) or getattr(auth, 'name', '') or ''


def _scope_writeoff_rows(request, qs):
    from common.data_scope import apply_data_scope, resolve_data_scope
    from core.erp.arap_service import _visible_arap_scope
    from core.erp.arap_model import AdvanceApplicationLine
    from core.erp.finance_model import Payment, Receipt
    from core.erp.purchase_model import PurchaseIn, PurchaseOrder
    from core.erp.sales_model import SalesOut, SalesOrder

    user = getattr(request, 'auth', None)
    ctx = resolve_data_scope(user)
    if ctx.is_all:
        return qs
    ar = _visible_arap_scope(direction='receivable', user=user)
    ap = _visible_arap_scope(direction='payable', user=user)
    receipt_ids = apply_data_scope(Receipt.objects.filter(is_deleted=False), user, 'receipt').values('id')
    payment_ids = apply_data_scope(Payment.objects.filter(is_deleted=False), user, 'payment').values('id')
    sales_order_ids = apply_data_scope(SalesOrder.objects.filter(is_deleted=False), user, 'sales_order').values('id')
    purchase_order_ids = apply_data_scope(PurchaseOrder.objects.filter(is_deleted=False), user, 'purchase_order').values('id')
    allowed_advance_ids = (ar['advance_ids'] if ar else set()) | (ap['advance_ids'] if ap else set())
    advance_writeoff_ids = AdvanceApplicationLine.objects.filter(
        advance_balance_id__in=allowed_advance_ids
    ).values('writeoff_id')
    visible = (
        Q(target_type='sales_out', target_id__in=(ar['doc_ids'] if ar else set()))
        | Q(target_type='purchase_in', target_id__in=(ap['doc_ids'] if ap else set()))
        | Q(target_type='sales_order', target_id__in=sales_order_ids)
        | Q(target_type='purchase_order', target_id__in=purchase_order_ids)
        | Q(receipt_id__in=receipt_ids)
        | Q(payment_id__in=payment_ids)
        | Q(id__in=advance_writeoff_ids)
        | Q(target_type='opening', direction='receivable', client_id__in=(ar['partner_ids'] if ar else set()))
        | Q(target_type='opening', direction='payable', supplier_id__in=(ap['partner_ids'] if ap else set()))
    )
    return qs.filter(visible).distinct()


@router.get('/finance/writeoff', response=List[WriteOffSchemaOut], summary='核销记录列表')
def api_list_writeoff(
    request,
    direction: Optional[str] = None,
    client_id: Optional[str] = None,
    supplier_id: Optional[str] = None,
    target_type: Optional[str] = None,
    target_id: Optional[str] = None,
    status: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
):
    """按往来单位 / 被核销单据 / 状态 / 日期区间查询核销明细。"""
    qs = list_writeoffs(
        direction=direction,
        client_id=client_id,
        supplier_id=supplier_id,
        target_type=target_type,
        target_id=target_id,
        status=status,
        start_date=start_date,
        end_date=end_date,
    )
    return _scope_writeoff_rows(request, qs)


@router.get(
    '/finance/writeoff/unsettled', response=List[UnsettledRowOut], summary='未结清单据'
)
def api_unsettled(
    request,
    direction: str,
    client_id: Optional[str] = None,
    supplier_id: Optional[str] = None,
):
    """贸易一体：出库/入库 + 期初未核。"""
    return unsettled_documents(
        direction=direction, client_id=client_id, supplier_id=supplier_id, user=request.auth
    )


@router.post('/finance/writeoff/auto', summary='自动核销')
def api_auto_writeoff(request, data: AutoWriteOffIn):
    """按单据日期由早到晚自动占用未结余额，并落核销记录。"""
    from core.erp.finance_model import Payment, Receipt
    from common.data_scope import assert_object_in_scope

    if data.receipt_id:
        if data.direction != 'receivable':
            raise HttpError(400, '应收核销只能关联收款单')
        receipt = Receipt.objects.filter(id=data.receipt_id, is_deleted=False).first()
        if not receipt:
            raise HttpError(404, '收款单不存在')
        assert_object_in_scope(receipt, request.auth, 'receipt')
    if data.payment_id:
        if data.direction != 'payable':
            raise HttpError(400, '应付核销只能关联付款单')
        payment = Payment.objects.filter(id=data.payment_id, is_deleted=False).first()
        if not payment:
            raise HttpError(404, '付款单不存在')
        assert_object_in_scope(payment, request.auth, 'payment')
    return auto_writeoff(
        direction=data.direction,
        amount=data.amount,
        writeoff_date=data.writeoff_date,
        client_id=data.client_id,
        supplier_id=data.supplier_id,
        receipt_id=data.receipt_id,
        payment_id=data.payment_id,
        operator=_operator(request),
        creator=getattr(request, 'auth', None),
        request=request,
    )


@router.post('/finance/writeoff/auto/preview', summary='自动核销预览')
def api_auto_writeoff_preview(request, data: AutoWriteOffPreviewIn):
    from core.erp.arap_service import preview_auto_allocation

    return preview_auto_allocation(
        direction=data.direction,
        amount=data.amount,
        client_id=data.client_id,
        supplier_id=data.supplier_id,
        user=request.auth,
    )


@router.post('/finance/advance/apply', summary='预收冲应收 / 预付冲应付')
def api_advance_apply(request, data: AdvanceApplyIn):
    from core.erp.arap_service import apply_advance
    from core.erp.purchase_model import PurchaseIn
    from core.erp.sales_model import SalesOut
    from common.data_scope import assert_object_in_scope
    from core.erp.arap_service import _visible_arap_scope

    client_id, supplier_id = data.client_id, data.supplier_id
    for item in data.applications:
        target_type = item.get('target_type')
        target_id = str(item.get('target_id') or '')
        if target_type == 'sales_out' and data.direction == 'receivable':
            doc = SalesOut.objects.filter(id=target_id, is_deleted=False).first()
            if not doc:
                raise HttpError(404, '销售出库单不存在')
            assert_object_in_scope(doc, request.auth, 'sales_out')
            if client_id and str(doc.client_id) != str(client_id):
                raise HttpError(400, '冲抵目标客户与所选客户不一致')
            client_id = client_id or str(doc.client_id)
        elif target_type == 'purchase_in' and data.direction == 'payable':
            doc = PurchaseIn.objects.filter(id=target_id, is_deleted=False).first()
            if not doc:
                raise HttpError(404, '采购入库单不存在')
            assert_object_in_scope(doc, request.auth, 'purchase_in')
            if supplier_id and str(doc.supplier_id) != str(supplier_id):
                raise HttpError(400, '冲抵目标供应商与所选供应商不一致')
            supplier_id = supplier_id or str(doc.supplier_id)
        elif target_type in ('sales_out', 'purchase_in'):
            raise HttpError(400, '冲抵方向与目标单据类型不一致')
        elif target_type == 'opening':
            if data.direction == 'receivable':
                if client_id and str(target_id) != str(client_id):
                    raise HttpError(400, '期初往来客户与所选客户不一致')
                client_id = client_id or target_id
            else:
                if supplier_id and str(target_id) != str(supplier_id):
                    raise HttpError(400, '期初往来供应商与所选供应商不一致')
                supplier_id = supplier_id or target_id

    scope = _visible_arap_scope(
        direction=data.direction, user=getattr(request, 'auth', None)
    )
    opening_partner_id = client_id if data.direction == 'receivable' else supplier_id
    if any(item.get('target_type') == 'opening' for item in data.applications):
        if scope is not None and str(opening_partner_id or '') not in scope['partner_ids']:
            raise HttpError(403, '无权访问该往来单位的期初余额')

    return apply_advance(
        direction=data.direction,
        apply_date=data.apply_date,
        applications=data.applications,
        client_id=client_id,
        supplier_id=supplier_id,
        advance_id=data.advance_id,
        operator=_operator(request),
        creator=getattr(request, 'auth', None),
        request=request,
    )


@router.post('/finance/advance/apply/{application_id}/reverse', summary='撤销预收预付冲抵')
def api_reverse_advance_application(request, application_id: str):
    from core.erp.arap_service import reverse_advance_application
    from core.erp.arap_model import AdvanceApplication
    from core.erp.purchase_model import PurchaseIn
    from core.erp.sales_model import SalesOut
    from common.data_scope import assert_object_in_scope

    # A batch can span multiple documents, so checking only its API permission
    # would let a user reverse another handler's AR/AP settlement.
    application = AdvanceApplication.objects.filter(
        id=application_id, is_deleted=False
    ).first()
    if not application:
        raise HttpError(404, '预收预付冲抵批次不存在')
    from core.erp.arap_service import _advance_in_scope

    for line in application.lines.select_related(
        'writeoff',
        'advance_balance__source_receipt',
        'advance_balance__source_payment',
        'advance_balance__sales_order',
        'advance_balance__purchase_order',
    ):
        writeoff = line.writeoff
        if writeoff.target_type == 'sales_out':
            doc = SalesOut.objects.filter(id=writeoff.target_id).first()
            if doc:
                assert_object_in_scope(doc, request.auth, 'sales_out')
        elif writeoff.target_type == 'purchase_in':
            doc = PurchaseIn.objects.filter(id=writeoff.target_id).first()
            if doc:
                assert_object_in_scope(doc, request.auth, 'purchase_in')
        if not _advance_in_scope(line.advance_balance, request.auth):
            raise HttpError(403, '无权访问该数据')

    return reverse_advance_application(
        application_id,
        operator=_operator(request),
        request=request,
    )


@router.get('/finance/advance', summary='预收预付余额列表')
def api_list_advances(
    request,
    direction: str,
    client_id: Optional[str] = None,
    supplier_id: Optional[str] = None,
):
    from core.erp.arap_service import list_advances

    return list_advances(
        direction=direction, client_id=client_id, supplier_id=supplier_id,
        only_open=True, user=request.auth,
    )


@router.get('/finance/statement', summary='往来对账单（未结明细）')
def api_statement(request, direction: str, partner_id: str):
    from core.erp.arap_service import statement_rows

    return statement_rows(direction=direction, partner_id=partner_id, user=request.auth)


@router.get('/finance/statement/export', summary='往来对账单导出 CSV')
def api_statement_export(request, direction: str, partner_id: str):
    import csv
    import io

    from core.erp.arap_service import statement_rows

    rows = statement_rows(direction=direction, partner_id=partner_id, user=request.auth)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(['类型', '单号', '日期', '原金额', '已结', '未结', '账龄天数'])
    for r in rows:
        writer.writerow(
            [
                r.get('item_type'),
                r.get('number'),
                r.get('biz_date') or '',
                r.get('original_amount'),
                r.get('settled_amount'),
                r.get('open_amount'),
                r.get('age_days') if r.get('age_days') is not None else '',
            ]
        )
    resp = HttpResponse('\ufeff' + buf.getvalue(), content_type='text/csv; charset=utf-8')
    resp['Content-Disposition'] = f'attachment; filename="statement-{partner_id}.csv"'
    return resp
