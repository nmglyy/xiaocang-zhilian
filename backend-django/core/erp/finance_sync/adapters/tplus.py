# -*- coding: utf-8 -*-
"""畅捷通 T+ OpenAPI 凭证适配器"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional
from urllib.parse import urljoin

import requests

from core.erp.finance_sync.adapters.base import AdapterResult, BaseFinanceAdapter, VoucherPayload

logger = logging.getLogger(__name__)


class TPlusAdapter(BaseFinanceAdapter):
    """
    凭证创建：POST /tplus/api/v2/doc/Create
    Token：按开放平台 appKey/appSecret 获取（具体路径随云端版本可能略有差异）
    """

    def _base(self) -> str:
        return (self.cfg.get("tplus_base_url") or "").rstrip("/") + "/"

    def _headers(self, token: Optional[str] = None) -> Dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "appKey": self.cfg.get("tplus_app_key") or "",
            "appSecret": self.cfg.get("tplus_app_secret") or "",
            "orgId": self.cfg.get("tplus_org_id") or "",
        }
        if token:
            headers["access_token"] = token
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: Optional[dict] = None,
        token: Optional[str] = None,
        timeout: int = 30,
    ) -> Dict[str, Any]:
        url = urljoin(self._base(), path.lstrip("/"))
        resp = requests.request(
            method,
            url,
            json=json_body,
            headers=self._headers(token),
            timeout=timeout,
        )
        try:
            data = resp.json()
        except Exception:
            data = {"raw": resp.text[:2000], "status_code": resp.status_code}
        if resp.status_code >= 400:
            raise RuntimeError(f"T+ HTTP {resp.status_code}: {data}")
        return data if isinstance(data, dict) else {"data": data}

    def _get_token(self) -> str:
        # 优先使用已有 token 配置；否则尝试开放平台常见获取接口
        cached = (self.cfg.get("tplus_access_token") or "").strip()
        if cached:
            return cached
        app_key = self.cfg.get("tplus_app_key") or ""
        app_secret = self.cfg.get("tplus_app_secret") or ""
        if not app_key or not app_secret:
            raise RuntimeError("T+ 未配置 app_key / app_secret")
        # Chanjet openAPI 常见路径（具体以客户环境为准）
        for path in (
            "tplus/api/v2/authorization/GetAccessToken",
            "api/v2/authorization/GetAccessToken",
        ):
            try:
                data = self._request(
                    "POST",
                    path,
                    json_body={"appKey": app_key, "appSecret": app_secret},
                )
                token = (
                    data.get("access_token")
                    or data.get("accessToken")
                    or (data.get("data") or {}).get("access_token")
                    or (data.get("data") or {}).get("accessToken")
                    or ""
                )
                if token:
                    return str(token)
            except Exception as exc:
                logger.debug("T+ token via %s failed: %s", path, exc)
        # 部分专版用 appKey 头直接鉴权，无独立 token
        return ""

    def test_connection(self) -> AdapterResult:
        req: Dict[str, Any] = {
            "base_url": self.cfg.get("tplus_base_url"),
            "org_id": self.cfg.get("tplus_org_id"),
        }
        try:
            if not self.cfg.get("tplus_base_url"):
                return AdapterResult(ok=False, error="未配置 tplus_base_url", request_payload=req)
            if not self.cfg.get("tplus_app_key") or not self.cfg.get("tplus_app_secret"):
                return AdapterResult(ok=False, error="未配置 T+ app_key/app_secret", request_payload=req)
            token = self._get_token()
            return AdapterResult(
                ok=True,
                request_payload=req,
                response_payload={"token_obtained": bool(token)},
            )
        except Exception as exc:
            return AdapterResult(ok=False, error=str(exc)[:500], request_payload=req)

    def _build_body(self, payload: VoucherPayload) -> dict:
        entrys = []
        for row in payload.entries:
            item: Dict[str, Any] = {
                "Summary": (row.get("summary") or payload.summary or "")[:200],
                "Account": {"Code": row["remote_code"]},
                "Currency": {"Code": "RMB"},
            }
            debit = float(row.get("debit") or 0)
            credit = float(row.get("credit") or 0)
            if debit > 0:
                item["AmountDr"] = f"{debit:.2f}"
            if credit > 0:
                item["AmountCr"] = f"{credit:.2f}"
            entrys.append(item)
        body: Dict[str, Any] = {
            "ExternalCode": payload.external_code[:50],
            "VoucherDate": payload.voucher_date,
            "Memo": (payload.summary or "")[:50],
            "Entrys": entrys,
        }
        doc_type = (self.cfg.get("tplus_doc_type") or "").strip()
        if doc_type:
            body["DocType"] = doc_type
        return body

    def create_voucher(self, payload: VoucherPayload) -> AdapterResult:
        body = self._build_body(payload)
        try:
            token = self._get_token()
            data = self._request("POST", "tplus/api/v2/doc/Create", json_body=body, token=token)
            # 兼容多种返回结构
            remote_id = str(
                data.get("ID")
                or data.get("id")
                or (data.get("data") or {}).get("ID")
                or (data.get("data") or {}).get("id")
                or data.get("Code")
                or ""
            )
            err = data.get("message") or data.get("Message") or data.get("msg") or ""
            code = data.get("code") or data.get("Code") or data.get("status")
            if code not in (None, 0, "0", 200, "200", True, "Success", "success") and not remote_id:
                if data.get("data") is None and err:
                    return AdapterResult(
                        ok=False,
                        error=str(err)[:500],
                        request_payload=body,
                        response_payload=data,
                    )
            return AdapterResult(
                ok=True,
                remote_id=remote_id or payload.external_code,
                request_payload=body,
                response_payload=data,
            )
        except Exception as exc:
            return AdapterResult(ok=False, error=str(exc)[:500], request_payload=body)

    def void_voucher(self, payload: VoucherPayload) -> AdapterResult:
        """T+ 标准作废接口因版本差异较大：有 remote_id 时尝试删除，否则跳过。"""
        if not payload.remote_id and not payload.external_code:
            return AdapterResult(
                ok=False,
                skipped=True,
                error="无远端凭证标识，跳过作废",
                request_payload={"external_code": payload.external_code},
            )
        body = {
            "ExternalCode": payload.external_code[:50],
            "ID": payload.remote_id or "",
        }
        try:
            token = self._get_token()
            for path in ("tplus/api/v2/doc/Delete", "tplus/api/v2/doc/Remove"):
                try:
                    data = self._request("POST", path, json_body=body, token=token)
                    return AdapterResult(
                        ok=True,
                        remote_id=payload.remote_id,
                        request_payload=body,
                        response_payload=data,
                    )
                except Exception as exc:
                    last_err = str(exc)
                    logger.debug("T+ void via %s failed: %s", path, exc)
            return AdapterResult(
                ok=False,
                skipped=True,
                error=f"T+ 作废接口不可用: {last_err}"[:500],
                request_payload=body,
            )
        except Exception as exc:
            return AdapterResult(
                ok=False,
                skipped=True,
                error=str(exc)[:500],
                request_payload=body,
            )
