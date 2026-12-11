# -*- coding: utf-8 -*-
"""项目收入确认：借 应收账款 / 贷 主营业务收入（项目辅助）。"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.ledger_service import (
    SUBJ_AR,
    SUBJ_REVENUE,
    _entry,
    create_voucher,
    find_active_auto_voucher,
    get_subject,
    void_voucher,
)
from core.erp.money_utils import to_money
from core.erp.project_model import ProjectMilestone, ProjectReceiptPlan, ProjectRevenueConfirm

SOURCE_TYPE = 'pm_revenue'


def _money(v) -> Decimal:
    return to_money(v or 0)


def compute_confirm_amount(
    proj,
    *,
    method: str,
    progress_pct,
    contract_amount,
    amount,
    milestone_id=None,
    contract_id=None,
    include_drafts=True,
) -> Decimal:
    method = method or 'manual'
    if method == 'manual':
        return _money(amount)
    contract = _money(contract_amount)
    if contract <= 0:
        if contract_id:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                '关联合同金额必须大于 0，才能按百分比或里程碑确认收入',
            )
        # 回退：收款计划合计
        contract = _money(
            ProjectReceiptPlan.objects.filter(project=proj, is_deleted=False)
            .exclude(status='cancelled')
            .aggregate(s=Sum('plan_amount'))['s']
        )
    if method == 'percent':
        pct = _money(progress_pct)
        if pct <= 0:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '完工百分比须大于 0')
        # 累计应确认 = 合同 * pct%；本次 = 累计 − 已确认
        cumulative = _money(contract * pct / Decimal('100'))
        statuses = ('posted', 'draft') if include_drafts else ('posted',)
        posted_qs = ProjectRevenueConfirm.objects.filter(
            project=proj, is_deleted=False, status__in=statuses
        )
        if contract_id:
            posted_qs = posted_qs.filter(contract_id=contract_id)
        posted = _money(posted_qs.aggregate(s=Sum('amount'))['s'])
        return _money(max(Decimal('0'), cumulative - posted))
    if method == 'milestone':
        if not milestone_id:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请选择里程碑')
        ms = ProjectMilestone.objects.filter(
            id=milestone_id, project=proj, is_deleted=False
        ).first()
        if not ms:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '里程碑不存在')
        if amount is not None and _money(amount) > 0:
            return _money(amount)
        # 无金额时按里程碑完成% * 合同
        return _money(contract * _money(ms.progress_pct) / Decimal('100'))
    raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效确认方式')


@transaction.atomic
def post_revenue_confirm(confirm: ProjectRevenueConfirm, *, operator=None):
    from core.erp.project_model import BusinessProject

    proj = BusinessProject.objects.select_for_update().get(id=confirm.project_id)
    confirm = ProjectRevenueConfirm.objects.select_for_update().get(id=confirm.id)
    if confirm.status == 'posted':
        return confirm
    if confirm.status == 'void':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已作废的确认单不可入账')
    if not confirm.contract_id:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '收入确认必须关联履约中或已关闭的销售合同',
        )
    from core.erp.project_model import ProjectSalesContract

    contract = ProjectSalesContract.objects.select_for_update().filter(
        id=confirm.contract_id, project=proj, is_deleted=False
    ).first()
    if not contract or contract.status not in {'active', 'closed'}:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '收入确认关联合同已不存在或不再有效',
        )
    amount = _money(confirm.amount)
    if confirm.method == 'percent':
        contract_amount = contract.amount
        amount = compute_confirm_amount(
            proj,
            method='percent',
            progress_pct=confirm.progress_pct,
            contract_amount=contract_amount,
            amount=confirm.amount,
            contract_id=str(contract.id),
            include_drafts=False,
        )
        if amount <= 0:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                '该草稿的确认进度已被其他收入确认覆盖，请作废后重新创建',
            )
        confirm.amount = amount
        confirm.contract_amount = contract_amount
        confirm.save(update_fields=['amount', 'contract_amount', 'sys_update_datetime'])
    if amount <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '确认金额必须大于 0')

    from core.erp.project_policy import assert_project_accepts_cost

    assert_project_accepts_cost(proj, doc_label='收入确认入账')
    book = proj.book
    ar = get_subject(SUBJ_AR, book=book)
    revenue = get_subject(SUBJ_REVENUE, book=book)
    summary = f'项目收入确认 {proj.code} {confirm.confirm_date}'
    dims = {}
    if proj.accounting_project_id:
        dims['aux_project_id'] = str(proj.accounting_project_id)
        ap = proj.accounting_project
        dims['aux_project_name'] = ap.name if ap else proj.name
    if getattr(proj, 'dept_id', None):
        dims['aux_dept_id'] = str(proj.dept_id)
        if getattr(proj, 'dept', None):
            dims['aux_dept_name'] = proj.dept.name

    party = {}
    client = getattr(proj, 'client', None)
    if client is None and contract is not None:
        client = getattr(contract, 'client', None)
    if client is None and getattr(contract, 'client_id', None):
        from core.erp.base_model import Client

        client = Client.objects.filter(id=contract.client_id, is_deleted=False).first()
    if client is None:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '收入确认入账失败：项目或合同未关联客户，无法写入应收账款辅助核算',
        )
    party = {
        'aux_customer_id': str(client.id),
        'aux_customer_name': getattr(client, 'name', None),
    }

    voucher = create_voucher(
        voucher_date=confirm.confirm_date or date.today(),
        summary=summary,
        entries=[
            _entry(ar, debit=amount, summary=summary, **party),
            _entry(revenue, credit=amount, summary=summary, **dims),
        ],
        source_type=SOURCE_TYPE,
        source_id=str(confirm.id),
        source_number=f'RC-{proj.code}',
        status='posted',
        book=book,
        auto_post=True,
    )
    confirm.status = 'posted'
    confirm.voucher_id = str(voucher.id) if voucher else None
    if operator is not None:
        confirm.sys_modifier = operator
    confirm.save(update_fields=['status', 'voucher_id', 'sys_update_datetime', 'sys_modifier'])
    return confirm


@transaction.atomic
def void_revenue_confirm(confirm: ProjectRevenueConfirm, *, operator=None):
    from core.erp.project_model import BusinessProject

    BusinessProject.objects.select_for_update().get(id=confirm.project_id)
    confirm = ProjectRevenueConfirm.objects.select_for_update().get(id=confirm.id)
    if confirm.status == 'void':
        return confirm
    existing = find_active_auto_voucher(
        SOURCE_TYPE, str(confirm.id), book=getattr(confirm.project, 'book', None)
    )
    if existing:
        void_voucher(existing, remark=f'收入确认作废 {confirm.id}')
    confirm.status = 'void'
    if operator is not None:
        confirm.sys_modifier = operator
    confirm.save(update_fields=['status', 'sys_update_datetime', 'sys_modifier'])
    return confirm
