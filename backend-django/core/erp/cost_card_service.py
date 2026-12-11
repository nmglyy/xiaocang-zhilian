# -*- coding: utf-8 -*-
"""S8：人工/制费归集分摊与工单成本卡"""
from __future__ import annotations

import logging
from datetime import date
from decimal import Decimal
from typing import Iterable, Optional

from django.db import transaction
from django.db.models import Q, Sum

from common.business_exceptions import BusinessException, raise_business_error
from common.error_codes import ErrorCode
from core.erp.cost_alloc_model import EquivalentFactor, LaborRate, WoCostAlloc, WoCostAllocLine
from core.erp.manufacture_model import WorkOrder, WorkOrderIssue
from core.erp.money_utils import to_money
from core.erp.routing_model import ShopReport

logger = logging.getLogger(__name__)


def _money(v) -> Decimal:
    return to_money(v)


def _qty(v) -> Decimal:
    return to_money(v, '0.0001')


def resolve_hourly_rate(rate_type: str, work_center_id: str | None = None) -> Decimal:
    """优先工作中心费率，其次全局默认（work_center 为空）。"""
    qs = LaborRate.objects.filter(rate_type=rate_type, is_active=True)
    if work_center_id:
        hit = qs.filter(work_center_id=work_center_id).order_by('-sys_update_datetime').first()
        if hit:
            return _qty(hit.hourly_rate)
    hit = qs.filter(work_center__isnull=True).order_by('-sys_update_datetime').first()
    return _qty(hit.hourly_rate) if hit else Decimal('0')


def get_default_equivalent() -> EquivalentFactor | None:
    return (
        EquivalentFactor.objects.filter(is_active=True, is_default=True).first()
        or EquivalentFactor.objects.filter(is_active=True).order_by('number').first()
    )


def _posted_reports(work_order_ids: Iterable[str], period_start=None, period_end=None):
    qs = ShopReport.objects.filter(
        work_order_id__in=list(work_order_ids), status='posted'
    ).select_related('work_center', 'work_order')
    if period_start:
        qs = qs.filter(report_date__gte=period_start)
    if period_end:
        qs = qs.filter(report_date__lte=period_end)
    return qs


def preview_labor_collect(
    work_order_ids: list[str],
    *,
    period_start: date | None = None,
    period_end: date | None = None,
) -> list[dict]:
    """按报工工时 × 人工费率预览归集行。"""
    if not work_order_ids:
        return []
    rows: dict[tuple, dict] = {}
    for report in _posted_reports(work_order_ids, period_start, period_end):
        hours = _qty(report.labor_hours)
        if hours <= 0:
            continue
        wc_id = str(report.work_center_id) if report.work_center_id else None
        rate = resolve_hourly_rate('labor', wc_id)
        amount = _money(hours * rate)
        key = (str(report.work_order_id), wc_id or '')
        bucket = rows.get(key)
        if not bucket:
            bucket = {
                'work_order_id': str(report.work_order_id),
                'work_order_number': report.work_order.number,
                'work_center_id': wc_id,
                'work_center_name': getattr(report.work_center, 'name', None),
                'hours': Decimal('0'),
                'rate': rate,
                'amount': Decimal('0'),
            }
            rows[key] = bucket
        bucket['hours'] = _qty(bucket['hours'] + hours)
        # 加权平均费率
        bucket['amount'] = _money(bucket['amount'] + amount)
        if bucket['hours'] > 0:
            bucket['rate'] = _qty(bucket['amount'] / bucket['hours'])
    return list(rows.values())


def preview_overhead_alloc(
    pool_amount: Decimal | float | int,
    work_order_ids: list[str],
    *,
    basis: str = 'hours',
    period_start: date | None = None,
    period_end: date | None = None,
) -> list[dict]:
    """按工时/产量/机时预览制费分摊。机时暂用工时近似。"""
    pool = _money(pool_amount)
    if pool <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '待分摊金额必须大于 0')
    if not work_order_ids:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请选择工单')
    if basis not in ('hours', 'qty', 'machine_hours'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'无效分摊基准: {basis}')

    bases: list[tuple[WorkOrder, Decimal]] = []
    wos = {str(w.id): w for w in WorkOrder.objects.filter(id__in=work_order_ids)}
    for wo_id in work_order_ids:
        wo = wos.get(str(wo_id))
        if not wo:
            continue
        if basis in ('hours', 'machine_hours'):
            agg = (
                _posted_reports([str(wo.id)], period_start, period_end).aggregate(s=Sum('labor_hours'))
            )
            value = _qty(agg['s'] or 0)
        else:
            value = _qty(wo.completed_qty) or _qty(wo.plan_qty)
        bases.append((wo, value))

    total_basis = sum((v for _, v in bases), Decimal('0'))
    if total_basis <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '分摊基数合计为 0，无法分摊')

    lines = []
    allocated = Decimal('0')
    for idx, (wo, value) in enumerate(bases):
        if idx == len(bases) - 1:
            amount = _money(pool - allocated)
        else:
            amount = _money(pool * value / total_basis)
            allocated += amount
        rate = resolve_hourly_rate('overhead') if basis != 'qty' else Decimal('0')
        lines.append(
            {
                'work_order_id': str(wo.id),
                'work_order_number': wo.number,
                'work_center_id': None,
                'work_center_name': None,
                'basis_value': value,
                'hours': value if basis != 'qty' else Decimal('0'),
                'rate': rate,
                'amount': amount,
            }
        )
    return lines


@transaction.atomic
def create_and_post_alloc(
    *,
    cost_type: str,
    basis: str = 'hours',
    alloc_date: date | None = None,
    pool_amount: Decimal | float | int = 0,
    work_order_ids: list[str] | None = None,
    period_start: date | None = None,
    period_end: date | None = None,
    lines: list[dict] | None = None,
    remark: str | None = None,
    auto_post: bool = True,
) -> WoCostAlloc:
    if cost_type not in ('labor', 'overhead'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '费用类型无效')

    if lines is None:
        if cost_type == 'labor':
            if not work_order_ids:
                raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请选择工单')
            lines = preview_labor_collect(
                work_order_ids, period_start=period_start, period_end=period_end
            )
        else:
            lines = preview_overhead_alloc(
                pool_amount,
                work_order_ids or [],
                basis=basis,
                period_start=period_start,
                period_end=period_end,
            )
    if not lines:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无可分摊明细')

    alloc = WoCostAlloc(
        number=WoCostAlloc.get_number(),
        alloc_date=alloc_date or date.today(),
        cost_type=cost_type,
        basis=basis,
        status='draft',
        pool_amount=_money(pool_amount) if cost_type == 'overhead' else Decimal('0'),
        period_start=period_start,
        period_end=period_end,
        remark=remark,
    )
    alloc.save()

    total = Decimal('0')
    for row in lines:
        amount = _money(row.get('amount') or 0)
        if amount <= 0 and _qty(row.get('hours') or 0) <= 0:
            continue
        line = WoCostAllocLine(
            alloc=alloc,
            work_order_id=row['work_order_id'],
            work_center_id=row.get('work_center_id') or None,
            basis_value=_qty(row.get('basis_value') or row.get('hours') or 0),
            hours=_qty(row.get('hours') or 0),
            rate=_qty(row.get('rate') or 0),
            amount=amount,
            remark=row.get('remark'),
        )
        line.save()
        total += amount

    alloc.total_amount = _money(total)
    if cost_type == 'labor':
        alloc.pool_amount = alloc.total_amount
    alloc.save(update_fields=['pool_amount', 'total_amount', 'sys_update_datetime'])

    if auto_post:
        return post_cost_alloc(alloc)
    return alloc


@transaction.atomic
def post_cost_alloc(alloc: WoCostAlloc) -> WoCostAlloc:
    if alloc.status == 'posted':
        return alloc
    if alloc.status == 'voided':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已作废分摊单不可过账')
    lines = list(alloc.lines.select_related('work_order'))
    if not lines:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '分摊明细为空')

    from core.erp.manufacture_service import assert_work_order_cost_mutable

    for line in lines:
        wo = WorkOrder.objects.select_for_update().get(id=line.work_order_id)
        assert_work_order_cost_mutable(
            wo, voucher_date=alloc.alloc_date or date.today()
        )
        if alloc.cost_type == 'labor':
            wo.total_labor_cost = _money(_money(wo.total_labor_cost) + line.amount)
            wo.save(update_fields=['total_labor_cost', 'sys_update_datetime'])
        else:
            wo.total_overhead_cost = _money(_money(wo.total_overhead_cost) + line.amount)
            wo.save(update_fields=['total_overhead_cost', 'sys_update_datetime'])

    voucher = _post_alloc_voucher(alloc, lines)
    alloc.status = 'posted'
    if voucher:
        alloc.voucher_id = str(voucher.id)
        alloc.voucher_number = getattr(voucher, 'number', None)
    alloc.save(
        update_fields=['status', 'voucher_id', 'voucher_number', 'sys_update_datetime']
    )
    return alloc


@transaction.atomic
def void_cost_alloc(alloc: WoCostAlloc, *, remark: str | None = None) -> WoCostAlloc:
    if alloc.status == 'voided':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '分摊单已作废')
    if alloc.status == 'posted':
        lines = list(alloc.lines.select_related('work_order'))
        for line in lines:
            wo = WorkOrder.objects.select_for_update().get(id=line.work_order_id)
            if alloc.cost_type == 'labor':
                wo.total_labor_cost = _money(
                    max(_money(wo.total_labor_cost) - line.amount, Decimal('0'))
                )
                wo.save(update_fields=['total_labor_cost', 'sys_update_datetime'])
            else:
                wo.total_overhead_cost = _money(
                    max(_money(wo.total_overhead_cost) - line.amount, Decimal('0'))
                )
                wo.save(update_fields=['total_overhead_cost', 'sys_update_datetime'])
    alloc.status = 'voided'
    if remark:
        alloc.remark = (alloc.remark or '') + f'；作废:{remark}'
    alloc.save(update_fields=['status', 'remark', 'sys_update_datetime'])
    return alloc


def _post_alloc_voucher(alloc: WoCostAlloc, lines: list[WoCostAllocLine]):
    """借 4001 / 贷 2211(人工) 或 5101(制费)。

    审计 #03：原实现在整个函数外包 `except Exception: return None`——
    凭证生成真失败（借贷不平、S110 辅助维度非法、DB 错误）也被吞掉，
    post_cost_alloc 照样把分摊单标 posted：工单成本加了、账上却没凭证。
    现在只有「科目未配置」是合法跳过路径（允许先分摊后补科目）；
    其余异常一律向上抛，post_cost_alloc 的 @transaction.atomic 整体回滚，
    分摊单状态与工单成本回到过账前。
    """
    total = _money(alloc.total_amount)
    if total <= 0:
        return None

    from core.erp.ledger_service import _aux_dept_project, _entry, create_voucher, get_subject

    # 仅科目缺失走跳过（BusinessException）；其它异常绝不吞
    try:
        cost_subject = get_subject('4001')
    except BusinessException:
        logger.warning('分摊 %s 跳过凭证：4001 生产成本科目未配置', alloc.number)
        return None
    credit_code = '2211' if alloc.cost_type == 'labor' else '5101'
    try:
        credit_subject = get_subject(credit_code)
    except BusinessException:
        try:
            credit_subject = get_subject('2241' if alloc.cost_type == 'labor' else '5602')
        except BusinessException:
            logger.warning(
                '分摊 %s 跳过凭证：%s 及备选科目均未配置', alloc.number, credit_code
            )
            return None

    # 以下无任何兜底：任何异常向上抛 → 事务回滚，不得标 posted（审计 #03）
    wo = lines[0].work_order
    dims = _aux_dept_project(wo)
    label = '人工' if alloc.cost_type == 'labor' else '制费'
    summary = f'工单{label}分摊 {alloc.number}'
    entries = [
        _entry(cost_subject, debit=total, summary=summary, **dims),
        _entry(credit_subject, credit=total, summary=summary, **dims),
    ]
    return create_voucher(
        voucher_date=alloc.alloc_date or date.today(),
        summary=summary,
        entries=entries,
        source_type='wo_cost_alloc',
        source_id=str(alloc.id),
        source_number=alloc.number,
        status='posted',
        auto_post=True,
    )


def _equivalent_costs(work_order: WorkOrder, factor: EquivalentFactor | None) -> dict:
    plan = _qty(work_order.plan_qty)
    completed = _qty(work_order.completed_qty)
    wip_qty = max(plan - completed, Decimal('0'))
    mat_pct = _qty(factor.material_pct if factor else 100) / Decimal('100')
    conv_pct = _qty(factor.conversion_pct if factor else 50) / Decimal('100')

    mat_eu = completed + wip_qty * mat_pct
    conv_eu = completed + wip_qty * conv_pct

    material = _money(work_order.total_material_cost)
    labor = _money(work_order.total_labor_cost)
    overhead = _money(work_order.total_overhead_cost)

    mat_unit = _money(material / mat_eu) if mat_eu > 0 else Decimal('0')
    conv_input = labor + overhead
    conv_unit = _money(conv_input / conv_eu) if conv_eu > 0 else Decimal('0')

    finished_material = _money(mat_unit * completed)
    finished_conversion = _money(conv_unit * completed)
    wip_material = _money(material - finished_material)
    wip_conversion = _money(conv_input - finished_conversion)

    return {
        'plan_qty': plan,
        'completed_qty': completed,
        'wip_qty': wip_qty,
        'material_pct': _qty(mat_pct * 100),
        'conversion_pct': _qty(conv_pct * 100),
        'material_eu': mat_eu,
        'conversion_eu': conv_eu,
        'finished_material_cost': finished_material,
        'finished_labor_overhead_cost': finished_conversion,
        'finished_total_cost': _money(finished_material + finished_conversion),
        'wip_material_cost': wip_material,
        'wip_labor_overhead_cost': wip_conversion,
        'wip_total_cost': _money(wip_material + wip_conversion),
        'unit_material_cost': mat_unit,
        'unit_conversion_cost': conv_unit,
        'unit_total_cost': _money(mat_unit + conv_unit),
    }


def build_cost_card(work_order: WorkOrder) -> dict:
    """工单成本卡：料/工/费 + 约当 + 穿透单据。"""
    factor = get_default_equivalent()
    eq = _equivalent_costs(work_order, factor)

    material = _money(work_order.total_material_cost)
    labor = _money(work_order.total_labor_cost)
    overhead = _money(work_order.total_overhead_cost)
    total = _money(material + labor + overhead)

    issues = list(
        WorkOrderIssue.objects.filter(work_order=work_order)
        .select_related('other_out', 'other_in')
        .order_by('-sys_create_datetime')[:50]
    )
    reports = list(
        ShopReport.objects.filter(work_order=work_order, status='posted')
        .select_related('work_order_op', 'work_center')
        .order_by('-sys_create_datetime')[:50]
    )
    alloc_lines = list(
        WoCostAllocLine.objects.filter(
            work_order=work_order, alloc__status='posted'
        )
        .select_related('alloc')
        .order_by('-sys_create_datetime')[:50]
    )

    vouchers = []
    for issue in issues:
        if issue.other_out_id:
            vouchers.append(
                {
                    'source_type': 'other_out',
                    'source_id': str(issue.other_out_id),
                    'source_number': getattr(issue.other_out, 'number', None),
                    'label': f'领料 {issue.number}',
                }
            )
        if getattr(issue, 'other_in_id', None):
            vouchers.append(
                {
                    'source_type': 'work_order_return',
                    'source_id': str(issue.id),
                    'source_number': issue.number,
                    'label': f'退料 {issue.number}',
                }
            )
    for line in alloc_lines:
        if line.alloc.voucher_id:
            vouchers.append(
                {
                    'source_type': 'wo_cost_alloc',
                    'source_id': str(line.alloc_id),
                    'source_number': line.alloc.voucher_number or line.alloc.number,
                    'label': f'分摊 {line.alloc.number}',
                }
            )

    return {
        'work_order_id': str(work_order.id),
        'work_order_number': work_order.number,
        'product_id': str(work_order.product_id),
        'product_number': getattr(work_order.product, 'number', None),
        'product_name': getattr(work_order.product, 'name', None),
        'status': work_order.status,
        'status_display': dict(WorkOrder.STATUS_CHOICES).get(
            work_order.status, work_order.status
        ),
        'material_cost': material,
        'labor_cost': labor,
        'overhead_cost': overhead,
        'total_cost': total,
        'cost_share': {
            'material_pct': _money(material / total * 100) if total > 0 else Decimal('0'),
            'labor_pct': _money(labor / total * 100) if total > 0 else Decimal('0'),
            'overhead_pct': _money(overhead / total * 100) if total > 0 else Decimal('0'),
        },
        'equivalent': eq,
        'equivalent_factor': (
            {
                'id': str(factor.id),
                'name': factor.name,
                'material_pct': factor.material_pct,
                'conversion_pct': factor.conversion_pct,
            }
            if factor
            else None
        ),
        'issues': [
            {
                'id': str(i.id),
                'number': i.number,
                'issue_type': i.issue_type,
                'issue_type_display': dict(WorkOrderIssue.TYPE_CHOICES).get(
                    i.issue_type, i.issue_type
                ),
                'issue_date': i.issue_date,
                'total_amount': i.total_amount,
                'other_out_number': getattr(i.other_out, 'number', None),
            }
            for i in issues
        ],
        'reports': [
            {
                'id': str(r.id),
                'number': r.number,
                'op_name': getattr(r.work_order_op, 'name', None),
                'report_date': r.report_date,
                'good_qty': r.good_qty,
                'scrap_qty': r.scrap_qty,
                'labor_hours': r.labor_hours,
                'work_center_name': getattr(r.work_center, 'name', None),
            }
            for r in reports
        ],
        'alloc_lines': [
            {
                'id': str(a.id),
                'alloc_id': str(a.alloc_id),
                'alloc_number': a.alloc.number,
                'cost_type': a.alloc.cost_type,
                'cost_type_display': dict(WoCostAlloc.COST_TYPE_CHOICES).get(
                    a.alloc.cost_type, a.alloc.cost_type
                ),
                'alloc_date': a.alloc.alloc_date,
                'hours': a.hours,
                'rate': a.rate,
                'amount': a.amount,
                'voucher_number': a.alloc.voucher_number,
            }
            for a in alloc_lines
        ],
        'vouchers': vouchers,
    }


def work_order_full_unit_cost(work_order: WorkOrder, qty: Decimal, share: Decimal) -> Decimal:
    """完工入库单价：按料+工+费总额 × 本次占比 / 数量。"""
    total = (
        _money(work_order.total_material_cost)
        + _money(work_order.total_labor_cost)
        + _money(work_order.total_overhead_cost)
    )
    if qty <= 0:
        return Decimal('0')
    return _money(total * share / qty)
