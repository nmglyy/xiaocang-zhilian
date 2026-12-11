#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""系统配置 API"""
from ninja import Router
from ninja.errors import HttpError

from core.system_config.system_config_defaults import CONFIG_DEFAULTS
from core.system_config.system_config_schema import GroupConfigUpdateIn
from core.system_config.system_config_service import SystemConfigService

router = Router()


@router.get("/system-config", summary="获取全部系统配置")
def get_all_configs(request):
    return SystemConfigService.get_all_public()


@router.get("/system-config/{group}", summary="获取分组系统配置")
def get_group_config(request, group: str):
    if group not in CONFIG_DEFAULTS:
        raise HttpError(404, f"未知配置分组: {group}")
    return SystemConfigService.get_group_public(group)


@router.put("/system-config/{group}", summary="更新分组系统配置")
def update_group_config(request, group: str, data: GroupConfigUpdateIn):
    if group not in CONFIG_DEFAULTS:
        raise HttpError(404, f"未知配置分组: {group}")
    try:
        return SystemConfigService.update_group(group, data.configs or {})
    except ValueError as exc:
        raise HttpError(400, str(exc)) from exc


@router.delete("/system-config/{group}", summary="重置分组系统配置")
def delete_group_config(request, group: str):
    if group not in CONFIG_DEFAULTS:
        raise HttpError(404, f"未知配置分组: {group}")
    return SystemConfigService.reset_group(group)
