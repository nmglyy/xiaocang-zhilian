#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""企微 JS-SDK 签名（侧边栏 getCurExternalContact）。"""
from __future__ import annotations

import hashlib
import logging
import random
import string
import time
from typing import Any, Optional
from urllib.parse import unquote

import requests
from django.core.cache import cache
from ninja.errors import HttpError

logger = logging.getLogger("django")


def _nonce(n: int = 16) -> str:
    return "".join(random.choices(string.ascii_letters + string.digits, k=n))


def _sha1_sign(jsapi_ticket: str, nonce_str: str, timestamp: int, url: str) -> str:
    raw = f"jsapi_ticket={jsapi_ticket}&noncestr={nonce_str}&timestamp={timestamp}&url={url}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _pick_wecom_creds() -> dict[str, str]:
    """读取 corp_id / agent_id / secrets（优先客户联系 Secret，应用 Secret 用于 agentConfig）。"""
    from core.system_config.system_config_service import SystemConfigService

    sync = SystemConfigService.get_group_raw("sync_wecom") or {}
    oauth = SystemConfigService.get_group_raw("oauth_wecom") or {}
    notify = SystemConfigService.get_group_raw("notify_wecom") or {}

    corp_id = (
        (sync.get("corp_id") or oauth.get("corp_id") or notify.get("corp_id") or "")
        .strip()
    )
    agent_id = (oauth.get("agent_id") or notify.get("agent_id") or "").strip()

    def _secret(raw: dict, *keys: str) -> str:
        for k in keys:
            v = (raw.get(k) or "").strip()
            if v and "***" not in v:
                return v
        return ""

    # 企业 jsapi_ticket：客户联系 Secret 优先
    corp_secret = (
        _secret(sync, "corp_secret", "secret")
        or _secret(oauth, "client_secret", "secret", "corp_secret")
        or _secret(notify, "app_secret", "secret", "corp_secret")
    )
    # 应用 agentConfig ticket：应用 Secret
    agent_secret = (
        _secret(oauth, "client_secret", "secret", "app_secret")
        or _secret(notify, "app_secret", "secret", "client_secret")
        or corp_secret
    )

    if not corp_id:
        raise HttpError(400, "未配置企微 CorpId（sync_wecom / oauth_wecom）")
    if not corp_secret:
        raise HttpError(400, "未配置企微 Secret，无法签发 JS-SDK 签名")
    if not agent_id:
        raise HttpError(400, "未配置企微 AgentId（oauth_wecom / notify_wecom），侧边栏 agentConfig 需要应用 ID")

    return {
        "corp_id": corp_id,
        "agent_id": str(agent_id),
        "corp_secret": corp_secret,
        "agent_secret": agent_secret,
    }


def _access_token(corp_id: str, secret: str, cache_suffix: str) -> str:
    from core.system_config.sync_service import OrgSyncService

    key = f"wecom:access_token:{cache_suffix}:{corp_id}:{hashlib.md5(secret.encode()).hexdigest()[:12]}"
    cached = cache.get(key)
    if cached:
        return cached
    token = OrgSyncService._wecom_token(corp_id, secret)
    cache.set(key, token, 7000)
    return token


def _jsapi_ticket(access_token: str, *, agent_config: bool = False) -> str:
    kind = "agent" if agent_config else "corp"
    key = f"wecom:jsapi_ticket:{kind}:{hashlib.md5(access_token.encode()).hexdigest()[:16]}"
    cached = cache.get(key)
    if cached:
        return cached
    params: dict[str, Any] = {"access_token": access_token}
    if agent_config:
        params["type"] = "agent_config"
    resp = requests.get(
        "https://qyapi.weixin.qq.com/cgi-bin/get_jsapi_ticket",
        params=params,
        timeout=15,
    )
    data = resp.json()
    if data.get("errcode") not in (0, None) or not data.get("ticket"):
        raise HttpError(400, f"获取企微 jsapi_ticket 失败: {data.get('errmsg') or data}")
    ticket = data["ticket"]
    # 官方 7200s，提前失效
    cache.set(key, ticket, int(data.get("expires_in") or 7200) - 200)
    return ticket


def build_jsapi_signature(page_url: str) -> dict[str, Any]:
    """
    为当前页面签发 wx.config + wx.agentConfig / ww.register 所需签名。
    page_url：调用 JS-SDK 的完整 URL（不含 #hash）。
    """
    url = unquote((page_url or "").strip())
    if not url:
        raise HttpError(400, "url 不能为空")
    if "#" in url:
        url = url.split("#", 1)[0]

    creds = _pick_wecom_creds()
    corp_token = _access_token(creds["corp_id"], creds["corp_secret"], "corp")
    agent_token = _access_token(creds["corp_id"], creds["agent_secret"], "agent")

    corp_ticket = _jsapi_ticket(corp_token, agent_config=False)
    agent_ticket = _jsapi_ticket(agent_token, agent_config=True)

    timestamp = int(time.time())
    nonce_str = _nonce()
    signature = _sha1_sign(corp_ticket, nonce_str, timestamp, url)
    agent_signature = _sha1_sign(agent_ticket, nonce_str, timestamp, url)

    return {
        "corpId": creds["corp_id"],
        "agentId": int(creds["agent_id"]) if str(creds["agent_id"]).isdigit() else creds["agent_id"],
        "timestamp": timestamp,
        "nonceStr": nonce_str,
        "signature": signature,
        "agentSignature": agent_signature,
        "url": url,
        "jsApiList": ["getCurExternalContact", "getCurExternalChat", "openUserProfile"],
    }
