# -*- coding: utf-8 -*-
"""
干跑验收：不连真实 T+/K3，验证入队 → 映射 → 适配器载荷 → 成功落库。

用法（在 backend-django 目录）:
  set DJANGO_SETTINGS_MODULE=application.settings
  set ZQ_ENV=dev
  python -c "import django; django.setup(); from core.erp.finance_sync.tests_dry_run import run; run()"
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.db import connection


def run() -> dict:
    from core.erp.finance_sync.adapters.base import AdapterResult
    from core.erp.finance_sync.service import (
        build_external_code,
        enqueue_finance_sync,
        process_finance_sync_log,
    )
    from core.erp.finance_sync_model import AccountSubjectMap, FinanceSyncLog
    from core.erp.ledger_model import AccountSubject, Voucher, VoucherEntry
    from core.erp.ledger_service import ensure_default_subjects
    from core.system_config.system_config_service import SystemConfigService

    ensure_default_subjects()
    SystemConfigService.update_group(
        "erp_finance_sync",
        {
            "enabled": "true",
            "target": "tplus",
            "source_types": "receipt,payment,charge",
            "missing_map_policy": "fail",
            "tplus_base_url": "https://example.invalid",
            "tplus_app_key": "k",
            "tplus_app_secret": "s",
            "tplus_org_id": "org",
        },
    )

    cash = AccountSubject.objects.get(code="1001")
    ar = AccountSubject.objects.get(code="1122")
    AccountSubjectMap.objects.update_or_create(
        target="tplus",
        local_subject=cash,
        defaults={"remote_code": "1001", "is_deleted": False},
    )
    AccountSubjectMap.objects.update_or_create(
        target="tplus",
        local_subject=ar,
        defaults={"remote_code": "1122", "is_deleted": False},
    )

    voucher = Voucher.objects.create(
        number="PZ-DRY-001",
        voucher_date=date.today(),
        summary="干跑收款凭证",
        status="posted",
        source_type="receipt",
        source_id="dry-run-receipt",
        source_number="SK-DRY-001",
        total_debit=Decimal("100.00"),
        total_credit=Decimal("100.00"),
    )
    VoucherEntry.objects.create(
        voucher=voucher,
        subject=cash,
        summary="借现金",
        debit_amount=Decimal("100.00"),
        credit_amount=Decimal("0"),
        line_no=1,
    )
    VoucherEntry.objects.create(
        voucher=voucher,
        subject=ar,
        summary="贷应收",
        debit_amount=Decimal("0"),
        credit_amount=Decimal("100.00"),
        line_no=2,
    )

    # 避免 on_commit 异步；直接 process
    with patch(
        "core.erp.finance_sync.service.transaction.on_commit",
        side_effect=lambda fn: None,
    ):
        log_id = enqueue_finance_sync(voucher, action="create")

    assert log_id, "enqueue should return log id"
    external = build_external_code(str(voucher.id))
    assert external.startswith("ZQ-"), external

    fake = AdapterResult(
        ok=True,
        remote_id="REMOTE-DRY-1",
        request_payload={"ExternalCode": external},
        response_payload={"ID": "REMOTE-DRY-1"},
    )
    with patch(
        "core.erp.finance_sync.adapters.tplus.TPlusAdapter.create_voucher",
        return_value=fake,
    ):
        result = process_finance_sync_log(log_id)

    log = FinanceSyncLog.objects.get(id=log_id)
    assert result.get("ok") is True, result
    assert log.status == FinanceSyncLog.STATUS_SUCCESS, log.status
    assert log.remote_id == "REMOTE-DRY-1"
    assert log.external_code == external

    out = {
        "ok": True,
        "schema": getattr(connection, "schema_name", "public"),
        "log_id": log_id,
        "external_code": log.external_code,
        "remote_id": log.remote_id,
        "voucher_id": str(voucher.id),
    }
    print("DRY_RUN_OK", out)
    return out


if __name__ == "__main__":
    import django
    import os

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "application.settings")
    django.setup()
    run()
