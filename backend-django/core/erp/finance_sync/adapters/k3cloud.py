# -*- coding: utf-8 -*-
"""金蝶云星空 K3Cloud WebAPI 凭证适配器"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

import requests

from core.erp.finance_sync.adapters.base import AdapterResult, BaseFinanceAdapter, VoucherPayload

logger = logging.getLogger(__name__)


class K3CloudAdapter(BaseFinanceAdapter):
    """
    Login + DynamicFormService.Save(GL_VOUCHER)
    可选 Submit / Audit（auto_submit=true）
    """

    def __init__(self, cfg: dict):
        super().__init__(cfg)
        self._session = requests.Session()

    def _base(self) -> str:
        return (self.cfg.get("k3_base_url") or "").rstrip("/") + "/"

    def _url(self, path: str) -> str:
        return urljoin(self._base(), path.lstrip("/"))

    def _login(self) -> Dict[str, Any]:
        acct_id = self.cfg.get("k3_acct_id") or ""
        username = self.cfg.get("k3_username") or ""
        password = self.cfg.get("k3_password") or ""
        lcid = int(self.cfg.get("k3_lcid") or 2052)
        if not self.cfg.get("k3_base_url"):
            raise RuntimeError("未配置 k3_base_url")
        if not acct_id or not username or not password:
            raise RuntimeError("未配置 k3_acct_id / k3_username / k3_password")
        payload = {
            "acctID": acct_id,
            "username": username,
            "password": password,
            "lcid": lcid,
        }
        resp = self._session.post(
            self._url("K3Cloud/Kingdee.BOS.WebApi.ServicesStub.AuthService.ValidateUser.common.kdsvc"),
            json=payload,
            timeout=30,
        )
        data = resp.json() if resp.content else {}
        # LoginResultType == 1 表示成功
        login_ok = False
        if isinstance(data, dict):
            login_ok = data.get("LoginResultType") in (1, "1") or data.get("IsSuccessByAPI") is True
            if not login_ok and data.get("Context"):
                login_ok = True
        if not login_ok and resp.status_code >= 400:
            raise RuntimeError(f"K3Cloud 登录失败 HTTP {resp.status_code}: {data}")
        if not login_ok:
            msg = (data or {}).get("Message") or (data or {}).get("msg") or str(data)[:200]
            raise RuntimeError(f"K3Cloud 登录失败: {msg}")
        return data if isinstance(data, dict) else {"raw": data}

    def _invoke(self, service: str, parameters: List[Any]) -> Dict[str, Any]:
        url = self._url(f"K3Cloud/{service}.common.kdsvc")
        resp = self._session.post(url, json={"parameters": parameters}, timeout=60)
        try:
            data = resp.json()
        except Exception:
            data = {"raw": resp.text[:2000], "status_code": resp.status_code}
        if resp.status_code >= 400:
            raise RuntimeError(f"K3Cloud HTTP {resp.status_code}: {data}")
        return data if isinstance(data, dict) else {"data": data}

    def test_connection(self) -> AdapterResult:
        req = {
            "base_url": self.cfg.get("k3_base_url"),
            "acct_id": self.cfg.get("k3_acct_id"),
            "username": self.cfg.get("k3_username"),
            "account_book": self.cfg.get("k3_account_book"),
        }
        try:
            data = self._login()
            return AdapterResult(ok=True, request_payload=req, response_payload={"login": data})
        except Exception as exc:
            return AdapterResult(ok=False, error=str(exc)[:500], request_payload=req)

    def _build_model(self, payload: VoucherPayload) -> dict:
        book = (self.cfg.get("k3_account_book") or "").strip()
        group = (self.cfg.get("k3_voucher_group") or "PRE001").strip()
        if not book:
            raise RuntimeError("未配置 k3_account_book（账簿编码）")
        entity = []
        for row in payload.entries:
            line: Dict[str, Any] = {
                "FEXPLANATION": (row.get("summary") or payload.summary or "")[:200],
                "FACCOUNTID": {"FNumber": row["remote_code"]},
            }
            debit = float(row.get("debit") or 0)
            credit = float(row.get("credit") or 0)
            if debit > 0:
                line["FDEBIT"] = round(debit, 2)
            if credit > 0:
                line["FCREDIT"] = round(credit, 2)
            entity.append(line)
        return {
            "FAccountBookID": {"FNumber": book},
            "FDate": payload.voucher_date,
            "FVOUCHERGROUPID": {"FNumber": group},
            "FEntity": entity,
        }

    @staticmethod
    def _parse_save_result(data: Dict[str, Any]) -> AdapterResult:
        result = data.get("Result") if isinstance(data.get("Result"), dict) else data
        response_status = (result or {}).get("ResponseStatus") or {}
        success = response_status.get("IsSuccess") is True
        errors = response_status.get("Errors") or []
        err_msg = "; ".join(
            e.get("Message") or str(e) for e in errors if isinstance(e, dict)
        ) or (data.get("Message") or "")
        remote_id = ""
        if isinstance(result, dict):
            remote_id = str(result.get("Id") or result.get("ID") or "")
            numbers = result.get("Number") or result.get("Number")
            if not remote_id and numbers:
                remote_id = str(numbers)
        return AdapterResult(
            ok=success,
            remote_id=remote_id,
            response_payload=data,
            error=("" if success else (err_msg or "K3Cloud Save 失败"))[:500],
        )

    def create_voucher(self, payload: VoucherPayload) -> AdapterResult:
        model = None
        try:
            self._login()
            model = self._build_model(payload)
            save_body = {
                "Creator": "ZQ-ERP",
                "NeedUpDateFields": [],
                "Model": model,
            }
            data = self._invoke(
                "Kingdee.BOS.WebApi.ServicesStub.DynamicFormService.Save",
                ["GL_VOUCHER", save_body],
            )
            result = self._parse_save_result(data)
            result.request_payload = save_body
            if not result.ok:
                return result

            auto_submit = str(self.cfg.get("auto_submit") or "").lower() in ("1", "true", "yes")
            if auto_submit and result.remote_id:
                try:
                    submit_data = self._invoke(
                        "Kingdee.BOS.WebApi.ServicesStub.DynamicFormService.Submit",
                        ["GL_VOUCHER", {"Ids": result.remote_id}],
                    )
                    result.response_payload = {
                        "save": data,
                        "submit": submit_data,
                    }
                    audit_data = self._invoke(
                        "Kingdee.BOS.WebApi.ServicesStub.DynamicFormService.Audit",
                        ["GL_VOUCHER", {"Ids": result.remote_id}],
                    )
                    result.response_payload["audit"] = audit_data
                except Exception as exc:
                    logger.warning("K3Cloud submit/audit failed: %s", exc)
                    result.response_payload = {
                        "save": data,
                        "submit_error": str(exc)[:300],
                    }
            return result
        except Exception as exc:
            return AdapterResult(
                ok=False,
                error=str(exc)[:500],
                request_payload={"Model": model} if model else {},
            )

    def void_voucher(self, payload: VoucherPayload) -> AdapterResult:
        if not payload.remote_id:
            return AdapterResult(
                ok=False,
                skipped=True,
                error="无远端凭证 ID，跳过作废",
                request_payload={"external_code": payload.external_code},
            )
        body = {"Ids": payload.remote_id}
        try:
            self._login()
            # 尝试反审核 + 删除
            try:
                self._invoke(
                    "Kingdee.BOS.WebApi.ServicesStub.DynamicFormService.UnAudit",
                    ["GL_VOUCHER", body],
                )
            except Exception as exc:
                logger.debug("K3 UnAudit: %s", exc)
            data = self._invoke(
                "Kingdee.BOS.WebApi.ServicesStub.DynamicFormService.Delete",
                ["GL_VOUCHER", body],
            )
            parsed = self._parse_save_result(data)
            parsed.request_payload = body
            if not parsed.ok:
                parsed.skipped = True
            return parsed
        except Exception as exc:
            return AdapterResult(
                ok=False,
                skipped=True,
                error=str(exc)[:500],
                request_payload=body,
            )
