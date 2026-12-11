# -*- coding: utf-8 -*-
"""S16–S18：生产参数 / 报表 / 工厂 / ATP·CTP / 标准成本 / 工序委外"""
from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from django.shortcuts import get_object_or_404
from ninja import Router, Schema

from common.fu_schema import response_success
from core.erp.manufacture_model import WorkOrder
from core.erp.mfg_ext_model import (
    Factory,
    PlanParam,
    StandardCost,
    StandardCostReval,
    WorkOrderChangeLog,
)
from core.erp.mfg_ext_service import (
    atp_ctp_promise,
    bom_standard_cost_rollup,
    change_work_order,
    cost_analysis_report,
    cost_variance_report,
    create_op_subcontract,
    create_standard_cost_reval,
    efficiency_yield_report,
    get_manufacture_setting,
    list_factories,
    post_standard_cost_reval,
    schedule_overload_hints,
    update_manufacture_setting,
    upsert_standard_cost,
    wip_complete_report,
)
from core.erp.schedule_service import load_view
from core.erp.subcontract_api import _order_out

router = Router()


# ---------- schemas ----------


class SettingIn(Schema):
    over_issue_tolerance_pct: Optional[Decimal] = None
    require_over_issue_approval: Optional[bool] = None
    default_loss_threshold_pct: Optional[Decimal] = None
    kit_complete_ratio: Optional[Decimal] = None
    allow_incomplete_complete: Optional[bool] = None
    remark: Optional[str] = None


class PlanParamIn(Schema):
    number: Optional[str] = None
    name: str
    goods_id: Optional[str] = None
    category_id: Optional[str] = None
    lot_size: Decimal = Decimal('1')
    lead_time_days: int = 1
    safety_stock: Decimal = Decimal('0')
    scrap_rate: Decimal = Decimal('0')
    is_active: bool = True
    remark: Optional[str] = None


class WoChangeIn(Schema):
    plan_qty: Optional[Decimal] = None
    plan_date: Optional[date] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    remark: Optional[str] = None


class FactoryIn(Schema):
    number: Optional[str] = None
    name: str
    is_active: bool = True
    remark: Optional[str] = None


class StandardCostIn(Schema):
    goods_id: str
    material_cost: Decimal = Decimal('0')
    labor_cost: Decimal = Decimal('0')
    overhead_cost: Decimal = Decimal('0')
    effective_date: Optional[date] = None
    remark: Optional[str] = None


class RevalIn(Schema):
    goods_id: str
    new_unit_cost: Decimal
    reval_date: Optional[date] = None
    remark: Optional[str] = None


class AtpCtpIn(Schema):
    product_id: str
    quantity: Decimal
    as_of: Optional[date] = None


class OpSubcontractIn(Schema):
    work_order_id: str
    work_order_op_id: str
    supplier_id: str
    process_unit_price: Decimal = Decimal('0')
    due_date: Optional[date] = None
    remark: Optional[str] = None


def _setting_out(obj) -> dict:
    return {
        'id': str(obj.id),
        'over_issue_tolerance_pct': obj.over_issue_tolerance_pct,
        'require_over_issue_approval': obj.require_over_issue_approval,
        'default_loss_threshold_pct': obj.default_loss_threshold_pct,
        'remark': obj.remark,
    }


def _plan_param_out(obj: PlanParam) -> dict:
    return {
        'id': str(obj.id),
        'number': obj.number,
        'name': obj.name,
        'goods_id': str(obj.goods_id) if obj.goods_id else None,
        'goods_number': obj.goods.number if obj.goods_id else None,
        'goods_name': obj.goods.name if obj.goods_id else None,
        'category_id': str(obj.category_id) if obj.category_id else None,
        'category_name': obj.category.name if obj.category_id else None,
        'lot_size': obj.lot_size,
        'lead_time_days': obj.lead_time_days,
        'safety_stock': obj.safety_stock,
        'scrap_rate': obj.scrap_rate,
        'is_active': obj.is_active,
        'remark': obj.remark,
    }


def _factory_out(obj: Factory) -> dict:
    return {
        'id': str(obj.id),
        'number': obj.number,
        'name': obj.name,
        'is_active': obj.is_active,
        'remark': obj.remark,
    }


def _std_cost_out(obj: StandardCost) -> dict:
    return {
        'id': str(obj.id),
        'goods_id': str(obj.goods_id),
        'goods_number': obj.goods.number if obj.goods_id else None,
        'goods_name': obj.goods.name if obj.goods_id else None,
        'material_cost': obj.material_cost,
        'labor_cost': obj.labor_cost,
        'overhead_cost': obj.overhead_cost,
        'unit_cost': obj.unit_cost,
        'effective_date': obj.effective_date,
        'is_active': obj.is_active,
        'remark': obj.remark,
    }


def _reval_out(obj: StandardCostReval) -> dict:
    return {
        'id': str(obj.id),
        'number': obj.number,
        'reval_date': obj.reval_date,
        'goods_id': str(obj.goods_id),
        'goods_number': obj.goods.number if obj.goods_id else None,
        'goods_name': obj.goods.name if obj.goods_id else None,
        'old_unit_cost': obj.old_unit_cost,
        'new_unit_cost': obj.new_unit_cost,
        'inventory_qty': obj.inventory_qty,
        'variance_amount': obj.variance_amount,
        'status': obj.status,
        'status_display': obj.get_status_display(),
        'voucher_id': obj.voucher_id,
        'remark': obj.remark,
    }


# ---------- 生产参数 ----------


@router.get('/manufacture/setting', summary='生产全局参数')
def api_get_setting(request):
    return _setting_out(get_manufacture_setting())


@router.put('/manufacture/setting', summary='更新生产全局参数')
def api_put_setting(request, data: SettingIn):
    obj = update_manufacture_setting(**data.dict(exclude_unset=True))
    return _setting_out(obj)


@router.get('/plan-param', summary='计划参数列表')
def api_list_plan_param(
    request, goods_id: Optional[str] = None, category_id: Optional[str] = None
):
    qs = (
        PlanParam.objects.filter(is_deleted=False)
        .select_related('goods', 'category')
        .order_by('number')
    )
    if goods_id:
        qs = qs.filter(goods_id=goods_id)
    if category_id:
        qs = qs.filter(category_id=category_id)
    return [_plan_param_out(p) for p in qs]


@router.post('/plan-param', summary='创建计划参数')
def api_create_plan_param(request, data: PlanParamIn):
    obj = PlanParam(
        number=data.number or PlanParam.get_number(),
        name=data.name,
        goods_id=data.goods_id,
        category_id=data.category_id,
        lot_size=data.lot_size,
        lead_time_days=data.lead_time_days,
        safety_stock=data.safety_stock,
        scrap_rate=data.scrap_rate,
        is_active=data.is_active,
        remark=data.remark,
    )
    obj.sys_creator = request.auth
    obj.save()
    return _plan_param_out(
        PlanParam.objects.select_related('goods', 'category').get(id=obj.id)
    )


@router.put('/plan-param/{param_id}', summary='更新计划参数')
def api_update_plan_param(request, param_id: str, data: PlanParamIn):
    obj = get_object_or_404(PlanParam, id=param_id, is_deleted=False)
    if data.number:
        obj.number = data.number
    obj.name = data.name
    obj.goods_id = data.goods_id
    obj.category_id = data.category_id
    obj.lot_size = data.lot_size
    obj.lead_time_days = data.lead_time_days
    obj.safety_stock = data.safety_stock
    obj.scrap_rate = data.scrap_rate
    obj.is_active = data.is_active
    obj.remark = data.remark
    obj.save()
    return _plan_param_out(
        PlanParam.objects.select_related('goods', 'category').get(id=obj.id)
    )


@router.delete('/plan-param/{param_id}', summary='删除计划参数')
def api_delete_plan_param(request, param_id: str):
    obj = get_object_or_404(PlanParam, id=param_id, is_deleted=False)
    obj.is_deleted = True
    obj.save(update_fields=['is_deleted', 'sys_update_datetime'])
    return response_success()


# ---------- 工单变更 ----------


@router.post('/work-order/{wo_id}/change', summary='工单变更（留痕）')
def api_change_wo(request, wo_id: str, data: WoChangeIn):
    wo = get_object_or_404(WorkOrder, id=wo_id, is_deleted=False)
    change_work_order(
        wo,
        plan_qty=data.plan_qty,
        plan_date=data.plan_date,
        project_id=data.project_id,
        project_name=data.project_name,
        remark=data.remark,
        user=request.auth,
    )
    return {
        'id': str(wo.id),
        'number': wo.number,
        'plan_qty': wo.plan_qty,
        'plan_date': wo.plan_date,
        'project_id': wo.project_id,
        'project_name': wo.project_name,
    }


@router.get('/work-order/{wo_id}/change-logs', summary='工单变更日志')
def api_wo_change_logs(request, wo_id: str):
    logs = (
        WorkOrderChangeLog.objects.filter(work_order_id=wo_id)
        .select_related('sys_creator')
        .order_by('-sys_create_datetime')
    )
    return [
        {
            'id': str(l.id),
            'field_name': l.field_name,
            'old_value': l.old_value,
            'new_value': l.new_value,
            'remark': l.remark,
            'creator': getattr(l.sys_creator, 'username', None),
            'created_at': l.sys_create_datetime,
        }
        for l in logs
    ]


# ---------- 报表 ----------


@router.get('/manufacture/report/wip-complete', summary='在制与完工报表')
def api_wip_complete(
    request,
    product_id: Optional[str] = None,
    project_id: Optional[str] = None,
    work_center_id: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    status: Optional[str] = None,
):
    return wip_complete_report(
        product_id=product_id,
        project_id=project_id,
        work_center_id=work_center_id,
        start=start_date,
        end=end_date,
        status=status,
    )


@router.get('/manufacture/report/efficiency-yield', summary='效率/良率分析')
def api_efficiency_yield(request, work_center_id: Optional[str] = None):
    return efficiency_yield_report(work_center_id=work_center_id)


@router.get('/manufacture/report/cost-analysis', summary='料工费成本分析')
def api_cost_analysis(request, product_id: Optional[str] = None, limit: int = 50):
    return cost_analysis_report(product_id=product_id, limit=limit)


@router.get('/manufacture/report/cost-variance', summary='标准成本差异分析')
def api_cost_variance(request, product_id: Optional[str] = None, limit: int = 50):
    return cost_variance_report(product_id=product_id, limit=limit)


@router.get('/manufacture/report/bom-cost-rollup', summary='BOM 标准料费卷算')
def api_bom_cost_rollup(request, product_id: str, quantity: Decimal = Decimal('1')):
    return bom_standard_cost_rollup(product_id, quantity=quantity)


# ---------- 工厂 ----------


@router.get('/factory', summary='工厂列表')
def api_list_factory(request):
    return [_factory_out(f) for f in Factory.objects.filter(is_deleted=False).order_by('number')]


@router.get('/factory/active', summary='启用工厂')
def api_active_factory(request):
    return [_factory_out(f) for f in list_factories()]


@router.post('/factory', summary='创建工厂')
def api_create_factory(request, data: FactoryIn):
    obj = Factory(
        number=data.number or Factory.get_number(),
        name=data.name,
        is_active=data.is_active,
        remark=data.remark,
    )
    obj.sys_creator = request.auth
    obj.save()
    return _factory_out(obj)


@router.put('/factory/{factory_id}', summary='更新工厂')
def api_update_factory(request, factory_id: str, data: FactoryIn):
    obj = get_object_or_404(Factory, id=factory_id, is_deleted=False)
    if data.number:
        obj.number = data.number
    obj.name = data.name
    obj.is_active = data.is_active
    obj.remark = data.remark
    obj.save()
    return _factory_out(obj)


@router.delete('/factory/{factory_id}', summary='删除工厂')
def api_delete_factory(request, factory_id: str):
    obj = get_object_or_404(Factory, id=factory_id, is_deleted=False)
    obj.is_deleted = True
    obj.save(update_fields=['is_deleted', 'sys_update_datetime'])
    return response_success()


# ---------- ATP/CTP ----------


@router.post('/manufacture/atp-ctp', summary='交期承诺 ATP/CTP')
def api_atp_ctp(request, data: AtpCtpIn):
    return atp_ctp_promise(data.product_id, data.quantity, as_of=data.as_of)


# ---------- 标准成本 ----------


@router.get('/standard-cost', summary='标准成本列表')
def api_list_std_cost(request, goods_id: Optional[str] = None, active_only: bool = True):
    qs = StandardCost.objects.filter(is_deleted=False).select_related('goods')
    if goods_id:
        qs = qs.filter(goods_id=goods_id)
    if active_only:
        qs = qs.filter(is_active=True)
    return [_std_cost_out(c) for c in qs.order_by('-effective_date')]


@router.post('/standard-cost', summary='维护标准成本')
def api_upsert_std_cost(request, data: StandardCostIn):
    obj = upsert_standard_cost(
        goods_id=data.goods_id,
        material_cost=data.material_cost,
        labor_cost=data.labor_cost,
        overhead_cost=data.overhead_cost,
        effective_date=data.effective_date,
        remark=data.remark,
    )
    return _std_cost_out(obj)


@router.get('/standard-cost-reval', summary='标准成本重估列表')
def api_list_reval(request):
    qs = StandardCostReval.objects.filter(is_deleted=False).select_related('goods')
    return [_reval_out(r) for r in qs]


@router.post('/standard-cost-reval', summary='创建标准成本重估')
def api_create_reval(request, data: RevalIn):
    obj = create_standard_cost_reval(
        goods_id=data.goods_id,
        new_unit_cost=data.new_unit_cost,
        reval_date=data.reval_date,
        remark=data.remark,
    )
    return _reval_out(obj)


@router.post('/standard-cost-reval/{reval_id}/post', summary='过账标准成本重估')
def api_post_reval(request, reval_id: str):
    obj = get_object_or_404(StandardCostReval, id=reval_id, is_deleted=False)
    return _reval_out(post_standard_cost_reval(obj))


# ---------- 工序委外 ----------


@router.post('/subcontract/op', summary='创建工序委外单')
def api_op_subcontract(request, data: OpSubcontractIn):
    order = create_op_subcontract(
        work_order_id=data.work_order_id,
        work_order_op_id=data.work_order_op_id,
        supplier_id=data.supplier_id,
        process_unit_price=data.process_unit_price,
        due_date=data.due_date,
        remark=data.remark,
        user=request.auth,
    )
    return _order_out(order)


# ---------- 超载回写 ----------


@router.post('/schedule/overload-hints', summary='产能超载回写工单备注')
def api_overload_hints(
    request,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    work_center_id: Optional[str] = None,
):
    view = load_view(start_date=start_date, end_date=end_date, work_center_id=work_center_id)
    rows = []
    for c in view.get('centers') or []:
        max_rate = 0.0
        for d in c.get('days') or []:
            max_rate = max(max_rate, float(d.get('load_rate') or 0))
        rows.append(
            {
                'work_center_id': c.get('work_center_id'),
                'work_center_name': c.get('work_center_name'),
                'load_rate': max_rate,
            }
        )
    return schedule_overload_hints(rows)


# ---------- S19：ECN / 超领审批 ----------


class EcnIn(Schema):
    from_bom_id: Optional[str] = None
    to_bom_id: Optional[str] = None
    product_id: Optional[str] = None
    project_id: Optional[str] = None
    stage: str = 'ecn'
    reason: str
    effective_date: Optional[date] = None
    switch_strategy: Optional[str] = 'natural'
    remark: Optional[str] = None
    number: Optional[str] = None


class EcnPromoteIn(Schema):
    from_bom_id: Optional[str] = None
    to_bom_id: Optional[str] = None
    effective_date: Optional[date] = None
    switch_strategy: Optional[str] = None


class OverIssueLineIn(Schema):
    material_id: str
    extra_qty: Decimal


class OverIssueIn(Schema):
    work_order_id: str
    reason: str
    lines: list[OverIssueLineIn]
    remark: Optional[str] = None
    submit: bool = True


class RejectIn(Schema):
    reason: Optional[str] = None


def _ecn_out(obj) -> dict:
    project = getattr(obj, 'project', None)
    return {
        'id': str(obj.id),
        'number': obj.number,
        'stage': getattr(obj, 'stage', 'ecn'),
        'stage_display': obj.get_stage_display() if hasattr(obj, 'get_stage_display') else None,
        'product_id': str(obj.product_id),
        'product_number': obj.product.number if obj.product_id else None,
        'from_bom_id': str(obj.from_bom_id) if obj.from_bom_id else None,
        'from_bom_number': obj.from_bom.number if obj.from_bom_id else None,
        'from_bom_version': obj.from_bom.version if obj.from_bom_id else None,
        'to_bom_id': str(obj.to_bom_id) if obj.to_bom_id else None,
        'to_bom_number': obj.to_bom.number if obj.to_bom_id else None,
        'to_bom_version': obj.to_bom.version if obj.to_bom_id else None,
        'project_id': str(obj.project_id) if getattr(obj, 'project_id', None) else None,
        'project_code': getattr(project, 'code', None) if project else None,
        'project_name': getattr(project, 'name', None) if project else None,
        'effective_date': obj.effective_date,
        'switch_strategy': getattr(obj, 'switch_strategy', 'natural'),
        'status': obj.status,
        'status_display': obj.get_status_display(),
        'reason': obj.reason,
        'remark': obj.remark,
        'submitted_at': getattr(obj, 'submitted_at', None),
        'submitted_by': getattr(obj, 'submitted_by', None),
        'approved_at': getattr(obj, 'approved_at', None),
        'approved_by': getattr(obj, 'approved_by', None),
        'reject_reason': getattr(obj, 'reject_reason', None),
    }


def _over_issue_out(obj) -> dict:
    return {
        'id': str(obj.id),
        'number': obj.number,
        'work_order_id': str(obj.work_order_id),
        'work_order_number': obj.work_order.number if obj.work_order_id else None,
        'status': obj.status,
        'status_display': obj.get_status_display(),
        'reason': obj.reason,
        'approved_by': obj.approved_by,
        'approved_at': obj.approved_at,
        'reject_reason': obj.reject_reason,
        'remark': obj.remark,
        'lines': [
            {
                'id': str(l.id),
                'material_id': str(l.material_id),
                'material_number': l.material.number if l.material_id else None,
                'material_name': l.material.name if l.material_id else None,
                'extra_qty': l.extra_qty,
                'used_qty': l.used_qty,
            }
            for l in obj.lines.select_related('material').all()
        ],
    }


@router.get('/ecn', summary='ECR/ECN 列表')
def api_list_ecn(
    request,
    product_id: Optional[str] = None,
    stage: Optional[str] = None,
    status: Optional[str] = None,
    project_id: Optional[str] = None,
):
    from core.erp.ecn_model import EcnOrder

    qs = EcnOrder.objects.filter(is_deleted=False).select_related(
        'product', 'from_bom', 'to_bom', 'project'
    )
    if product_id:
        qs = qs.filter(product_id=product_id)
    if stage:
        qs = qs.filter(stage=stage)
    if status:
        qs = qs.filter(status=status)
    if project_id:
        qs = qs.filter(project_id=project_id)
    return [_ecn_out(o) for o in qs]


@router.post('/ecn', summary='创建 ECR/ECN')
def api_create_ecn(request, data: EcnIn):
    from core.erp.ecn_service import create_ecn_order

    obj = create_ecn_order(
        from_bom_id=data.from_bom_id,
        to_bom_id=data.to_bom_id,
        product_id=data.product_id,
        project_id=data.project_id,
        stage=data.stage or 'ecn',
        reason=data.reason,
        effective_date=data.effective_date,
        switch_strategy=data.switch_strategy or 'natural',
        remark=data.remark,
        number=data.number,
        user=request.auth,
    )
    return _ecn_out(obj)


@router.get('/ecn/{ecn_id}/impact', summary='变更影响面')
def api_ecn_impact(request, ecn_id: str):
    from core.erp.ecn_model import EcnOrder
    from core.erp.ecn_service import analyze_ecn_impact

    obj = get_object_or_404(EcnOrder, id=ecn_id, is_deleted=False)
    return analyze_ecn_impact(obj)


@router.post('/ecn/{ecn_id}/submit', summary='提交 ECR')
def api_submit_ecr(request, ecn_id: str):
    from core.erp.ecn_model import EcnOrder
    from core.erp.ecn_service import submit_ecr

    obj = get_object_or_404(EcnOrder, id=ecn_id, is_deleted=False)
    return _ecn_out(submit_ecr(obj, user=request.auth))


@router.post('/ecn/{ecn_id}/approve', summary='批准 ECR')
def api_approve_ecr(request, ecn_id: str):
    from core.erp.ecn_model import EcnOrder
    from core.erp.ecn_service import approve_ecr

    obj = get_object_or_404(EcnOrder, id=ecn_id, is_deleted=False)
    return _ecn_out(approve_ecr(obj, user=request.auth))


@router.post('/ecn/{ecn_id}/reject', summary='驳回 ECR')
def api_reject_ecr(request, ecn_id: str, data: RejectIn = RejectIn()):
    from core.erp.ecn_model import EcnOrder
    from core.erp.ecn_service import reject_ecr

    obj = get_object_or_404(EcnOrder, id=ecn_id, is_deleted=False)
    return _ecn_out(reject_ecr(obj, reason=data.reason, user=request.auth))


@router.post('/ecn/{ecn_id}/to-ecn', summary='ECR 转为 ECN')
def api_promote_to_ecn(request, ecn_id: str, data: EcnPromoteIn = EcnPromoteIn()):
    from core.erp.ecn_model import EcnOrder
    from core.erp.ecn_service import promote_ecr_to_ecn

    obj = get_object_or_404(EcnOrder, id=ecn_id, is_deleted=False)
    return _ecn_out(
        promote_ecr_to_ecn(
            obj,
            from_bom_id=data.from_bom_id,
            to_bom_id=data.to_bom_id,
            effective_date=data.effective_date,
            switch_strategy=data.switch_strategy,
            user=request.auth,
        )
    )


@router.post('/ecn/{ecn_id}/post', summary='ECN 生效')
def api_post_ecn(request, ecn_id: str):
    from core.erp.ecn_exec_service import auto_build_after_post
    from core.erp.ecn_model import EcnOrder
    from core.erp.ecn_service import post_ecn_order

    obj = get_object_or_404(EcnOrder, id=ecn_id, is_deleted=False)
    posted = post_ecn_order(obj)
    # S37：生效即按影响面生成执行清单（失败不影响生效）
    auto_build_after_post(posted)
    return _ecn_out(posted)


# ---------- S37：ECN 执行清单 ----------

class EcnExecItemUpdateIn(Schema):
    status: Optional[str] = None
    remark: Optional[str] = None
    handler: Optional[str] = None


@router.get('/ecn/{ecn_id}/exec-checklist', summary='ECN 执行清单')
def api_ecn_exec_checklist(request, ecn_id: str):
    from core.erp.ecn_exec_service import ecn_exec_progress, list_ecn_exec_items
    from core.erp.ecn_model import EcnOrder

    obj = get_object_or_404(EcnOrder, id=ecn_id, is_deleted=False)
    return {
        'ecn_id': str(obj.id),
        'number': obj.number,
        'status': obj.status,
        'items': list_ecn_exec_items(obj),
        'progress': ecn_exec_progress(obj),
    }


@router.post('/ecn/{ecn_id}/exec-checklist/generate', summary='生成/刷新执行清单')
def api_ecn_exec_generate(request, ecn_id: str):
    from core.erp.ecn_exec_service import build_ecn_exec_checklist, list_ecn_exec_items
    from core.erp.ecn_model import EcnOrder

    obj = get_object_or_404(EcnOrder, id=ecn_id, is_deleted=False)
    result = build_ecn_exec_checklist(obj)
    return {'created': result.get('created'), 'items': list_ecn_exec_items(obj), 'progress': result}


@router.put('/ecn/exec-item/{item_id}', summary='更新执行清单项')
def api_ecn_exec_item_update(request, item_id: str, data: EcnExecItemUpdateIn):
    from core.erp.ecn_exec_service import _item_out, update_ecn_exec_item
    from core.erp.ecn_model import EcnExecItem

    item = get_object_or_404(EcnExecItem, id=item_id, is_deleted=False)
    # 三态语义：不传 = 默认记录当前操作人（比如点「完成」）；
    # 传具体值 = 指派给某人；传空串 = 显式清空（退回未指派）。
    # 旧写法 `data.handler or 当前用户` 会把想清空的请求悄悄变成指派给自己。
    current_user = getattr(request.auth, 'username', None)
    if data.handler is None:
        handler = current_user
    else:
        # 空串原样下传：服务层将其解释为「显式清空」，不能在这里转成 None
        handler = data.handler.strip()
    updated = update_ecn_exec_item(
        item, status=data.status, remark=data.remark, handler=handler
    )
    return _item_out(updated)


class EcnExecAssignIn(Schema):
    # 空字符串 = 退回未指派
    handler: str = ''


@router.get('/ecn/exec-handlers', summary='ECN 处理人候选')
def api_ecn_exec_handlers(request):
    """只返回有 ECN 菜单授权的启用用户，避免指派给打不开页面的人。"""
    from core.erp.ecn_exec_service import resolve_ecn_handlers

    return resolve_ecn_handlers()


@router.post('/ecn/{ecn_id}/exec-assign', summary='指派执行清单处理人')
def api_ecn_exec_assign(request, ecn_id: str, data: EcnExecAssignIn):
    """整单指派：把该 ECN 下所有待处理项给一个人（已完成项保留原处理人）。"""
    from core.erp.ecn_exec_service import assign_exec_items
    from core.erp.ecn_model import EcnOrder

    obj = get_object_or_404(EcnOrder, id=ecn_id, is_deleted=False)
    return assign_exec_items(obj, data.handler)


@router.get('/ecn/exec-overview', summary='ECN 执行清单跨单看板')
def api_ecn_exec_overview(request, stale_days: int = 7, only_pending: bool = True):
    """S42：跨 ECN 汇总执行清单，按最老待处理项滞留天数排序。只读。"""
    from core.erp.ecn_exec_service import ecn_exec_overview

    return ecn_exec_overview(stale_days=stale_days, only_pending=only_pending)


@router.get('/ecn/exec-overview/export', summary='ECN 执行看板导出 CSV')
def api_ecn_exec_overview_export(request, stale_days: int = 7, only_pending: bool = True):
    """S52：与看板同口径导出，供管理层线下跟进。"""
    from core.erp.csv_export import csv_response
    from core.erp.ecn_exec_service import ecn_overview_export_rows

    header, rows = ecn_overview_export_rows(stale_days=stale_days, only_pending=only_pending)
    return csv_response('ecn-exec-overview.csv', header, rows)


@router.post('/ecn/{ecn_id}/void', summary='作废变更单')
def api_void_ecn(request, ecn_id: str, data: RejectIn = RejectIn()):
    from core.erp.ecn_model import EcnOrder
    from core.erp.ecn_service import void_ecn_order

    obj = get_object_or_404(EcnOrder, id=ecn_id, is_deleted=False)
    return _ecn_out(void_ecn_order(obj, remark=data.reason))


@router.get('/over-issue', summary='超领审批列表')
def api_list_over_issue(request, work_order_id: Optional[str] = None):
    from core.erp.mfg_ext_model import OverIssueRequest

    qs = OverIssueRequest.objects.filter(is_deleted=False).select_related('work_order')
    if work_order_id:
        qs = qs.filter(work_order_id=work_order_id)
    return [_over_issue_out(o) for o in qs]


@router.post('/over-issue', summary='创建超领审批')
def api_create_over_issue(request, data: OverIssueIn):
    from core.erp.over_issue_service import create_over_issue_request

    wo = get_object_or_404(WorkOrder, id=data.work_order_id, is_deleted=False)
    obj = create_over_issue_request(
        wo,
        [{'material_id': x.material_id, 'extra_qty': x.extra_qty} for x in data.lines],
        reason=data.reason,
        remark=data.remark,
        submit=data.submit,
        user=request.auth,
    )
    return _over_issue_out(obj)


@router.post('/over-issue/{req_id}/submit', summary='提交超领审批')
def api_submit_over_issue(request, req_id: str):
    from core.erp.mfg_ext_model import OverIssueRequest
    from core.erp.over_issue_service import submit_over_issue_request

    obj = get_object_or_404(OverIssueRequest, id=req_id, is_deleted=False)
    return _over_issue_out(submit_over_issue_request(obj))


@router.post('/over-issue/{req_id}/approve', summary='批准超领')
def api_approve_over_issue(request, req_id: str):
    from core.erp.mfg_ext_model import OverIssueRequest
    from core.erp.over_issue_service import approve_over_issue_request

    obj = get_object_or_404(OverIssueRequest, id=req_id, is_deleted=False)
    return _over_issue_out(approve_over_issue_request(obj, user=request.auth))


@router.post('/over-issue/{req_id}/reject', summary='驳回超领')
def api_reject_over_issue(request, req_id: str, data: RejectIn = RejectIn()):
    from core.erp.mfg_ext_model import OverIssueRequest
    from core.erp.over_issue_service import reject_over_issue_request

    obj = get_object_or_404(OverIssueRequest, id=req_id, is_deleted=False)
    return _over_issue_out(reject_over_issue_request(obj, reason=data.reason, user=request.auth))


# ==================== S59：超领审批独立页 ====================


@router.get('/over-issue/page', summary='超领审批分页列表')
def api_page_over_issue(
    request,
    status: Optional[str] = None,
    work_order_id: Optional[str] = None,
    keyword: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
):
    """服务端分页：独立页要经得起「一年几百张单」的量，不能整表拉回来前端过滤。"""
    from core.erp.over_issue_service import (
        extra_total,
        pending_days,
        over_issue_qs,
        over_issue_summary,
    )

    page = max(page, 1)
    page_size = min(max(page_size, 1), 200)
    qs = over_issue_qs(status=status, work_order_id=work_order_id, keyword=keyword)
    total = qs.count()
    rows = []
    for r in qs.prefetch_related('lines__material')[(page - 1) * page_size : page * page_size]:
        row = _over_issue_out(r)
        row['pending_days'] = pending_days(r)
        row['total_extra_qty'] = extra_total(r)
        rows.append(row)
    return {
        'items': rows,
        'total': total,
        'page': page,
        'page_size': page_size,
        'summary': over_issue_summary(qs),
    }


@router.get('/over-issue/stats', summary='超领统计看板（按月）')
def api_over_issue_stats(request, month: Optional[str] = None):
    """S68：本月超领张数/数量按工单与物料聚合。month 形如 '2026-11'。"""
    from core.erp.over_issue_service import over_issue_stats

    return over_issue_stats(month)


@router.get('/over-issue/export', summary='超领审批导出 CSV')
def api_export_over_issue(
    request,
    status: Optional[str] = None,
    work_order_id: Optional[str] = None,
    keyword: Optional[str] = None,
):
    from core.erp.csv_export import csv_response
    from core.erp.over_issue_service import over_issue_export_rows

    header, rows = over_issue_export_rows(
        status=status, work_order_id=work_order_id, keyword=keyword
    )
    return csv_response('over-issue.csv', header, rows)


class OverIssueBatchIn(Schema):
    action: Literal['approve', 'reject']
    ids: list[str]
    # 仅批量驳回必填
    reason: Optional[str] = None


@router.post('/over-issue/batch-decide', summary='批量批准/驳回超领')
def api_batch_decide_over_issue(request, data: OverIssueBatchIn):
    """逐单独立处理并回报：部分成功不算失败，一张旧单不挡整批。"""
    from core.erp.over_issue_service import batch_decide_over_issue

    return batch_decide_over_issue(
        data.ids, action=data.action, reason=data.reason, user=request.auth
    )
