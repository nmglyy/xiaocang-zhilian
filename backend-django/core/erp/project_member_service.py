# -*- coding: utf-8 -*-
"""项目成员 ACL：可见 / 编预算 / 归集成本 / 结项。"""
from __future__ import annotations

from typing import Optional

from django.db.models import Exists, OuterRef, Q, QuerySet

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.project_model import BusinessProject, ProjectMember
from core.erp.project_policy import CONFIG_GROUP
from core.system_config.system_config_service import SystemConfigService

PERM_VIEW = 'view'
PERM_BUDGET = 'budget'
PERM_COST = 'cost'
PERM_CLOSE = 'close'
PERM_MANAGE = 'manage'  # 管理成员：负责人/超管/可结项成员

_FLAG_MAP = {
    PERM_VIEW: 'can_view',
    PERM_BUDGET: 'can_budget',
    PERM_COST: 'can_cost',
    PERM_CLOSE: 'can_close',
}

_PERM_LABEL = {
    PERM_VIEW: '查看项目',
    PERM_BUDGET: '编制预算',
    PERM_COST: '归集成本/报工/WBS',
    PERM_CLOSE: '结项关闭',
    PERM_MANAGE: '管理项目成员',
}


def member_acl_enabled() -> bool:
    raw = (
        SystemConfigService.get_value(CONFIG_GROUP, 'member_acl_enabled', 'false') or 'false'
    ).strip().lower()
    return raw in {'1', 'true', 'yes', 'on'}


def _user_id(user) -> Optional[str]:
    if user is None:
        return None
    uid = getattr(user, 'id', None)
    return str(uid) if uid else None


def _is_super(user) -> bool:
    return bool(getattr(user, 'is_superuser', False))


def _is_owner(proj: BusinessProject, user) -> bool:
    uid = _user_id(user)
    if not uid:
        return False
    if proj.owner_id and str(proj.owner_id) == uid:
        return True
    if getattr(proj, 'sys_creator_id', None) and str(proj.sys_creator_id) == uid:
        return True
    return False


def get_member(proj: BusinessProject, user) -> Optional[ProjectMember]:
    uid = _user_id(user)
    if not uid:
        return None
    return ProjectMember.objects.filter(project=proj, user_id=uid, is_deleted=False).first()


def user_has_perm(proj: BusinessProject, user, perm: str) -> bool:
    if _is_super(user) or _is_owner(proj, user):
        return True
    if not member_acl_enabled():
        return True
    # 未配置任何成员时保持开放，避免误伤历史数据
    if not ProjectMember.objects.filter(project=proj, is_deleted=False).exists():
        return True
    m = get_member(proj, user)
    if not m:
        return False
    if perm == PERM_MANAGE:
        return bool(m.can_close)
    if perm == PERM_VIEW:
        return bool(m.can_view or m.can_budget or m.can_cost or m.can_close)
    field = _FLAG_MAP.get(perm)
    if not field:
        return False
    return bool(getattr(m, field, False))


def assert_project_perm(proj: BusinessProject, user, perm: str, *, label: str = ''):
    if user_has_perm(proj, user, perm):
        return
    action = label or _PERM_LABEL.get(perm, perm)
    err = getattr(ErrorCode, 'COMMON_PERMISSION_DENIED', None) or ErrorCode.COMMON_VALIDATION_ERROR
    raise_business_error(
        err,
        f'无权限：{action}',
        data={'project_id': str(proj.id), 'perm': perm},
    )


def filter_projects_for_user(qs: QuerySet, user) -> QuerySet:
    """列表可见过滤：ACL 关闭或超管不过滤；否则仅成员/负责人/创建人，或尚无成员的开放项目。"""
    if _is_super(user) or not member_acl_enabled():
        return qs
    uid = _user_id(user)
    if not uid:
        return qs.none()
    open_projects = ~Exists(
        ProjectMember.objects.filter(project_id=OuterRef('pk'), is_deleted=False)
    )
    my_member_projects = (
        ProjectMember.objects.filter(user_id=uid, is_deleted=False)
        .filter(Q(can_view=True) | Q(can_budget=True) | Q(can_cost=True) | Q(can_close=True))
        .values_list('project_id', flat=True)
    )
    return qs.filter(
        Q(owner_id=uid)
        | Q(sys_creator_id=uid)
        | Q(id__in=my_member_projects)
        | open_projects
    )
