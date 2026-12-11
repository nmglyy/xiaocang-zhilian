# -*- coding: utf-8 -*-
"""项目预算刚柔控制：审核/完成单据时校验支出预算剩余。

占用层级（F-05，配置 erp_project.budget_occupy_layer）：
- po_commit（默认）：已发生 + 未清采购订单承诺；有来源的入库/付款不再重复加码
- actual：仅对照总账已发生；仅其他支出等「直接费用」加码，采购链单据不加码
"""
from __future__ import annotations

from decimal import Decimal
from typing import Optional

from django.db.models import Sum

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.project_model import BusinessProject, ProjectBudgetLine, ProjectTimesheet
from core.erp.project_policy import (
    APPROVAL_LIKE_STATUSES,
    CONFIG_GROUP,
    assert_project_accepts_cost,
)
from core.erp.project_service import _money, project_actuals
from core.system_config.system_config_service import SystemConfigService

# 占用单据种类
OCCUPY_PURCHASE_ORDER = 'purchase_order'
OCCUPY_PURCHASE_IN = 'purchase_in'
OCCUPY_PAYMENT = 'payment'
OCCUPY_CHARGE = 'charge'

PO_OPEN_STATUSES = frozenset({'approved', 'processing'})
PIN_POSTED_STATUSES = frozenset({'approved', 'completed'})


def budget_control_mode() -> str:
    """none | soft | hard"""
    raw = (SystemConfigService.get_value(CONFIG_GROUP, 'budget_control_mode', 'none') or 'none').strip().lower()
    if raw in {'soft', 'warn', 'warning', 'flexible'}:
        return 'soft'
    if raw in {'hard', 'rigid', 'strict', 'block'}:
        return 'hard'
    return 'none'


def budget_occupy_layer() -> str:
    """po_commit | actual"""
    raw = (
        SystemConfigService.get_value(CONFIG_GROUP, 'budget_occupy_layer', 'po_commit') or 'po_commit'
    ).strip().lower()
    if raw in {'actual', 'actual_only', 'gl', 'spent'}:
        return 'actual'
    return 'po_commit'


def resolve_business_project_by_accounting_id(accounting_project_id: Optional[str]) -> Optional[BusinessProject]:
    if not accounting_project_id:
        return None
    return (
        BusinessProject.objects.filter(
            accounting_project_id=str(accounting_project_id),
            is_deleted=False,
        )
        .select_related('book', 'accounting_project')
        .first()
    )


def project_spent_amount(proj: BusinessProject, *, year: Optional[int] = None) -> Decimal:
    """已发生支出：凭证成本+费用；报工人工仅在未入总账时叠加（与看板口径一致）。"""
    actual = {
        'actual_cost': Decimal('0'),
        'actual_expense': Decimal('0'),
    }
    if proj.accounting_project_id:
        actual = project_actuals(
            book=proj.book,
            accounting_project_id=str(proj.accounting_project_id),
            year=year,
        )
    from core.erp.timesheet_voucher_service import timesheet_post_enabled

    labor = Decimal('0')
    if not timesheet_post_enabled():
        for row in ProjectTimesheet.objects.filter(project=proj, is_deleted=False).only(
            'hours', 'hourly_rate'
        ):
            labor += _money(row.hours) * _money(row.hourly_rate)
    return _money(actual['actual_cost'] + actual['actual_expense'] + labor)


def project_open_po_commitment(
    proj: BusinessProject,
    *,
    exclude_order_id: Optional[str] = None,
) -> Decimal:
    """未清采购订单承诺：已审/处理中订单额 − 已审入库额（同项目）。"""
    from core.erp.purchase_model import PurchaseIn, PurchaseOrder

    if not proj.accounting_project_id:
        return Decimal('0')
    qs = PurchaseOrder.objects.filter(
        project_id=str(proj.accounting_project_id),
        is_deleted=False,
        status__in=list(PO_OPEN_STATUSES),
    )
    if exclude_order_id:
        qs = qs.exclude(id=exclude_order_id)
    total = Decimal('0')
    for po in qs.only('id', 'total_amount'):
        pin_sum = (
            PurchaseIn.objects.filter(
                purchase_order_id=po.id,
                is_deleted=False,
                status__in=list(PIN_POSTED_STATUSES),
            ).aggregate(s=Sum('total_amount'))['s']
        )
        remaining = _money(po.total_amount) - _money(pin_sum)
        if remaining > 0:
            total += remaining
    return _money(total)


def project_open_direct_pin_commitment(
    proj: BusinessProject,
    *,
    exclude_pin_id: Optional[str] = None,
) -> Decimal:
    """无来源采购订单的已审入库（直接占用，尚未进损益时仍占预算）。"""
    from core.erp.purchase_model import PurchaseIn

    if not proj.accounting_project_id:
        return Decimal('0')
    qs = PurchaseIn.objects.filter(
        project_id=str(proj.accounting_project_id),
        purchase_order_id__isnull=True,
        is_deleted=False,
        status__in=list(PIN_POSTED_STATUSES),
    )
    if exclude_pin_id:
        qs = qs.exclude(id=exclude_pin_id)
    return _money(qs.aggregate(s=Sum('total_amount'))['s'])


def project_occupied_base(
    proj: BusinessProject,
    *,
    year: Optional[int] = None,
    exclude_order_id: Optional[str] = None,
    exclude_pin_id: Optional[str] = None,
) -> Decimal:
    """占用基线：已发生；po_commit 层再加未清 PO / 无来源入库。"""
    base = project_spent_amount(proj, year=year)
    if budget_occupy_layer() != 'po_commit':
        return base
    return _money(
        base
        + project_open_po_commitment(proj, exclude_order_id=exclude_order_id)
        + project_open_direct_pin_commitment(proj, exclude_pin_id=exclude_pin_id)
    )


def payment_budget_additional(payment) -> Decimal:
    """付款仅「无采购来源」行（预付/期初）占用；核销入库/订单行不再加码。"""
    total = Decimal('0')
    items = getattr(payment, 'items', None)
    if items is None:
        return total
    qs = items.all() if hasattr(items, 'all') else items
    for row in qs:
        if getattr(row, 'purchase_in_id', None) or getattr(row, 'purchase_order_id', None):
            continue
        settle = (getattr(row, 'settle_type', None) or '').strip()
        if settle in {'purchase_in'}:
            continue
        total += _money(getattr(row, 'amount', 0))
    return _money(total)


def budget_additional_for_doc(occupy_kind: str, doc) -> Decimal:
    """
    按占用层级计算「本单应加码」金额。
    actual 层：采购链为 0，仅支出类其他收支加码。
    po_commit 层：PO 全额；有来源入库 0；无来源入库全额；付款仅无来源行；支出加码。
    """
    layer = budget_occupy_layer()
    kind = (occupy_kind or '').strip()

    if kind == OCCUPY_CHARGE:
        if getattr(doc, 'type', '') != 'expenditure':
            return Decimal('0')
        return _money(getattr(doc, 'total_amount', None) or getattr(doc, 'amount', 0))

    if layer == 'actual':
        return Decimal('0')

    # po_commit
    if kind == OCCUPY_PURCHASE_ORDER:
        return _money(getattr(doc, 'total_amount', 0))
    if kind == OCCUPY_PURCHASE_IN:
        if getattr(doc, 'purchase_order_id', None):
            return Decimal('0')
        return _money(getattr(doc, 'total_amount', 0))
    if kind == OCCUPY_PAYMENT:
        return payment_budget_additional(doc)
    return Decimal('0')


def project_expenditure_budget(proj: BusinessProject, *, year: Optional[int] = None) -> Decimal:
    """支出预算合计；year=None 为全期，指定年含 budget_year=年或空（与看板一致）。"""
    from core.erp.project_service import filter_budget_qs_by_period

    qs = filter_budget_qs_by_period(
        ProjectBudgetLine.objects.filter(
            project=proj, is_deleted=False, direction='expenditure'
        ),
        year=year,
    )
    return _money(qs.aggregate(s=Sum('budget_amount'))['s'])


def check_budget_allows(
    *,
    accounting_project_id: Optional[str],
    additional_amount=None,
    doc_label: str,
    new_status: Optional[str] = None,
    old_status: Optional[str] = None,
    occupy_kind: Optional[str] = None,
    doc=None,
) -> Optional[str]:
    """
    返回超预算预警文案；刚性模式下直接 raise。
    none / 未超预算时返回 None。

    - 进入审核态才加码；审核态内流转（如 approved→completed）不再重复加本单金额。
    - 传入 occupy_kind+doc 时按层级计算加码；否则沿用 additional_amount。
    """
    if new_status is not None and new_status not in APPROVAL_LIKE_STATUSES:
        return None

    proj = resolve_business_project_by_accounting_id(accounting_project_id)
    # 关闭/归档：无论预算模式如何，均拦截新成本挂接
    if proj:
        assert_project_accepts_cost(proj, doc_label=doc_label)

    mode = budget_control_mode()
    if mode == 'none':
        return None

    entering = old_status is None or old_status not in APPROVAL_LIKE_STATUSES
    if occupy_kind and doc is not None:
        amount = budget_additional_for_doc(occupy_kind, doc) if entering else Decimal('0')
    else:
        amount = _money(additional_amount) if entering else Decimal('0')

    if amount <= 0:
        return None

    if not proj:
        if mode == 'hard' and accounting_project_id:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f'{doc_label}所选项目未绑定业务项目，无法校验预算',
            )
        return None

    budget = project_expenditure_budget(proj)
    if budget <= 0:
        msg = f'{doc_label}对应项目「{proj.code}」尚未编制支出预算'
        if mode == 'hard':
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f'{msg}，刚性控制下不可过账',
            )
        return f'预算预警：{msg}'

    exclude_order_id = None
    exclude_pin_id = None
    if occupy_kind == OCCUPY_PURCHASE_ORDER and doc is not None:
        exclude_order_id = str(getattr(doc, 'id', '') or '') or None
    if occupy_kind == OCCUPY_PURCHASE_IN and doc is not None:
        exclude_pin_id = str(getattr(doc, 'id', '') or '') or None

    occupied = project_occupied_base(
        proj,
        exclude_order_id=exclude_order_id,
        exclude_pin_id=exclude_pin_id,
    )
    projected = occupied + amount
    if projected <= budget:
        return None

    over = _money(projected - budget)
    msg = (
        f'{doc_label}将超项目「{proj.code}」支出预算：'
        f'预算 {budget}，已占用 {occupied}，本单 {amount}，超额 {over}'
    )
    if mode == 'hard':
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            msg,
            data={
                'budget': str(budget),
                'occupied': str(occupied),
                'spent': str(occupied),
                'amount': str(amount),
                'over': str(over),
                'mode': mode,
                'occupy_layer': budget_occupy_layer(),
            },
        )
    return f'预算预警：{msg}'
