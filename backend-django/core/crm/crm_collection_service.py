#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""CRM 催收工作台（阶段 B）：账龄聚合、扫描建任务、收款闭环。"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Optional

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from ninja.errors import HttpError

from core.crm.crm_model import CrmAccountProfile, CrmActivity
from core.crm.crm_service import apply_owner_scope
from core.erp.base_model import Client


_OPEN_DOC_STATUSES = ("approved", "processing", "completed")

AGING_BUCKET_LABELS = {
    "within_30": "0-30天",
    "within_60": "31-60天",
    "within_90": "61-90天",
    "over_90": "90天以上",
    "opening": "期初欠款",
    "none": "无欠款",
}


def _bucket_key(age_days: int) -> str:
    if age_days <= 30:
        return "within_30"
    if age_days <= 60:
        return "within_60"
    if age_days <= 90:
        return "within_90"
    return "over_90"


def _bucket_rank(bucket: str) -> int:
    order = {"within_30": 1, "within_60": 2, "within_90": 3, "over_90": 4, "opening": 2, "none": 0}
    return order.get(bucket, 0)


def live_client_arrears(client: Client) -> Decimal:
    """与财务客户应收接近：期初 + 出库未收余额。"""
    return Decimal(str(compute_client_aging(client)["arrears_amount"] or 0))


def compute_client_aging(client: Client, as_of: date | None = None) -> dict[str, Any]:
    """单客户账龄摘要（口径对齐 report/aging/receivable）。"""
    from core.erp.sales_model import SalesOut

    as_of = as_of or date.today()
    opening = Decimal(str(client.initial_arrears_amount or 0))
    buckets = {
        "opening_amount": opening,
        "within_30": Decimal("0"),
        "within_60": Decimal("0"),
        "within_90": Decimal("0"),
        "over_90": Decimal("0"),
    }
    max_age = 0
    docs = SalesOut.objects.filter(client_id=client.id, status__in=_OPEN_DOC_STATUSES)
    if hasattr(SalesOut, "is_deleted"):
        docs = docs.filter(is_deleted=False)
    for doc in docs:
        remaining = Decimal(str(doc.total_amount or 0)) - Decimal(str(doc.received_amount or 0))
        if remaining <= 0:
            continue
        doc_date = doc.out_date or as_of
        age_days = max((as_of - doc_date).days, 0)
        max_age = max(max_age, age_days)
        key = _bucket_key(age_days)
        buckets[key] += remaining

    total = (
        buckets["opening_amount"]
        + buckets["within_30"]
        + buckets["within_60"]
        + buckets["within_90"]
        + buckets["over_90"]
    )
    dominant = "none"
    if total > 0:
        if max_age > 0 and (
            buckets["within_30"] + buckets["within_60"] + buckets["within_90"] + buckets["over_90"] > 0
        ):
            dominant = _bucket_key(max_age)
        else:
            dominant = "opening"
            max_age = max(max_age, 30)

    return {
        "arrears_amount": total,
        "aging_bucket": dominant,
        "aging_bucket_label": AGING_BUCKET_LABELS.get(dominant, dominant),
        "aging_days": max_age if total > 0 else 0,
        "buckets": {k: str(v) for k, v in buckets.items()},
        "over_credit": bool(
            Decimal(str(client.credit_limit or 0)) > 0
            and total >= Decimal(str(client.credit_limit or 0))
        ),
        "credit_limit": Decimal(str(client.credit_limit or 0)),
    }


def client_credit_warning(client: Client | None) -> dict[str, Any]:
    if not client:
        return {"over_credit": False, "message": None, "arrears_amount": 0, "credit_limit": 0}
    aging = compute_client_aging(client)
    over = aging["over_credit"]
    msg = None
    if over:
        msg = (
            f"客户「{client.name}」欠款 ¥{aging['arrears_amount']} "
            f"已达/超过信用额度 ¥{aging['credit_limit']}，请谨慎推进。"
        )
    return {
        "over_credit": over,
        "message": msg,
        "arrears_amount": aging["arrears_amount"],
        "credit_limit": aging["credit_limit"],
    }


def build_collection_board(
    request,
    *,
    page: int = 1,
    page_size: int = 20,
    aging_bucket: str | None = None,
    owner_id: str | None = None,
    min_arrears: Decimal | float | None = None,
    only_open_task: bool = False,
    keyword: str | None = None,
) -> dict[str, Any]:
    """催收工作台列表：CRM 档案范围内、有欠款的客户。"""
    page = max(int(page or 1), 1)
    page_size = min(max(int(page_size or 20), 1), 100)
    min_arrears = Decimal(str(min_arrears if min_arrears is not None else "0.01"))

    qs = CrmAccountProfile.objects.filter(is_deleted=False).select_related("client", "owner")
    qs = apply_owner_scope(qs, request)
    if owner_id:
        qs = qs.filter(owner_id=owner_id)
    if keyword:
        kw = keyword.strip()
        qs = qs.filter(Q(client__name__icontains=kw) | Q(client__number__icontains=kw) | Q(client__phone__icontains=kw))

    rows: list[dict[str, Any]] = []
    for profile in qs.iterator(chunk_size=200):
        client = profile.client
        if not client or getattr(client, "is_deleted", False):
            continue
        aging = compute_client_aging(client)
        arrears = Decimal(str(aging["arrears_amount"] or 0))
        if arrears < min_arrears:
            continue
        if aging_bucket and aging["aging_bucket"] != aging_bucket:
            continue

        open_tasks = CrmActivity.objects.filter(
            is_deleted=False,
            activity_type="collection",
            status="open",
            related_type="client",
            related_id=str(client.id),
        )
        open_count = open_tasks.count()
        if only_open_task and open_count <= 0:
            continue

        next_promise = (
            CrmActivity.objects.filter(
                is_deleted=False,
                related_type="client",
                related_id=str(client.id),
                status="open",
                channel="promise",
            )
            .order_by("due_at")
            .values_list("due_at", flat=True)
            .first()
        )

        rows.append(
            {
                "client_id": str(client.id),
                "client_name": client.name,
                "client_number": client.number,
                "profile_id": str(profile.id),
                "owner_id": str(profile.owner_id) if profile.owner_id else None,
                "owner_name": (profile.owner.name or profile.owner.username) if profile.owner_id else None,
                "arrears_amount": arrears,
                "aging_bucket": aging["aging_bucket"],
                "aging_bucket_label": aging["aging_bucket_label"],
                "aging_days": aging["aging_days"],
                "open_collection_tasks": open_count,
                "last_follow_at": profile.last_follow_at.isoformat() if profile.last_follow_at else None,
                "next_promise_at": next_promise.isoformat() if next_promise else None,
                "credit_limit": aging["credit_limit"],
                "over_credit": aging["over_credit"],
            }
        )

    rows.sort(key=lambda r: (Decimal(str(r["arrears_amount"])), r.get("aging_days") or 0), reverse=True)
    total = len(rows)
    start = (page - 1) * page_size
    end = start + page_size
    return {
        "items": rows[start:end],
        "total": total,
        "page": page,
        "pageSize": page_size,
    }


def _open_collection_for_client(client_id: str) -> Optional[CrmActivity]:
    return (
        CrmActivity.objects.filter(
            is_deleted=False,
            activity_type="collection",
            status="open",
            related_type="client",
            related_id=str(client_id),
        )
        .order_by("sys_create_datetime")
        .first()
    )


def create_collection_task(
    request,
    *,
    client_id: str,
    owner_id=None,
    arrears_amount=None,
    aging_bucket: str | None = None,
    aging_days: int | None = None,
    source: str = "manual",
    due_days: int = 3,
    title: str | None = None,
) -> CrmActivity:
    client = Client.objects.filter(id=client_id, is_deleted=False).first()
    if not client:
        raise HttpError(404, "客户不存在")
    profile = CrmAccountProfile.objects.filter(client_id=client_id, is_deleted=False).first()
    if not profile:
        raise HttpError(400, "客户尚未建立 CRM 档案，无法建催收任务")

    existing = _open_collection_for_client(client_id)
    aging = compute_client_aging(client)
    arrears = Decimal(str(arrears_amount if arrears_amount is not None else aging["arrears_amount"]))
    bucket = aging_bucket or aging["aging_bucket"]
    days = aging_days if aging_days is not None else aging["aging_days"]
    extra = {
        "arrears_amount": str(arrears),
        "aging_bucket": bucket,
        "aging_days": days,
        "source": source,
        "finance_doc_ids": [],
    }
    owner = owner_id or profile.owner_id or getattr(getattr(request, "auth", None), "id", None)
    if existing:
        existing.extra = {**(existing.extra or {}), **extra}
        existing.title = title or existing.title or f"催收：{client.name}"
        existing.sys_modifier_id = getattr(getattr(request, "auth", None), "id", None)
        existing.save(update_fields=["extra", "title", "sys_modifier_id", "sys_update_datetime"])
        return existing

    due_at = timezone.now() + timedelta(days=int(due_days or 3))
    act = CrmActivity.objects.create(
        activity_type="collection",
        related_type="client",
        related_id=str(client_id),
        title=(title or f"催收：{client.name}（欠款¥{arrears}）")[:128],
        content=f"账龄 {AGING_BUCKET_LABELS.get(bucket, bucket)}，欠款 ¥{arrears}",
        owner_id=owner,
        status="open",
        due_at=due_at,
        channel=source,
        extra=extra,
        sys_creator_id=getattr(getattr(request, "auth", None), "id", None),
    )
    _notify_collection_assigned(act)
    return act


def _notify_collection_assigned(activity: CrmActivity) -> None:
    if not activity.owner_id:
        return
    from core.crm.crm_notify_service import notify_by_intent

    try:
        notify_by_intent(
            "crm_collection_assigned",
            recipient_ids=[str(activity.owner_id)],
            title=f"催收任务：{activity.title}",
            content=activity.content or "您有一条新的催收待办，请及时跟进回款。",
            link_type="crm_activity",
            link_id=str(activity.id),
        )
    except Exception:  # noqa: BLE001
        pass


@transaction.atomic
def scan_collection_tasks(
    request,
    *,
    dry_run: bool = True,
    min_aging_days: int = 30,
    min_arrears: Decimal | float = Decimal("0.01"),
    limit: int = 500,
) -> dict[str, Any]:
    """扫描账龄，为达标客户创建催收任务（幂等）。"""
    if not getattr(getattr(request, "auth", None), "is_superuser", False) and not dry_run:
        raise HttpError(403, "仅管理员可正式执行催收扫描")

    min_arrears = Decimal(str(min_arrears or "0.01"))
    min_aging_days = int(min_aging_days or 30)
    qs = CrmAccountProfile.objects.filter(is_deleted=False).select_related("client", "owner")
    # 扫描默认全量档案（管理员）；非超管 dry_run 仍按权限
    if not getattr(request.auth, "is_superuser", False):
        qs = apply_owner_scope(qs, request)

    will_create: list[dict[str, Any]] = []
    will_skip: list[dict[str, Any]] = []
    will_update: list[dict[str, Any]] = []
    created = 0
    updated = 0
    skipped = 0

    for profile in qs[: max(int(limit or 500), 1)]:
        client = profile.client
        if not client:
            continue
        aging = compute_client_aging(client)
        arrears = Decimal(str(aging["arrears_amount"] or 0))
        days = int(aging["aging_days"] or 0)
        # 期初欠款无明确天数时，按 30 天处理是否纳入
        if aging["aging_bucket"] == "opening" and arrears > 0 and days < min_aging_days:
            days = min_aging_days
        if arrears < min_arrears or days < min_aging_days:
            continue

        sample = {
            "client_id": str(client.id),
            "client_name": client.name,
            "arrears_amount": str(arrears),
            "aging_days": days,
            "aging_bucket": aging["aging_bucket"],
            "owner_id": str(profile.owner_id) if profile.owner_id else None,
        }
        existing = _open_collection_for_client(str(client.id))
        if existing:
            will_update.append(sample)
            if not dry_run:
                existing.extra = {
                    **(existing.extra or {}),
                    "arrears_amount": str(arrears),
                    "aging_bucket": aging["aging_bucket"],
                    "aging_days": days,
                    "source": "aging_scan",
                }
                existing.save(update_fields=["extra", "sys_update_datetime"])
                updated += 1
            else:
                skipped += 1
            continue

        will_create.append(sample)
        if not dry_run:
            create_collection_task(
                request,
                client_id=str(client.id),
                owner_id=profile.owner_id,
                arrears_amount=arrears,
                aging_bucket=aging["aging_bucket"],
                aging_days=days,
                source="aging_scan",
            )
            created += 1
        else:
            skipped += 0

    return {
        "dry_run": dry_run,
        "min_aging_days": min_aging_days,
        "min_arrears": str(min_arrears),
        "created": created,
        "updated": updated,
        "skipped": skipped,
        "will_create": will_create[:50],
        "will_update": will_update[:50],
        "will_skip": will_skip[:50],
        "will_create_count": len(will_create),
        "will_update_count": len(will_update),
    }


@transaction.atomic
def resolve_collection_activity(
    request,
    activity_id: str,
    *,
    note: str | None = None,
    receipt_no: str | None = None,
) -> CrmActivity:
    qs = CrmActivity.objects.filter(id=activity_id, is_deleted=False, activity_type="collection")
    qs = apply_owner_scope(qs, request)
    act = qs.first()
    if not act:
        raise HttpError(404, "催收任务不存在或无权访问")
    if act.status != "open":
        raise HttpError(400, "任务已关闭")
    parts = [act.content or ""]
    if note:
        parts.append(f"结案说明：{note}")
    if receipt_no:
        parts.append(f"关联收款单：{receipt_no}")
    parts.append("人工结案")
    act.content = "\n".join([p for p in parts if p]).strip()
    act.status = "done"
    act.done_at = timezone.now()
    act.sys_modifier_id = getattr(getattr(request, "auth", None), "id", None)
    act.save(update_fields=["content", "status", "done_at", "sys_modifier_id", "sys_update_datetime"])
    return act


@transaction.atomic
def sync_collection_after_receipt(client_id: str, *, receipt_no: str | None = None) -> dict[str, Any]:
    """收款完成后：欠款清零则关闭催收；否则刷新金额。"""
    client = Client.objects.filter(id=client_id, is_deleted=False).first()
    if not client:
        return {"updated": 0, "closed": 0}
    aging = compute_client_aging(client)
    arrears = Decimal(str(aging["arrears_amount"] or 0))
    # 同步写入 client.arrears_amount 便于 360/工作台
    try:
        client.arrears_amount = arrears
        client.has_arrears = arrears > 0
        client.save(update_fields=["arrears_amount", "has_arrears", "sys_update_datetime"])
    except Exception:  # noqa: BLE001
        pass

    open_qs = CrmActivity.objects.filter(
        is_deleted=False,
        activity_type="collection",
        status="open",
        related_type="client",
        related_id=str(client_id),
    )
    closed = 0
    updated = 0
    for act in open_qs:
        extra = dict(act.extra or {})
        extra["arrears_amount"] = str(arrears)
        extra["aging_bucket"] = aging["aging_bucket"]
        extra["aging_days"] = aging["aging_days"]
        if receipt_no:
            docs = list(extra.get("finance_doc_ids") or [])
            if receipt_no not in docs:
                docs.append(receipt_no)
            extra["finance_doc_ids"] = docs[-20:]
        if arrears <= 0:
            note = "系统：欠款已清"
            if receipt_no:
                note += f"（收款单 {receipt_no}）"
            act.content = ((act.content or "") + f"\n{note}").strip()
            act.status = "done"
            act.done_at = timezone.now()
            act.extra = extra
            act.save(update_fields=["content", "status", "done_at", "extra", "sys_update_datetime"])
            closed += 1
        else:
            act.extra = extra
            act.save(update_fields=["extra", "sys_update_datetime"])
            updated += 1
    return {"updated": updated, "closed": closed, "arrears_amount": str(arrears)}


def collection_dashboard_stats(request, days: int = 30) -> dict[str, Any]:
    since = timezone.now() - timedelta(days=days)
    qs = CrmActivity.objects.filter(is_deleted=False, activity_type="collection")
    qs = apply_owner_scope(qs, request)
    open_tasks = qs.filter(status="open").count()
    done_period = qs.filter(status="done", done_at__gte=since).count()
    created_period = qs.filter(sys_create_datetime__gte=since).count()
    done_rate = round((done_period / created_period) * 100, 2) if created_period else 0.0

    profile_qs = CrmAccountProfile.objects.filter(is_deleted=False).select_related("client")
    profile_qs = apply_owner_scope(profile_qs, request)
    ar_clients = 0
    for p in profile_qs[:2000]:
        if p.client_id and Decimal(str(getattr(p.client, "arrears_amount", 0) or 0)) > 0:
            ar_clients += 1
        elif p.client_id:
            # fallback live check for a sample would be heavy; prefer stored field
            pass
    # 更准确：对有档案客户用 live（限制数量）
    ar_clients = 0
    for p in profile_qs.select_related("client")[:500]:
        if not p.client:
            continue
        if compute_client_aging(p.client)["arrears_amount"] > 0:
            ar_clients += 1

    return {
        "open_tasks": open_tasks,
        "done_period": done_period,
        "created_period": created_period,
        "done_rate": done_rate,
        "ar_clients": ar_clients,
    }
