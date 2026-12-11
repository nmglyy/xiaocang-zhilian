# -*- coding: utf-8 -*-
"""财务凭证外推 Celery 任务"""
from __future__ import annotations

import logging

from celery import shared_task

logger = logging.getLogger(__name__)

MAX_RETRIES = 5


@shared_task(
    name="erp.finance_sync.push_voucher",
    bind=True,
    max_retries=MAX_RETRIES,
    soft_time_limit=120,
    default_retry_delay=30,
)
def push_finance_voucher_task(self, log_id: str):
    from core.erp.finance_sync.service import process_finance_sync_log
    from core.erp.finance_sync_model import FinanceSyncLog

    try:
        result = process_finance_sync_log(log_id)
    except Exception as exc:
        logger.exception("push_finance_voucher_task error log=%s", log_id)
        raise self.retry(exc=exc, countdown=min(300, 30 * (2 ** self.request.retries)))

    if result.get("ok") or result.get("skipped"):
        return result

    # 映射缺失等业务失败不重试
    status = result.get("status")
    if status == FinanceSyncLog.STATUS_SKIPPED:
        return result
    err = (result.get("error") or "").lower()
    if "缺少科目映射" in (result.get("error") or "") or "未配置" in (result.get("error") or ""):
        return result

    if self.request.retries < MAX_RETRIES:
        raise self.retry(
            countdown=min(300, 30 * (2 ** self.request.retries)),
            exc=RuntimeError(result.get("error") or "finance sync failed"),
        )
    return result
