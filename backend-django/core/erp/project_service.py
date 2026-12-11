# -*- coding: utf-8 -*-
"""业务项目服务：绑定核算项目、看板实际数汇总、结项校验。"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from django.db import transaction
from django.db.models import Sum

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.ledger_book import resolve_book_from_request
from core.erp.ledger_model import AccountingProject, VoucherEntry
from core.erp.project_model import (
    BusinessProject,
    ProjectBudgetChangeLog,
    ProjectBudgetLine,
    ProjectMilestone,
    ProjectTimesheet,
)
from core.erp.project_policy import close_block_open_milestones, close_warn_no_budget


def _money(v) -> Decimal:
    try:
        return Decimal(str(v or 0)).quantize(Decimal('0.01'))
    except Exception:
        return Decimal('0.00')


def book_from_request(request):
    return resolve_book_from_request(request)


def assert_status_transition(old_status: str, new_status: str):
    if old_status == new_status:
        return
    allowed = BusinessProject.STATUS_TRANSITIONS.get(old_status) or set()
    if new_status not in allowed:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'项目状态不可从「{dict(BusinessProject.STATUS_CHOICES).get(old_status, old_status)}」'
            f'变更为「{dict(BusinessProject.STATUS_CHOICES).get(new_status, new_status)}」',
        )


def evaluate_close(proj: BusinessProject) -> dict:
    """结项检查：返回 blockers / warnings。"""
    from core.erp.invoice_model import TaxInvoice
    from core.erp.project_model import ProjectReceiptPlan, ProjectRevenueConfirm
    from core.erp.sales_model import SalesOrder

    blockers: list[str] = []
    warnings: list[str] = []

    open_ms = (
        ProjectMilestone.objects.filter(project=proj, is_deleted=False)
        .exclude(status__in=['done', 'cancelled'])
        .count()
    )
    if open_ms > 0:
        msg = f'仍有 {open_ms} 个未完成里程碑'
        if close_block_open_milestones():
            blockers.append(msg)
        else:
            warnings.append(msg)

    budget_cnt = ProjectBudgetLine.objects.filter(project=proj, is_deleted=False).count()
    if budget_cnt == 0 and close_warn_no_budget():
        warnings.append('尚未编制任何预算行')

    # P3：五算决算
    from core.erp.five_calc_service import (
        close_require_settlement,
        close_warn_no_settlement,
        has_settlement,
    )

    if not has_settlement(proj):
        msg = '尚未生成决算快照'
        if close_require_settlement():
            blockers.append(msg)
        elif close_warn_no_settlement():
            warnings.append(msg)

    # P2：收款计划未收齐
    open_plans = (
        ProjectReceiptPlan.objects.filter(project=proj, is_deleted=False)
        .exclude(status__in=['received', 'cancelled'])
        .count()
    )
    if open_plans > 0:
        warnings.append(f'仍有 {open_plans} 条收款计划未收齐')

    unpaid_orders = 0
    unpaid_amount = Decimal('0')
    if proj.accounting_project_id:
        ap_id = str(proj.accounting_project_id)
        for so in (
            SalesOrder.objects.filter(project_id=ap_id, is_deleted=False)
            .exclude(status='cancelled')
            .only('total_amount', 'received_amount')
        ):
            gap = _money(so.total_amount) - _money(so.received_amount)
            if gap > 0:
                unpaid_orders += 1
                unpaid_amount += gap
        if unpaid_orders > 0:
            warnings.append(
                f'仍有 {unpaid_orders} 张销售订单未收清（差额约 {_money(unpaid_amount)}）'
            )

        draft_rc = ProjectRevenueConfirm.objects.filter(
            project=proj, is_deleted=False, status='draft'
        ).count()
        if draft_rc > 0:
            warnings.append(f'仍有 {draft_rc} 条收入确认草稿未入账')

        open_inv = (
            TaxInvoice.objects.filter(
                project_id=ap_id, is_deleted=False, direction='output'
            )
            .exclude(status__in=['matched', 'certified', 'void'])
            .count()
        )
        if open_inv > 0:
            warnings.append(f'仍有 {open_inv} 张销项发票未勾稽/完结')

    return {
        'blockers': blockers,
        'warnings': warnings,
        'can_close': len(blockers) == 0,
        'open_milestone_count': open_ms,
        'budget_line_count': budget_cnt,
        'open_receipt_plan_count': open_plans,
        'unpaid_sales_order_count': unpaid_orders,
    }


@transaction.atomic
def create_business_project(request, data) -> BusinessProject:
    book = book_from_request(request)
    payload = data.dict() if hasattr(data, 'dict') else dict(data)
    code = (payload.get('code') or '').strip()
    name = (payload.get('name') or '').strip()
    if not code or not name:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '项目编码和名称必填')
    if BusinessProject.objects.filter(book=book, code=code, is_deleted=False).exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'项目编码已存在: {code}')

    project_type = payload.get('project_type') or 'other'
    if project_type not in dict(BusinessProject.TYPE_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效项目类型')

    accounting_project_id = payload.get('accounting_project_id')
    auto_create = payload.get('auto_create_accounting', True)
    accounting = None
    if accounting_project_id:
        accounting = AccountingProject.objects.filter(
            id=accounting_project_id, book=book, is_deleted=False
        ).first()
        if not accounting:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '核算项目不存在或不属于当前账套')
        if BusinessProject.objects.filter(
            accounting_project=accounting, is_deleted=False
        ).exists():
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '该核算项目已绑定其他业务项目')
    elif auto_create:
        existing = AccountingProject.objects.filter(book=book, code=code, is_deleted=False).first()
        if existing:
            if BusinessProject.objects.filter(accounting_project=existing, is_deleted=False).exists():
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    f'核算项目编码 {code} 已被其他业务项目绑定',
                )
            accounting = existing
        else:
            accounting = AccountingProject(
                book=book,
                code=code,
                name=name,
                is_enabled=True,
                remark=payload.get('remark') or '',
            )
            accounting.sys_creator = getattr(request, 'auth', None)
            accounting.save()

    status = payload.get('status') or 'draft'
    if status not in dict(BusinessProject.STATUS_CHOICES):
        status = 'draft'

    proj = BusinessProject(
        book=book,
        code=code,
        name=name,
        project_type=project_type,
        client_id=payload.get('client_id') or None,
        dept_id=payload.get('dept_id') or None,
        owner_id=payload.get('owner_id') or None,
        owner_name=payload.get('owner_name') or None,
        start_date=payload.get('start_date'),
        end_date=payload.get('end_date'),
        status=status,
        accounting_project=accounting,
        remark=payload.get('remark') or None,
    )
    proj.sys_creator = getattr(request, 'auth', None)
    proj.save()
    return proj


def update_business_project(proj: BusinessProject, data) -> BusinessProject:
    payload = data.dict(exclude_unset=True) if hasattr(data, 'dict') else dict(data)
    force_close = bool(payload.pop('force_close', False))

    new_status = payload.get('status')
    if new_status is not None:
        if new_status not in dict(BusinessProject.STATUS_CHOICES):
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效项目状态')
        assert_status_transition(proj.status, new_status)
        if new_status == 'closed' and proj.status != 'closed':
            check = evaluate_close(proj)
            if check['blockers'] and not force_close:
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    '结项校验未通过：' + '；'.join(check['blockers']),
                    data=check,
                )

    if 'project_type' in payload and payload['project_type']:
        if payload['project_type'] not in dict(BusinessProject.TYPE_CHOICES):
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效项目类型')

    for field in (
        'name',
        'project_type',
        'client_id',
        'dept_id',
        'owner_id',
        'owner_name',
        'start_date',
        'end_date',
        'status',
        'remark',
    ):
        if field in payload:
            val = payload[field]
            # 前端清空下拉时常传空串，FK 需落成 None
            if field in {'client_id', 'dept_id', 'owner_id'} and val in ('', None):
                val = None
            if field in {'start_date', 'end_date'} and val == '':
                val = None
            setattr(proj, field, val)

    # 同步核算项目名称
    if proj.accounting_project_id and 'name' in payload and payload['name']:
        ap = proj.accounting_project
        if ap and ap.name != payload['name']:
            ap.name = payload['name']
            ap.save(update_fields=['name', 'sys_update_datetime'])
    proj.save()
    return proj


def soft_delete_project(proj: BusinessProject):
    # 释放 OneToOne，避免软删后核算项目无法再绑定
    proj.accounting_project = None
    proj.is_deleted = True
    proj.save(update_fields=['accounting_project', 'is_deleted', 'sys_update_datetime'])


def project_actuals(*, book, accounting_project_id: str, year: Optional[int] = None) -> dict:
    """从已过账凭证按 aux_project 汇总收入/成本/费用。

    year=None：全期（与全期预算/预算占用对齐）；指定年：仅该自然年凭证。
    """
    qs = VoucherEntry.objects.filter(
        voucher__book=book,
        voucher__status='posted',
        aux_project_id=str(accounting_project_id),
        subject__subject_type__in=['income', 'expense', 'cost'],
    ).select_related('subject')
    if year is not None:
        qs = qs.filter(
            voucher__voucher_date__gte=date(year, 1, 1),
            voucher__voucher_date__lte=date(year, 12, 31),
        )

    revenue = Decimal('0')
    cost = Decimal('0')
    expense = Decimal('0')
    for e in qs.iterator():
        debit = _money(e.debit_amount)
        credit = _money(e.credit_amount)
        stype = e.subject.subject_type
        if stype == 'income':
            revenue += credit - debit
        elif stype == 'cost':
            cost += debit - credit
        else:
            expense += debit - credit
    return {
        'actual_revenue': _money(revenue),
        'actual_cost': _money(cost),
        'actual_expense': _money(expense),
    }


def _month_sequence(start: date, count: int) -> list[tuple[int, int]]:
    seq: list[tuple[int, int]] = []
    year, month = start.year, start.month
    for _ in range(count):
        seq.append((year, month))
        month += 1
        if month > 12:
            month = 1
            year += 1
    return seq


def portfolio_monthly_trend(
    *,
    book,
    accounting_project_ids=None,
    year: Optional[int] = None,
    months: int = 12,
) -> dict:
    """组合驾驶舱月度趋势：按 `aux_project` 归集已过账凭证的收入/成本/费用。

    口径与 `project_actuals` 严格对齐（`posted` + subject_type ∈ income/cost/expense，
    收入 credit-debit，成本/费用 debit-credit），但改为一次 `GROUP BY 月份` 聚合，
    避免逐月、逐项目的 N+1。`year=None` 时取当前月往前推 `months` 个自然月。
    """
    from django.db.models import Sum
    from django.db.models.functions import TruncMonth

    if year is None:
        today = date.today()
        index = today.year * 12 + (today.month - 1) - (months - 1)
        start = date(index // 12, index % 12 + 1, 1)
        end = date(today.year, today.month, 1)
        span = months
    else:
        start = date(year, 1, 1)
        end = date(year, 12, 31)
        span = 12

    seq = _month_sequence(start, span)
    buckets: dict[str, dict[str, Decimal]] = {
        f'{y:04d}-{m:02d}': {'revenue': Decimal('0'), 'cost': Decimal('0'), 'expense': Decimal('0')}
        for y, m in seq
    }

    qs = (
        VoucherEntry.objects.filter(
            voucher__book=book,
            voucher__status='posted',
            subject__subject_type__in=['income', 'cost', 'expense'],
            voucher__voucher_date__gte=start,
            voucher__voucher_date__lte=end,
        )
        .exclude(aux_project_id__isnull=True)
        .exclude(aux_project_id='')
    )

    project_ids = None
    if accounting_project_ids is not None:
        project_ids = [str(i) for i in accounting_project_ids if i]
        qs = qs.filter(aux_project_id__in=project_ids) if project_ids else qs.none()

    rows = (
        qs.annotate(month=TruncMonth('voucher__voucher_date'))
        .values('month', 'subject__subject_type')
        .annotate(debit=Sum('debit_amount'), credit=Sum('credit_amount'))
    )
    for row in rows:
        bucket = buckets.get(row['month'].strftime('%Y-%m'))
        if bucket is None:
            continue
        debit = _money(row['debit'])
        credit = _money(row['credit'])
        stype = row['subject__subject_type']
        if stype == 'income':
            bucket['revenue'] += credit - debit
        elif stype == 'cost':
            bucket['cost'] += debit - credit
        else:
            bucket['expense'] += debit - credit

    total_revenue = sum((b['revenue'] for b in buckets.values()), Decimal('0'))
    total_cost = sum((b['cost'] for b in buckets.values()), Decimal('0'))
    total_expense = sum((b['expense'] for b in buckets.values()), Decimal('0'))
    total_spent = total_cost + total_expense

    # 预算只有年度粒度（budget_year），按月硬拆会造出假数据：只给全年参考线。
    budget_qs = ProjectBudgetLine.objects.filter(
        project__book=book,
        project__is_deleted=False,
        is_deleted=False,
        direction='expenditure',
    )
    if project_ids is not None:
        budget_qs = (
            budget_qs.filter(project__accounting_project_id__in=project_ids)
            if project_ids
            else budget_qs.none()
        )
    if year is not None:
        budget_qs = filter_budget_qs_by_period(budget_qs, year=year)
    budget_total = _money(budget_qs.aggregate(s=Sum('budget_amount'))['s'])

    spend_rate = (
        (total_spent / budget_total * Decimal('100')).quantize(Decimal('0.01'))
        if budget_total > 0
        else Decimal('0')
    )

    return {
        'year': year if year is not None else date.today().year,
        'range_start': f'{seq[0][0]:04d}-{seq[0][1]:02d}',
        'range_end': f'{seq[-1][0]:04d}-{seq[-1][1]:02d}',
        'months': [
            {
                'month': f'{y:04d}-{m:02d}',
                'revenue': float(buckets[f'{y:04d}-{m:02d}']['revenue']),
                'cost': float(buckets[f'{y:04d}-{m:02d}']['cost']),
                'expense': float(buckets[f'{y:04d}-{m:02d}']['expense']),
            }
            for y, m in seq
        ],
        'totals': {
            'revenue': float(total_revenue),
            'cost': float(total_cost),
            'expense': float(total_expense),
            'gross_margin': float(total_revenue - total_spent),
        },
        'budget_expenditure_total': float(budget_total),
        'spend_rate': float(spend_rate),
    }


def _allocated_expense_to_project(proj: BusinessProject) -> Decimal:
    """已过账费用分摊单摊到本核算项目的金额合计。"""
    if not proj.accounting_project_id:
        return Decimal('0.00')
    try:
        from core.erp.ledger_model import ExpenseAllocationLine

        total = ExpenseAllocationLine.objects.filter(
            is_deleted=False,
            target_id=str(proj.accounting_project_id),
            allocation__status='posted',
            allocation__book=proj.book,
            allocation__is_deleted=False,
        ).aggregate(s=Sum('amount'))['s']
        return _money(total)
    except Exception:
        return Decimal('0.00')


def bump_budget_version(
    proj: BusinessProject,
    *,
    action: str,
    summary: str,
    line_id: Optional[str] = None,
    before_amount=None,
    after_amount=None,
    operator=None,
) -> int:
    """预算变更：版本 +1 并写审计日志（附行快照便于版本对比）。"""
    new_ver = int(proj.budget_version or 1) + 1
    proj.budget_version = new_ver
    proj.save(update_fields=['budget_version', 'sys_update_datetime'])
    try:
        from core.erp.budget_adjustment_service import serialize_budget_lines

        snap = serialize_budget_lines(proj)
    except Exception:
        snap = None
    log = ProjectBudgetChangeLog(
        project=proj,
        version=new_ver,
        action=action,
        line_id=str(line_id) if line_id else None,
        summary=summary[:256],
        before_amount=_money(before_amount) if before_amount is not None else None,
        after_amount=_money(after_amount) if after_amount is not None else None,
        lines_snapshot=snap,
    )
    if operator is not None:
        log.sys_creator = operator
    log.save()
    return new_ver


def filter_budget_qs_by_period(qs, *, year: Optional[int] = None, phase: Optional[str] = None):
    """年度过滤：匹配该年或未拆年度(null)；阶段精确匹配（空=不过滤）。"""
    from django.db.models import Q

    if year is not None:
        qs = qs.filter(Q(budget_year=year) | Q(budget_year__isnull=True))
    if phase:
        qs = qs.filter(phase=phase)
    return qs


def project_dashboard(
    proj: BusinessProject, *, year: Optional[int] = None, phase: Optional[str] = None
) -> dict:
    budget_qs = filter_budget_qs_by_period(
        ProjectBudgetLine.objects.filter(project=proj, is_deleted=False),
        year=year,
        phase=phase,
    )
    budget_income = _money(
        budget_qs.filter(direction='income').aggregate(s=Sum('budget_amount'))['s']
    )
    budget_expenditure = _money(
        budget_qs.filter(direction='expenditure').aggregate(s=Sum('budget_amount'))['s']
    )
    # 兼容旧数据：无方向字段前默认 expenditure；合计仍给 budget_total=支出侧
    budget_total = budget_expenditure
    if budget_income == 0 and budget_expenditure == 0:
        budget_total = _money(budget_qs.aggregate(s=Sum('budget_amount'))['s'])
        budget_expenditure = budget_total

    actual = {
        'actual_revenue': Decimal('0'),
        'actual_cost': Decimal('0'),
        'actual_expense': Decimal('0'),
    }
    if proj.accounting_project_id:
        actual = project_actuals(
            book=proj.book, accounting_project_id=str(proj.accounting_project_id), year=year
        )

    ts = ProjectTimesheet.objects.filter(project=proj, is_deleted=False)
    hours = _money(ts.aggregate(s=Sum('hours'))['s'])
    labor = Decimal('0')
    for row in ts.only('hours', 'hourly_rate'):
        labor += _money(row.hours) * _money(row.hourly_rate)
    labor = _money(labor)

    milestones = ProjectMilestone.objects.filter(project=proj, is_deleted=False)
    m_count = milestones.count()
    m_done = milestones.filter(status='done').count()
    if m_count:
        avg_pct = milestones.aggregate(s=Sum('progress_pct'))['s']
        progress = _money(Decimal(str(avg_pct or 0)) / Decimal(m_count))
    else:
        progress = Decimal('0')

    spent = actual['actual_expense'] + actual['actual_cost']
    # 报工若已入总账，凭证实际已含人工，毛利/EAC 不再重复加报工
    from core.erp.timesheet_voucher_service import timesheet_post_enabled

    labor_in_gl = timesheet_post_enabled()
    labor_for_pnl = Decimal('0') if labor_in_gl else labor
    spent_with_labor = spent + labor_for_pnl
    allocated_expense = _allocated_expense_to_project(proj)
    # 简易毛利：收入 − 成本 − 费用 −（未入账报工人工）
    gross_margin = _money(
        actual['actual_revenue']
        - actual['actual_cost']
        - actual['actual_expense']
        - labor_for_pnl
    )
    # EAC：算法可配置（erp_project.eac_formula）
    from core.erp.project_policy import eac_formula

    formula = eac_formula()
    if formula == 'budget_remain':
        remain = max(Decimal('0'), budget_expenditure - spent_with_labor)
        eac = _money(spent_with_labor + remain)
    elif formula == 'max_ac_budget':
        eac = _money(max(spent_with_labor, budget_expenditure))
    else:
        # progress：有进度则 AC/进度%；否则退化为 max(已发生, 支出预算)
        if progress and progress > 0:
            eac = _money(spent_with_labor / (progress / Decimal('100')))
        else:
            eac = _money(max(spent_with_labor, budget_expenditure))
    etc = _money(max(Decimal('0'), eac - spent_with_labor))

    return {
        'project_id': str(proj.id),
        'year': year,
        'phase': phase,
        'budget_total': budget_total,
        'budget_income': budget_income,
        'budget_expenditure': budget_expenditure,
        'budget_version': int(proj.budget_version or 1),
        'actual_expense': actual['actual_expense'],
        'actual_cost': actual['actual_cost'],
        'actual_revenue': actual['actual_revenue'],
        'allocated_expense': allocated_expense,
        'budget_variance': _money(budget_expenditure - spent),
        'timesheet_hours': hours,
        'labor_cost': labor,
        'labor_posted_to_gl': labor_in_gl,
        'gross_margin': gross_margin,
        'eac': eac,
        'etc': etc,
        'eac_formula': formula,
        'milestone_count': m_count,
        'milestone_done': m_done,
        'progress_pct': progress,
    }


@transaction.atomic
def sync_shadow_projects_from_accounting(*, book=None, request=None) -> dict:
    """为尚未绑定业务项目的核算项目生成影子业务项目。"""
    if book is None and request is not None:
        book = book_from_request(request)
    if book is None:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '缺少账套')

    created = 0
    skipped = 0
    qs = AccountingProject.objects.filter(book=book, is_deleted=False).order_by('code')
    for ap in qs:
        if BusinessProject.objects.filter(accounting_project=ap, is_deleted=False).exists():
            skipped += 1
            continue
        if BusinessProject.objects.filter(book=book, code=ap.code, is_deleted=False).exists():
            bp = BusinessProject.objects.filter(book=book, code=ap.code, is_deleted=False).first()
            if bp and not bp.accounting_project_id:
                bp.accounting_project = ap
                bp.save(update_fields=['accounting_project', 'sys_update_datetime'])
                created += 1
            else:
                skipped += 1
            continue
        bp = BusinessProject(
            book=book,
            code=ap.code,
            name=ap.name,
            project_type='other',
            status='active' if ap.is_enabled else 'closed',
            accounting_project=ap,
            remark=ap.remark or '由核算项目同步',
        )
        if request is not None:
            bp.sys_creator = getattr(request, 'auth', None)
        bp.save()
        created += 1
    return {'created': created, 'skipped': skipped}
