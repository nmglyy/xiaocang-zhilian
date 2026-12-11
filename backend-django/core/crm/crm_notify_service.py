#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""CRM 通知编排中心（C-23）：意图 → 通道优先级（站内/企微/短信）。不含语音。"""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any, Optional

from django.utils import timezone

from core.crm.crm_model import CrmNotifyLog, CrmNotifyPolicy

logger = logging.getLogger(__name__)

# V1 允许通道；voice 预留不发
ALLOWED_CHANNELS = ("wechat", "site", "sms")
BLOCKED_CHANNELS = ("voice", "notify_voice_call", "voice_call")

DEFAULT_POLICIES = [
    {
        "intent": "oms_shipment",
        "name": "发货通知（含运单号）",
        "channel_priority": ["wechat", "site"],
        "fallback_until_success": True,
        "rate_limit_hours": 0,
        "quiet_start": None,
        "quiet_end": None,
        "allow_in_quiet": ["site", "wechat"],
    },
    {
        "intent": "crm_activity_overdue",
        "name": "跟进/任务逾期",
        "channel_priority": ["wechat", "site", "sms"],
        "fallback_until_success": True,
        "rate_limit_hours": 6,
        "quiet_start": 22,
        "quiet_end": 8,
        "allow_in_quiet": ["site"],
    },
    {
        "intent": "crm_activity_assigned",
        "name": "任务分派",
        "channel_priority": ["wechat", "site"],
        "fallback_until_success": True,
        "rate_limit_hours": 1,
        "quiet_start": None,
        "quiet_end": None,
        "allow_in_quiet": ["site"],
    },
    {
        "intent": "crm_ticket_sla",
        "name": "工单SLA超时",
        "channel_priority": ["wechat", "sms", "site"],
        "fallback_until_success": True,
        "rate_limit_hours": 2,
        "quiet_start": None,
        "quiet_end": None,
        "allow_in_quiet": ["site", "wechat", "sms"],
    },
    {
        "intent": "crm_ticket_event",
        "name": "工单事件（派工/分派/结案等）",
        "channel_priority": ["wechat", "site"],
        "fallback_until_success": True,
        "rate_limit_hours": 1,
        "quiet_start": 22,
        "quiet_end": 8,
        "allow_in_quiet": ["site"],
    },
    {
        "intent": "crm_pool_reclaim",
        "name": "公海回收预警",
        "channel_priority": ["wechat", "site"],
        "fallback_until_success": True,
        "rate_limit_hours": 24,
        "quiet_start": 22,
        "quiet_end": 8,
        "allow_in_quiet": ["site"],
    },
    {
        "intent": "crm_collection_assigned",
        "name": "催收任务分派",
        "channel_priority": ["wechat", "site"],
        "fallback_until_success": True,
        "rate_limit_hours": 1,
        "quiet_start": None,
        "quiet_end": None,
        "allow_in_quiet": ["site"],
    },
    {
        "intent": "crm_collection_overdue",
        "name": "催收任务逾期",
        "channel_priority": ["wechat", "site", "sms"],
        "fallback_until_success": True,
        "rate_limit_hours": 6,
        "quiet_start": 22,
        "quiet_end": 8,
        "allow_in_quiet": ["site"],
    },
    {
        "intent": "crm_generic",
        "name": "通用CRM通知",
        "channel_priority": ["site", "wechat"],
        "fallback_until_success": True,
        "rate_limit_hours": 1,
        "quiet_start": None,
        "quiet_end": None,
        "allow_in_quiet": ["site"],
    },
    {
        # S43：财务逾期（应收/应付）。rate_limit_hours=24 → 同一收件人每天最多一条，
        # 因为一次推送已是「全部逾期客商」的聚合，重复推没有新增信息。
        "intent": "finance_arap_overdue",
        "name": "应收应付逾期提醒",
        "channel_priority": ["site", "wechat"],
        "fallback_until_success": True,
        "rate_limit_hours": 24,
        "quiet_start": 22,
        "quiet_end": 8,
        "allow_in_quiet": ["site"],
    },
    {
        "intent": "crm_wecom_lost",
        "name": "企微好友流失",
        "channel_priority": ["wechat", "site"],
        "fallback_until_success": True,
        "rate_limit_hours": 6,
        "quiet_start": 22,
        "quiet_end": 8,
        "allow_in_quiet": ["site"],
    },
    {
        "intent": "crm_wecom_new_friend",
        "name": "企微新好友/线索",
        "channel_priority": ["wechat", "site"],
        "fallback_until_success": True,
        "rate_limit_hours": 1,
        "quiet_start": None,
        "quiet_end": None,
        "allow_in_quiet": ["site"],
    },
]


def ensure_default_notify_policies(request=None) -> list[CrmNotifyPolicy]:
    creator_id = getattr(getattr(request, "auth", None), "id", None)
    out = []
    for item in DEFAULT_POLICIES:
        obj, _ = CrmNotifyPolicy.objects.get_or_create(
            intent=item["intent"],
            defaults={
                "name": item["name"],
                "channel_priority": item["channel_priority"],
                "fallback_until_success": item.get("fallback_until_success", True),
                "rate_limit_hours": item.get("rate_limit_hours", 1),
                "quiet_start": item.get("quiet_start"),
                "quiet_end": item.get("quiet_end"),
                "allow_in_quiet": item.get("allow_in_quiet") or ["site"],
                "is_active": True,
                "sys_creator_id": creator_id,
            },
        )
        out.append(obj)
    return out


def get_policy(intent: str) -> CrmNotifyPolicy:
    ensure_default_notify_policies()
    policy = CrmNotifyPolicy.objects.filter(intent=intent, is_deleted=False, is_active=True).first()
    if policy:
        return policy
    policy = CrmNotifyPolicy.objects.filter(intent="crm_generic", is_deleted=False, is_active=True).first()
    if policy:
        return policy
    # 极端兜底
    return CrmNotifyPolicy(
        intent=intent or "crm_generic",
        name="临时兜底",
        channel_priority=["site", "wechat"],
        fallback_until_success=True,
        rate_limit_hours=1,
        allow_in_quiet=["site"],
        is_active=True,
    )


def _normalize_channels(raw: list | None) -> list[str]:
    out = []
    for ch in raw or []:
        c = str(ch or "").strip().lower()
        if not c or c in BLOCKED_CHANNELS:
            continue
        if c == "wecom":
            c = "wechat"
        if c in ALLOWED_CHANNELS and c not in out:
            out.append(c)
    return out or ["site"]


def _in_quiet_hours(policy: CrmNotifyPolicy) -> bool:
    if policy.quiet_start is None or policy.quiet_end is None:
        return False
    try:
        start = int(policy.quiet_start) % 24
        end = int(policy.quiet_end) % 24
    except (TypeError, ValueError):
        return False
    hour = timezone.now().hour
    if start == end:
        return False
    if start < end:
        return start <= hour < end
    # 跨夜 22-8
    return hour >= start or hour < end


def _rate_limited(intent: str, recipient_id: str, hours: int) -> bool:
    if hours <= 0:
        return False
    since = timezone.now() - timedelta(hours=hours)
    return CrmNotifyLog.objects.filter(
        intent=intent,
        recipient_id=str(recipient_id),
        success=True,
        is_deleted=False,
        sys_create_datetime__gte=since,
    ).exists()


def notify_by_intent(
    intent: str,
    *,
    recipient_ids: list[str],
    title: str,
    content: str,
    link_type: str = "",
    link_id: str = "",
    msg_type: str | None = None,
    context: dict | None = None,
    sender_id: str | None = None,
    force_channels: list[str] | None = None,
) -> dict[str, Any]:
    """
    按意图编排发送。返回:
    { success, channel_results, skipped, logs }
    """
    from core.message.message_service import NotifyService

    recipients = [str(r) for r in (recipient_ids or []) if r]
    if not recipients:
        return {"success": False, "channel_results": {}, "skipped": "no_recipients", "logs": []}

    policy = get_policy(intent)
    channels = _normalize_channels(force_channels or policy.channel_priority)
    quiet = _in_quiet_hours(policy)
    allow_quiet = _normalize_channels(policy.allow_in_quiet or ["site"])
    if quiet:
        channels = [c for c in channels if c in allow_quiet] or ["site"]

    msg_type = msg_type or intent
    all_results: dict[str, bool] = {}
    logs = []
    any_success = False

    for rid in recipients:
        if _rate_limited(intent, rid, int(policy.rate_limit_hours or 0)):
            log = CrmNotifyLog.objects.create(
                intent=intent,
                recipient_id=rid,
                title=title[:256],
                content=content,
                channels_tried=[],
                channel_results={},
                success=False,
                skipped_reason="rate_limited",
                link_type=link_type or None,
                link_id=link_id or None,
            )
            logs.append(str(log.id))
            continue

        tried = []
        results: dict[str, bool] = {}
        ok_any = False
        for ch in channels:
            tried.append(ch)
            try:
                sent = NotifyService.send(
                    recipient_ids=[rid],
                    title=title,
                    content=content,
                    channels=[ch],
                    msg_type=msg_type,
                    context=context,
                    link_type=link_type or "",
                    link_id=link_id or "",
                    sender_id=sender_id,
                )
                ok = bool(sent.get(ch))
            except Exception as exc:  # noqa: BLE001
                logger.exception("notify channel failed: %s %s", ch, exc)
                ok = False
            results[ch] = ok
            all_results[f"{rid}:{ch}"] = ok
            if ok:
                ok_any = True
                any_success = True
                if policy.fallback_until_success:
                    break

        log = CrmNotifyLog.objects.create(
            intent=intent,
            recipient_id=rid,
            title=title[:256],
            content=content,
            channels_tried=tried,
            channel_results=results,
            success=ok_any,
            skipped_reason="quiet_hours" if quiet and not ok_any else None,
            link_type=link_type or None,
            link_id=link_id or None,
        )
        logs.append(str(log.id))

    return {
        "success": any_success,
        "intent": intent,
        "channel_results": all_results,
        "channels": channels,
        "quiet": quiet,
        "logs": logs,
    }


def list_recent_logs(*, intent: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
    qs = CrmNotifyLog.objects.filter(is_deleted=False).order_by("-sys_create_datetime")
    if intent:
        qs = qs.filter(intent=intent)
    rows = []
    for log in qs[: max(1, min(int(limit or 50), 200))]:
        rows.append(
            {
                "id": str(log.id),
                "intent": log.intent,
                "recipient_id": log.recipient_id,
                "title": log.title,
                "channels_tried": log.channels_tried or [],
                "channel_results": log.channel_results or {},
                "success": log.success,
                "skipped_reason": log.skipped_reason,
                "link_type": log.link_type,
                "link_id": log.link_id,
                "created_at": log.sys_create_datetime.isoformat() if log.sys_create_datetime else None,
            }
        )
    return rows
