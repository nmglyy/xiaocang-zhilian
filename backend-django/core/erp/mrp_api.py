# -*- coding: utf-8 -*-
"""S10：需求 / MPS / MRP / LRP API"""
from datetime import date
from decimal import Decimal
from typing import List, Optional

from django.db import transaction
from django.shortcuts import get_object_or_404
from ninja import Router, Schema

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from common.fu_schema import response_success
from core.erp.mrp_model import DemandSource, MpsPlan, MpsPlanLine, MrpException, MrpRun, MrpSuggestion
from core.erp.mrp_service import (
    batch_handle_exceptions,
    release_mrp_suggestions,
    run_mrp,
    sync_sales_order_demands,
)

router = Router()


# ---------- schemas ----------

class DemandSourceIn(Schema):
    number: Optional[str] = None
    source_type: str = 'manual'
    product_id: str
    quantity: Decimal
    due_date: date
    warehouse_id: Optional[str] = None
    source_id: Optional[str] = None
    source_number: Optional[str] = None
    remark: Optional[str] = None


class DemandSourceOut(Schema):
    id: Optional[str] = None
    number: str
    source_type: str
    source_type_display: Optional[str] = None
    product_id: Optional[str] = None
    product_number: Optional[str] = None
    product_name: Optional[str] = None
    quantity: Decimal
    due_date: Optional[date] = None
    warehouse_id: Optional[str] = None
    source_number: Optional[str] = None
    status: str
    status_display: Optional[str] = None
    remark: Optional[str] = None


class MpsLineIn(Schema):
    product_id: str
    period_start: date
    period_end: date
    quantity: Decimal
    is_locked: bool = False
    remark: Optional[str] = None


class MpsPlanIn(Schema):
    number: Optional[str] = None
    name: str
    period_type: str = 'week'
    start_date: date
    end_date: date
    is_active: bool = True
    remark: Optional[str] = None
    lines: List[MpsLineIn] = []


class MpsLineOut(Schema):
    id: Optional[str] = None
    product_id: Optional[str] = None
    product_number: Optional[str] = None
    product_name: Optional[str] = None
    period_start: Optional[date] = None
    period_end: Optional[date] = None
    quantity: Decimal
    is_locked: bool = False
    remark: Optional[str] = None


class MpsPlanOut(Schema):
    id: Optional[str] = None
    number: str
    name: str
    period_type: str
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    is_active: bool = True
    remark: Optional[str] = None
    lines: List[MpsLineOut] = []


class MrpRunIn(Schema):
    run_type: str = 'mrp'
    horizon_start: Optional[date] = None
    horizon_end: Optional[date] = None
    mps_plan_id: Optional[str] = None
    sales_order_id: Optional[str] = None
    is_simulate: bool = False
    sync_so: bool = True
    remark: Optional[str] = None


class MrpSuggestionOut(Schema):
    id: Optional[str] = None
    suggest_type: str
    suggest_type_display: Optional[str] = None
    product_id: Optional[str] = None
    product_number: Optional[str] = None
    product_name: Optional[str] = None
    quantity: Decimal
    due_date: Optional[date] = None
    start_date: Optional[date] = None
    gross_qty: Decimal = Decimal('0')
    on_hand_qty: Decimal = Decimal('0')
    supply_qty: Decimal = Decimal('0')
    net_qty: Decimal = Decimal('0')
    level: int = 0
    status: str
    status_display: Optional[str] = None
    released_doc_number: Optional[str] = None
    source_sales_order_number: Optional[str] = None


class MrpExceptionOut(Schema):
    id: Optional[str] = None
    product_number: Optional[str] = None
    product_name: Optional[str] = None
    severity: str
    action: str
    action_display: Optional[str] = None
    message: str
    due_date: Optional[date] = None
    quantity: Decimal = Decimal('0')
    status: str


class MrpRunOut(Schema):
    id: Optional[str] = None
    number: str
    run_type: str
    run_type_display: Optional[str] = None
    status: str
    run_date: Optional[date] = None
    is_simulate: bool = False
    demand_count: int = 0
    suggestion_count: int = 0
    exception_count: int = 0
    sales_order_number: Optional[str] = None
    remark: Optional[str] = None
    suggestions: List[MrpSuggestionOut] = []
    exceptions: List[MrpExceptionOut] = []


class MrpReleaseIn(Schema):
    suggestion_ids: List[str]
    warehouse_id: Optional[str] = None


class ExceptionHandleIn(Schema):
    exception_ids: List[str]
    status: str = 'done'


def _demand_out(obj: DemandSource) -> dict:
    return {
        'id': str(obj.id),
        'number': obj.number,
        'source_type': obj.source_type,
        'source_type_display': dict(DemandSource.SOURCE_TYPE_CHOICES).get(
            obj.source_type, obj.source_type
        ),
        'product_id': str(obj.product_id),
        'product_number': getattr(obj.product, 'number', None),
        'product_name': getattr(obj.product, 'name', None),
        'quantity': obj.quantity,
        'due_date': obj.due_date,
        'warehouse_id': str(obj.warehouse_id) if obj.warehouse_id else None,
        'source_number': obj.source_number,
        'status': obj.status,
        'status_display': dict(DemandSource.STATUS_CHOICES).get(obj.status, obj.status),
        'remark': obj.remark,
    }


def _mps_out(obj: MpsPlan) -> dict:
    lines = []
    for line in obj.lines.select_related('product').all():
        lines.append(
            {
                'id': str(line.id),
                'product_id': str(line.product_id),
                'product_number': getattr(line.product, 'number', None),
                'product_name': getattr(line.product, 'name', None),
                'period_start': line.period_start,
                'period_end': line.period_end,
                'quantity': line.quantity,
                'is_locked': line.is_locked,
                'remark': line.remark,
            }
        )
    return {
        'id': str(obj.id),
        'number': obj.number,
        'name': obj.name,
        'period_type': obj.period_type,
        'start_date': obj.start_date,
        'end_date': obj.end_date,
        'is_active': obj.is_active,
        'remark': obj.remark,
        'lines': lines,
    }


def _sug_out(obj: MrpSuggestion) -> dict:
    return {
        'id': str(obj.id),
        'suggest_type': obj.suggest_type,
        'suggest_type_display': dict(MrpSuggestion.SUGGEST_TYPE_CHOICES).get(
            obj.suggest_type, obj.suggest_type
        ),
        'product_id': str(obj.product_id),
        'product_number': getattr(obj.product, 'number', None),
        'product_name': getattr(obj.product, 'name', None),
        'quantity': obj.quantity,
        'due_date': obj.due_date,
        'start_date': obj.start_date,
        'gross_qty': obj.gross_qty,
        'on_hand_qty': obj.on_hand_qty,
        'supply_qty': obj.supply_qty,
        'net_qty': obj.net_qty,
        'level': obj.level,
        'status': obj.status,
        'status_display': dict(MrpSuggestion.STATUS_CHOICES).get(obj.status, obj.status),
        'released_doc_number': obj.released_doc_number,
        'source_sales_order_number': obj.source_sales_order_number,
    }


def _exc_out(obj: MrpException) -> dict:
    return {
        'id': str(obj.id),
        'product_number': getattr(obj.product, 'number', None) if obj.product_id else None,
        'product_name': getattr(obj.product, 'name', None) if obj.product_id else None,
        'severity': obj.severity,
        'action': obj.action,
        'action_display': dict(MrpException.ACTION_CHOICES).get(obj.action, obj.action),
        'message': obj.message,
        'due_date': obj.due_date,
        'quantity': obj.quantity,
        'status': obj.status,
    }


def _run_out(obj: MrpRun, with_detail: bool = False) -> dict:
    data = {
        'id': str(obj.id),
        'number': obj.number,
        'run_type': obj.run_type,
        'run_type_display': dict(MrpRun.RUN_TYPE_CHOICES).get(obj.run_type, obj.run_type),
        'status': obj.status,
        'run_date': obj.run_date,
        'is_simulate': obj.is_simulate,
        'demand_count': obj.demand_count,
        'suggestion_count': obj.suggestion_count,
        'exception_count': obj.exception_count,
        'sales_order_number': obj.sales_order_number,
        'remark': obj.remark,
        'suggestions': [],
        'exceptions': [],
    }
    if with_detail:
        data['suggestions'] = [
            _sug_out(s)
            for s in obj.suggestions.select_related('product').all()
        ]
        data['exceptions'] = [
            _exc_out(e)
            for e in obj.exceptions.select_related('product').all()
        ]
    return data


# ---------- Demand ----------

@router.get('/demand-source', response=List[DemandSourceOut], summary='需求来源列表')
def list_demands(request):
    qs = DemandSource.objects.select_related('product').order_by('due_date')[:500]
    return [_demand_out(x) for x in qs]


@router.post('/demand-source', response=DemandSourceOut, summary='创建需求来源')
def create_demand(request, data: DemandSourceIn):
    if data.source_type not in dict(DemandSource.SOURCE_TYPE_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '来源类型无效')
    obj = DemandSource(
        number=data.number or DemandSource.get_number(),
        source_type=data.source_type,
        product_id=data.product_id,
        quantity=data.quantity,
        due_date=data.due_date,
        warehouse_id=data.warehouse_id,
        source_id=data.source_id,
        source_number=data.source_number,
        remark=data.remark,
        status='open',
    )
    obj.sys_creator = request.auth
    obj.save()
    return _demand_out(DemandSource.objects.select_related('product').get(id=obj.id))


@router.post('/demand-source/sync-sales', summary='同步销售订单需求')
def api_sync_sales_demands(request):
    n = sync_sales_order_demands()
    return {'created_or_updated_hint': n, 'message': f'同步完成，新建 {n} 条'}


@router.delete('/demand-source/{did}', summary='关闭需求')
def close_demand(request, did: str):
    obj = get_object_or_404(DemandSource, id=did)
    obj.status = 'cancelled'
    obj.save(update_fields=['status', 'sys_update_datetime'])
    return response_success('已关闭')


# ---------- MPS ----------

@router.get('/mps', response=List[MpsPlanOut], summary='MPS列表')
def list_mps(request):
    return [_mps_out(x) for x in MpsPlan.objects.prefetch_related('lines__product').order_by('-sys_create_datetime')[:100]]


@router.get('/mps/{plan_id}', response=MpsPlanOut, summary='MPS详情')
def get_mps(request, plan_id: str):
    obj = get_object_or_404(MpsPlan.objects.prefetch_related('lines__product'), id=plan_id)
    return _mps_out(obj)


@router.post('/mps', response=MpsPlanOut, summary='创建MPS')
def create_mps(request, data: MpsPlanIn):
    with transaction.atomic():
        plan = MpsPlan(
            number=data.number or MpsPlan.get_number(),
            name=data.name,
            period_type=data.period_type,
            start_date=data.start_date,
            end_date=data.end_date,
            is_active=data.is_active,
            remark=data.remark,
        )
        plan.sys_creator = request.auth
        plan.save()
        for line in data.lines:
            MpsPlanLine.objects.create(
                plan=plan,
                product_id=line.product_id,
                period_start=line.period_start,
                period_end=line.period_end,
                quantity=line.quantity,
                is_locked=line.is_locked,
                remark=line.remark,
            )
    return _mps_out(MpsPlan.objects.prefetch_related('lines__product').get(id=plan.id))


@router.post('/mps/{plan_id}/lines/{line_id}/lock', summary='锁定/解锁MPS行')
def toggle_mps_lock(request, plan_id: str, line_id: str, locked: bool = True):
    line = get_object_or_404(MpsPlanLine, id=line_id, plan_id=plan_id)
    line.is_locked = locked
    line.save(update_fields=['is_locked', 'sys_update_datetime'])
    return {'id': str(line.id), 'is_locked': line.is_locked}


# ---------- MRP / LRP ----------

@router.get('/mrp/runs', response=List[MrpRunOut], summary='MRP运行列表')
def list_mrp_runs(request):
    return [_run_out(x) for x in MrpRun.objects.order_by('-sys_create_datetime')[:100]]


@router.get('/mrp/runs/{run_id}', response=MrpRunOut, summary='MRP运行详情')
def get_mrp_run(request, run_id: str):
    obj = get_object_or_404(MrpRun, id=run_id)
    return _run_out(obj, with_detail=True)


@router.post('/mrp/run', response=MrpRunOut, summary='运行MRP/LRP/模拟')
def api_run_mrp(request, data: MrpRunIn):
    run = run_mrp(
        run_type=data.run_type,
        horizon_start=data.horizon_start,
        horizon_end=data.horizon_end,
        mps_plan_id=data.mps_plan_id,
        sales_order_id=data.sales_order_id,
        is_simulate=data.is_simulate,
        sync_so=data.sync_so,
        remark=data.remark,
    )
    return _run_out(MrpRun.objects.get(id=run.id), with_detail=True)


@router.post('/mrp/release', summary='发放MRP建议')
def api_release_suggestions(request, data: MrpReleaseIn):
    return release_mrp_suggestions(
        data.suggestion_ids,
        warehouse_id=data.warehouse_id,
        user=request.auth,
    )


@router.post('/mrp/exceptions/handle', summary='批量处理例外')
def api_handle_exceptions(request, data: ExceptionHandleIn):
    n = batch_handle_exceptions(data.exception_ids, status=data.status)
    return {'updated': n}
