# -*- coding: utf-8 -*-
"""工程变更：ECR 审签 → ECN 生效；影响面分析"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.ecn_model import EcnOrder
from core.erp.manufacture_model import Bom, WorkOrder


def _actor_name(user) -> str | None:
    if not user:
        return None
    return (
        getattr(user, 'name', None)
        or getattr(user, 'username', None)
        or str(getattr(user, 'id', '') or '')
    ) or None


@transaction.atomic
def create_ecn_order(
    *,
    from_bom_id: str | None = None,
    to_bom_id: str | None = None,
    reason: str,
    effective_date: date | None = None,
    remark: str | None = None,
    number: str | None = None,
    user=None,
    stage: str = 'ecn',
    product_id: str | None = None,
    project_id: str | None = None,
    switch_strategy: str = 'natural',
) -> EcnOrder:
    if not reason or not str(reason).strip():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '变更原因必填')
    if stage not in ('ecr', 'ecn'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'stage 须为 ecr 或 ecn')

    from_bom = Bom.objects.filter(id=from_bom_id).first() if from_bom_id else None
    to_bom = Bom.objects.filter(id=to_bom_id).first() if to_bom_id else None

    if stage == 'ecn':
        if not from_bom or not to_bom:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'ECN 须指定新旧 BOM')
        if str(from_bom.product_id) != str(to_bom.product_id):
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '新旧 BOM 产成品须一致')
        if str(from_bom.id) == str(to_bom.id):
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '新旧 BOM 不能相同')
        if from_bom.version == to_bom.version:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '新版版本号须与旧版不同')
        resolved_product_id = from_bom.product_id
    else:
        if from_bom and to_bom:
            if str(from_bom.product_id) != str(to_bom.product_id):
                raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '新旧 BOM 产成品须一致')
            if str(from_bom.id) == str(to_bom.id):
                to_bom = None
        if from_bom:
            resolved_product_id = from_bom.product_id
        elif product_id:
            resolved_product_id = product_id
        else:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'ECR 须指定产品或旧版 BOM')

    prefix = 'ECR001' if stage == 'ecr' else 'ECN001'
    ecn = EcnOrder(
        number=number or EcnOrder.get_number(prefix),
        stage=stage,
        product_id=resolved_product_id,
        from_bom=from_bom,
        to_bom=to_bom,
        project_id=project_id,
        effective_date=effective_date or (date.today() if stage == 'ecn' else None),
        switch_strategy=switch_strategy or 'natural',
        reason=reason.strip(),
        remark=remark,
        status='draft',
    )
    if user is not None:
        ecn.sys_creator = user
    ecn.save()
    return ecn


@transaction.atomic
def submit_ecr(ecn: EcnOrder, user=None) -> EcnOrder:
    if ecn.stage != 'ecr':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '仅 ECR 可提交审签')
    if ecn.status not in ('draft', 'rejected'):
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '仅草稿/已驳回 ECR 可提交')
    ecn.status = 'submitted'
    ecn.submitted_at = timezone.now()
    ecn.submitted_by = _actor_name(user)
    ecn.reject_reason = None
    ecn.save(
        update_fields=[
            'status',
            'submitted_at',
            'submitted_by',
            'reject_reason',
            'sys_update_datetime',
        ]
    )
    return ecn


@transaction.atomic
def approve_ecr(ecn: EcnOrder, user=None) -> EcnOrder:
    if ecn.stage != 'ecr':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '仅 ECR 可批准')
    if ecn.status != 'submitted':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '仅已提交 ECR 可批准')
    ecn.status = 'approved'
    ecn.approved_at = timezone.now()
    ecn.approved_by = _actor_name(user)
    ecn.save(update_fields=['status', 'approved_at', 'approved_by', 'sys_update_datetime'])
    return ecn


@transaction.atomic
def reject_ecr(ecn: EcnOrder, reason: str | None = None, user=None) -> EcnOrder:
    if ecn.stage != 'ecr':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '仅 ECR 可驳回')
    if ecn.status != 'submitted':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '仅已提交 ECR 可驳回')
    ecn.status = 'rejected'
    ecn.reject_reason = (reason or '')[:256] or None
    ecn.save(update_fields=['status', 'reject_reason', 'sys_update_datetime'])
    return ecn


@transaction.atomic
def promote_ecr_to_ecn(
    ecn: EcnOrder,
    *,
    from_bom_id: str | None = None,
    to_bom_id: str | None = None,
    effective_date: date | None = None,
    switch_strategy: str | None = None,
    user=None,
) -> EcnOrder:
    """已批准 ECR → ECN 草稿（同单转换）。"""
    if ecn.stage != 'ecr' or ecn.status != 'approved':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '仅已批准 ECR 可转为 ECN')

    from_id = from_bom_id or (str(ecn.from_bom_id) if ecn.from_bom_id else None)
    to_id = to_bom_id or (str(ecn.to_bom_id) if ecn.to_bom_id else None)
    if not from_id or not to_id:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '转 ECN 须指定新旧 BOM')
    from_bom = Bom.objects.filter(id=from_id).first()
    to_bom = Bom.objects.filter(id=to_id).first()
    if not from_bom or not to_bom:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, 'BOM 不存在', status_code=404)
    if str(from_bom.product_id) != str(to_bom.product_id):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '新旧 BOM 产成品须一致')
    if str(from_bom.id) == str(to_bom.id):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '新旧 BOM 不能相同')
    if str(from_bom.product_id) != str(ecn.product_id):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'BOM 须属于变更产品')

    ecn.stage = 'ecn'
    ecn.status = 'draft'
    ecn.from_bom = from_bom
    ecn.to_bom = to_bom
    ecn.effective_date = effective_date or date.today()
    if switch_strategy:
        ecn.switch_strategy = switch_strategy
    if not str(ecn.number).upper().startswith('ECN'):
        ecn.number = EcnOrder.get_number('ECN001')
    if user is not None:
        ecn.sys_modifier = user
    ecn.save()
    return ecn


@transaction.atomic
def post_ecn_order(ecn: EcnOrder) -> EcnOrder:
    """生效：新版启用；同产品其他启用 BOM 冻结；在制工单仍引用旧版。"""
    if ecn.stage != 'ecn':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '仅 ECN 可生效')
    if ecn.status != 'draft':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '仅草稿 ECN 可生效')
    if not ecn.from_bom_id or not ecn.to_bom_id:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'ECN 缺少新旧 BOM')

    to_bom = Bom.objects.select_for_update().get(id=ecn.to_bom_id)
    from_bom = Bom.objects.select_for_update().get(id=ecn.from_bom_id)

    # S30：ECN 生效即「发布新版 + 停用旧版」，状态字段同步，避免列表显示「已发布」却已停用
    Bom.objects.filter(product_id=ecn.product_id, is_active=True).exclude(id=to_bom.id).update(
        is_active=False, approval_status='obsolete'
    )
    if to_bom.approval_status != 'released':
        to_bom.approval_status = 'released'
        to_bom.save(update_fields=['approval_status', 'sys_update_datetime'])
    if not to_bom.is_active:
        to_bom.is_active = True
        to_bom.save(update_fields=['is_active', 'sys_update_datetime'])

    if from_bom.is_active and str(from_bom.id) != str(to_bom.id):
        from_bom.is_active = False
        from_bom.save(update_fields=['is_active', 'sys_update_datetime'])

    if not ecn.effective_date:
        ecn.effective_date = date.today()
    ecn.status = 'posted'
    ecn.save(update_fields=['status', 'effective_date', 'sys_update_datetime'])
    return ecn


@transaction.atomic
def void_ecn_order(ecn: EcnOrder, remark: str | None = None) -> EcnOrder:
    if ecn.status == 'posted':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '已生效不可作废')
    if ecn.status == 'void':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '已作废')
    ecn.status = 'void'
    if remark:
        ecn.remark = ((ecn.remark or '') + f' | 作废:{remark}')[:512]
    ecn.save(update_fields=['status', 'remark', 'sys_update_datetime'])
    return ecn


def analyze_ecn_impact(ecn: EcnOrder) -> dict:
    """在制工单 + 产品库存提示（不拦生效，仅提示）。"""
    from core.erp.goods_model import Inventory

    open_statuses = ('draft', 'released', 'processing')
    wo_qs = WorkOrder.objects.filter(
        is_deleted=False,
        status__in=open_statuses,
    )
    if ecn.from_bom_id:
        wo_qs = wo_qs.filter(bom_id=ecn.from_bom_id)
    else:
        wo_qs = wo_qs.filter(product_id=ecn.product_id)

    open_work_orders = [
        {
            'id': str(w.id),
            'number': w.number,
            'status': w.status,
            'status_display': w.get_status_display(),
            'qty': float(w.plan_qty or 0),
            'bom_id': str(w.bom_id) if w.bom_id else None,
        }
        for w in wo_qs.select_related('bom').order_by('-sys_create_datetime')[:50]
    ]

    inv_agg = (
        Inventory.objects.filter(goods_id=ecn.product_id, is_deleted=False, has_stock=True)
        .aggregate(total=Sum('total_quantity'))
    )
    product_on_hand = Decimal(str(inv_agg['total'] or 0))

    material_ids = []
    if ecn.from_bom_id:
        material_ids = list(
            Bom.objects.filter(id=ecn.from_bom_id)
            .values_list('items__material_id', flat=True)
        )
        material_ids = [m for m in material_ids if m]

    material_stock = []
    if material_ids:
        rows = (
            Inventory.objects.filter(
                goods_id__in=material_ids, is_deleted=False, total_quantity__gt=0
            )
            .values('goods_id', 'goods__number', 'goods__name')
            .annotate(qty=Sum('total_quantity'))
            .order_by('-qty')[:20]
        )
        material_stock = [
            {
                'goods_id': str(r['goods_id']),
                'goods_number': r['goods__number'],
                'goods_name': r['goods__name'],
                'qty': float(r['qty'] or 0),
            }
            for r in rows
        ]

    from core.erp.drawing_model import DrawingDoc

    released_drawings = DrawingDoc.objects.filter(
        product_id=ecn.product_id, is_deleted=False, status='released'
    ).count()

    return {
        'ecn_id': str(ecn.id),
        'number': ecn.number,
        'stage': ecn.stage,
        'status': ecn.status,
        'switch_strategy': ecn.switch_strategy,
        'open_wo_count': len(open_work_orders)
        if len(open_work_orders) < 50
        else wo_qs.count(),
        'open_work_orders': open_work_orders,
        'product_on_hand': float(product_on_hand),
        'material_stock': material_stock,
        'released_drawing_count': released_drawings,
        'hints': _build_hints(
            open_wo_count=wo_qs.count(),
            product_on_hand=product_on_hand,
            switch_strategy=ecn.switch_strategy,
        ),
    }


def _build_hints(*, open_wo_count: int, product_on_hand: Decimal, switch_strategy: str) -> list[str]:
    hints = []
    if open_wo_count:
        hints.append(f'有 {open_wo_count} 张在制/未结工单仍挂旧版 BOM，生效后不自动切换。')
    if product_on_hand > 0:
        hints.append(f'产成品现存 {product_on_hand}，请评估是否需返工/隔离。')
    if switch_strategy == 'immediate' and open_wo_count:
        hints.append('切换策略为「立即」：在制工单仍引用旧版，请人工评估是否改挂或关单。')
    if switch_strategy == 'natural':
        hints.append('切换策略为「自然」：新工单用新版，在制工单自然消化旧版。')
    if not hints:
        hints.append('暂无在制工单与成品库存提示。')
    return hints


def assert_bom_deletable(bom: Bom):
    """旧版有在制/历史工单不可删（与 delete_bom 一致，供 ECN 前校验）。"""
    if WorkOrder.objects.filter(bom=bom).exclude(status='cancelled').exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'BOM已关联工单，不可删除')
