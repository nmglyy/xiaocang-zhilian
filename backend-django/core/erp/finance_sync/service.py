# -*- coding: utf-8 -*-
"""财务凭证外推：入队、映射、推送、重试"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

from django.db import connection, transaction

from core.erp.finance_sync.adapters import get_adapter
from core.erp.finance_sync.adapters.base import AdapterResult, VoucherPayload
from core.erp.finance_sync_model import AccountSubjectMap, FinanceSyncLog
from core.erp.ledger_model import Voucher

logger = logging.getLogger(__name__)

SYNCABLE_SOURCES = frozenset({"receipt", "payment", "charge", "tax_invoice_certify"})
MAX_RETRIES = 5


def _cfg(key: str, default: str = "") -> str:
    from core.system_config.system_config_service import SystemConfigService

    val = SystemConfigService.get_value("erp_finance_sync", key)
    if val is None:
        return default
    return str(val)


def _cfg_bool(key: str, default: bool = False) -> bool:
    raw = _cfg(key, "true" if default else "false").strip().lower()
    return raw in ("1", "true", "yes", "on")


def _parse_csv(raw: str) -> List[str]:
    return [x.strip() for x in (raw or "").split(",") if x.strip()]


def is_finance_sync_enabled() -> bool:
    if not _cfg_bool("enabled", False):
        return False
    target = (_cfg("target", "none") or "none").strip().lower()
    return target in (FinanceSyncLog.TARGET_TPLUS, FinanceSyncLog.TARGET_K3CLOUD)


def get_sync_target() -> str:
    return (_cfg("target", "none") or "none").strip().lower()


def get_sync_config() -> Dict[str, Any]:
    keys = [
        "enabled",
        "target",
        "source_types",
        "missing_map_policy",
        "tplus_base_url",
        "tplus_app_key",
        "tplus_app_secret",
        "tplus_org_id",
        "tplus_doc_type",
        "k3_base_url",
        "k3_acct_id",
        "k3_username",
        "k3_password",
        "k3_lcid",
        "k3_account_book",
        "k3_voucher_group",
        "auto_submit",
    ]
    return {k: _cfg(k, "") for k in keys}


def build_external_code(voucher_id: str) -> str:
    schema = getattr(connection, "schema_name", None) or "public"
    short_schema = schema.replace("tenant_", "")[:12]
    code = f"ZQ-{short_schema}-{voucher_id}"
    return code[:50]


def _allowed_source(source_type: str) -> bool:
    allowed = _parse_csv(_cfg("source_types", "receipt,payment,charge"))
    if not allowed:
        return source_type in SYNCABLE_SOURCES
    return source_type in allowed


def enqueue_finance_sync(voucher: Voucher, *, action: str = FinanceSyncLog.ACTION_CREATE) -> Optional[str]:
    """
    业务侧调用：本地凭证创建/作废后入队。失败不影响主流程。
    返回 log_id 或 None。
    """
    try:
        if not is_finance_sync_enabled():
            return None
        if getattr(voucher, "source_type", None) not in SYNCABLE_SOURCES:
            return None
        if not _allowed_source(voucher.source_type):
            return None
        if action == FinanceSyncLog.ACTION_CREATE and voucher.status != "posted":
            return None

        target = get_sync_target()
        external_code = build_external_code(str(voucher.id))

        log, created = FinanceSyncLog.objects.get_or_create(
            voucher=voucher,
            target=target,
            action=action,
            defaults={
                "status": FinanceSyncLog.STATUS_PENDING,
                "external_code": external_code,
            },
        )
        if not created:
            if log.status == FinanceSyncLog.STATUS_SUCCESS:
                return str(log.id)
            log.status = FinanceSyncLog.STATUS_PENDING
            log.error_message = ""
            if not log.external_code:
                log.external_code = external_code
            log.save(update_fields=["status", "error_message", "external_code", "sys_update_datetime"])

        log_id = str(log.id)

        def _dispatch():
            try:
                from core.erp.finance_sync.tasks import push_finance_voucher_task

                push_finance_voucher_task.delay(log_id)
            except Exception as exc:
                logger.warning("finance sync celery enqueue failed, run sync: %s", exc)
                try:
                    process_finance_sync_log(log_id)
                except Exception:
                    logger.exception("finance sync sync fallback failed log=%s", log_id)

        transaction.on_commit(_dispatch)
        return log_id
    except Exception:
        logger.exception("enqueue_finance_sync failed voucher=%s action=%s", getattr(voucher, "id", None), action)
        return None


def _load_mapped_entries(voucher: Voucher, target: str) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    maps = {
        m.local_subject_id: m.remote_code
        for m in AccountSubjectMap.objects.filter(target=target, is_deleted=False).select_related("local_subject")
    }
    entries: List[Dict[str, Any]] = []
    missing: List[str] = []
    for row in voucher.entries.select_related("subject").all():
        remote = maps.get(row.subject_id) or maps.get(str(row.subject_id))
        if not remote:
            code = getattr(row.subject, "code", None) or str(row.subject_id)
            missing.append(code)
            continue
        entries.append(
            {
                "remote_code": remote,
                "summary": row.summary or voucher.summary or "",
                "debit": float(row.debit_amount or 0),
                "credit": float(row.credit_amount or 0),
            }
        )
    if missing:
        return entries, f"缺少科目映射: {', '.join(missing[:20])}"
    if not entries:
        return entries, "凭证无分录"
    return entries, None


def build_payload(log: FinanceSyncLog) -> Tuple[Optional[VoucherPayload], Optional[str]]:
    voucher = log.voucher
    entries, err = _load_mapped_entries(voucher, log.target)
    if err:
        return None, err
    # 作废时带上 create 成功的 remote_id
    remote_id = log.remote_id or ""
    if log.action == FinanceSyncLog.ACTION_VOID and not remote_id:
        create_log = (
            FinanceSyncLog.objects.filter(
                voucher=voucher,
                target=log.target,
                action=FinanceSyncLog.ACTION_CREATE,
                status=FinanceSyncLog.STATUS_SUCCESS,
            )
            .order_by("-sys_create_datetime")
            .first()
        )
        if create_log:
            remote_id = create_log.remote_id or ""
    return (
        VoucherPayload(
            external_code=log.external_code or build_external_code(str(voucher.id)),
            voucher_date=voucher.voucher_date.isoformat(),
            summary=voucher.summary or "",
            number=voucher.number or "",
            entries=entries,
            remote_id=remote_id,
        ),
        None,
    )


def process_finance_sync_log(log_id: str) -> Dict[str, Any]:
    """执行单条推送日志。"""
    log = (
        FinanceSyncLog.objects.select_related("voucher")
        .prefetch_related("voucher__entries__subject")
        .filter(id=log_id, is_deleted=False)
        .first()
    )
    if not log:
        return {"ok": False, "error": "log not found"}

    if log.status == FinanceSyncLog.STATUS_SUCCESS:
        return {"ok": True, "skipped": True, "reason": "already success"}

    cfg = get_sync_config()
    target = log.target or cfg.get("target") or ""
    if target not in (FinanceSyncLog.TARGET_TPLUS, FinanceSyncLog.TARGET_K3CLOUD):
        log.status = FinanceSyncLog.STATUS_SKIPPED
        log.error_message = "未配置有效 target"
        log.save(update_fields=["status", "error_message", "sys_update_datetime"])
        return {"ok": False, "skipped": True, "error": log.error_message}

    payload, map_err = build_payload(log)
    if map_err:
        policy = (_cfg("missing_map_policy", "fail") or "fail").strip().lower()
        log.request_payload = {}
        log.error_message = map_err[:512]
        if policy == "skip":
            log.status = FinanceSyncLog.STATUS_SKIPPED
        else:
            log.status = FinanceSyncLog.STATUS_FAILED
        log.save(update_fields=["status", "error_message", "request_payload", "sys_update_datetime"])
        return {"ok": False, "error": map_err, "status": log.status}

    assert payload is not None
    adapter = get_adapter(target, cfg)
    if log.action == FinanceSyncLog.ACTION_VOID:
        result: AdapterResult = adapter.void_voucher(payload)
    else:
        result = adapter.create_voucher(payload)

    log.request_payload = result.request_payload or {}
    log.response_payload = result.response_payload or {}
    log.retry_count = (log.retry_count or 0) + 1
    if result.ok:
        log.status = FinanceSyncLog.STATUS_SUCCESS
        log.remote_id = (result.remote_id or log.remote_id or "")[:128]
        log.error_message = ""
    elif result.skipped:
        log.status = FinanceSyncLog.STATUS_SKIPPED
        log.error_message = (result.error or "skipped")[:512]
    else:
        log.status = FinanceSyncLog.STATUS_FAILED
        log.error_message = (result.error or "push failed")[:512]
    log.save(
        update_fields=[
            "status",
            "remote_id",
            "request_payload",
            "response_payload",
            "error_message",
            "retry_count",
            "sys_update_datetime",
        ]
    )
    return {
        "ok": result.ok,
        "skipped": result.skipped,
        "status": log.status,
        "remote_id": log.remote_id,
        "error": log.error_message,
        "retry_count": log.retry_count,
    }


def retry_finance_sync_log(log_id: str) -> Dict[str, Any]:
    log = FinanceSyncLog.objects.filter(id=log_id, is_deleted=False).first()
    if not log:
        return {"ok": False, "error": "log not found"}
    if log.status == FinanceSyncLog.STATUS_SUCCESS:
        return {"ok": True, "skipped": True, "reason": "already success"}
    log.status = FinanceSyncLog.STATUS_PENDING
    log.error_message = ""
    log.save(update_fields=["status", "error_message", "sys_update_datetime"])
    return process_finance_sync_log(log_id)


def test_finance_connection() -> Dict[str, Any]:
    if not is_finance_sync_enabled():
        return {"ok": False, "error": "未启用财务同步或未选择目标系统"}
    cfg = get_sync_config()
    target = get_sync_target()
    adapter = get_adapter(target, cfg)
    result = adapter.test_connection()
    return {
        "ok": result.ok,
        "target": target,
        "error": result.error,
        "response": result.response_payload,
    }
