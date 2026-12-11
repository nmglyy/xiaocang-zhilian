# -*- coding: utf-8 -*-
"""项目管理策略：单据项目必填、结项规则（读系统配置 erp_project）。"""
from __future__ import annotations

from typing import Optional

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.system_config.system_config_service import SystemConfigService

CONFIG_GROUP = 'erp_project'

# 审核/完成类状态：进入这些状态时校验项目号
APPROVAL_LIKE_STATUSES = frozenset({'approved', 'completed', 'processing'})


def _flag(key: str, default: str = 'false') -> bool:
    raw = (SystemConfigService.get_value(CONFIG_GROUP, key, default) or default).strip().lower()
    return raw in {'1', 'true', 'yes', 'on'}


def is_project_required_on_docs() -> bool:
    return _flag('require_project_on_docs', 'false')


def close_block_open_milestones() -> bool:
    return _flag('close_block_open_milestones', 'true')


def close_warn_no_budget() -> bool:
    return _flag('close_warn_no_budget', 'true')


def block_cost_on_closed() -> bool:
    """关闭后禁止再挂新成本类单据（默认开启，可配置关闭）。"""
    return _flag('block_cost_on_closed', 'true')


def eac_formula() -> str:
    """
    EAC 算法：
    - progress：已发生 / 完工%（默认）
    - budget_remain：已发生 + max(0, 支出预算−已发生)
    - max_ac_budget：max(已发生, 支出预算)
    """
    raw = (
        SystemConfigService.get_value(CONFIG_GROUP, 'eac_formula', 'progress') or 'progress'
    ).strip().lower()
    if raw in {'progress', 'budget_remain', 'max_ac_budget'}:
        return raw
    return 'progress'


def assert_project_accepts_cost(proj, *, doc_label: str = '单据'):
    """归档或（可配置）关闭状态下禁止继续业财过账（成本/收入确认/报工等）。"""
    if proj is None:
        return
    if getattr(proj, 'is_archived', False):
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'{doc_label}失败：项目已归档，禁止继续过账',
            data={'project_id': str(proj.id), 'is_archived': True},
        )
    if getattr(proj, 'status', None) == 'closed' and block_cost_on_closed():
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'{doc_label}失败：项目已关闭，禁止继续过账'
            f'（可在系统配置 erp_project.block_cost_on_closed 关闭此限制）',
            data={'project_id': str(proj.id), 'status': 'closed'},
        )


_SOURCE_RELATIONS = (
    # 一级上游（doc 直接 FK）：出库/入库/退货/发票/收付款 → 其上游
    'sales_out',
    'purchase_in',
    'sales_return',
    'purchase_return',
    'sales_order',
    'purchase_order',
)
_SECOND_LEVEL = ('sales_order', 'purchase_order')


def inherit_project_from_source(doc) -> bool:
    """S121b/审计#04：缺项目时从上游单据链自动继承（写回 doc）。

    链路：发票/收付款 → 出入库 → 订单；退货 → 出入库 → 订单。
    找到首个带项目的上游即回填 project_id/name，返回 True。
    纯内存回溯 + 写回，不抛错——继承是兜底，失败时仍走人工校验。
    """
    if getattr(doc, 'project_id', None):
        return False
    for rel in _SOURCE_RELATIONS:
        src = getattr(doc, rel, None)
        if src is None:
            continue
        if getattr(src, 'project_id', None):
            doc.project_id = src.project_id
            if hasattr(doc, 'project_name'):
                doc.project_name = (
                    getattr(src, 'project_name', '')
                    or getattr(getattr(src, 'project', None), 'name', '')
                    or ''
                )
            return True
        for rel2 in _SECOND_LEVEL:
            up = getattr(src, rel2, None)
            if up is not None and getattr(up, 'project_id', None):
                doc.project_id = up.project_id
                if hasattr(doc, 'project_name'):
                    doc.project_name = (
                        getattr(up, 'project_name', '')
                        or getattr(getattr(up, 'project', None), 'name', '')
                        or ''
                    )
                return True
    return False


def assert_doc_project_required(doc, *, doc_label: str, new_status: Optional[str] = None):
    """关键单据进入审核/完成态时，若开启配置则必须有 project_id。

    S121b/审计#04：校验前先尝试从上游单据自动继承项目——继承成功
    即通过（并写回单据），把「人工选填」压缩到订单这一业务源头。
    """
    if new_status is not None and new_status not in APPROVAL_LIKE_STATUSES:
        return
    if not is_project_required_on_docs():
        return
    project_id = getattr(doc, 'project_id', None)
    if not project_id and hasattr(doc, 'save'):
        if inherit_project_from_source(doc):
            doc.save(update_fields=['project_id', 'project_name', 'sys_update_datetime'])
            project_id = doc.project_id
    if project_id:
        return
    raise_business_error(
        ErrorCode.COMMON_VALIDATION_ERROR,
        f'{doc_label}未选择项目：系统已开启「单据项目必填」，请填写核算/业务项目后再审核',
        data={'field': 'project_id', 'doc_label': doc_label},
    )
