# -*- coding: utf-8 -*-
"""S12：质检 API"""
from datetime import date
from decimal import Decimal
from typing import List, Optional

from django.shortcuts import get_object_or_404
from ninja import Router, Schema

from common.fu_schema import response_success
from core.erp.qc_model import QcAqlPlan, QcOrder
from core.erp.qc_service import (
    cancel_qc_order,
    create_qc_order,
    defect_rate_stats,
    get_gate_config,
    judge_qc_order,
    resolve_aql_plan,
    trace_quality,
    update_gate_config,
)

router = Router()


class QcItemIn(Schema):
    """检验项明细入参"""
    item_name: str
    standard_value: Optional[str] = None
    actual_value: Optional[str] = None
    result: str = 'pass'
    defect_qty: Decimal = Decimal('0')
    seq: Optional[int] = None
    remark: Optional[str] = None


class QcOrderIn(Schema):
    number: Optional[str] = None
    qc_type: str
    product_id: str
    inspect_qty: Decimal
    scheme: str = 'full'
    sample_qty: Optional[Decimal] = None
    supplier_id: Optional[str] = None
    work_order_id: Optional[str] = None
    work_order_op_id: Optional[str] = None
    purchase_in_id: Optional[str] = None
    purchase_in_number: Optional[str] = None
    batch_no: Optional[str] = None
    aql_plan_id: Optional[str] = None
    remark: Optional[str] = None
    lines: Optional[List[QcItemIn]] = None


class DefectIn(Schema):
    defect_code: str
    defect_reason: str
    quantity: Decimal = Decimal('0')


class JudgeIn(Schema):
    judgment: str
    pass_qty: Optional[Decimal] = None
    fail_qty: Optional[Decimal] = None
    defect_code: Optional[str] = None
    defect_reason: Optional[str] = None
    defects: Optional[List[DefectIn]] = None
    lines: Optional[List[QcItemIn]] = None
    remark: Optional[str] = None


class GateConfigIn(Schema):
    block_complete_on_fail: Optional[bool] = None
    require_ipqc_before_report: Optional[bool] = None
    require_fqc_before_complete: Optional[bool] = None
    remark: Optional[str] = None


def _qc_out(o: QcOrder) -> dict:
    return {
        'id': str(o.id),
        'number': o.number,
        'qc_type': o.qc_type,
        'qc_type_display': o.get_qc_type_display(),
        'scheme': o.scheme,
        'scheme_display': o.get_scheme_display(),
        'sample_qty': o.sample_qty,
        'inspect_qty': o.inspect_qty,
        'pass_qty': o.pass_qty,
        'fail_qty': o.fail_qty,
        'product_id': str(o.product_id),
        'product_number': o.product.number if o.product_id else None,
        'product_name': o.product.name if o.product_id else None,
        'supplier_id': str(o.supplier_id) if o.supplier_id else None,
        'supplier_name': o.supplier.name if o.supplier_id else None,
        'work_order_id': str(o.work_order_id) if o.work_order_id else None,
        'work_order_number': o.work_order.number if o.work_order_id else None,
        'work_order_op_id': str(o.work_order_op_id) if o.work_order_op_id else None,
        'op_name': o.work_order_op.name if o.work_order_op_id else None,
        'purchase_in_number': o.purchase_in_number,
        'batch_no': o.batch_no,
        'aql_plan_id': str(o.aql_plan_id) if o.aql_plan_id else None,
        'aql_plan_name': o.aql_plan.name if o.aql_plan_id else None,
        'purchase_return_id': o.purchase_return_id,
        'purchase_return_number': o.purchase_return_number,
        'status': o.status,
        'status_display': o.get_status_display(),
        'judgment': o.judgment,
        'judgment_display': o.get_judgment_display(),
        'defect_code': o.defect_code,
        'defect_reason': o.defect_reason,
        'inspect_date': o.inspect_date,
        'judge_date': o.judge_date,
        'remark': o.remark,
        'lines': [
            {
                'id': str(line.id),
                'seq': line.seq,
                'item_name': line.item_name,
                'standard_value': line.standard_value,
                'actual_value': line.actual_value,
                'result': line.result,
                'result_display': line.get_result_display(),
                'defect_qty': line.defect_qty,
                'remark': line.remark,
            }
            for line in o.lines.all()
        ],
    }


class AqlPlanIn(Schema):
    number: Optional[str] = None
    name: str
    lot_size_min: Decimal = Decimal('1')
    lot_size_max: Decimal = Decimal('999999')
    sample_size: Decimal = Decimal('1')
    accept_number: int = 0
    reject_number: int = 1
    aql_value: Decimal = Decimal('1')
    is_active: bool = True
    remark: Optional[str] = None


def _aql_out(p: QcAqlPlan) -> dict:
    return {
        'id': str(p.id),
        'number': p.number,
        'name': p.name,
        'lot_size_min': p.lot_size_min,
        'lot_size_max': p.lot_size_max,
        'sample_size': p.sample_size,
        'accept_number': p.accept_number,
        'reject_number': p.reject_number,
        'aql_value': p.aql_value,
        'is_active': p.is_active,
        'remark': p.remark,
    }


@router.get('/qc', summary='检验单列表')
def list_qc(
    request,
    qc_type: Optional[str] = None,
    status: Optional[str] = None,
    work_order_id: Optional[str] = None,
):
    qs = QcOrder.objects.select_related(
        'product', 'supplier', 'work_order', 'work_order_op'
    ).prefetch_related('lines').filter(is_deleted=False)
    if qc_type:
        qs = qs.filter(qc_type=qc_type)
    if status:
        qs = qs.filter(status=status)
    if work_order_id:
        qs = qs.filter(work_order_id=work_order_id)
    return [_qc_out(o) for o in qs[:200]]


@router.get('/qc/gate-config', summary='质检门禁配置')
def api_get_gate(request):
    cfg = get_gate_config()
    return {
        'id': str(cfg.id),
        'block_complete_on_fail': cfg.block_complete_on_fail,
        'require_ipqc_before_report': cfg.require_ipqc_before_report,
        'require_fqc_before_complete': cfg.require_fqc_before_complete,
        'remark': cfg.remark,
    }


@router.put('/qc/gate-config', summary='更新质检门禁')
def api_put_gate(request, data: GateConfigIn):
    cfg = update_gate_config(
        block_complete_on_fail=data.block_complete_on_fail,
        require_ipqc_before_report=data.require_ipqc_before_report,
        require_fqc_before_complete=data.require_fqc_before_complete,
        remark=data.remark,
    )
    return {
        'id': str(cfg.id),
        'block_complete_on_fail': cfg.block_complete_on_fail,
        'require_ipqc_before_report': cfg.require_ipqc_before_report,
        'require_fqc_before_complete': cfg.require_fqc_before_complete,
        'remark': cfg.remark,
    }


@router.get('/qc/defect-stats', summary='不良率统计')
def api_defect_stats(request, group_by: str = 'product', qc_type: Optional[str] = None):
    return defect_rate_stats(group_by=group_by, qc_type=qc_type)


@router.get('/qc/trace', summary='质量追溯')
def api_trace(
    request,
    batch_no: Optional[str] = None,
    work_order_id: Optional[str] = None,
    work_order_number: Optional[str] = None,
    supplier_id: Optional[str] = None,
):
    return trace_quality(
        batch_no=batch_no,
        work_order_id=work_order_id,
        work_order_number=work_order_number,
        supplier_id=supplier_id,
    )


@router.get('/qc/aql-plan', summary='AQL 方案列表')
def api_list_aql(request):
    return [_aql_out(p) for p in QcAqlPlan.objects.filter(is_deleted=False).order_by('lot_size_min')]


@router.post('/qc/aql-plan', summary='创建 AQL 方案')
def api_create_aql(request, data: AqlPlanIn):
    p = QcAqlPlan.objects.create(
        number=data.number or QcAqlPlan.get_number(),
        name=data.name,
        lot_size_min=data.lot_size_min,
        lot_size_max=data.lot_size_max,
        sample_size=data.sample_size,
        accept_number=data.accept_number,
        reject_number=data.reject_number,
        aql_value=data.aql_value,
        is_active=data.is_active,
        remark=data.remark,
    )
    return _aql_out(p)


@router.put('/qc/aql-plan/{plan_id}', summary='更新 AQL 方案')
def api_update_aql(request, plan_id: str, data: AqlPlanIn):
    p = get_object_or_404(QcAqlPlan, id=plan_id, is_deleted=False)
    p.name = data.name
    p.lot_size_min = data.lot_size_min
    p.lot_size_max = data.lot_size_max
    p.sample_size = data.sample_size
    p.accept_number = data.accept_number
    p.reject_number = data.reject_number
    p.aql_value = data.aql_value
    p.is_active = data.is_active
    p.remark = data.remark
    if data.number:
        p.number = data.number
    p.save()
    return _aql_out(p)


@router.get('/qc/aql-plan/resolve', summary='按批量匹配 AQL')
def api_resolve_aql(request, inspect_qty: Decimal, aql_plan_id: Optional[str] = None):
    p = resolve_aql_plan(inspect_qty, aql_plan_id)
    return _aql_out(p) if p else None


@router.get('/qc/{qc_id}', summary='检验单详情')
def get_qc(request, qc_id: str):
    o = get_object_or_404(
        QcOrder.objects.select_related('product', 'supplier', 'work_order', 'work_order_op'),
        id=qc_id,
        is_deleted=False,
    )
    data = _qc_out(o)
    data['defects'] = [
        {
            'defect_code': d.defect_code,
            'defect_reason': d.defect_reason,
            'quantity': d.quantity,
        }
        for d in o.defects.all()
    ]
    return data


@router.post('/qc', summary='创建检验单')
def api_create_qc(request, data: QcOrderIn):
    order = create_qc_order(
        qc_type=data.qc_type,
        product_id=data.product_id,
        inspect_qty=data.inspect_qty,
        scheme=data.scheme,
        sample_qty=data.sample_qty,
        supplier_id=data.supplier_id,
        work_order_id=data.work_order_id,
        work_order_op_id=data.work_order_op_id,
        purchase_in_id=data.purchase_in_id,
        purchase_in_number=data.purchase_in_number,
        batch_no=data.batch_no,
        aql_plan_id=data.aql_plan_id,
        remark=data.remark,
        number=data.number,
        lines=[line.dict() for line in data.lines] if data.lines else None,
        user=getattr(request, 'auth', None),
    )
    order = QcOrder.objects.select_related(
        'product', 'supplier', 'work_order', 'work_order_op', 'aql_plan'
    ).get(id=order.id)
    return _qc_out(order)


@router.post('/qc/{qc_id}/judge', summary='判定检验单')
def api_judge_qc(request, qc_id: str, data: JudgeIn):
    order = get_object_or_404(QcOrder, id=qc_id, is_deleted=False)
    order = judge_qc_order(
        order,
        judgment=data.judgment,
        pass_qty=data.pass_qty,
        fail_qty=data.fail_qty,
        defect_code=data.defect_code,
        defect_reason=data.defect_reason,
        defects=[d.dict() for d in data.defects] if data.defects else None,
        lines=[line.dict() for line in data.lines] if data.lines else None,
        remark=data.remark,
    )
    order = QcOrder.objects.select_related(
        'product', 'supplier', 'work_order', 'work_order_op'
    ).get(id=order.id)
    return _qc_out(order)


@router.post('/qc/{qc_id}/cancel', summary='取消检验单')
def api_cancel_qc(request, qc_id: str):
    order = get_object_or_404(QcOrder, id=qc_id, is_deleted=False)
    cancel_qc_order(order)
    return response_success(msg='已取消')
