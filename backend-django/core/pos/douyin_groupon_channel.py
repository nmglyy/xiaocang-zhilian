# -*- coding: utf-8 -*-
"""抖音来客团购核销客户端（验券准备 + 验券）。

流程：
  1) GET  /goodlife/v1/fulfilment/certificate/prepare/  → encrypted_code + verify_token
  2) POST /goodlife/v1/fulfilment/certificate/verify/   → 确认核销

鉴权：Header access-token = client_token（oauth/client_token）
沙箱：sandbox=true 或不启用时不调外网，返回可联调模拟数据。
"""
from __future__ import annotations

import json
import re
import time
import uuid
from typing import Any, Optional
from urllib import error, parse, request

from django.conf import settings
from django.core.cache import cache

from core.system_config.system_config_service import SystemConfigService

GROUP = "groupon_douyin"
BASE_URL = "https://open.douyin.com"
TOKEN_PATH = "/oauth/client_token/"
PREPARE_PATH = "/goodlife/v1/fulfilment/certificate/prepare/"
VERIFY_PATH = "/goodlife/v1/fulfilment/certificate/verify/"
TOKEN_CACHE_TTL = 7000  # client_token 通常 2h，提前刷新


def _cfg(key: str, default: str = "") -> str:
    return str(SystemConfigService.get_value(GROUP, key, default) or "").strip()


def douyin_sandbox_enabled() -> bool:
    raw = _cfg("sandbox", "true").lower()
    if raw in ("1", "true", "yes", "on"):
        return True
    if raw in ("0", "false", "no", "off"):
        return False
    return bool(getattr(settings, "DOUYIN_GROUPON_SANDBOX", True))


def douyin_enabled() -> bool:
    return _cfg("enabled", "false").lower() in ("1", "true", "yes", "on")


def _fen_to_yuan(val: Any) -> float:
    try:
        n = float(val or 0)
    except (TypeError, ValueError):
        return 0.0
    # 抖音金额多为分；若已是元级小数则原样返回
    if abs(n) >= 100 and float(n).is_integer():
        return round(n / 100.0, 2)
    return round(n, 2)


def _http_json(
    method: str,
    url: str,
    *,
    headers: Optional[dict] = None,
    params: Optional[dict] = None,
    body: Optional[dict] = None,
    timeout: int = 20,
) -> dict:
    if params:
        qs = parse.urlencode({k: v for k, v in params.items() if v is not None and v != ""})
        url = f"{url}?{qs}" if qs else url
    data = None
    hdrs = {"Content-Type": "application/json", **(headers or {})}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = request.Request(url, data=data, method=method.upper(), headers=hdrs)
    try:
        with request.urlopen(req, timeout=timeout) as resp:
            text = resp.read().decode("utf-8", "ignore")
    except error.HTTPError as exc:
        text = exc.read().decode("utf-8", "ignore")
        raise RuntimeError(f"抖音接口 HTTP {exc.code}: {text[:300]}") from exc
    except error.URLError as exc:
        raise RuntimeError(f"抖音接口网络错误: {exc.reason}") from exc
    try:
        return json.loads(text) if text else {}
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"抖音接口返回非 JSON: {text[:200]}") from exc


def _extract_encrypted_data(raw: str) -> tuple[str, str]:
    """返回 (mode, value)：mode 为 code | encrypted_data。"""
    text = str(raw or "").strip()
    if not text:
        return "code", ""
    # 长链 object_id
    m = re.search(r"[?&]object_id=([^&]+)", text)
    if m:
        return "encrypted_data", parse.unquote(m.group(1))
    # 短链 / 其它 URL：整段作为 encrypted_data 交给抖音（官方支持扫码短链场景由商户侧解析）
    if text.startswith("http://") or text.startswith("https://"):
        # 尝试跟随短链拿 object_id
        try:
            req = request.Request(text, method="GET", headers={"User-Agent": "zq-pos/1.0"})
            with request.urlopen(req, timeout=8) as resp:
                final = resp.geturl() or text
            m2 = re.search(r"[?&]object_id=([^&]+)", final)
            if m2:
                return "encrypted_data", parse.unquote(m2.group(1))
        except Exception:
            pass
        return "encrypted_data", text
    return "code", text


class DouyinGrouponClient:
    """抖音团购核销。"""

    def __init__(self):
        self.app_id = _cfg("app_id") or str(getattr(settings, "DOUYIN_GROUPON_APP_ID", "") or "")
        self.app_secret = _cfg("app_secret") or str(
            getattr(settings, "DOUYIN_GROUPON_APP_SECRET", "") or ""
        )
        self.poi_id = _cfg("poi_id") or ""
        self.account_id = _cfg("account_id") or ""
        self.sandbox = douyin_sandbox_enabled()

    def _ensure_live_config(self):
        if not all([self.app_id, self.app_secret, self.poi_id]):
            raise RuntimeError(
                "抖音团购未配置 app_id / app_secret / poi_id（系统配置 → 团购核销）"
            )

    def _client_token(self) -> str:
        cache_key = f"cache:douyin_groupon_token:{self.app_id}"
        cached = cache.get(cache_key)
        if cached:
            return str(cached)
        self._ensure_live_config()
        raw = _http_json(
            "POST",
            f"{BASE_URL}{TOKEN_PATH}",
            body={
                "client_key": self.app_id,
                "client_secret": self.app_secret,
                "grant_type": "client_credential",
            },
        )
        # 常见结构：{data:{access_token, expires_in}, message} 或 {access_token}
        data = raw.get("data") if isinstance(raw.get("data"), dict) else raw
        token = (data or {}).get("access_token") or raw.get("access_token") or ""
        if not token:
            msg = raw.get("message") or raw.get("description") or str(raw)[:200]
            raise RuntimeError(f"抖音获取 client_token 失败: {msg}")
        expires = int((data or {}).get("expires_in") or TOKEN_CACHE_TTL)
        cache.set(cache_key, token, max(min(expires - 120, TOKEN_CACHE_TTL), 60))
        return token

    def _headers(self) -> dict:
        return {
            "access-token": self._client_token(),
            "Content-Type": "application/json",
        }

    def _check_biz(self, raw: dict) -> dict:
        # 外层 extra / data.error_code
        extra = raw.get("extra") if isinstance(raw.get("extra"), dict) else {}
        data = raw.get("data") if isinstance(raw.get("data"), dict) else raw
        err = (
            extra.get("error_code")
            if extra.get("error_code") not in (None, 0, "0")
            else (data or {}).get("error_code")
        )
        if err not in (None, 0, "0"):
            msg = (
                extra.get("description")
                or (data or {}).get("description")
                or raw.get("message")
                or str(raw)[:200]
            )
            raise RuntimeError(f"抖音验券失败: {msg}")
        return data if isinstance(data, dict) else {"raw": data}

    def prepare(self, code: str) -> dict:
        code = str(code or "").strip()
        if not code:
            raise ValueError("请输入/扫描抖音券码或核销二维码")
        if self.sandbox or not douyin_enabled():
            return self._sandbox_prepare(code)
        self._ensure_live_config()
        mode, value = _extract_encrypted_data(code)
        params: dict[str, Any] = {"poi_id": self.poi_id}
        if self.account_id:
            params["account_id"] = self.account_id
        if mode == "encrypted_data":
            params["encrypted_data"] = value
        else:
            params["code"] = value
        raw = _http_json(
            "GET",
            f"{BASE_URL}{PREPARE_PATH}",
            headers=self._headers(),
            params=params,
        )
        data = self._check_biz(raw)
        return self._normalize_prepare(code, data)

    def consume(
        self,
        code: str,
        num: int = 1,
        *,
        encrypted_codes: Optional[list] = None,
        verify_token: str = "",
        idempotent: str = "",
    ) -> dict:
        code = str(code or "").strip()
        if not code and not encrypted_codes:
            raise ValueError("请输入/扫描抖音券码")
        num = max(int(num or 1), 1)
        if self.sandbox or not douyin_enabled():
            return self._sandbox_consume(code or (encrypted_codes or [""])[0], num, idempotent=idempotent)
        self._ensure_live_config()
        codes = list(encrypted_codes or [])
        if not codes:
            # 无加密码时尝试再 prepare 一次
            prepared = self.prepare(code)
            enc = prepared.get("encrypted_code") or ""
            if not enc:
                raise RuntimeError("抖音验券准备未返回 encrypted_code")
            codes = [enc] * num
            verify_token = verify_token or prepared.get("verify_token") or ""
        elif num > 1 and len(codes) == 1:
            codes = codes * num
        body: dict[str, Any] = {
            "verify_token": verify_token or idempotent or f"POS{uuid.uuid4().hex}",
            "poi_id": self.poi_id,
            "encrypted_codes": codes,
        }
        if self.account_id:
            body["account_id"] = self.account_id
        raw = _http_json(
            "POST",
            f"{BASE_URL}{VERIFY_PATH}",
            headers=self._headers(),
            body=body,
        )
        data = self._check_biz(raw)
        return self._normalize_consume(code, num, data, verify_token=body["verify_token"], encrypted_codes=codes)

    def _sandbox_prepare(self, code: str) -> dict:
        title = "【沙箱】抖音团购套餐"
        enc = f"SBXENC{uuid.uuid4().hex[:12]}"
        return {
            "channel": "douyin",
            "sandbox": True,
            "coupon_code": code[:64],
            "deal_title": title,
            "deal_id": "SBX-DY-DEAL-001",
            "deal_value": 128.0,
            "buy_price": 79.0,
            "count_available": 1,
            "encrypted_code": enc,
            "verify_token": f"SBXVT{uuid.uuid4().hex[:10]}",
            "order_id": f"SBXORD{uuid.uuid4().hex[:8]}",
            "poi_id": self.poi_id or "sandbox-dy-poi",
            "raw": {"sandbox": True, "code": code, "encrypted_code": enc},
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

    def _pick_certificate(self, data: dict) -> dict:
        certs = data.get("certificates") or data.get("certificates_v2") or []
        if isinstance(certs, list) and certs:
            first = certs[0]
            return first if isinstance(first, dict) else {}
        return {}

    def _normalize_prepare(self, code: str, data: dict) -> dict:
        cert = self._pick_certificate(data)
        sku = cert.get("sku") if isinstance(cert.get("sku"), dict) else {}
        amount = cert.get("amount") if isinstance(cert.get("amount"), dict) else {}
        title = sku.get("title") or cert.get("title") or "抖音团购"
        enc = cert.get("encrypted_code") or ""
        return {
            "channel": "douyin",
            "sandbox": False,
            "coupon_code": str(cert.get("code") or code)[:64],
            "deal_title": str(title)[:256],
            "deal_id": str(sku.get("sku_id") or sku.get("product_id") or cert.get("certificate_id") or ""),
            "deal_value": _fen_to_yuan(amount.get("list_market_amount") or amount.get("original_amount") or 0),
            "buy_price": _fen_to_yuan(amount.get("pay_amount") or amount.get("coupon_pay_amount") or 0),
            "count_available": max(len(data.get("certificates") or [1]), 1),
            "encrypted_code": enc,
            "verify_token": str(data.get("verify_token") or ""),
            "order_id": str(data.get("order_id") or ""),
            "poi_id": self.poi_id,
            "raw": data,
        }

    def _normalize_consume(
        self,
        code: str,
        num: int,
        data: dict,
        *,
        verify_token: str = "",
        encrypted_codes: Optional[list] = None,
    ) -> dict:
        base = self._normalize_prepare(code, data) if data.get("certificates") else {
            "channel": "douyin",
            "sandbox": False,
            "coupon_code": code[:64],
            "deal_title": "",
            "deal_id": "",
            "deal_value": 0.0,
            "buy_price": 0.0,
            "count_available": num,
            "encrypted_code": (encrypted_codes or [""])[0],
            "verify_token": verify_token,
            "order_id": str(data.get("order_id") or ""),
            "poi_id": self.poi_id,
        }
        return {
            **base,
            "status": "success",
            "consumed_num": num,
            "coupon_codes": encrypted_codes or [code],
            "message": "核销成功",
            "raw": data,
        }


def get_douyin_client() -> DouyinGrouponClient:
    return DouyinGrouponClient()
