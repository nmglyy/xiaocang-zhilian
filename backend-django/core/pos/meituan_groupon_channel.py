# -*- coding: utf-8 -*-
"""美团开放平台团购核销客户端（验券准备 + 执行验券）。

签名规则（团购 ISV）：
  除 sign 外所有参数按 key 字典序拼接 key+value，前缀 signKey，SHA1 小写。
沙箱：sandbox=true 时不调外网，返回可联调的模拟券信息。
"""
from __future__ import annotations

import hashlib
import json
import time
import uuid
from typing import Any, Optional
from urllib import error, parse, request

from django.conf import settings

from core.system_config.system_config_service import SystemConfigService

GROUP = "groupon_meituan"
BASE_URL = "https://api-open-cater.meituan.com"
PREPARE_PATH = "/tuangou/ng/coupon/msprepare"
CONSUME_PATH = "/tuangou/ng/coupon/msconsume"


def _cfg(key: str, default: str = "") -> str:
    return str(SystemConfigService.get_value(GROUP, key, default) or "").strip()


def meituan_sandbox_enabled() -> bool:
    raw = _cfg("sandbox", "true").lower()
    if raw in ("1", "true", "yes", "on"):
        return True
    if raw in ("0", "false", "no", "off"):
        return False
    return bool(getattr(settings, "MEITUAN_GROUPON_SANDBOX", True))


def meituan_enabled() -> bool:
    return _cfg("enabled", "false").lower() in ("1", "true", "yes", "on")


def _sign(params: dict, sign_key: str) -> str:
    items = []
    for k in sorted(params.keys()):
        if k == "sign":
            continue
        v = params.get(k)
        if v is None or v == "":
            continue
        items.append(f"{k}{v}")
    raw = f"{sign_key}{''.join(items)}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _http_post_form(url: str, data: dict, timeout: int = 20) -> dict:
    body = parse.urlencode(data).encode("utf-8")
    req = request.Request(
        url,
        data=body,
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded;charset=utf-8"},
    )
    try:
        with request.urlopen(req, timeout=timeout) as resp:
            text = resp.read().decode("utf-8", "ignore")
    except error.HTTPError as exc:
        text = exc.read().decode("utf-8", "ignore")
        raise RuntimeError(f"美团接口 HTTP {exc.code}: {text[:300]}") from exc
    except error.URLError as exc:
        raise RuntimeError(f"美团接口网络错误: {exc.reason}") from exc
    try:
        return json.loads(text) if text else {}
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"美团接口返回非 JSON: {text[:200]}") from exc


class MeituanGrouponClient:
    """美团团购核销。"""

    def __init__(self):
        self.developer_id = _cfg("developer_id") or str(getattr(settings, "MEITUAN_DEVELOPER_ID", "") or "")
        self.sign_key = _cfg("sign_key") or str(getattr(settings, "MEITUAN_SIGN_KEY", "") or "")
        self.app_auth_token = _cfg("app_auth_token") or str(getattr(settings, "MEITUAN_APP_AUTH_TOKEN", "") or "")
        self.business_id = _cfg("business_id", "1") or "1"
        self.poi_id = _cfg("poi_id") or ""
        self.sandbox = meituan_sandbox_enabled()

    def _ensure_live_config(self):
        if not all([self.developer_id, self.sign_key, self.app_auth_token]):
            raise RuntimeError(
                "美团团购未配置 developer_id / sign_key / app_auth_token（系统配置 → 团购核销）"
            )

    def _common_params(self, biz: dict) -> dict:
        params = {
            "developerId": self.developer_id,
            "charset": "utf-8",
            "timestamp": str(int(time.time())),
            "version": "2",
            "businessId": str(self.business_id),
            "biz": json.dumps(biz, ensure_ascii=False, separators=(",", ":")),
            "appAuthToken": self.app_auth_token,
        }
        params["sign"] = _sign(params, self.sign_key)
        return params

    def _call(self, path: str, biz: dict) -> dict:
        self._ensure_live_config()
        url = f"{BASE_URL}{path}"
        payload = self._common_params(biz)
        raw = _http_post_form(url, payload)
        # 常见包装：{code, msg, data} 或 {code, message, data}
        code = str(raw.get("code") if raw.get("code") is not None else raw.get("status") or "")
        if code and code not in ("0", "200", "OP_SUCCESS", "success"):
            msg = raw.get("msg") or raw.get("message") or raw.get("error") or str(raw)[:200]
            raise RuntimeError(f"美团验券失败: {msg}")
        data = raw.get("data")
        if data is None:
            return raw
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except json.JSONDecodeError:
                pass
        return data if isinstance(data, dict) else {"raw": data}

    def prepare(self, code: str) -> dict:
        code = str(code or "").strip()
        if not code:
            raise ValueError("请输入/扫描美团券码")
        if self.sandbox or not meituan_enabled():
            return self._sandbox_prepare(code)
        data = self._call(PREPARE_PATH, {"code": code, "version": 1})
        return self._normalize_prepare(code, data)

    def consume(self, code: str, num: int = 1, *, idempotent: str = "") -> dict:
        code = str(code or "").strip()
        if not code:
            raise ValueError("请输入/扫描美团券码")
        num = max(int(num or 1), 1)
        if self.sandbox or not meituan_enabled():
            return self._sandbox_consume(code, num, idempotent=idempotent)
        biz = {
            "code": code,
            "num": num,
            "idempotent": idempotent or f"POS{int(time.time() * 1000)}{uuid.uuid4().hex[:6]}",
        }
        data = self._call(CONSUME_PATH, biz)
        return self._normalize_consume(code, num, data)

    def _sandbox_prepare(self, code: str) -> dict:
        title = "【沙箱】美团团购套餐"
        return {
            "channel": "meituan",
            "sandbox": True,
            "coupon_code": code,
            "deal_title": title,
            "deal_id": "SBX-DEAL-001",
            "deal_value": 100.0,
            "buy_price": 68.0,
            "count_available": 1,
            "raw_title": title,
            "platform_title": title,
            "poi_id": self.poi_id or "sandbox-poi",
            "raw": {"sandbox": True, "code": code},
        }

    def _sandbox_consume(self, code: str, num: int, *, idempotent: str = "") -> dict:
        prepared = self._sandbox_prepare(code)
        return {
            **prepared,
            "status": "success",
            "consumed_num": num,
            "coupon_codes": [code],
            "idempotent": idempotent or f"SBX{uuid.uuid4().hex[:10]}",
            "message": "沙箱核销成功",
        }

    def _normalize_prepare(self, code: str, data: dict) -> dict:
        return {
            "channel": "meituan",
            "sandbox": False,
            "coupon_code": data.get("couponCode") or data.get("code") or code,
            "deal_title": data.get("dealTitle") or data.get("platformTitle") or data.get("rawTitle") or "",
            "deal_id": str(data.get("dealId") or data.get("longDealId") or ""),
            "deal_value": float(data.get("dealValue") or data.get("couponBuyPrice") or 0),
            "buy_price": float(data.get("couponBuyPrice") or data.get("bizCost") or 0),
            "count_available": int(data.get("count") or data.get("minConsume") or 1),
            "raw_title": data.get("rawTitle") or "",
            "platform_title": data.get("platformTitle") or "",
            "poi_id": str(data.get("poiid") or data.get("poiId") or self.poi_id or ""),
            "raw": data,
        }

    def _normalize_consume(self, code: str, num: int, data: dict) -> dict:
        base = self._normalize_prepare(code, data)
        codes = data.get("couponCodes") or [code]
        return {
            **base,
            "status": "success",
            "consumed_num": num,
            "coupon_codes": codes if isinstance(codes, list) else [str(codes)],
            "message": data.get("message") or "核销成功",
            "raw": data,
        }


def get_meituan_client() -> MeituanGrouponClient:
    return MeituanGrouponClient()
