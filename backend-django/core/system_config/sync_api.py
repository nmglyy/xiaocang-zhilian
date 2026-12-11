#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""钉钉 / 企微 / 飞书 组织同步 API"""
from ninja import Router, Schema
from ninja.errors import HttpError
from typing import Optional

from core.system_config.system_config_schema import SyncConfigUpdateIn, TestConnectionIn
from core.system_config.sync_service import OrgSyncService

dingtalk_router = Router()
wecom_router = Router()
feishu_router = Router()


def _handle(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except ValueError as exc:
        raise HttpError(400, str(exc)) from exc
    except Exception as exc:
        raise HttpError(500, str(exc)) from exc


# ==================== 钉钉 ====================

@dingtalk_router.get("/config", summary="获取钉钉同步配置")
def dingtalk_get_config(request):
    return OrgSyncService.get_config("dingtalk")


@dingtalk_router.put("/config", summary="更新钉钉同步配置")
def dingtalk_update_config(request, data: SyncConfigUpdateIn):
    return _handle(OrgSyncService.update_config, "dingtalk", data.model_dump(exclude_none=True))


@dingtalk_router.post("/test-connection", summary="测试钉钉连接")
def dingtalk_test(request, data: TestConnectionIn):
    return _handle(OrgSyncService.test_connection, "dingtalk", data.model_dump(exclude_none=True))


@dingtalk_router.get("/dept-tree", summary="获取钉钉部门树")
def dingtalk_dept_tree(request, app_key: Optional[str] = None, app_secret: Optional[str] = None):
    return _handle(OrgSyncService.get_dept_tree, "dingtalk", {"app_key": app_key, "app_secret": app_secret})


@dingtalk_router.get("/stats", summary="钉钉同步统计")
def dingtalk_stats(request):
    return OrgSyncService.get_stats("dingtalk")


@dingtalk_router.post("/sync-dept", summary="同步钉钉部门")
def dingtalk_sync_dept(request):
    return _handle(OrgSyncService.sync_dept, "dingtalk")


@dingtalk_router.post("/sync-user", summary="同步钉钉用户")
def dingtalk_sync_user(request):
    return _handle(OrgSyncService.sync_user, "dingtalk")


@dingtalk_router.get("/callback/status", summary="钉钉回调状态")
def dingtalk_callback_status(request):
    return OrgSyncService.callback_status("dingtalk")


@dingtalk_router.post("/callback/register", summary="注册钉钉回调")
def dingtalk_callback_register(request):
    return _handle(OrgSyncService.register_callback, "dingtalk")


@dingtalk_router.delete("/callback", summary="删除钉钉回调")
def dingtalk_callback_delete(request):
    return _handle(OrgSyncService.delete_callback, "dingtalk")


# ==================== 企微 ====================

@wecom_router.get("/config", summary="获取企微同步配置")
def wecom_get_config(request):
    return OrgSyncService.get_config("wecom")


@wecom_router.put("/config", summary="更新企微同步配置")
def wecom_update_config(request, data: SyncConfigUpdateIn):
    return _handle(OrgSyncService.update_config, "wecom", data.model_dump(exclude_none=True))


@wecom_router.post("/test-connection", summary="测试企微连接")
def wecom_test(request, data: TestConnectionIn):
    return _handle(OrgSyncService.test_connection, "wecom", data.model_dump(exclude_none=True))


@wecom_router.get("/dept-tree", summary="获取企微部门树")
def wecom_dept_tree(request, corp_id: Optional[str] = None, corp_secret: Optional[str] = None):
    return _handle(OrgSyncService.get_dept_tree, "wecom", {"corp_id": corp_id, "corp_secret": corp_secret})


@wecom_router.get("/stats", summary="企微同步统计")
def wecom_stats(request):
    return OrgSyncService.get_stats("wecom")


@wecom_router.post("/sync-dept", summary="同步企微部门")
def wecom_sync_dept(request):
    return _handle(OrgSyncService.sync_dept, "wecom")


@wecom_router.post("/sync-user", summary="同步企微用户")
def wecom_sync_user(request):
    return _handle(OrgSyncService.sync_user, "wecom")


@wecom_router.get("/callback/status", summary="企微回调状态")
def wecom_callback_status(request):
    return OrgSyncService.callback_status("wecom")


@wecom_router.post("/callback/register", summary="注册企微回调")
def wecom_callback_register(request):
    return _handle(OrgSyncService.register_callback, "wecom")


@wecom_router.delete("/callback", summary="删除企微回调")
def wecom_callback_delete(request):
    return _handle(OrgSyncService.delete_callback, "wecom")


# ==================== 飞书 ====================

@feishu_router.get("/config", summary="获取飞书同步配置")
def feishu_get_config(request):
    return OrgSyncService.get_config("feishu")


@feishu_router.put("/config", summary="更新飞书同步配置")
def feishu_update_config(request, data: SyncConfigUpdateIn):
    return _handle(OrgSyncService.update_config, "feishu", data.model_dump(exclude_none=True))


@feishu_router.post("/test-connection", summary="测试飞书连接")
def feishu_test(request, data: TestConnectionIn):
    return _handle(OrgSyncService.test_connection, "feishu", data.model_dump(exclude_none=True))


@feishu_router.get("/dept-tree", summary="获取飞书部门树")
def feishu_dept_tree(request, app_id: Optional[str] = None, app_secret: Optional[str] = None):
    return _handle(OrgSyncService.get_dept_tree, "feishu", {"app_id": app_id, "app_secret": app_secret})


@feishu_router.get("/stats", summary="飞书同步统计")
def feishu_stats(request):
    return OrgSyncService.get_stats("feishu")


@feishu_router.post("/sync-dept", summary="同步飞书部门")
def feishu_sync_dept(request):
    return _handle(OrgSyncService.sync_dept, "feishu")


@feishu_router.post("/sync-user", summary="同步飞书用户")
def feishu_sync_user(request):
    return _handle(OrgSyncService.sync_user, "feishu")


@feishu_router.get("/callback/status", summary="飞书回调状态")
def feishu_callback_status(request):
    return OrgSyncService.callback_status("feishu")


@feishu_router.post("/callback/register", summary="注册飞书回调")
def feishu_callback_register(request):
    return _handle(OrgSyncService.register_callback, "feishu")


@feishu_router.delete("/callback", summary="删除飞书回调")
def feishu_callback_delete(request):
    return _handle(OrgSyncService.delete_callback, "feishu")
