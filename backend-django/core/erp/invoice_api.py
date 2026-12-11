# -*- coding: utf-8 -*-
"""税务发票 API"""
from typing import List

from django.shortcuts import get_object_or_404
from ninja import Query, Router
from ninja.pagination import paginate

from common.fu_crud import retrieve
from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from common.business_exceptions import raise_business_error
from common.data_scope import apply_data_scope, assert_object_in_scope
from common.error_codes import ErrorCode
from core.erp.invoice_model import TaxInvoice, TaxInvoiceAttachment
from core.erp.invoice_ocr_service import recognize_invoice_file
from core.erp.invoice_verify_service import verify_invoice_with_bureau
from core.erp.invoice_schema import (
    InvoiceOcrRecognizeIn,
    InvoiceOcrRecognizeOut,
    TaxInvoiceAttachmentIn,
    TaxInvoiceAttachmentOut,
    TaxInvoiceCertifyIn,
    TaxInvoiceFilters,
    TaxInvoiceMatchIn,
    TaxInvoiceSchemaIn,
    TaxInvoiceSchemaOut,
    TaxInvoiceStatusIn,
)
from core.erp.invoice_service import (
    add_attachment,
    certify_invoice,
    create_invoice,
    match_invoice,
    update_invoice,
    update_invoice_status,
    vat_summary,
)

router = Router()


def _scoped_invoice(request, invoice_id: str, *, prefetch: bool = False) -> TaxInvoice:
    """S111 审计#34：取税票并强制对象级数据范围。

    此前全部按 ID 直取，拿到 invoice_id 即可越权读/改/认证/删除。
    """
    qs = TaxInvoice.objects.all()
    if prefetch:
        qs = qs.prefetch_related('items', 'attachments').select_related(
            'client', 'supplier', 'sales_out', 'purchase_in'
        )
    invoice = get_object_or_404(qs, id=invoice_id)
    assert_object_in_scope(invoice, request.auth, 'tax_invoice')
    return invoice


@router.post('/tax-invoice', response=TaxInvoiceSchemaOut, summary='创建税务发票')
def api_create_invoice(request, data: TaxInvoiceSchemaIn):
    payload = data.dict()
    return create_invoice(payload, creator=request.auth)


# ⚠️ ninja 的路由按「路径键首次插入顺序」解析：同前缀的静态路由（/summary、
# /by-doc）必须先于任何 /{invoice_id} 路由注册，否则被参数路由吞掉返回
# 404（潜伏 bug：PUT /{invoice_id} 在文件里靠前，导致 summary/by-doc 一直
# 匹配到详情路由）。S111 修复时把这两个挪到最前。
@router.get('/tax-invoice/summary', summary='增值税申报底稿')
def api_vat_summary(request, period: str = Query(...)):
    return vat_summary(period)


@router.get('/tax-invoice/by-doc', response=List[TaxInvoiceSchemaOut], summary='按出入库反查发票')
def api_invoice_by_doc(
    request,
    purchase_in_id: str = Query(None),
    sales_out_id: str = Query(None),
):
    qs = TaxInvoice.objects.filter(is_deleted=False)
    if purchase_in_id:
        qs = qs.filter(purchase_in_id=purchase_in_id)
    elif sales_out_id:
        qs = qs.filter(sales_out_id=sales_out_id)
    else:
        return []
    # S111：反查同样受对象级范围约束
    qs = apply_data_scope(qs, request.auth, 'tax_invoice')
    return list(qs.exclude(status='void').order_by('-invoice_date')[:20])


@router.put('/tax-invoice/{invoice_id}', response=TaxInvoiceSchemaOut, summary='更新税务发票')
def api_update_invoice(request, invoice_id: str, data: TaxInvoiceSchemaIn):
    invoice = _scoped_invoice(request, invoice_id)
    return update_invoice(invoice, data.dict())


@router.get('/tax-invoice', response=List[TaxInvoiceSchemaOut], summary='税务发票列表')
@paginate(MyPagination)
def api_list_invoice(request, filters: TaxInvoiceFilters = Query(...)):
    # S111：列表按数据范围过滤（与销售/采购单列表同一模式）
    query_set = retrieve(request, TaxInvoice, filters)
    query_set = apply_data_scope(query_set, request.auth, 'tax_invoice')
    return query_set.prefetch_related('items', 'attachments').select_related(
        'client', 'supplier', 'sales_out', 'purchase_in'
    )


@router.get('/tax-invoice/{invoice_id}', response=TaxInvoiceSchemaOut, summary='税务发票详情')
def api_get_invoice(request, invoice_id: str):
    return _scoped_invoice(request, invoice_id, prefetch=True)


@router.put('/tax-invoice/{invoice_id}/status', summary='更新发票状态')
def api_update_invoice_status(request, invoice_id: str, data: TaxInvoiceStatusIn):
    invoice = _scoped_invoice(request, invoice_id)
    update_invoice_status(invoice, data.status, data.remark or '')
    return response_success(f'发票状态已更新为: {invoice.get_status_display()}')


@router.post('/tax-invoice/{invoice_id}/match', summary='票单勾稽')
def api_match_invoice(request, invoice_id: str, data: TaxInvoiceMatchIn):
    invoice = _scoped_invoice(request, invoice_id)
    return match_invoice(invoice, force=bool(data.force))


@router.post('/tax-invoice/{invoice_id}/certify', response=TaxInvoiceSchemaOut, summary='进项认证')
def api_certify_invoice(request, invoice_id: str, data: TaxInvoiceCertifyIn):
    invoice = _scoped_invoice(request, invoice_id)
    return certify_invoice(invoice, data.certify_period)


@router.delete('/tax-invoice/{invoice_id}', summary='删除税务发票')
def api_delete_invoice(request, invoice_id: str):
    invoice = _scoped_invoice(request, invoice_id)
    if invoice.status in {'issued', 'registered', 'matched', 'certified'}:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已登记发票请先作废再删除')
    # S111：不再走 fu_crud.delete——它把模型实例直接当响应返回，路由没声明
    # response schema，JSON 序列化直接炸（潜伏 bug，测试首次触达暴露）
    invoice.delete()
    return response_success('发票已删除')


@router.get(
    '/tax-invoice/{invoice_id}/attachments',
    response=List[TaxInvoiceAttachmentOut],
    summary='发票附件列表',
)
def api_list_attachments(request, invoice_id: str):
    invoice = _scoped_invoice(request, invoice_id)
    return [
        TaxInvoiceAttachmentOut(
            id=att.id,
            file=att.file,
            name=att.name,
            file_ext=att.file_ext,
            mime_type=att.mime_type,
            sort=att.sort or 0,
        )
        for att in invoice.attachments.all()
    ]


@router.post(
    '/tax-invoice/{invoice_id}/attachments',
    response=TaxInvoiceAttachmentOut,
    summary='添加发票附件',
)
def api_add_attachment(request, invoice_id: str, data: TaxInvoiceAttachmentIn):
    invoice = _scoped_invoice(request, invoice_id)
    att = add_attachment(
        invoice,
        file_id=data.file_id,
        name=data.name,
        sort=data.sort,
        creator=request.auth,
    )
    return TaxInvoiceAttachmentOut(
        id=att.id,
        file=att.file,
        name=att.name,
        file_ext=att.file_ext,
        mime_type=att.mime_type,
        sort=att.sort or 0,
    )


@router.delete('/tax-invoice/{invoice_id}/attachments/{attachment_id}', summary='删除发票附件')
def api_delete_attachment(request, invoice_id: str, attachment_id: str):
    # S111：附件随发票走对象级范围（附件本身没有归属字段）
    _scoped_invoice(request, invoice_id)
    att = get_object_or_404(TaxInvoiceAttachment, id=attachment_id, invoice_id=invoice_id)
    att.delete()
    return response_success('附件已删除')


@router.post(
    '/tax-invoice/ocr/recognize',
    response=InvoiceOcrRecognizeOut,
    summary='识别发票附件（PDF文本/RapidOCR）',
)
def api_recognize_invoice(request, data: InvoiceOcrRecognizeIn):
    result = recognize_invoice_file(data.file_id)
    return InvoiceOcrRecognizeOut(**result)


@router.post('/tax-invoice/{invoice_id}/verify', summary='税局查验（独立开关，默认关闭）')
def api_verify_invoice(request, invoice_id: str):
    """
    FIN-P0-08：真实调用可配置的税局查验网关并回写结果。
    未开启开关 / 未配置网关地址时返回明确原因，不再是"打开开关也必定报错"的死桩。
    """
    invoice = _scoped_invoice(request, invoice_id)
    return verify_invoice_with_bureau(invoice)
