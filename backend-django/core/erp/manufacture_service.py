# -*- coding: utf-8 -*-
"""轻量生产服务：下达、分批领退料、完工、总览"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Iterable, Optional

from django.db import transaction
from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.bom_service import get_active_bom_for_product
from core.erp.budget_control import resolve_business_project_by_accounting_id
from core.erp.cost_service import apply_inbound_cost
from core.erp.goods_model import Inventory
from core.erp.manufacture_model import (
    Bom,
    BomItem,
    WorkOrder,
    WorkOrderIssue,
    WorkOrderIssueLine,
    WorkOrderMaterial,
)
from core.erp.money_utils import to_money
from core.erp.other_out_service import apply_other_out_status_change
from core.erp.outbound_service import apply_inbound_line
from core.erp.project_policy import assert_doc_project_required, assert_project_accepts_cost
from core.erp.stock_flow_service import StockFlowService
from core.erp.stock_operation_model import OtherIn, OtherInItem, OtherOut, OtherOutItem


def _qty(value) -> Decimal:
    return to_money(value, '0.0001')


def _with_loss(qty_per: Decimal, loss_rate: Decimal) -> Decimal:
    rate = to_money(loss_rate or 0, '0.01')
    return _qty(qty_per * (Decimal('1') + rate / Decimal('100')))


def _assert_wo_operable(work_order: WorkOrder, action: str):
    if work_order.status in ('closed', 'cancelled', 'completed'):
        if work_order.status == 'completed' and action == 'close':
            return
        raise_business_error(
            ErrorCode.ERP_WO_STATUS_FORBIDDEN,
            f'工单已{dict(WorkOrder.STATUS_CHOICES).get(work_order.status, work_order.status)}，不可{action}',
        )


def assert_work_order_cost_mutable(
    work_order: WorkOrder, *, voucher_date: date | None = None
) -> None:
    """G6：新凭证日须期间开放；工单历史凭证若已在结账期则禁止再改成本。"""
    from django.db.models import Q

    from core.erp.ledger_model import Voucher
    from core.erp.ledger_service import (
        assert_period_open,
        ensure_default_book,
        get_or_create_period,
    )

    biz = voucher_date or date.today()
    assert_period_open(biz)

    other_out_ids = [
        str(i)
        for i in work_order.issues.exclude(other_out_id=None).values_list(
            'other_out_id', flat=True
        )
    ]
    q = Q(source_type='production_in', source_number=work_order.number) | Q(
        source_type='work_order_return', source_number=work_order.number
    )
    if other_out_ids:
        q |= Q(source_type='other_out', source_id__in=other_out_ids)
    try:
        from core.erp.cost_alloc_model import WoCostAlloc

        alloc_ids = [
            str(a)
            for a in WoCostAlloc.objects.filter(
                lines__work_order_id=work_order.id
            )
            .values_list('id', flat=True)
            .distinct()
        ]
        if alloc_ids:
            q |= Q(source_type='wo_cost_alloc', source_id__in=alloc_ids)
    except Exception:
        pass

    book = ensure_default_book()
    for v in Voucher.objects.filter(q).only('voucher_date', 'number'):
        if not v.voucher_date:
            continue
        period = get_or_create_period(
            v.voucher_date.year, v.voucher_date.month, book=book
        )
        if period.status == 'closed':
            raise_business_error(
                ErrorCode.ERP_PERIOD_CLOSED,
                f'工单 {work_order.number} 已有凭证落在已结账期间 '
                f'{period.period_key}，禁止再改成本（可走差异/重估）',
                data={'year': period.year, 'month': period.month},
            )


def snapshot_materials_from_bom(work_order: WorkOrder):
    """按 BOM × 计划数量生成工单用料。"""
    if not work_order.bom_id:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '工单未关联 BOM')
    WorkOrderMaterial.objects.filter(work_order=work_order).delete()
    items = list(BomItem.objects.filter(bom_id=work_order.bom_id).select_related('material', 'unit'))
    if not items:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'BOM 无明细，无法下达')
    plan_qty = _qty(work_order.plan_qty)
    for item in items:
        planned = _qty(_with_loss(_qty(item.qty_per), _qty(item.loss_rate)) * plan_qty)
        WorkOrderMaterial.objects.create(
            work_order=work_order,
            material_id=item.material_id,
            unit_id=item.unit_id,
            planned_qty=planned,
            issued_qty=0,
            unit_cost=0,
            amount=0,
            remark=item.remark,
        )


@transaction.atomic
def release_work_order(work_order: WorkOrder) -> WorkOrder:
    if work_order.status != 'draft':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '仅草稿工单可下达')
    if _qty(work_order.plan_qty) <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '计划数量必须大于 0')
    snapshot_materials_from_bom(work_order)
    if work_order.routing_id:
        from core.erp.routing_service import snapshot_ops_from_routing

        snapshot_ops_from_routing(work_order)
    work_order.status = 'released'
    if not work_order.plan_date:
        work_order.plan_date = date.today()
    work_order.save(update_fields=['status', 'plan_date', 'sys_update_datetime'])
    from core.erp.barcode_service import generate_work_order_barcodes

    generate_work_order_barcodes(work_order)
    return work_order


def _normalize_issue_lines(
    materials: list[WorkOrderMaterial],
    lines: Optional[Iterable[dict]],
    *,
    for_return: bool = False,
    over_issue_request=None,
) -> list[tuple[WorkOrderMaterial, Decimal]]:
    by_material = {str(m.material_id): m for m in materials}
    result: list[tuple[WorkOrderMaterial, Decimal]] = []

    if lines is None:
        if for_return:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '退料必须指定明细')
        for line in materials:
            remain = _qty(line.planned_qty) - _qty(line.issued_qty)
            if remain > 0:
                result.append((line, remain))
        return result

    seen: set[str] = set()
    for raw in lines:
        material_id = str(raw.get('material_id') or '')
        qty = _qty(raw.get('quantity'))
        if not material_id:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '领退料明细缺少物料')
        if qty <= 0:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '领退料数量必须大于 0')
        if material_id in seen:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'物料 {material_id} 重复')
        seen.add(material_id)
        line = by_material.get(material_id)
        if not line:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'物料不在工单用料中: {material_id}')

        if for_return:
            available = _qty(line.issued_qty)
            if qty > available:
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    f'{line.material.name if line.material_id else material_id} 退料数量超出已领 {available}',
                )
        else:
            from core.erp.mfg_ext_service import over_issue_allowed_qty
            from core.erp.over_issue_service import allowed_issue_qty, require_approval_for_over

            remain = allowed_issue_qty(line, over_issue_request=over_issue_request)
            if qty > remain:
                tol_remain = over_issue_allowed_qty(line.planned_qty, line.issued_qty)
                if require_approval_for_over() and qty > tol_remain and not over_issue_request:
                    raise_business_error(
                        ErrorCode.COMMON_VALIDATION_ERROR,
                        f'{line.material.name if line.material_id else material_id} '
                        f'超出超领容差（可领 {tol_remain}），请先提交超领审批',
                    )
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    f'{line.material.name if line.material_id else material_id} 领料数量超出可领 {remain}',
                )
        result.append((line, qty))
    return result


def _prepare_issue_rows(
    work_order: WorkOrder,
    materials: list[WorkOrderMaterial],
    lines: Optional[list[dict]],
    *,
    over_issue_request=None,
) -> list[dict]:
    """组装领料行：支持 actual_material_id / substitute_material_id 替代实发。"""
    from core.erp.bom_service import resolve_substitute

    base = _normalize_issue_lines(
        materials, lines, for_return=False, over_issue_request=over_issue_request
    )
    raw_by_material: dict[str, dict] = {}
    if lines:
        for raw in lines:
            raw_by_material[str(raw.get('material_id'))] = raw

    rows = []
    for line, planned_qty in base:
        raw = raw_by_material.get(str(line.material_id), {})
        actual_id = raw.get('actual_material_id') or raw.get('substitute_material_id')
        actual_material_id, actual_unit_id, ratio, is_sub = resolve_substitute(
            work_order, str(line.material_id), actual_id
        )
        actual_qty = _qty(planned_qty * ratio)
        # 有单位换算时按库存单位落账（M1-11）
        from core.erp.uom_service import to_stock_unit_qty

        stock_qty, stock_unit_id = to_stock_unit_qty(
            actual_material_id, actual_qty, actual_unit_id, strict=False
        )
        rows.append(
            {
                'line': line,
                'planned_qty': planned_qty,
                'actual_material_id': actual_material_id,
                'actual_unit_id': stock_unit_id or actual_unit_id,
                'actual_qty': stock_qty,
                'is_substitute': is_sub,
            }
        )
    return rows


def _refresh_materials_issued_flag(work_order: WorkOrder) -> None:
    has_issued = work_order.materials.filter(issued_qty__gt=0).exists()
    work_order.materials_issued = has_issued
    if not has_issued:
        work_order.other_out = None


def _create_issue_header(
    work_order: WorkOrder,
    *,
    issue_type: str,
    issue_date: date,
    total_quantity: Decimal,
    total_amount: Decimal,
    remark: str | None,
) -> WorkOrderIssue:
    issue = WorkOrderIssue(
        work_order=work_order,
        number=WorkOrderIssue.get_number(),
        issue_type=issue_type,
        issue_date=issue_date,
        total_quantity=total_quantity,
        total_amount=total_amount,
        remark=remark,
    )
    if work_order.sys_creator_id:
        issue.sys_creator_id = work_order.sys_creator_id
    issue.save()
    return issue


@transaction.atomic
def issue_work_order_materials(
    work_order: WorkOrder,
    lines: Optional[list[dict]] = None,
    *,
    issue_date: date | None = None,
    remark: str | None = None,
    over_issue_request_id: str | None = None,
) -> WorkOrder:
    """
    工单领料（支持分批）：
    - lines=None：按未领全量领一次（兼容旧 POST /issue）
    - lines=[{material_id, quantity}]：按本次明细领料
    - over_issue_request_id：超容差领料时绑定已批准超领单
    """
    _assert_wo_operable(work_order, '领料')
    if work_order.status not in ('released', 'processing'):
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '当前状态不可领料')
    assert_work_order_cost_mutable(work_order, voucher_date=issue_date or date.today())

    assert_doc_project_required(work_order, doc_label='工单领料', new_status='processing')
    if work_order.project_id:
        proj = resolve_business_project_by_accounting_id(work_order.project_id)
        assert_project_accepts_cost(proj, doc_label='工单领料')

    materials = list(work_order.materials.select_related('material').all())
    if not materials:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '工单无用料明细')

    over_req = None
    if over_issue_request_id:
        from core.erp.mfg_ext_model import OverIssueRequest

        over_req = (
            OverIssueRequest.objects.filter(
                id=over_issue_request_id, work_order=work_order, is_deleted=False
            )
            .prefetch_related('lines')
            .first()
        )
        if not over_req:
            raise_business_error(ErrorCode.COMMON_NOT_FOUND, '超领审批单不存在', status_code=404)
        if over_req.status != 'approved':
            raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '超领单未批准，不可领料')

    issue_rows = _prepare_issue_rows(
        work_order, materials, lines, over_issue_request=over_req
    )
    if not issue_rows:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无可领料数量')

    # 记录领料前 issued，供超领额度扣减
    pre_issued = {str(r['line'].material_id): _qty(r['line'].issued_qty) for r in issue_rows}

    biz_date = issue_date or date.today()
    total_qty = sum((row['actual_qty'] for row in issue_rows), Decimal('0'))
    other_out = OtherOut(
        number=OtherOut.get_number(),
        type='material',
        warehouse_id=work_order.warehouse_id,
        out_date=biz_date,
        project_id=work_order.project_id,
        project_name=work_order.project_name,
        total_quantity=total_qty,
        status='pending',
        remark=remark or f'工单领料 {work_order.number}',
    )
    if work_order.sys_creator_id:
        other_out.sys_creator_id = work_order.sys_creator_id
    other_out.save()

    for row in issue_rows:
        OtherOutItem.objects.create(
            other_out=other_out,
            goods_id=row['actual_material_id'],
            unit_id=row['actual_unit_id'],
            quantity=row['actual_qty'],
            price=Decimal('0'),
            amount=Decimal('0'),
            remark=(
                f"工单 {work_order.number}"
                + ('（替代料）' if row['is_substitute'] else '')
            ),
        )

    apply_other_out_status_change(
        other_out, 'approved', modifier=None, reason=f'工单领料 {work_order.number}'
    )
    other_out.refresh_from_db()

    cost_by_goods: dict[str, tuple[Decimal, Decimal, Decimal]] = {}
    for item in other_out.items.all():
        qty = _qty(item.quantity)
        unit_cost = to_money(item.cost_price or 0, '0.0001')
        amount = to_money(qty * unit_cost)
        key = str(item.goods_id)
        prev = cost_by_goods.get(key)
        if prev:
            prev_qty, prev_amt, _ = prev
            new_qty = prev_qty + qty
            new_amt = to_money(prev_amt + amount)
            avg = to_money(new_amt / new_qty, '0.0001') if new_qty > 0 else to_money(0, '0.0001')
            cost_by_goods[key] = (new_qty, new_amt, avg)
        else:
            cost_by_goods[key] = (qty, amount, unit_cost)

    issue = _create_issue_header(
        work_order,
        issue_type='issue',
        issue_date=biz_date,
        total_quantity=total_qty,
        total_amount=Decimal('0'),
        remark=remark or f'工单领料 {work_order.number}',
    )
    issue.other_out = other_out
    issue.save(update_fields=['other_out', 'sys_update_datetime'])

    total_cost = Decimal('0')
    for row in issue_rows:
        line = row['line']
        planned_qty = row['planned_qty']
        packed = cost_by_goods.get(str(row['actual_material_id']))
        if packed:
            _actual_issued, line_cost, unit_cost = packed
        else:
            line_cost, unit_cost = Decimal('0'), Decimal('0')
        # 用料累计按计划量推进；成本按实发出库
        line.issued_qty = _qty(line.issued_qty) + planned_qty
        if unit_cost > 0 and _qty(line.issued_qty) > 0:
            line.unit_cost = to_money(
                (_qty(line.amount) + line_cost) / _qty(line.issued_qty), '0.0001'
            )
        line.amount = to_money(_qty(line.amount) + line_cost)
        line.save(update_fields=['issued_qty', 'unit_cost', 'amount', 'sys_update_datetime'])
        WorkOrderIssueLine.objects.create(
            issue=issue,
            material_id=row['actual_material_id'],
            planned_material_id=line.material_id if row['is_substitute'] else None,
            unit_id=row['actual_unit_id'],
            quantity=row['actual_qty'],
            unit_cost=unit_cost,
            amount=line_cost,
            is_substitute=row['is_substitute'],
            remark=f"工单 {work_order.number}" + ('（替代料）' if row['is_substitute'] else ''),
        )
        total_cost += line_cost

    issue.total_amount = to_money(total_cost)
    issue.save(update_fields=['total_amount', 'sys_update_datetime'])

    work_order.total_material_cost = to_money(_qty(work_order.total_material_cost) + total_cost)
    work_order.status = 'processing'
    work_order.other_out = other_out
    work_order.materials_issued = True
    if not work_order.start_date:
        work_order.start_date = biz_date
    work_order.save(
        update_fields=[
            'materials_issued',
            'total_material_cost',
            'status',
            'start_date',
            'other_out',
            'sys_update_datetime',
        ]
    )
    if over_req:
        from core.erp.over_issue_service import consume_over_issue_on_issue

        consume_over_issue_on_issue(over_req, issue_rows, pre_issued=pre_issued)
    return work_order


@transaction.atomic
def create_rework_work_order(
    parent: WorkOrder,
    *,
    plan_qty,
    bom_id: str | None = None,
    warehouse_id: str | None = None,
    plan_date: date | None = None,
    remark: str | None = None,
    number: str | None = None,
    user=None,
) -> WorkOrder:
    """返工/重工：继承产品与项目，成本单独归集；关联原工单。"""
    qty = _qty(plan_qty)
    if qty <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '返工数量必须大于 0')
    if parent.status == 'cancelled':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '已取消工单不可开返工')

    bom = None
    if bom_id:
        bom = Bom.objects.filter(id=bom_id, is_active=True).first()
        if not bom:
            raise_business_error(ErrorCode.COMMON_NOT_FOUND, 'BOM 不存在或未启用', status_code=404)
        if str(bom.product_id) != str(parent.product_id):
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '返工 BOM 须与原工单产品一致')
    else:
        # S30：统一按生命周期解析（已发布且在生效期内）
        bom = get_active_bom_for_product(str(parent.product_id))
        if not bom:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无启用 BOM，无法开返工')

    wo = WorkOrder(
        number=number or WorkOrder.get_number(),
        bom=bom,
        routing_id=parent.routing_id,
        product_id=parent.product_id,
        warehouse_id=warehouse_id or parent.warehouse_id,
        plan_qty=qty,
        plan_date=plan_date or date.today(),
        project_id=parent.project_id,
        project_name=parent.project_name,
        source_type='rework',
        source_id=str(parent.id),
        source_number=parent.number,
        parent_work_order=parent,
        remark=remark or f'返工自 {parent.number}',
        status='draft',
    )
    if user is not None:
        wo.sys_creator = user
    wo.save()
    return wo


def _post_return_voucher(
    work_order: WorkOrder,
    issue: WorkOrderIssue,
    line_costs: list[tuple[str, object, Decimal]],
) -> None:
    """退料红冲：借 1405 / 贷 4001（或 5401）。"""
    from common.business_exceptions import BusinessException
    from core.erp.ledger_service import (
        SUBJ_COGS,
        SUBJ_INVENTORY,
        _aux_dept_project,
        _entry,
        create_voucher,
        get_subject,
    )

    total = sum((amt for _, _, amt in line_costs), Decimal('0'))
    if total <= 0:
        return

    summary = f'工单退料 {work_order.number} / {issue.number}'
    dims = _aux_dept_project(work_order)
    try:
        cost_subject = get_subject('4001')
    except BusinessException:
        cost_subject = get_subject(SUBJ_COGS)

    entries = [
        _entry(
            get_subject(SUBJ_INVENTORY),
            debit=amt,
            summary=summary,
            aux_inventory_id=str(goods_id),
            aux_inventory_name=getattr(goods, 'name', None),
        )
        for goods_id, goods, amt in line_costs
        if amt > 0
    ]
    entries.append(_entry(cost_subject, credit=total, summary=summary, **dims))
    create_voucher(
        voucher_date=issue.issue_date or date.today(),
        summary=summary,
        entries=entries,
        source_type='work_order_return',
        source_id=str(issue.id),
        source_number=issue.number,
        status='posted',
        auto_post=True,
    )


@transaction.atomic
def return_work_order_materials(
    work_order: WorkOrder,
    lines: list[dict],
    *,
    issue_date: date | None = None,
    remark: str | None = None,
) -> WorkOrder:
    """工单退料：OtherIn 入库 + 凭证红冲（借存货 / 贷生产成本）。"""
    _assert_wo_operable(work_order, '退料')
    if work_order.status not in ('released', 'processing'):
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '当前状态不可退料')
    assert_work_order_cost_mutable(work_order, voucher_date=issue_date or date.today())

    materials = list(work_order.materials.select_related('material').all())
    if not materials:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '工单无用料明细')

    return_lines = _normalize_issue_lines(materials, lines, for_return=True)
    if not return_lines:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无退料明细')

    biz_date = issue_date or date.today()
    total_qty = sum((qty for _, qty in return_lines), Decimal('0'))

    other_in = OtherIn(
        number=OtherIn.get_number(),
        type='other',
        warehouse_id=work_order.warehouse_id,
        in_date=biz_date,
        total_quantity=total_qty,
        status='pending',
        remark=remark or f'工单退料 {work_order.number}',
    )
    if work_order.sys_creator_id:
        other_in.sys_creator_id = work_order.sys_creator_id
    other_in.save()

    priced: list[tuple[WorkOrderMaterial, Decimal, Decimal, Decimal]] = []
    for line, qty in return_lines:
        unit_cost = to_money(line.unit_cost or 0, '0.0001')
        amount = to_money(qty * unit_cost)
        OtherInItem.objects.create(
            other_in=other_in,
            goods_id=line.material_id,
            unit_id=line.unit_id,
            quantity=qty,
            price=to_money(unit_cost),
            amount=amount,
            remark=f'工单退料 {work_order.number}',
        )
        priced.append((line, qty, unit_cost, amount))

    # 审核入库（库存加回）
    other_in.status = 'approved'
    other_in.save(update_fields=['status', 'sys_update_datetime'])
    for item in other_in.items.select_related('goods').all():
        apply_inbound_line(
            warehouse_id=other_in.warehouse_id,
            goods=item.goods,
            quantity=item.quantity,
            business_type='other_in',
            order_type='other_in',
            order_id=str(other_in.id),
            order_number=other_in.number,
            flow_date=datetime.combine(other_in.in_date, datetime.now().time()),
            unit_price=item.price,
            preferred_batch_id=str(item.batch_id) if item.batch_id else None,
            production_date=other_in.in_date,
        )

    issue = _create_issue_header(
        work_order,
        issue_type='return',
        issue_date=biz_date,
        total_quantity=total_qty,
        total_amount=Decimal('0'),
        remark=remark or f'工单退料 {work_order.number}',
    )
    issue.other_in = other_in
    issue.save(update_fields=['other_in', 'sys_update_datetime'])

    total_cost = Decimal('0')
    voucher_rows: list[tuple[str, object, Decimal]] = []
    for line, qty, unit_cost, amount in priced:
        line.issued_qty = _qty(line.issued_qty) - qty
        if line.issued_qty < 0:
            line.issued_qty = Decimal('0')
        line.amount = to_money(max(_qty(line.amount) - amount, Decimal('0')))
        if _qty(line.issued_qty) <= 0:
            line.issued_qty = Decimal('0')
            line.amount = Decimal('0')
            line.unit_cost = Decimal('0')
        line.save(update_fields=['issued_qty', 'unit_cost', 'amount', 'sys_update_datetime'])
        WorkOrderIssueLine.objects.create(
            issue=issue,
            material_id=line.material_id,
            unit_id=line.unit_id,
            quantity=qty,
            unit_cost=unit_cost,
            amount=amount,
            remark=f'工单退料 {work_order.number}',
        )
        total_cost += amount
        voucher_rows.append((str(line.material_id), line.material, amount))

    issue.total_amount = to_money(total_cost)
    issue.save(update_fields=['total_amount', 'sys_update_datetime'])

    work_order.total_material_cost = to_money(
        max(_qty(work_order.total_material_cost) - total_cost, Decimal('0'))
    )
    _refresh_materials_issued_flag(work_order)
    # 全部退净且未开工完成：回到 released，便于再领
    if not work_order.materials_issued and _qty(work_order.completed_qty) <= 0:
        work_order.status = 'released'
        work_order.start_date = None
    work_order.save(
        update_fields=[
            'materials_issued',
            'total_material_cost',
            'status',
            'start_date',
            'other_out',
            'sys_update_datetime',
        ]
    )

    _post_return_voucher(work_order, issue, voucher_rows)
    return work_order


def list_work_order_issues(work_order: WorkOrder):
    return (
        WorkOrderIssue.objects.filter(work_order=work_order)
        .select_related('other_out', 'other_in')
        .prefetch_related('lines__material', 'lines__planned_material', 'lines__unit')
        .order_by('-sys_create_datetime')
    )


def shortage_analysis(work_order: WorkOrder) -> dict:
    """
    欠料分析：缺口 = max(0, 计划 − 已领 − 仓库可用库存)。
    P0 不计在途/分配量。
    """
    materials = list(work_order.materials.select_related('material', 'unit').all())
    inv_map: dict[str, Decimal] = {}
    if materials:
        goods_ids = [m.material_id for m in materials]
        for row in Inventory.objects.filter(
            warehouse_id=work_order.warehouse_id, goods_id__in=goods_ids
        ):
            inv_map[str(row.goods_id)] = _qty(row.total_quantity)

    lines = []
    has_shortage = False
    for line in materials:
        planned = _qty(line.planned_qty)
        issued = _qty(line.issued_qty)
        remain_need = max(planned - issued, Decimal('0'))
        available = inv_map.get(str(line.material_id), Decimal('0'))
        gap = max(remain_need - available, Decimal('0'))
        suggest_purchase = gap
        if gap > 0:
            has_shortage = True
        lines.append(
            {
                'material_id': str(line.material_id),
                'material_number': getattr(line.material, 'number', None),
                'material_name': getattr(line.material, 'name', None),
                'unit_id': str(line.unit_id) if line.unit_id else None,
                'unit_name': getattr(line.unit, 'name', None),
                'planned_qty': planned,
                'issued_qty': issued,
                'remain_need': remain_need,
                'available_qty': available,
                'shortage_qty': gap,
                'suggest_purchase_qty': suggest_purchase,
            }
        )
    return {
        'work_order_id': str(work_order.id),
        'work_order_number': work_order.number,
        'warehouse_id': str(work_order.warehouse_id),
        'warehouse_name': getattr(work_order.warehouse, 'name', None),
        'has_shortage': has_shortage,
        'lines': lines,
    }


def list_shortage_work_orders() -> list[dict]:
    """在制工单欠料汇总（仅返回有缺口的）。"""
    result = []
    qs = (
        WorkOrder.objects.filter(status__in=['draft', 'released', 'processing'])
        .select_related('warehouse')
        .prefetch_related('materials__material', 'materials__unit')
        .order_by('-sys_create_datetime')
    )
    for wo in qs:
        analysis = shortage_analysis(wo)
        if analysis['has_shortage']:
            result.append(analysis)
    return result


def manufacture_overview() -> dict:
    """生产总览：KPI + 延期/欠料待办预览。"""
    today = date.today()
    status_label = dict(WorkOrder.STATUS_CHOICES)
    active_qs = WorkOrder.objects.filter(status__in=['released', 'processing'])
    in_progress = active_qs.count()
    completed_today = WorkOrder.objects.filter(
        status__in=['completed', 'closed'], finish_date=today
    ).count()

    delayed_qs = (
        active_qs.filter(plan_date__lt=today)
        .select_related('product', 'warehouse')
        .order_by('plan_date', 'number')
    )
    delayed_orders = delayed_qs.count()
    delayed_items = []
    for wo in delayed_qs[:8]:
        days_late = (today - wo.plan_date).days if wo.plan_date else 0
        delayed_items.append(
            {
                'id': str(wo.id),
                'number': wo.number,
                'product_number': getattr(wo.product, 'number', None),
                'product_name': getattr(wo.product, 'name', None),
                'status': wo.status,
                'status_display': status_label.get(wo.status, wo.status),
                'plan_date': wo.plan_date,
                'days_late': days_late,
                'warehouse_name': getattr(wo.warehouse, 'name', None),
            }
        )

    shortage_rows = list_shortage_work_orders()
    shortage_orders = len(shortage_rows)
    shortage_items = []
    for row in shortage_rows[:8]:
        lines = [ln for ln in (row.get('lines') or []) if _qty(ln.get('shortage_qty') or 0) > 0]
        shortage_items.append(
            {
                'id': row['work_order_id'],
                'number': row['work_order_number'],
                'warehouse_name': row.get('warehouse_name'),
                'shortage_line_count': len(lines),
                'shortage_qty_total': sum((_qty(ln.get('shortage_qty') or 0) for ln in lines), Decimal('0')),
            }
        )

    return {
        'in_progress': in_progress,
        'completed_today': completed_today,
        'shortage_orders': shortage_orders,
        'delayed_orders': delayed_orders,
        'as_of': today,
        'delayed_items': delayed_items,
        'shortage_items': shortage_items,
    }


def work_order_kit_ratio(work_order: WorkOrder) -> Decimal:
    """齐套率 = Σmin(issued,planned) / Σplanned（仅 planned>0）。无用料行视为 1。"""
    planned_sum = Decimal('0')
    covered = Decimal('0')
    for line in work_order.materials.all():
        planned = _qty(line.planned_qty)
        if planned <= 0:
            continue
        planned_sum += planned
        covered += min(_qty(line.issued_qty), planned)
    if planned_sum <= 0:
        return Decimal('1')
    return to_money(covered / planned_sum, '0.0001')


def assert_kit_complete_for_finish(
    work_order: WorkOrder, *, incomplete_remark: str | None = None
) -> None:
    from core.erp.mfg_ext_service import get_manufacture_setting

    cfg = get_manufacture_setting()
    threshold = to_money(cfg.kit_complete_ratio or 1, '0.0001')
    if threshold <= 0:
        return
    ratio = work_order_kit_ratio(work_order)
    if ratio + Decimal('0.00005') >= threshold:
        return
    if cfg.allow_incomplete_complete:
        note = (incomplete_remark or '').strip()
        if len(note) < 5:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f'齐套率 {ratio} 低于门槛 {threshold}，特批完工须填写说明',
            )
        return
    raise_business_error(
        ErrorCode.ERP_WO_STATUS_FORBIDDEN,
        f'齐套率 {ratio} 低于门槛 {threshold}，不可完工',
    )


@transaction.atomic
def complete_work_order(
    work_order: WorkOrder,
    complete_qty: Decimal | float | None = None,
    *,
    incomplete_remark: str | None = None,
) -> WorkOrder:
    _assert_wo_operable(work_order, '完工')
    if work_order.status not in ('processing', 'released'):
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '当前状态不可完工')
    if not work_order.materials_issued:
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '请先领料再完工')
    assert_work_order_cost_mutable(work_order)

    assert_kit_complete_for_finish(work_order, incomplete_remark=incomplete_remark)

    from core.erp.qc_service import assert_fqc_allows_complete

    assert_fqc_allows_complete(work_order)

    remain = _qty(work_order.plan_qty) - _qty(work_order.completed_qty)
    qty = _qty(complete_qty) if complete_qty is not None else remain
    if qty <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '完工数量必须大于 0')
    if qty > remain:
        raise_business_error(
            ErrorCode.ERP_WO_OVER_COMPLETE,
            f'完工数量超出剩余可完工数量 {remain}',
        )

    # 按本次完工占比分摊料+工+费（S8：无工费时退化为仅材料）
    plan = _qty(work_order.plan_qty)
    share = qty / plan if plan > 0 else Decimal('0')
    from core.erp.cost_card_service import work_order_full_unit_cost

    unit_cost = work_order_full_unit_cost(work_order, qty, share) if qty > 0 else to_money(0)

    inventory, _ = Inventory.objects.get_or_create(
        warehouse_id=work_order.warehouse_id,
        goods_id=work_order.product_id,
        defaults={'total_quantity': 0, 'initial_quantity': 0},
    )
    qty_before = float(inventory.total_quantity or 0)
    goods = work_order.product
    batch = None
    batch_qty_before = None
    if goods.enable_batch_control:
        batch = StockFlowService.ensure_in_batch(
            warehouse_id=str(work_order.warehouse_id),
            goods=goods,
            inventory=inventory,
            quantity=float(qty),
            order_number=work_order.number,
            production_date=date.today(),
        )
        batch_qty_before = float(batch.remain_quantity or 0) - float(qty)

    inventory.total_quantity = qty_before + float(qty)
    inventory.has_stock = inventory.total_quantity > 0
    inventory.save(update_fields=['total_quantity', 'has_stock', 'sys_update_datetime'])

    apply_inbound_cost(
        inventory=inventory,
        inbound_qty=float(qty),
        unit_price=unit_cost,
        qty_before=qty_before,
        batch=batch,
        batch_qty_before=batch_qty_before,
    )

    StockFlowService.create_flow(
        warehouse_id=str(work_order.warehouse_id),
        goods_id=str(work_order.product_id),
        business_type='production_in',
        order_type='work_order',
        order_id=str(work_order.id),
        order_number=work_order.number,
        change_quantity=float(qty),
        price=unit_cost,
        batch_id=str(batch.id) if batch else None,
        flow_date=datetime.now(),
        remark=f'工单完工 {work_order.number}',
    )

    work_order.completed_qty = _qty(work_order.completed_qty) + qty
    if _qty(work_order.completed_qty) >= plan:
        work_order.status = 'completed'
        work_order.finish_date = date.today()
    else:
        work_order.status = 'processing'
    work_order.save(
        update_fields=['completed_qty', 'status', 'finish_date', 'sys_update_datetime']
    )

    from core.erp.ledger_service import sync_production_in_voucher

    sync_production_in_voucher(
        work_order,
        qty=qty,
        unit_cost=unit_cost,
        complete_key=f'{work_order.id}:{work_order.completed_qty}',
        voucher_date=date.today(),
    )

    # S32：完工事件（handler 失败降级日志，不影响完工主流程）
    from core.erp.event_bus_service import WORK_ORDER_COMPLETED, publish

    publish(
        WORK_ORDER_COMPLETED,
        {
            'work_order_id': str(work_order.id),
            'work_order_number': work_order.number,
            'product_id': str(work_order.product_id),
            'completed_qty': float(qty),
            'total_completed': float(_qty(work_order.completed_qty)),
        },
    )
    return work_order


def _remaining_issued_lines(work_order: WorkOrder) -> list[dict]:
    rows = []
    for line in work_order.materials.all():
        qty = _qty(line.issued_qty)
        if qty > 0:
            rows.append({'material_id': str(line.material_id), 'quantity': qty})
    return rows


def _scrap_remaining_materials(work_order: WorkOrder, *, remark: str | None = None) -> None:
    """余料转损耗：先退库回冲，再按同量报废出库，净库存不变、成本出工单进损耗。"""
    remain = _remaining_issued_lines(work_order)
    if not remain:
        return
    scrap_tag = f'关单转损耗 {work_order.number}'
    return_work_order_materials(
        work_order,
        remain,
        remark=f'{scrap_tag}-退库',
    )
    work_order.refresh_from_db()
    biz_date = date.today()
    total_qty = sum((_qty(r['quantity']) for r in remain), Decimal('0'))
    other_out = OtherOut(
        number=OtherOut.get_number(),
        type='scrap',
        warehouse_id=work_order.warehouse_id,
        out_date=biz_date,
        project_id=work_order.project_id,
        project_name=work_order.project_name,
        total_quantity=total_qty,
        status='pending',
        remark=scrap_tag,
    )
    if work_order.sys_creator_id:
        other_out.sys_creator_id = work_order.sys_creator_id
    other_out.save()
    mat_map = {str(m.material_id): m for m in work_order.materials.all()}
    for row in remain:
        mat = mat_map.get(str(row['material_id']))
        OtherOutItem.objects.create(
            other_out=other_out,
            goods_id=row['material_id'],
            unit_id=mat.unit_id if mat else None,
            quantity=row['quantity'],
            price=Decimal('0'),
            amount=Decimal('0'),
            remark=scrap_tag,
        )
    apply_other_out_status_change(
        other_out, 'approved', modifier=None, reason=scrap_tag
    )


@transaction.atomic
def close_work_order(
    work_order: WorkOrder,
    remark: str | None = None,
    *,
    remaining_action: str | None = None,
    closed_by: str | None = None,
) -> WorkOrder:
    """关单：余料策略 return/scrap/waive；写 closed_at/closed_by。"""
    from django.utils import timezone

    if work_order.status not in ('completed', 'processing', 'released'):
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '当前状态不可关单')

    has_remain = (
        work_order.status != 'completed'
        and work_order.materials.filter(issued_qty__gt=0).exists()
    )
    action = (remaining_action or 'return').strip().lower()
    if action not in ('return', 'scrap', 'waive'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '余料策略无效')

    if has_remain:
        if action == 'return':
            raise_business_error(
                ErrorCode.ERP_WO_STATUS_FORBIDDEN, '关单前请先退回未耗用材料'
            )
        if action == 'waive':
            note = (remark or '').strip()
            if len(note) < 10:
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    '放弃余料须填写差异说明（至少10字）',
                )
        elif action == 'scrap':
            _scrap_remaining_materials(work_order, remark=remark)
            work_order.refresh_from_db()

    work_order.status = 'closed'
    work_order.close_remark = remark or work_order.close_remark
    work_order.remaining_action = action if has_remain else (remaining_action or action)
    work_order.closed_at = timezone.now()
    work_order.closed_by = (closed_by or '')[:64] or None
    if not work_order.finish_date and _qty(work_order.completed_qty) > 0:
        work_order.finish_date = date.today()
    work_order.save(
        update_fields=[
            'status',
            'close_remark',
            'remaining_action',
            'closed_at',
            'closed_by',
            'finish_date',
            'sys_update_datetime',
        ]
    )
    return work_order


@transaction.atomic
def cancel_work_order(work_order: WorkOrder) -> WorkOrder:
    if work_order.status not in ('draft', 'released'):
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '已领料或已完工工单不可直接取消')
    if work_order.materials.filter(issued_qty__gt=0).exists():
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '请先退料再取消工单')
    work_order.status = 'cancelled'
    work_order.save(update_fields=['status', 'sys_update_datetime'])
    return work_order
