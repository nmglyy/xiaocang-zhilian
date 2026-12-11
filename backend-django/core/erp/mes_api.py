# -*- coding: utf-8 -*-
"""MES 车间看板 / 制令接收 / 不良提 ECR。"""
from datetime import date, datetime, timedelta
from typing import List, Optional

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from ninja import Router, Schema
from ninja.errors import HttpError

from core.erp.equipment_model import Equipment, OeeRecord
from core.erp.manufacture_model import Bom, WorkOrder
from core.erp.routing_model import ShopReport, WorkOrderOp

router = Router()


class MesDashboardOut(Schema):
    open_ops: int
    reports_today: int
    defect_qty_today: float
    delayed_orders: int
    equipment_running: int
    equipment_total: int
    oee_avg: Optional[float] = None
    recent_feedback: List[dict]
    delayed_items: List[dict]


class MesDispatchRow(Schema):
    id: str
    number: str
    product_id: str
    product_number: Optional[str] = None
    product_name: Optional[str] = None
    plan_qty: float
    completed_qty: float
    status: str
    status_display: Optional[str] = None
    plan_date: Optional[date] = None
    finish_date: Optional[date] = None
    work_center_names: Optional[str] = None
    mes_claimed_at: Optional[datetime] = None
    mes_claimed_by: Optional[str] = None
    is_delayed: bool = False


class DefectToEcnIn(Schema):
    product_id: str
    from_bom_id: Optional[str] = None
    to_bom_id: Optional[str] = None
    reason: str
    remark: Optional[str] = None
    work_order_id: Optional[str] = None


def _operator(request) -> str:
    auth = getattr(request, 'auth', None)
    if not auth:
        return ''
    return getattr(auth, 'username', None) or getattr(auth, 'name', '') or ''


@router.get('/mes/dashboard', response=MesDashboardOut, summary='MES车间看板')
def mes_dashboard(request):
    today = timezone.localdate()
    open_ops = (
        WorkOrderOp.objects.filter(
            is_deleted=False,
            work_order__is_deleted=False,
            work_order__status__in=('released', 'processing'),
        )
        .exclude(status__in=('done', 'skipped'))
        .count()
    )

    reports_qs = ShopReport.objects.filter(
        is_deleted=False,
        report_date=today,
    ).exclude(status='voided')
    reports_today = reports_qs.count()
    defect_agg = reports_qs.aggregate(s=Sum('scrap_qty'))
    defect_qty = float(defect_agg['s'] or 0)

    delayed_qs = WorkOrder.objects.filter(
        is_deleted=False,
        status__in=('released', 'processing'),
        finish_date__lt=today,
    )
    delayed_orders = delayed_qs.count()
    delayed_items = [
        {
            'id': str(w.id),
            'number': w.number,
            'product_number': getattr(w.product, 'number', None),
            'finish_date': w.finish_date.isoformat() if w.finish_date else None,
            'plan_qty': float(w.plan_qty or 0),
            'completed_qty': float(w.completed_qty or 0),
        }
        for w in delayed_qs.select_related('product')[:20]
    ]

    eq_qs = Equipment.objects.filter(is_deleted=False, is_active=True)
    equipment_total = eq_qs.count()
    equipment_running = eq_qs.filter(status__in=('running', 'idle')).count()

    oee_avg = None
    oee_qs = OeeRecord.objects.filter(
        is_deleted=False, record_date__gte=today - timedelta(days=7)
    )
    vals = []
    for row in oee_qs[:200]:
        oee_val = row.oee
        if oee_val is not None:
            vals.append(float(oee_val))
    if vals:
        oee_avg = round(sum(vals) / len(vals), 4)

    recent = []
    for r in (
        ShopReport.objects.filter(is_deleted=False)
        .exclude(status='voided')
        .select_related('work_order', 'work_order__product')
        .order_by('-sys_create_datetime')[:15]
    ):
        recent.append({
            'id': str(r.id),
            'type': 'shop_report',
            'work_order_number': getattr(r.work_order, 'number', None),
            'product_number': getattr(getattr(r.work_order, 'product', None), 'number', None),
            'qty': float(r.good_qty or 0),
            'defect_qty': float(r.scrap_qty or 0),
            'at': r.sys_create_datetime.isoformat() if r.sys_create_datetime else None,
        })

    return {
        'open_ops': open_ops,
        'reports_today': reports_today,
        'defect_qty_today': defect_qty,
        'delayed_orders': delayed_orders,
        'equipment_running': equipment_running,
        'equipment_total': equipment_total,
        'oee_avg': oee_avg,
        'recent_feedback': recent,
        'delayed_items': delayed_items,
    }


@router.get('/mes/dispatch', response=List[MesDispatchRow], summary='MES制令池')
def mes_dispatch_list(
    request,
    work_center_id: Optional[str] = None,
    status: Optional[str] = None,
):
    today = timezone.localdate()
    qs = WorkOrder.objects.filter(
        is_deleted=False,
        status__in=('released', 'processing'),
    ).select_related('product')
    if status:
        qs = qs.filter(status=status)
    if work_center_id:
        qs = qs.filter(ops__work_center_id=work_center_id, ops__is_deleted=False).distinct()

    rows = []
    for w in qs.order_by('finish_date', 'schedule_priority', 'number')[:300]:
        centers = (
            WorkOrderOp.objects.filter(work_order_id=w.id, is_deleted=False)
            .select_related('work_center')
            .values_list('work_center__name', flat=True)
        )
        names = ' / '.join([n for n in centers if n][:5])
        rows.append({
            'id': str(w.id),
            'number': w.number,
            'product_id': str(w.product_id),
            'product_number': getattr(w.product, 'number', None),
            'product_name': getattr(w.product, 'name', None),
            'plan_qty': float(w.plan_qty or 0),
            'completed_qty': float(w.completed_qty or 0),
            'status': w.status,
            'status_display': w.get_status_display(),
            'plan_date': w.plan_date,
            'finish_date': w.finish_date,
            'work_center_names': names or None,
            'mes_claimed_at': getattr(w, 'mes_claimed_at', None),
            'mes_claimed_by': getattr(w, 'mes_claimed_by', None),
            'is_delayed': bool(w.finish_date and w.finish_date < today),
        })
    return rows


@router.post('/mes/dispatch/{work_order_id}/claim', summary='MES认领制令')
@transaction.atomic
def mes_claim_work_order(request, work_order_id: str):
    wo = WorkOrder.objects.select_for_update().filter(id=work_order_id, is_deleted=False).first()
    if not wo:
        raise HttpError(404, '工单不存在')
    if wo.status not in ('released', 'processing'):
        raise HttpError(400, '仅已下达/生产中工单可认领')
    operator = _operator(request)
    now = timezone.now()
    update_fields = ['mes_claimed_at', 'mes_claimed_by', 'sys_update_datetime']
    wo.mes_claimed_at = now
    wo.mes_claimed_by = operator
    if wo.status == 'released':
        wo.status = 'processing'
        if not wo.start_date:
            wo.start_date = timezone.localdate()
            update_fields.append('start_date')
        update_fields.append('status')
    wo.save(update_fields=update_fields)
    return {
        'id': str(wo.id),
        'number': wo.number,
        'status': wo.status,
        'mes_claimed_at': wo.mes_claimed_at,
        'mes_claimed_by': wo.mes_claimed_by,
    }


@router.post('/mes/defect-to-ecn', summary='不良提起ECR草稿')
@transaction.atomic
def defect_to_ecn(request, data: DefectToEcnIn):
    """现场不良 → ECR 草稿（不自动改 BOM；评审通过后再转 ECN）。"""
    from core.erp.ecn_service import create_ecn_order

    if not data.reason or not data.reason.strip():
        raise HttpError(400, '请填写变更原因')

    from_bom = None
    to_bom = None
    if data.from_bom_id:
        from_bom = Bom.objects.filter(id=data.from_bom_id, is_deleted=False).first()
        if not from_bom:
            raise HttpError(404, '旧版BOM不存在')
        if str(from_bom.product_id) != str(data.product_id):
            raise HttpError(400, '旧版BOM与产品不一致')
    else:
        from_bom = (
            Bom.objects.filter(product_id=data.product_id, is_deleted=False, is_active=True)
            .order_by('-sys_create_datetime')
            .first()
        )

    if data.to_bom_id:
        to_bom = Bom.objects.filter(id=data.to_bom_id, is_deleted=False).first()
        if not to_bom:
            raise HttpError(404, '新版BOM不存在')
        if str(to_bom.product_id) != str(data.product_id):
            raise HttpError(400, '新版BOM与产品不一致')

    remark = data.remark or ''
    if data.work_order_id:
        wo = WorkOrder.objects.filter(id=data.work_order_id, is_deleted=False).first()
        if wo:
            remark = (remark + f' | 来源工单 {wo.number}').strip(' |')

    from common.business_exceptions import BusinessException

    try:
        ecn = create_ecn_order(
            stage='ecr',
            product_id=data.product_id,
            from_bom_id=str(from_bom.id) if from_bom else None,
            to_bom_id=str(to_bom.id) if to_bom else None,
            reason=data.reason.strip(),
            remark=remark or None,
            user=getattr(request, 'auth', None),
        )
    except BusinessException as exc:
        raise HttpError(getattr(exc, 'status_code', 400) or 400, str(exc))

    return {
        'id': str(ecn.id),
        'number': ecn.number,
        'stage': ecn.stage,
        'status': ecn.status,
        'product_id': str(ecn.product_id),
        'from_bom_id': str(ecn.from_bom_id) if ecn.from_bom_id else None,
        'to_bom_id': str(ecn.to_bom_id) if ecn.to_bom_id else None,
        'reason': ecn.reason,
    }
