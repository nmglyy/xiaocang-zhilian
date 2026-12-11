# -*- coding: utf-8 -*-
"""S9：条码规则 / 生成打印 / 扫码领料 API"""
from datetime import date
from decimal import Decimal
from typing import List, Optional

from django.shortcuts import get_object_or_404
from ninja import Router, Schema

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from common.fu_schema import response_success
from core.erp.barcode_model import BarcodeRule, BatchBarcode, WorkOrderBarcode
from core.erp.barcode_service import (
    build_scan_issue_preview,
    build_scan_report_preview,
    ensure_default_barcode_rules,
    generate_batch_barcode,
    generate_work_order_barcodes,
    list_work_order_barcodes,
    mark_barcodes_printed,
    mark_batch_barcodes_printed,
    match_material_line,
    resolve_barcode,
    scan_issue_materials,
    scan_report_work_order_op,
)
from core.erp.goods_model import Batch
from core.erp.manufacture_model import WorkOrder
from core.erp.manufacture_schema import WorkOrderDetailSchema

router = Router()


class BarcodeRuleSchemaIn(Schema):
    number: Optional[str] = None
    name: str
    object_type: str
    prefix: str = ''
    pattern: str = '{prefix}{number}'
    is_active: bool = True
    is_default: bool = False
    remark: Optional[str] = None


class BarcodeRuleSchemaOut(Schema):
    id: Optional[str] = None
    number: str
    name: str
    object_type: str
    object_type_display: Optional[str] = None
    prefix: str = ''
    pattern: str
    is_active: bool = True
    is_default: bool = False
    remark: Optional[str] = None


class WorkOrderBarcodeSchemaOut(Schema):
    id: Optional[str] = None
    code: str
    object_type: str
    object_type_display: Optional[str] = None
    work_order_id: Optional[str] = None
    work_order_number: Optional[str] = None
    work_order_op_id: Optional[str] = None
    op_seq: Optional[int] = None
    op_name: Optional[str] = None
    print_count: int = 0
    last_printed_at: Optional[str] = None
    is_active: bool = True


class BarcodeResolveSchemaIn(Schema):
    code: str


class BarcodePrintSchemaIn(Schema):
    barcode_ids: List[str]


class ScanIssueLineSchemaIn(Schema):
    material_id: str
    quantity: Decimal
    actual_material_id: Optional[str] = None


class ScanIssueSchemaIn(Schema):
    lines: List[ScanIssueLineSchemaIn]
    issue_date: Optional[date] = None
    remark: Optional[str] = None


class ScanMatchSchemaIn(Schema):
    material_code: str


def _rule_out(obj: BarcodeRule) -> dict:
    return {
        'id': str(obj.id),
        'number': obj.number,
        'name': obj.name,
        'object_type': obj.object_type,
        'object_type_display': dict(BarcodeRule.OBJECT_TYPE_CHOICES).get(
            obj.object_type, obj.object_type
        ),
        'prefix': obj.prefix,
        'pattern': obj.pattern,
        'is_active': obj.is_active,
        'is_default': obj.is_default,
        'remark': obj.remark,
    }


def _bc_out(obj: WorkOrderBarcode) -> dict:
    return {
        'id': str(obj.id),
        'code': obj.code,
        'object_type': obj.object_type,
        'object_type_display': dict(WorkOrderBarcode.OBJECT_TYPE_CHOICES).get(
            obj.object_type, obj.object_type
        ),
        'work_order_id': str(obj.work_order_id),
        'work_order_number': getattr(obj.work_order, 'number', None),
        'work_order_op_id': str(obj.work_order_op_id) if obj.work_order_op_id else None,
        'op_seq': getattr(obj.work_order_op, 'seq', None) if obj.work_order_op_id else None,
        'op_name': getattr(obj.work_order_op, 'name', None) if obj.work_order_op_id else None,
        'print_count': obj.print_count,
        'last_printed_at': obj.last_printed_at.isoformat() if obj.last_printed_at else None,
        'is_active': obj.is_active,
    }


@router.get('/barcode-rule', response=List[BarcodeRuleSchemaOut], summary='条码规则列表')
def list_barcode_rules(request):
    ensure_default_barcode_rules()
    return [_rule_out(x) for x in BarcodeRule.objects.order_by('object_type', 'number')]


@router.post('/barcode-rule', response=BarcodeRuleSchemaOut, summary='创建条码规则')
def create_barcode_rule(request, data: BarcodeRuleSchemaIn):
    if data.object_type not in dict(BarcodeRule.OBJECT_TYPE_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '对象类型无效')
    if data.is_default:
        BarcodeRule.objects.filter(object_type=data.object_type, is_default=True).update(
            is_default=False
        )
    obj = BarcodeRule(
        number=data.number or BarcodeRule.get_number(),
        name=data.name,
        object_type=data.object_type,
        prefix=data.prefix or '',
        pattern=data.pattern or '{prefix}{number}',
        is_active=data.is_active,
        is_default=data.is_default,
        remark=data.remark,
    )
    obj.sys_creator = request.auth
    obj.save()
    return _rule_out(obj)


@router.put('/barcode-rule/{rule_id}', response=BarcodeRuleSchemaOut, summary='更新条码规则')
def update_barcode_rule(request, rule_id: str, data: BarcodeRuleSchemaIn):
    obj = get_object_or_404(BarcodeRule, id=rule_id)
    if data.is_default:
        BarcodeRule.objects.filter(object_type=data.object_type, is_default=True).exclude(
            id=rule_id
        ).update(is_default=False)
    obj.name = data.name
    obj.object_type = data.object_type
    obj.prefix = data.prefix or ''
    obj.pattern = data.pattern
    obj.is_active = data.is_active
    obj.is_default = data.is_default
    obj.remark = data.remark
    if data.number:
        obj.number = data.number
    obj.save()
    return _rule_out(obj)


@router.delete('/barcode-rule/{rule_id}', summary='删除条码规则')
def delete_barcode_rule(request, rule_id: str):
    obj = get_object_or_404(BarcodeRule, id=rule_id)
    obj.delete()
    return response_success('已删除')


@router.post(
    '/work-order/{wo_id}/barcodes/generate',
    response=List[WorkOrderBarcodeSchemaOut],
    summary='生成工单/工序条码',
)
def api_generate_barcodes(request, wo_id: str, force: bool = False):
    wo = get_object_or_404(WorkOrder, id=wo_id)
    rows = generate_work_order_barcodes(wo, force=force)
    return [
        _bc_out(x)
        for x in WorkOrderBarcode.objects.filter(id__in=[r.id for r in rows]).select_related(
            'work_order', 'work_order_op'
        )
    ]


@router.get(
    '/work-order/{wo_id}/barcodes',
    response=List[WorkOrderBarcodeSchemaOut],
    summary='工单条码列表',
)
def api_list_barcodes(request, wo_id: str):
    wo = get_object_or_404(WorkOrder, id=wo_id)
    return [_bc_out(x) for x in list_work_order_barcodes(wo)]


@router.post('/barcode/print', summary='记录条码打印')
def api_print_barcodes(request, data: BarcodePrintSchemaIn):
    count = mark_barcodes_printed(data.barcode_ids)
    return {'printed': count}


@router.post('/barcode/resolve', summary='扫码解析')
def api_resolve_barcode(request, data: BarcodeResolveSchemaIn):
    return resolve_barcode(data.code)


@router.get('/work-order/{wo_id}/scan-issue-preview', summary='扫码领料预览')
def api_scan_issue_preview(request, wo_id: str):
    wo = get_object_or_404(
        WorkOrder.objects.select_related('product').prefetch_related(
            'materials__material', 'materials__unit'
        ),
        id=wo_id,
    )
    return build_scan_issue_preview(wo)


@router.post('/work-order/{wo_id}/scan-issue/match', summary='扫物料匹配用料行')
def api_scan_match_material(request, wo_id: str, data: ScanMatchSchemaIn):
    wo = get_object_or_404(
        WorkOrder.objects.select_related('product').prefetch_related(
            'materials__material', 'materials__unit'
        ),
        id=wo_id,
    )
    preview = build_scan_issue_preview(wo)
    line = match_material_line(preview, data.material_code)
    if not line:
        raise_business_error(
            ErrorCode.COMMON_NOT_FOUND,
            f'物料条码未匹配工单用料：{data.material_code}',
            status_code=404,
        )
    return line


@router.post(
    '/work-order/{wo_id}/scan-issue',
    response=WorkOrderDetailSchema,
    summary='扫码确认领料',
)
def api_scan_issue(request, wo_id: str, data: ScanIssueSchemaIn):
    wo = get_object_or_404(WorkOrder, id=wo_id)
    scan_issue_materials(
        wo,
        [x.dict() for x in data.lines],
        issue_date=data.issue_date,
        remark=data.remark,
    )
    from core.erp.manufacture_api import _work_order_detail

    return _work_order_detail(wo.id)


class ScanReportSchemaIn(Schema):
    op_id: str
    good_qty: Decimal = Decimal('0')
    scrap_qty: Decimal = Decimal('0')
    labor_hours: Decimal = Decimal('0')
    operator_name: Optional[str] = None
    remark: Optional[str] = None


def _batch_bc_out(obj: BatchBarcode) -> dict:
    return {
        'id': str(obj.id),
        'code': obj.code,
        'batch_id': str(obj.batch_id),
        'batch_number': getattr(obj.batch, 'number', None),
        'goods_id': str(obj.goods_id),
        'goods_number': getattr(obj.goods, 'number', None),
        'goods_name': getattr(obj.goods, 'name', None),
        'warehouse_id': str(obj.warehouse_id),
        'print_count': obj.print_count,
        'last_printed_at': obj.last_printed_at.isoformat() if obj.last_printed_at else None,
        'is_active': obj.is_active,
    }


@router.post('/batch/{batch_id}/barcodes/generate', summary='生成批次条码')
def api_generate_batch_barcode(request, batch_id: str, force: bool = False):
    batch = get_object_or_404(Batch, id=batch_id)
    bc = generate_batch_barcode(batch, force=force)
    bc = BatchBarcode.objects.select_related('batch', 'goods', 'warehouse').get(id=bc.id)
    return _batch_bc_out(bc)


@router.get('/batch/{batch_id}/barcodes', summary='批次条码列表')
def api_list_batch_barcodes(request, batch_id: str):
    qs = BatchBarcode.objects.filter(batch_id=batch_id, is_active=True).select_related(
        'batch', 'goods', 'warehouse'
    )
    return [_batch_bc_out(x) for x in qs]


@router.get('/batch-barcode', summary='批次条码检索')
def api_search_batch_barcodes(
    request, goods_id: Optional[str] = None, warehouse_id: Optional[str] = None
):
    qs = BatchBarcode.objects.filter(is_active=True).select_related('batch', 'goods', 'warehouse')
    if goods_id:
        qs = qs.filter(goods_id=goods_id)
    if warehouse_id:
        qs = qs.filter(warehouse_id=warehouse_id)
    return [_batch_bc_out(x) for x in qs.order_by('-sys_create_datetime')[:200]]


@router.post('/batch-barcode/print', summary='记录批次条码打印')
def api_print_batch_barcodes(request, data: BarcodePrintSchemaIn):
    return {'printed': mark_batch_barcodes_printed(data.barcode_ids)}


@router.get('/work-order/{wo_id}/scan-report-preview', summary='扫码报工预览')
def api_scan_report_preview(request, wo_id: str, op_id: Optional[str] = None):
    wo = get_object_or_404(
        WorkOrder.objects.select_related('product').prefetch_related('ops__work_center'),
        id=wo_id,
    )
    return build_scan_report_preview(wo, op_id=op_id)


@router.post('/work-order/{wo_id}/scan-report', summary='扫码确认报工')
def api_scan_report(request, wo_id: str, data: ScanReportSchemaIn):
    wo = get_object_or_404(WorkOrder, id=wo_id)
    report = scan_report_work_order_op(
        wo,
        op_id=data.op_id,
        good_qty=data.good_qty,
        scrap_qty=data.scrap_qty,
        labor_hours=data.labor_hours,
        operator_name=data.operator_name,
        remark=data.remark,
    )
    return {
        'id': str(report.id),
        'number': report.number,
        'work_order_id': str(report.work_order_id),
        'op_id': str(report.work_order_op_id),
        'good_qty': report.good_qty,
        'scrap_qty': report.scrap_qty,
        'labor_hours': report.labor_hours,
    }
