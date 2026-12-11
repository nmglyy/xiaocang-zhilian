# -*- coding: utf-8 -*-
"""S8：费率 / 约当 / 分摊 / 成本卡 API"""
from typing import List

from django.db import transaction
from django.shortcuts import get_object_or_404
from ninja import Router

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from common.fu_schema import response_success
from core.erp.cost_alloc_model import EquivalentFactor, LaborRate, WoCostAlloc
from core.erp.cost_card_service import (
    build_cost_card,
    create_and_post_alloc,
    post_cost_alloc,
    preview_labor_collect,
    preview_overhead_alloc,
    void_cost_alloc,
)
from core.erp.manufacture_model import WorkOrder
from core.erp.manufacture_schema import (
    CostAllocCreateSchemaIn,
    CostAllocLinePreviewSchema,
    CostAllocPreviewSchemaIn,
    CostAllocSchemaOut,
    CostCardSchema,
    EquivalentFactorSchemaIn,
    EquivalentFactorSchemaOut,
    LaborRateSchemaIn,
    LaborRateSchemaOut,
)

router = Router()


def _labor_rate_out(obj: LaborRate) -> dict:
    return {
        'id': str(obj.id),
        'number': obj.number,
        'name': obj.name,
        'rate_type': obj.rate_type,
        'rate_type_display': dict(LaborRate.RATE_TYPE_CHOICES).get(obj.rate_type, obj.rate_type),
        'work_center_id': str(obj.work_center_id) if obj.work_center_id else None,
        'work_center_name': getattr(obj.work_center, 'name', None) if obj.work_center_id else None,
        'hourly_rate': obj.hourly_rate,
        'is_active': obj.is_active,
        'remark': obj.remark,
    }


def _eq_out(obj: EquivalentFactor) -> dict:
    return {
        'id': str(obj.id),
        'number': obj.number,
        'name': obj.name,
        'material_pct': obj.material_pct,
        'conversion_pct': obj.conversion_pct,
        'is_default': obj.is_default,
        'is_active': obj.is_active,
        'remark': obj.remark,
    }


def _alloc_out(obj: WoCostAlloc) -> dict:
    lines = []
    for line in obj.lines.select_related('work_order', 'work_center').all():
        lines.append(
            {
                'id': str(line.id),
                'work_order_id': str(line.work_order_id),
                'work_order_number': getattr(line.work_order, 'number', None),
                'work_center_id': str(line.work_center_id) if line.work_center_id else None,
                'work_center_name': getattr(line.work_center, 'name', None)
                if line.work_center_id
                else None,
                'basis_value': line.basis_value,
                'hours': line.hours,
                'rate': line.rate,
                'amount': line.amount,
            }
        )
    return {
        'id': str(obj.id),
        'number': obj.number,
        'alloc_date': obj.alloc_date,
        'cost_type': obj.cost_type,
        'cost_type_display': dict(WoCostAlloc.COST_TYPE_CHOICES).get(obj.cost_type, obj.cost_type),
        'basis': obj.basis,
        'basis_display': dict(WoCostAlloc.BASIS_CHOICES).get(obj.basis, obj.basis),
        'status': obj.status,
        'status_display': dict(WoCostAlloc.STATUS_CHOICES).get(obj.status, obj.status),
        'pool_amount': obj.pool_amount,
        'total_amount': obj.total_amount,
        'period_start': obj.period_start,
        'period_end': obj.period_end,
        'voucher_id': obj.voucher_id,
        'voucher_number': obj.voucher_number,
        'remark': obj.remark,
        'lines': lines,
    }


# ---------- 费率 ----------

@router.get('/labor-rate', response=List[LaborRateSchemaOut], summary='工时费率列表')
def list_labor_rates(request):
    qs = LaborRate.objects.select_related('work_center').order_by('rate_type', 'number')
    return [_labor_rate_out(x) for x in qs]


@router.post('/labor-rate', response=LaborRateSchemaOut, summary='创建工时费率')
def create_labor_rate(request, data: LaborRateSchemaIn):
    if data.rate_type not in dict(LaborRate.RATE_TYPE_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '费率类型无效')
    obj = LaborRate(
        number=data.number or LaborRate.get_number(),
        name=data.name,
        rate_type=data.rate_type,
        work_center_id=data.work_center_id,
        hourly_rate=data.hourly_rate,
        is_active=data.is_active,
        remark=data.remark,
    )
    obj.sys_creator = request.auth
    obj.save()
    return _labor_rate_out(LaborRate.objects.select_related('work_center').get(id=obj.id))


@router.put('/labor-rate/{rate_id}', response=LaborRateSchemaOut, summary='更新工时费率')
def update_labor_rate(request, rate_id: str, data: LaborRateSchemaIn):
    obj = get_object_or_404(LaborRate, id=rate_id)
    obj.name = data.name
    obj.rate_type = data.rate_type
    obj.work_center_id = data.work_center_id
    obj.hourly_rate = data.hourly_rate
    obj.is_active = data.is_active
    obj.remark = data.remark
    if data.number:
        obj.number = data.number
    obj.save()
    return _labor_rate_out(LaborRate.objects.select_related('work_center').get(id=obj.id))


@router.delete('/labor-rate/{rate_id}', summary='删除工时费率')
def delete_labor_rate(request, rate_id: str):
    obj = get_object_or_404(LaborRate, id=rate_id)
    obj.delete()
    return response_success('已删除')


# ---------- 约当系数 ----------

@router.get('/equivalent-factor', response=List[EquivalentFactorSchemaOut], summary='约当系数列表')
def list_equivalent_factors(request):
    return [_eq_out(x) for x in EquivalentFactor.objects.order_by('-is_default', 'number')]


@router.post('/equivalent-factor', response=EquivalentFactorSchemaOut, summary='创建约当系数')
def create_equivalent_factor(request, data: EquivalentFactorSchemaIn):
    with transaction.atomic():
        if data.is_default:
            EquivalentFactor.objects.filter(is_default=True).update(is_default=False)
        obj = EquivalentFactor(
            number=data.number or EquivalentFactor.get_number(),
            name=data.name,
            material_pct=data.material_pct,
            conversion_pct=data.conversion_pct,
            is_default=data.is_default,
            is_active=data.is_active,
            remark=data.remark,
        )
        obj.sys_creator = request.auth
        obj.save()
    return _eq_out(obj)


@router.put('/equivalent-factor/{fid}', response=EquivalentFactorSchemaOut, summary='更新约当系数')
def update_equivalent_factor(request, fid: str, data: EquivalentFactorSchemaIn):
    obj = get_object_or_404(EquivalentFactor, id=fid)
    with transaction.atomic():
        if data.is_default:
            EquivalentFactor.objects.filter(is_default=True).exclude(id=fid).update(is_default=False)
        obj.name = data.name
        obj.material_pct = data.material_pct
        obj.conversion_pct = data.conversion_pct
        obj.is_default = data.is_default
        obj.is_active = data.is_active
        obj.remark = data.remark
        if data.number:
            obj.number = data.number
        obj.save()
    return _eq_out(obj)


@router.delete('/equivalent-factor/{fid}', summary='删除约当系数')
def delete_equivalent_factor(request, fid: str):
    obj = get_object_or_404(EquivalentFactor, id=fid)
    obj.delete()
    return response_success('已删除')


# ---------- 分摊 ----------

@router.post(
    '/cost-alloc/preview',
    response=List[CostAllocLinePreviewSchema],
    summary='分摊预览',
)
def api_cost_alloc_preview(request, data: CostAllocPreviewSchemaIn):
    if data.cost_type == 'labor':
        return preview_labor_collect(
            data.work_order_ids,
            period_start=data.period_start,
            period_end=data.period_end,
        )
    return preview_overhead_alloc(
        data.pool_amount,
        data.work_order_ids,
        basis=data.basis,
        period_start=data.period_start,
        period_end=data.period_end,
    )


@router.get('/cost-alloc', response=List[CostAllocSchemaOut], summary='分摊单列表')
def list_cost_allocs(request):
    qs = WoCostAlloc.objects.prefetch_related('lines__work_order', 'lines__work_center').order_by(
        '-sys_create_datetime'
    )[:100]
    return [_alloc_out(x) for x in qs]


@router.get('/cost-alloc/{alloc_id}', response=CostAllocSchemaOut, summary='分摊单详情')
def get_cost_alloc(request, alloc_id: str):
    obj = get_object_or_404(
        WoCostAlloc.objects.prefetch_related('lines__work_order', 'lines__work_center'),
        id=alloc_id,
    )
    return _alloc_out(obj)


@router.post('/cost-alloc', response=CostAllocSchemaOut, summary='创建并过账分摊单')
def create_cost_alloc(request, data: CostAllocCreateSchemaIn):
    alloc = create_and_post_alloc(
        cost_type=data.cost_type,
        basis=data.basis,
        alloc_date=data.alloc_date,
        pool_amount=data.pool_amount,
        work_order_ids=data.work_order_ids,
        period_start=data.period_start,
        period_end=data.period_end,
        remark=data.remark,
        auto_post=data.auto_post,
    )
    alloc = WoCostAlloc.objects.prefetch_related('lines__work_order', 'lines__work_center').get(
        id=alloc.id
    )
    return _alloc_out(alloc)


@router.post('/cost-alloc/{alloc_id}/post', response=CostAllocSchemaOut, summary='过账分摊单')
def api_post_cost_alloc(request, alloc_id: str):
    alloc = get_object_or_404(WoCostAlloc, id=alloc_id)
    post_cost_alloc(alloc)
    alloc = WoCostAlloc.objects.prefetch_related('lines__work_order', 'lines__work_center').get(
        id=alloc_id
    )
    return _alloc_out(alloc)


@router.post('/cost-alloc/{alloc_id}/void', response=CostAllocSchemaOut, summary='作废分摊单')
def api_void_cost_alloc(request, alloc_id: str, remark: str = ''):
    alloc = get_object_or_404(WoCostAlloc, id=alloc_id)
    void_cost_alloc(alloc, remark=remark or None)
    alloc = WoCostAlloc.objects.prefetch_related('lines__work_order', 'lines__work_center').get(
        id=alloc_id
    )
    return _alloc_out(alloc)


# ---------- 成本卡 ----------

@router.get('/work-order/{wo_id}/cost-card', response=CostCardSchema, summary='工单成本卡')
def api_work_order_cost_card(request, wo_id: str):
    wo = get_object_or_404(
        WorkOrder.objects.select_related('product'),
        id=wo_id,
    )
    return build_cost_card(wo)
