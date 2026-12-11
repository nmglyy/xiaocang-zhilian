# -*- coding: utf-8 -*-
"""项目归档：结项后只读复盘。"""
from __future__ import annotations

from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.project_model import BusinessProject


def assert_project_writable(proj: BusinessProject, *, action: str = '修改'):
    if getattr(proj, 'is_archived', False):
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'项目已归档，禁止{action}；如需调整请先解档',
            data={'project_id': str(proj.id), 'is_archived': True},
        )


def archive_project(proj: BusinessProject, *, operator=None) -> BusinessProject:
    if proj.is_archived:
        return proj
    if proj.status != 'closed':
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '仅已关闭项目可归档',
        )
    proj.is_archived = True
    proj.archived_at = timezone.now()
    if operator is not None:
        proj.sys_modifier = operator
    proj.save(update_fields=['is_archived', 'archived_at', 'sys_modifier', 'sys_update_datetime'])
    return proj


def unarchive_project(proj: BusinessProject, *, operator=None) -> BusinessProject:
    if not proj.is_archived:
        return proj
    proj.is_archived = False
    proj.archived_at = None
    if operator is not None:
        proj.sys_modifier = operator
    proj.save(update_fields=['is_archived', 'archived_at', 'sys_modifier', 'sys_update_datetime'])
    return proj
