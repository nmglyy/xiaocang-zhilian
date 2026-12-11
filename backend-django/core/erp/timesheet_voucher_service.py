# -*- coding: utf-8 -*-
"""项目报工入账：借 费用/成本科目(项目辅助) / 贷 应付职工薪酬。"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.ledger_service import (
    SUBJ_ADMIN_EXPENSE,
    _entry,
    create_voucher,
    find_active_auto_voucher,
    get_subject,
    void_voucher,
)
from core.erp.money_utils import to_money
from core.erp.project_policy import CONFIG_GROUP
from core.system_config.system_config_service import SystemConfigService

SOURCE_TYPE = 'pm_timesheet'
DEFAULT_CREDIT = '2211'  # 应付职工薪酬


def timesheet_post_enabled() -> bool:
    raw = (
        SystemConfigService.get_value(CONFIG_GROUP, 'timesheet_post_to_gl', 'false') or 'false'
    ).strip().lower()
    return raw in {'1', 'true', 'yes', 'on'}


def _debit_code() -> str:
    return (
        SystemConfigService.get_value(CONFIG_GROUP, 'timesheet_debit_subject', SUBJ_ADMIN_EXPENSE)
        or SUBJ_ADMIN_EXPENSE
    ).strip()


def _credit_code() -> str:
    return (
        SystemConfigService.get_value(CONFIG_GROUP, 'timesheet_credit_subject', DEFAULT_CREDIT)
        or DEFAULT_CREDIT
    ).strip()


def sync_timesheet_voucher(ts, *, create: bool = True):
    """
    create=True：按当前报工生成/更新已过账凭证（先作废旧凭证再重建）。
    create=False：作废来源凭证。
    配置关闭时仅作废（若有），不新建。
    """
    source_id = str(ts.id)
    existing = find_active_auto_voucher(SOURCE_TYPE, source_id, book=getattr(ts.project, 'book', None))

    if not create:
        if existing:
            return void_voucher(existing, remark=f'报工已删除 {source_id}')
        return None

    if not timesheet_post_enabled():
        if existing:
            return void_voucher(existing, remark='报工入账已关闭，作废原凭证')
        return None

    amount = to_money((ts.hours or 0) * (ts.hourly_rate or 0))
    if amount <= 0:
        if existing:
            return void_voucher(existing, remark='报工金额为 0，作废凭证')
        return None

    if existing:
        void_voucher(existing, remark='报工变更，重建凭证')

    proj = ts.project
    book = proj.book
    debit_subj = get_subject(_debit_code(), book=book)
    credit_subj = get_subject(_credit_code(), book=book)
    if getattr(debit_subj, 'aux_project', False) and not proj.accounting_project_id:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '报工入账失败：项目未绑定核算项目',
        )
    if getattr(debit_subj, 'aux_dept', False) and not getattr(proj, 'dept_id', None):
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '报工入账失败：借方科目启用部门核算，请先为项目选择部门',
        )
    summary = f'项目报工 {proj.code} {ts.user_name} {ts.work_date}'
    dims = {}
    if proj.accounting_project_id:
        dims['aux_project_id'] = str(proj.accounting_project_id)
        ap = getattr(proj, 'accounting_project', None)
        dims['aux_project_name'] = ap.name if ap else proj.name
    if getattr(proj, 'dept_id', None):
        dims['aux_dept_id'] = str(proj.dept_id)
        dept = getattr(proj, 'dept', None)
        if dept is not None:
            dims['aux_dept_name'] = dept.name

    entries = [
        _entry(debit_subj, debit=amount, summary=summary, **dims),
        _entry(credit_subj, credit=amount, summary=summary),
    ]
    return create_voucher(
        voucher_date=ts.work_date or date.today(),
        summary=summary,
        entries=entries,
        source_type=SOURCE_TYPE,
        source_id=source_id,
        source_number=f'TS-{proj.code}',
        status='posted',
        book=book,
        auto_post=True,
    )
