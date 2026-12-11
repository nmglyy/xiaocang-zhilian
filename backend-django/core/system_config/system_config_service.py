#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""系统配置读写服务"""
from typing import Dict, Optional

from django.conf import settings
from django.core.cache import cache
from django.db import transaction

from common.fu_cache import CacheKeyPrefix
from core.system_config.system_config_defaults import (
    CONFIG_DEFAULTS,
    OAUTH_SETTINGS_FALLBACK,
    PAYMENT_SETTINGS_FALLBACK,
    PROVIDER_TO_OAUTH_GROUP,
    SECRET_KEYS,
)
from core.system_config.system_config_model import SystemConfigItem

CACHE_TTL = 300


def _cache_key(group: Optional[str] = None) -> str:
    if group:
        return f"{CacheKeyPrefix.SYSTEM_CONFIG}:{group}"
    return f"{CacheKeyPrefix.SYSTEM_CONFIG}:all"


def _mask_secret(value: Optional[str]) -> Optional[str]:
    if not value:
        return value or ""
    if "***" in value:
        return value
    if len(value) <= 4:
        return "***"
    return f"{value[:2]}***{value[-2:]}"


def _is_masked(value: Optional[str]) -> bool:
    return bool(value and "***" in value)


def _sanitize_config_value(value: Optional[str]) -> str:
    """过滤未配置占位符（your-xxx / change-me），避免污染运行时读取。"""
    if value is None:
        return ""
    text = str(value).strip()
    if not text:
        return ""
    lower = text.lower()
    if lower.startswith("your-") or lower in {"xxx", "change-me", "todo", "placeholder"}:
        return ""
    return text


# 保存 OAuth 时同步到消息通知，避免两套凭证重复填写
_OAUTH_NOTIFY_MIRROR = {
    "oauth_wecom": {
        "corp_id": ("notify_wecom", "corp_id"),
        "agent_id": ("notify_wecom", "agent_id"),
        "client_secret": ("notify_wecom", "app_secret"),
    },
    "oauth_dingtalk": {
        "client_id": ("notify_dingtalk", "app_key"),
        "client_secret": ("notify_dingtalk", "app_secret"),
    },
}


class SystemConfigService:
    """系统配置服务"""

    @classmethod
    def invalidate(cls, group: Optional[str] = None):
        cache.delete(_cache_key())
        if group:
            cache.delete(_cache_key(group))
        else:
            for g in CONFIG_DEFAULTS:
                cache.delete(_cache_key(g))

    @classmethod
    def get_group_raw(cls, group: str) -> Dict[str, str]:
        """返回分组原始值（含密钥明文），合并默认字段。"""
        defaults = dict(CONFIG_DEFAULTS.get(group, {}))
        rows = SystemConfigItem.objects.filter(group=group).values_list("key", "value")
        for key, value in rows:
            defaults[key] = "" if value is None else str(value)
        # settings 回退（仅当 DB 空时）
        fallback = OAUTH_SETTINGS_FALLBACK.get(group) or PAYMENT_SETTINGS_FALLBACK.get(group) or {}
        for key, setting_name in fallback.items():
            if not _sanitize_config_value(defaults.get(key)):
                raw = getattr(settings, setting_name, "")
                if isinstance(raw, bool):
                    defaults[key] = "true" if raw else "false"
                else:
                    defaults[key] = str(raw or "")
        # 统一清洗占位符
        return {k: _sanitize_config_value(v) for k, v in defaults.items()}

    @classmethod
    def get_group_public(cls, group: str) -> Dict[str, str]:
        """返回给前端的分组配置（密钥脱敏）。"""
        data = cls.get_group_raw(group)
        for key, value in list(data.items()):
            if key in SECRET_KEYS and value:
                data[key] = _mask_secret(value)
        return data

    @classmethod
    def get_all_public(cls) -> Dict[str, Dict[str, str]]:
        cached = cache.get(_cache_key())
        if cached is not None:
            return cached
        result = {}
        for group in CONFIG_DEFAULTS:
            # sync 统计等内部字段也一并返回，前端 sync 表单另走专用接口
            result[group] = cls.get_group_public(group)
        cache.set(_cache_key(), result, CACHE_TTL)
        return result

    @classmethod
    def _mirror_oauth_to_notify(cls, group: str, current: Dict[str, str]):
        mapping = _OAUTH_NOTIFY_MIRROR.get(group)
        if not mapping:
            return
        for src_key, (dst_group, dst_key) in mapping.items():
            value = _sanitize_config_value(current.get(src_key))
            if not value:
                continue
            SystemConfigItem.objects.update_or_create(
                group=dst_group,
                key=dst_key,
                defaults={
                    "value": value,
                    "is_secret": dst_key in SECRET_KEYS,
                },
            )
        mirrored_groups = {dst_group for dst_group, _dst_key in mapping.values()}
        for dst_group in mirrored_groups:
            cls.invalidate(dst_group)

    @classmethod
    @transaction.atomic
    def update_group(cls, group: str, configs: Dict[str, Optional[str]]) -> Dict[str, str]:
        if group not in CONFIG_DEFAULTS:
            raise ValueError(f"未知配置分组: {group}")

        current = cls.get_group_raw(group)
        for key, value in (configs or {}).items():
            if key not in CONFIG_DEFAULTS[group] and key not in current:
                # 允许扩展写入同步统计等动态键
                pass
            if key in SECRET_KEYS and _is_masked(value):
                # 脱敏值表示未修改
                continue
            # 禁止把 your-xxx 占位符写回库
            if value not in ("", None) and not _sanitize_config_value(str(value)):
                normalized = None
            else:
                normalized = None if value in ("", None) else str(value)
            obj, _ = SystemConfigItem.objects.update_or_create(
                group=group,
                key=key,
                defaults={
                    "value": normalized,
                    "is_secret": key in SECRET_KEYS,
                },
            )
            current[key] = obj.value or ""

        cls._mirror_oauth_to_notify(group, current)
        cls.invalidate(group)
        return cls.get_group_public(group)

    @classmethod
    @transaction.atomic
    def reset_group(cls, group: str) -> Dict[str, str]:
        if group not in CONFIG_DEFAULTS:
            raise ValueError(f"未知配置分组: {group}")
        SystemConfigItem.objects.filter(group=group).delete()
        cls.invalidate(group)
        return cls.get_group_public(group)

    @classmethod
    def get_value(cls, group: str, key: str, default: str = "") -> str:
        data = cls.get_group_raw(group)
        return data.get(key) or default

    @classmethod
    def get_oauth_config(cls, provider: str) -> Dict[str, str]:
        """供 OAuth 服务读取：优先 DB，其次 settings。"""
        group = PROVIDER_TO_OAUTH_GROUP.get(provider)
        if not group:
            return {}
        return cls.get_group_raw(group)

    @classmethod
    def set_values(cls, group: str, values: Dict[str, Optional[str]]):
        """内部写入（不同脱敏逻辑）。"""
        for key, value in values.items():
            SystemConfigItem.objects.update_or_create(
                group=group,
                key=key,
                defaults={
                    "value": None if value in ("", None) else str(value),
                    "is_secret": key in SECRET_KEYS,
                },
            )
        cls.invalidate(group)
