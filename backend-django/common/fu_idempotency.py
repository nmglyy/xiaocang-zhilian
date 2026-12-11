#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
API 幂等工具（Idempotency-Key）。

用法：
  @idempotent(ttl=86400)
  def my_api(request, ...):
      ...

客户端传 Header: Idempotency-Key: <uuid>
也兼容 Query/Body: idempotency_key / client_request_id

行为：
  - 无 Key：默认放行（required=True 时 400）
  - 处理中：409
  - 已完成：直接返回首次成功结果（dict 原样；Model 按 id 再取）
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from functools import wraps
from typing import Any, Callable, Optional

from django.apps import apps
from django.core.cache import cache
from django.db import connection
from ninja.errors import HttpError

logger = logging.getLogger(__name__)

HEADER_NAMES = (
    "HTTP_IDEMPOTENCY_KEY",
    "HTTP_X_IDEMPOTENCY_KEY",
)
BODY_KEY_NAMES = ("idempotency_key", "client_request_id", "request_id")
KEY_RE = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")

CACHE_PREFIX = "cache:idempotency"
DEFAULT_TTL = 86400  # 24h
PROCESSING_TTL = 120  # 处理中锁


def _schema_name() -> str:
    try:
        return str(getattr(connection, "schema_name", None) or "public")
    except Exception:
        return "public"


def _user_id(request) -> str:
    auth = getattr(request, "auth", None)
    if auth is None:
        return "anon"
    uid = getattr(auth, "id", None)
    return str(uid) if uid else "anon"


def extract_idempotency_key(request, data: Any = None) -> Optional[str]:
    """从 Header / Query / Body 取幂等键。"""
    meta = getattr(request, "META", {}) or {}
    for hk in HEADER_NAMES:
        raw = meta.get(hk)
        if raw and str(raw).strip():
            return str(raw).strip()

    # Django Ninja 有时把自定义头放在 headers
    headers = getattr(request, "headers", None)
    if headers is not None:
        for name in ("Idempotency-Key", "X-Idempotency-Key", "idempotency-key"):
            try:
                raw = headers.get(name)
            except Exception:
                raw = None
            if raw and str(raw).strip():
                return str(raw).strip()

    try:
        q = request.GET.get("idempotency_key") or request.GET.get("client_request_id")
        if q and str(q).strip():
            return str(q).strip()
    except Exception:
        pass

    payload = data
    if payload is None:
        payload = getattr(request, "request_data", None)
    if payload is not None:
        if hasattr(payload, "dict"):
            try:
                payload = payload.dict()
            except Exception:
                pass
        if isinstance(payload, dict):
            for k in BODY_KEY_NAMES:
                if payload.get(k):
                    return str(payload.get(k)).strip()
    return None


def _validate_key(key: str) -> str:
    key = (key or "").strip()
    if not KEY_RE.match(key):
        raise HttpError(400, "Idempotency-Key 格式无效（8～128 位字母数字._:-）")
    return key


def build_cache_key(request, key: str, *, scope: str = "") -> str:
    path = getattr(request, "path", "") or ""
    method = (getattr(request, "method", "") or "POST").upper()
    raw = f"{_schema_name()}|{_user_id(request)}|{method}|{path}|{scope}|{key}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:40]
    return f"{CACHE_PREFIX}:{digest}"


def _serialize_result(result: Any) -> dict[str, Any]:
    if result is None:
        return {"kind": "null"}
    if isinstance(result, (dict, list, str, int, float, bool)):
        # 确保可 JSON
        try:
            json.dumps(result, default=str)
            return {"kind": "json", "data": result}
        except TypeError:
            return {"kind": "json", "data": json.loads(json.dumps(result, default=str))}
    # Django Model
    if hasattr(result, "_meta") and hasattr(result, "pk"):
        return {
            "kind": "model",
            "app_label": result._meta.app_label,
            "model": result._meta.model_name,
            "pk": str(result.pk),
        }
    if hasattr(result, "dict"):
        try:
            return {"kind": "json", "data": result.dict()}
        except Exception:
            pass
    if hasattr(result, "model_dump"):
        try:
            return {"kind": "json", "data": result.model_dump()}
        except Exception:
            pass
    # 兜底：转字符串不适合回放，标记不可回放
    return {"kind": "opaque", "repr": str(result)[:500]}


def _deserialize_result(stored: dict[str, Any]) -> Any:
    kind = stored.get("kind")
    if kind == "null":
        return None
    if kind == "json":
        return stored.get("data")
    if kind == "model":
        model = apps.get_model(stored["app_label"], stored["model"])
        obj = model.objects.filter(pk=stored["pk"]).first()
        if obj is None:
            raise HttpError(409, "幂等记录对应数据已不存在，请更换 Idempotency-Key 后重试")
        return obj
    if kind == "opaque":
        raise HttpError(409, "该请求结果无法安全回放，请更换 Idempotency-Key")
    raise HttpError(409, "幂等缓存损坏，请更换 Idempotency-Key")


def idempotent(
    *,
    ttl: int = DEFAULT_TTL,
    required: bool = False,
    scope: str = "",
    methods: tuple[str, ...] = ("POST", "PUT", "PATCH"),
):
    """
    Ninja 视图幂等装饰器。request 须为第一个参数。
    """

    def decorator(func: Callable):
        @wraps(func)
        def wrapper(request, *args, **kwargs):
            method = (getattr(request, "method", "") or "POST").upper()
            if method not in methods:
                return func(request, *args, **kwargs)

            # 尝试从 kwargs 里的 data Schema 取 key
            data_arg = kwargs.get("data")
            if data_arg is None and args:
                # 常见签名 (request, data) 或 (request, id, data)
                for a in args:
                    if hasattr(a, "dict") or isinstance(a, dict):
                        data_arg = a
                        break

            raw_key = extract_idempotency_key(request, data_arg)
            if not raw_key:
                if required:
                    raise HttpError(400, "缺少 Idempotency-Key（Header 或 client_request_id）")
                return func(request, *args, **kwargs)

            key = _validate_key(raw_key)
            cache_key = build_cache_key(request, key, scope=scope)

            cached = cache.get(cache_key)
            if isinstance(cached, dict):
                status = cached.get("status")
                if status == "done":
                    logger.info("idempotency hit done key=%s path=%s", key[:32], getattr(request, "path", ""))
                    return _deserialize_result(cached.get("result") or {})
                if status == "processing":
                    raise HttpError(409, "相同请求处理中，请稍后重试（勿更换 Idempotency-Key）")

            # SETNX 占位
            occupied = cache.add(cache_key, {"status": "processing"}, PROCESSING_TTL)
            if not occupied:
                # 并发竞争：再读一次
                cached = cache.get(cache_key)
                if isinstance(cached, dict) and cached.get("status") == "done":
                    return _deserialize_result(cached.get("result") or {})
                raise HttpError(409, "相同请求处理中，请稍后重试（勿更换 Idempotency-Key）")

            try:
                result = func(request, *args, **kwargs)
                try:
                    stored = _serialize_result(result)
                    cache.set(
                        cache_key,
                        {"status": "done", "result": stored},
                        max(60, int(ttl or DEFAULT_TTL)),
                    )
                except Exception as exc:  # noqa: BLE001
                    logger.warning("idempotency store failed: %s", exc)
                    cache.delete(cache_key)
                return result
            except Exception:
                # 失败释放，允许同 Key 重试
                cache.delete(cache_key)
                raise

        return wrapper

    return decorator
