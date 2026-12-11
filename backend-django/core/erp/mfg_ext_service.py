# -*- coding: utf-8 -*-
"""S16–S18 服务：参数、变更、报表、ATP/CTP、标准成本、工序委外辅助"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_UP, Decimal

from django.db import transaction
from django.db.models import Sum

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.bom_service import explode_bom, get_active_bom_for_product
from core.erp.goods_model import Goods, Inventory
from core.erp.manufacture_model import WorkOrder
from core.erp.mfg_ext_model import (
    Factory,
    ManufactureSetting,
    PlanParam,
    StandardCost,
    StandardCostReval,
    WorkOrderChangeLog,
)
from core.erp.money_utils import to_money
from core.erp.routing_model import Routing, RoutingOp, ShopReport, WorkOrderOp


def _qty(v) -> Decimal:
    return to_money(v or 0, '0.0001')


def get_manufacture_setting() -> ManufactureSetting:
    obj = ManufactureSetting.objects.order_by('sys_create_datetime').first()
    if not obj:
        obj = ManufactureSetting.objects.create()
    return obj


def update_manufacture_setting(**kwargs) -> ManufactureSetting:
    obj = get_manufacture_setting()
    for k, v in kwargs.items():
        if v is not None and hasattr(obj, k):
            setattr(obj, k, v)
    obj.save()
    return obj


def resolve_plan_param(goods_id: str | None = None) -> PlanParam | None:
    """优先级：物料 → 物料组(分类) → 全局（goods/category 皆空）。"""
    if goods_id:
        p = PlanParam.objects.filter(goods_id=goods_id, is_active=True).first()
        if p:
            return p
        goods = Goods.objects.filter(id=goods_id).only('category_id').first()
        if goods and goods.category_id:
            p = PlanParam.objects.filter(
                category_id=goods.category_id, goods__isnull=True, is_active=True
            ).first()
            if p:
                return p
    return PlanParam.objects.filter(
        goods__isnull=True, category__isnull=True, is_active=True
    ).first()


def over_issue_allowed_qty(planned: Decimal, issued: Decimal) -> Decimal:
    """可领上限 = 计划 × (1+容差%) − 已领。"""
    cfg = get_manufacture_setting()
    tol = _qty(cfg.over_issue_tolerance_pct) / Decimal('100')
    max_qty = _qty(planned) * (Decimal('1') + tol)
    return max(max_qty - _qty(issued), Decimal('0'))


@transaction.atomic
def change_work_order(
    work_order: WorkOrder,
    *,
    plan_qty=None,
    plan_date=None,
    project_id=None,
    project_name=None,
    remark: str | None = None,
    user=None,
) -> WorkOrder:
    """变更数量/日期/项目并留痕；已领料减量须先退料。"""
    if work_order.status in ('closed', 'cancelled', 'completed'):
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '当前状态不可变更')

    changes = []
    if plan_qty is not None:
        new_q = _qty(plan_qty)
        if new_q <= 0:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '计划数量必须大于 0')
        if new_q < _qty(work_order.completed_qty):
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '计划量不可小于已完工量')
        issued_any = work_order.materials.filter(issued_qty__gt=0).exists()
        if new_q < _qty(work_order.plan_qty) and issued_any:
            # 减量：要求各行已领不超过新计划对应用量——简化：禁止减量若已有领料
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                '已领料工单减量请先退料，再变更计划量',
            )
        if _qty(work_order.plan_qty) != new_q:
            changes.append(('plan_qty', str(work_order.plan_qty), str(new_q)))
            work_order.plan_qty = new_q
    if plan_date is not None:
        old = str(work_order.plan_date or '')
        new = str(plan_date or '')
        if old != new:
            changes.append(('plan_date', old, new))
            work_order.plan_date = plan_date
    if project_id is not None:
        old = work_order.project_id or ''
        new = project_id or ''
        if old != new:
            changes.append(('project_id', old, new))
            work_order.project_id = project_id or None
            work_order.project_name = project_name
    if not changes:
        return work_order
    work_order.save()
    for field, old_v, new_v in changes:
        log = WorkOrderChangeLog(
            work_order=work_order,
            field_name=field,
            old_value=old_v[:256],
            new_value=new_v[:256],
            remark=remark,
        )
        if user is not None:
            log.sys_creator = user
        log.save()
    return work_order


def bom_standard_cost_rollup(product_id: str, quantity=1) -> dict:
    """BOM 标准料费卷算：优先标准成本，否则库存单位成本/最近采购价占位。"""
    bom = get_active_bom_for_product(product_id)
    if not bom:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '无启用 BOM', status_code=404)
    tree = explode_bom(bom, qty=quantity)
    lines = []
    total = Decimal('0')

    def _walk(nodes):
        nonlocal total
        for n in nodes:
            mid = n['material_id']
            qty = _qty(n['quantity'])
            std = (
                StandardCost.objects.filter(goods_id=mid, is_active=True)
                .order_by('-effective_date')
                .first()
            )
            source = 'standard'
            unit = _qty(std.unit_cost) if std else Decimal('0')
            if not std:
                inv = (
                    Inventory.objects.filter(goods_id=mid, total_quantity__gt=0)
                    .order_by('-sys_update_datetime')
                    .first()
                )
                if inv and _qty(inv.unit_cost) > 0:
                    unit = _qty(inv.unit_cost)
                    source = 'inventory'
                else:
                    goods = Goods.objects.filter(id=mid).first()
                    unit = _qty(getattr(goods, 'purchase_price', 0) or 0)
                    source = 'purchase_price' if unit > 0 else 'missing'
            amount = to_money(qty * unit)
            total += amount
            lines.append(
                {
                    'level': n['level'],
                    'material_id': mid,
                    'material_number': n.get('material_number'),
                    'material_name': n.get('material_name'),
                    'quantity': qty,
                    'unit_cost': unit,
                    'amount': amount,
                    'price_source': source,
                }
            )
            if n.get('children'):
                _walk(n['children'])

    _walk(tree.get('children') or [])
    return {
        'product_id': product_id,
        'bom_id': str(bom.id),
        'bom_number': bom.number,
        'quantity': _qty(quantity),
        'total_material_cost': to_money(total),
        'lines': lines,
    }


def wip_complete_report(
    *,
    product_id: str | None = None,
    project_id: str | None = None,
    work_center_id: str | None = None,
    start: date | None = None,
    end: date | None = None,
    status: str | None = None,
) -> list[dict]:
    """在制/完工报表：按产品/项目/时间筛选工单。"""
    qs = WorkOrder.objects.filter(is_deleted=False).exclude(status='cancelled')
    if product_id:
        qs = qs.filter(product_id=product_id)
    if project_id:
        qs = qs.filter(project_id=project_id)
    if status:
        qs = qs.filter(status=status)
    if start:
        qs = qs.filter(plan_date__gte=start)
    if end:
        qs = qs.filter(plan_date__lte=end)
    if work_center_id:
        qs = qs.filter(ops__work_center_id=work_center_id).distinct()
    rows = []
    for wo in qs.select_related('product', 'warehouse').order_by('-sys_create_datetime')[:500]:
        plan = _qty(wo.plan_qty)
        done = _qty(wo.completed_qty)
        rows.append(
            {
                'work_order_id': str(wo.id),
                'work_order_number': wo.number,
                'product_id': str(wo.product_id) if wo.product_id else None,
                'product_number': getattr(wo.product, 'number', None),
                'product_name': getattr(wo.product, 'name', None),
                'warehouse_name': getattr(wo.warehouse, 'name', None),
                'project_id': wo.project_id,
                'project_name': wo.project_name,
                'status': wo.status,
                'status_display': dict(WorkOrder.STATUS_CHOICES).get(wo.status, wo.status),
                'plan_qty': plan,
                'completed_qty': done,
                'remain_qty': max(plan - done, Decimal('0')),
                'plan_date': wo.plan_date.isoformat() if wo.plan_date else None,
                'start_date': wo.start_date.isoformat() if wo.start_date else None,
                'finish_date': wo.finish_date.isoformat() if wo.finish_date else None,
                'material_cost': _qty(wo.total_material_cost),
                'labor_cost': _qty(wo.total_labor_cost),
                'overhead_cost': _qty(wo.total_overhead_cost),
            }
        )
    return rows


def efficiency_yield_report(*, work_center_id: str | None = None) -> list[dict]:
    """效率=标准工时/实际工时；良率=合格/(合格+不良)。"""
    qs = ShopReport.objects.filter(status='posted').select_related(
        'work_order_op', 'work_center', 'work_order'
    )
    if work_center_id:
        qs = qs.filter(work_center_id=work_center_id)
    buckets: dict[str, dict] = {}
    for r in qs:
        op = r.work_order_op
        key = str(r.work_center_id or op.work_center_id or 'none')
        b = buckets.setdefault(
            key,
            {
                'work_center_id': key if key != 'none' else None,
                'work_center_name': getattr(r.work_center, 'name', None)
                or getattr(op.work_center, 'name', None),
                'std_hours': Decimal('0'),
                'actual_hours': Decimal('0'),
                'good_qty': Decimal('0'),
                'scrap_qty': Decimal('0'),
            },
        )
        # 按报工合格占比分摊标准工时（工序标准×合格/投入近似）
        std = _qty(op.std_hours) if op else Decimal('0')
        plan = _qty(getattr(r.work_order, 'plan_qty', 0) or 0) or Decimal('1')
        b['std_hours'] += std * (_qty(r.good_qty) / plan)
        b['actual_hours'] += _qty(r.labor_hours)
        b['good_qty'] += _qty(r.good_qty)
        b['scrap_qty'] += _qty(r.scrap_qty)
    rows = []
    for b in buckets.values():
        actual = b['actual_hours']
        good = b['good_qty']
        scrap = b['scrap_qty']
        inp = good + scrap
        rows.append(
            {
                **b,
                'efficiency': to_money(b['std_hours'] / actual, '0.0001') if actual > 0 else None,
                'yield_rate': to_money(good / inp, '0.0001') if inp > 0 else None,
            }
        )
    return rows


def cost_analysis_report(*, product_id: str | None = None, limit: int = 50) -> list[dict]:
    qs = WorkOrder.objects.filter(is_deleted=False).exclude(status='cancelled')
    if product_id:
        qs = qs.filter(product_id=product_id)
    rows = []
    for wo in qs.select_related('product').order_by('-sys_create_datetime')[:limit]:
        mat = _qty(wo.total_material_cost)
        lab = _qty(wo.total_labor_cost)
        oh = _qty(wo.total_overhead_cost)
        total = mat + lab + oh
        qty = _qty(wo.completed_qty) or _qty(wo.plan_qty) or Decimal('1')
        rows.append(
            {
                'work_order_id': str(wo.id),
                'work_order_number': wo.number,
                'product_number': getattr(wo.product, 'number', None),
                'product_name': getattr(wo.product, 'name', None),
                'status': wo.status,
                'material_cost': mat,
                'labor_cost': lab,
                'overhead_cost': oh,
                'total_cost': total,
                'unit_cost': to_money(total / qty),
                'material_pct': to_money(mat / total, '0.0001') if total > 0 else None,
                'labor_pct': to_money(lab / total, '0.0001') if total > 0 else None,
                'overhead_pct': to_money(oh / total, '0.0001') if total > 0 else None,
            }
        )
    return rows


def cost_variance_report(*, product_id: str | None = None, limit: int = 50) -> list[dict]:
    """
    M6-08：标准 vs 实际差异（简化）。
    - 料价差 ≈ (实际料费/实际产量 − 标准单位料费) × 实际产量
    - 料量差 ≈ (实际领用约当产量 − 计划产量) × 标准单位料费（无明细时用计划量近似）
    - 效率差 ≈ (实际工时 − 标准工时) × 实际人工/实际工时
    """
    qs = (
        WorkOrder.objects.filter(is_deleted=False)
        .exclude(status__in=('cancelled', 'draft'))
        .select_related('product')
        .order_by('-sys_create_datetime')
    )
    if product_id:
        qs = qs.filter(product_id=product_id)

    rows = []
    for wo in qs[:limit]:
        actual_qty = _qty(wo.completed_qty) or _qty(wo.plan_qty)
        plan_qty = _qty(wo.plan_qty) or Decimal('1')
        if actual_qty <= 0:
            actual_qty = plan_qty

        std = (
            StandardCost.objects.filter(goods_id=wo.product_id, is_active=True)
            .order_by('-effective_date')
            .first()
        )
        std_mat_unit = _qty(std.material_cost) if std else Decimal('0')
        std_lab_unit = _qty(std.labor_cost) if std else Decimal('0')
        std_oh_unit = _qty(std.overhead_cost) if std else Decimal('0')
        std_unit = _qty(std.unit_cost) if std else (std_mat_unit + std_lab_unit + std_oh_unit)

        actual_mat = _qty(wo.total_material_cost)
        actual_lab = _qty(wo.total_labor_cost)
        actual_oh = _qty(wo.total_overhead_cost)
        actual_total = actual_mat + actual_lab + actual_oh
        actual_unit = to_money(actual_total / actual_qty) if actual_qty else Decimal('0')

        # 料价差：按实际产量上的单位料费差
        actual_mat_unit = to_money(actual_mat / actual_qty) if actual_qty else Decimal('0')
        price_var = to_money((actual_mat_unit - std_mat_unit) * actual_qty)
        # 料量差：产量偏离计划
        qty_var = to_money((actual_qty - plan_qty) * std_mat_unit)

        ops = list(WorkOrderOp.objects.filter(work_order=wo))
        std_hours = sum((_qty(o.std_hours) for o in ops), Decimal('0'))
        reports = ShopReport.objects.filter(work_order=wo, status='posted')
        actual_hours = _qty(
            reports.aggregate(s=Sum('labor_hours'))['s'] or 0
        )
        if actual_hours <= 0:
            actual_hours = sum((_qty(o.actual_hours) for o in ops), Decimal('0'))
        labor_rate = (
            to_money(actual_lab / actual_hours, '0.0001') if actual_hours > 0 else Decimal('0')
        )
        efficiency_var = to_money((actual_hours - std_hours) * labor_rate)

        std_total = to_money(std_unit * actual_qty)
        total_var = to_money(actual_total - std_total)

        rows.append(
            {
                'work_order_id': str(wo.id),
                'work_order_number': wo.number,
                'product_id': str(wo.product_id),
                'product_number': getattr(wo.product, 'number', None),
                'product_name': getattr(wo.product, 'name', None),
                'status': wo.status,
                'plan_qty': plan_qty,
                'actual_qty': actual_qty,
                'std_unit_cost': std_unit,
                'actual_unit_cost': actual_unit,
                'std_total_cost': std_total,
                'actual_total_cost': actual_total,
                'price_variance': price_var,
                'qty_variance': qty_var,
                'efficiency_variance': efficiency_var,
                'total_variance': total_var,
                'std_hours': std_hours,
                'actual_hours': actual_hours,
                'has_standard': bool(std),
            }
        )
    return rows


def atp_ctp_promise(product_id: str, quantity, as_of: date | None = None) -> dict:
    """
    简化 ATP/CTP：
    - ATP：现存量 − 安全库存 + 在制剩余
    - CTP：不足部分按工作中心日产能推算最早完工日
    """
    qty = _qty(quantity)
    if qty <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '需求数量无效')
    day0 = as_of or date.today()
    on_hand = _qty(
        Inventory.objects.filter(goods_id=product_id).aggregate(s=Sum('total_quantity'))['s'] or 0
    )
    param = resolve_plan_param(product_id)
    safety = _qty(param.safety_stock) if param else Decimal('0')
    lead = int(param.lead_time_days) if param else 1
    wip = Decimal('0')
    for wo in WorkOrder.objects.filter(
        product_id=product_id, status__in=('released', 'processing')
    ):
        rem = _qty(wo.plan_qty) - _qty(wo.completed_qty)
        if rem > 0:
            wip += rem
    available = on_hand - safety + wip
    short = max(qty - available, Decimal('0'))
    basis = {
        'on_hand': on_hand,
        'safety_stock': safety,
        'wip_supply': wip,
        'available': available,
        'demand': qty,
        'shortage': short,
        'lead_time_days': lead,
    }
    if short <= 0:
        return {
            'product_id': product_id,
            'promised_date': day0,
            'mode': 'ATP',
            'basis': basis,
            'message': '库存+在制可满足',
        }
    bom_routing = Routing.objects.filter(product_id=product_id, is_active=True).first()
    daily = Decimal('8')
    if bom_routing:
        op = (
            RoutingOp.objects.filter(routing=bom_routing)
            .select_related('work_center')
            .order_by('seq')
            .first()
        )
        if op and op.work_center_id:
            capped = _qty(op.work_center.daily_capacity) * (
                _qty(op.work_center.efficiency) / Decimal('100')
            )
            if capped > 0:
                daily = capped
    if daily > 0:
        days_need = int((short / daily).to_integral_value(rounding=ROUND_UP))
    else:
        days_need = lead
    days_need = max(days_need, lead)
    return {
        'product_id': product_id,
        'promised_date': day0 + timedelta(days=days_need),
        'mode': 'CTP',
        'basis': {**basis, 'daily_capacity_hours': daily, 'ctp_days': days_need},
        'message': f'缺 {short}，按产能约 {days_need} 天',
    }


@transaction.atomic
def upsert_standard_cost(
    *,
    goods_id: str,
    material_cost=0,
    labor_cost=0,
    overhead_cost=0,
    effective_date: date | None = None,
    remark: str | None = None,
) -> StandardCost:
    mat = _qty(material_cost)
    lab = _qty(labor_cost)
    oh = _qty(overhead_cost)
    unit = to_money(mat + lab + oh, '0.0001')
    eff = effective_date or date.today()
    StandardCost.objects.filter(goods_id=goods_id, is_active=True).update(is_active=False)
    return StandardCost.objects.create(
        goods_id=goods_id,
        material_cost=mat,
        labor_cost=lab,
        overhead_cost=oh,
        unit_cost=unit,
        effective_date=eff,
        is_active=True,
        remark=remark,
    )


@transaction.atomic
def create_standard_cost_reval(
    *,
    goods_id: str,
    new_unit_cost,
    reval_date: date | None = None,
    remark: str | None = None,
) -> StandardCostReval:
    old = (
        StandardCost.objects.filter(goods_id=goods_id, is_active=True)
        .order_by('-effective_date')
        .first()
    )
    old_u = _qty(old.unit_cost) if old else Decimal('0')
    new_u = _qty(new_unit_cost)
    inv_qty = _qty(
        Inventory.objects.filter(goods_id=goods_id).aggregate(s=Sum('total_quantity'))['s'] or 0
    )
    variance = to_money((new_u - old_u) * inv_qty)
    reval = StandardCostReval.objects.create(
        number=StandardCostReval.get_number(),
        reval_date=reval_date or date.today(),
        goods_id=goods_id,
        old_unit_cost=old_u,
        new_unit_cost=new_u,
        inventory_qty=inv_qty,
        variance_amount=variance,
        status='draft',
        remark=remark,
    )
    return reval


@transaction.atomic
def post_standard_cost_reval(reval: StandardCostReval) -> StandardCostReval:
    if reval.status != 'draft':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '仅草稿可过账')
    upsert_standard_cost(
        goods_id=str(reval.goods_id),
        material_cost=reval.new_unit_cost,
        labor_cost=0,
        overhead_cost=0,
        effective_date=reval.reval_date,
        remark=f'重估 {reval.number}',
    )
    voucher_id = None
    variance = _qty(reval.variance_amount)
    if variance != 0:
        try:
            from core.erp.ledger_service import (
                SUBJ_INVENTORY,
                SUBJ_MANUFACTURE_COST,
                SUBJ_OTHER_COST,
                _entry,
                create_voucher,
                get_subject,
            )

            inv = get_subject(SUBJ_INVENTORY)
            try:
                offset = get_subject(SUBJ_MANUFACTURE_COST)
            except Exception:
                offset = get_subject(SUBJ_OTHER_COST)
            amt = abs(variance)
            summary = f'标准成本重估 {reval.number}'
            goods = reval.goods
            # 标准成本上升：借存货 / 贷制造费用（增值）；下降则相反
            if variance > 0:
                entries = [
                    _entry(
                        inv,
                        debit=amt,
                        summary=summary,
                        aux_inventory_id=str(reval.goods_id),
                        aux_inventory_name=getattr(goods, 'name', None),
                    ),
                    _entry(offset, credit=amt, summary=summary),
                ]
            else:
                entries = [
                    _entry(offset, debit=amt, summary=summary),
                    _entry(
                        inv,
                        credit=amt,
                        summary=summary,
                        aux_inventory_id=str(reval.goods_id),
                        aux_inventory_name=getattr(goods, 'name', None),
                    ),
                ]
            voucher = create_voucher(
                voucher_date=reval.reval_date,
                summary=summary,
                entries=entries,
                source_type='standard_cost_reval',
                source_id=str(reval.id),
                source_number=reval.number,
                status='posted',
                auto_post=True,
            )
            voucher_id = str(voucher.id)
        except Exception:
            voucher_id = None
    reval.status = 'posted'
    reval.voucher_id = voucher_id
    reval.save(update_fields=['status', 'voucher_id', 'sys_update_datetime'])
    return reval


@transaction.atomic
def create_op_subcontract(
    *,
    work_order_id: str,
    work_order_op_id: str,
    supplier_id: str,
    process_unit_price=0,
    due_date: date | None = None,
    remark: str | None = None,
    user=None,
):
    """工序委外：为外协工序建委外单，并将工序标为 skipped（厂内不再报工）。"""
    from core.erp.subcontract_service import create_subcontract_order, confirm_subcontract_order

    wo = WorkOrder.objects.filter(id=work_order_id, is_deleted=False).first()
    if not wo:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '工单不存在', status_code=404)
    op = WorkOrderOp.objects.filter(id=work_order_op_id, work_order=wo).first()
    if not op:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '工序不存在', status_code=404)
    if not op.is_outsource:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '该工序未标记外协')
    if op.status == 'done':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '工序已完工')
    rem = _qty(wo.plan_qty) - _qty(wo.completed_qty)
    order = create_subcontract_order(
        supplier_id=supplier_id,
        product_id=str(wo.product_id),
        warehouse_id=str(wo.warehouse_id),
        plan_qty=rem if rem > 0 else _qty(wo.plan_qty),
        process_unit_price=process_unit_price,
        due_date=due_date,
        work_order_id=str(wo.id),
        remark=remark or f'工序委外 {op.seq} {op.name}',
        user=user,
    )
    order.work_order_op_id = op.id
    order.save(update_fields=['work_order_op_id', 'sys_update_datetime'])
    confirm_subcontract_order(order)
    op.status = 'skipped'
    op.save(update_fields=['status', 'sys_update_datetime'])
    return order


def schedule_overload_hints(load_rows: list[dict]) -> list[dict]:
    """超载工作中心提示，回写到相关在制工单 remark 前缀（非破坏）。"""
    hints = []
    for row in load_rows:
        rate = float(row.get('load_rate') or 0)
        if rate <= 1.0:
            continue
        wc_id = row.get('work_center_id')
        hint = {
            'work_center_id': wc_id,
            'work_center_name': row.get('work_center_name'),
            'load_rate': rate,
            'message': f"产能超载 {rate * 100:.0f}%",
        }
        if wc_id:
            ops = WorkOrderOp.objects.filter(
                work_center_id=wc_id,
                work_order__status__in=('released', 'processing'),
                is_outsource=False,
            ).select_related('work_order')[:20]
            touched = []
            for op in ops:
                tag = '[产能超载]'
                wo = op.work_order
                if wo.remark and tag in wo.remark:
                    touched.append(wo.number)
                    continue
                wo.remark = f'{tag}{wo.remark or ""}'[:512]
                wo.save(update_fields=['remark', 'sys_update_datetime'])
                touched.append(wo.number)
            hint['work_orders'] = touched
        hints.append(hint)
    return hints


def list_factories():
    return list(Factory.objects.filter(is_deleted=False, is_active=True).order_by('number'))
