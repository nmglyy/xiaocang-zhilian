#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""AI 服务：会话、配额、审计、Agent 调度。"""
from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional

from django.core.cache import cache
from django.db import transaction
from django.shortcuts import get_object_or_404

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.ai.ai_models import AiAuditLog, AiMessage, AiSession
from core.ai.agents.approval_agent import run_approval_agent
from core.ai.agents.crm_agent import run_crm_agent
from core.ai.agents.purchase_agent import run_purchase_agent
from core.crm.crm_model import CrmOpportunity
from core.erp.base_model import Client
from core.erp.purchase_model import PurchaseOrder
from core.user.user_model import User
from core.workflow.ticket_models import TicketCustomField, TicketRecord


AGENT_CATALOG = [
    {
        "key": "purchase",
        "name": "采购异常助手",
        "description": "解释采购单状态、审批卡点、价格与供应商风险（只读）",
        "enabled": True,
    },
    {
        "key": "crm",
        "name": "CRM 跟进助手",
        "description": "客户跟进摘要与建议草稿（确认后才写入）",
        "enabled": True,
    },
    {
        "key": "approval",
        "name": "审批辅助助手",
        "description": "审批意见草稿与风险提示（确认后才真正审批）",
        "enabled": True,
    },
]


def is_ai_enabled() -> bool:
    return (os.environ.get("AI_ENABLED", "true") or "true").lower() in {"1", "true", "yes", "on"}


def _daily_limit() -> int:
    try:
        return int(os.environ.get("AI_DAILY_TOKEN_LIMIT_PER_USER", "200000"))
    except ValueError:
        return 200000


def _check_quota(user_id: str):
    key = f"ai:quota:{user_id}:{time.strftime('%Y%m%d')}"
    used = int(cache.get(key) or 0)
    limit = _daily_limit()
    if used >= limit:
        raise_business_error(ErrorCode.AI_QUOTA_EXCEEDED, "今日 AI 调用额度已用尽")
    return key, used


def _consume_quota(cache_key: str, tokens: int):
    tokens = max(1, int(tokens or 1))
    try:
        cache.incr(cache_key, tokens)
    except ValueError:
        cache.set(cache_key, tokens, timeout=60 * 60 * 36)


def list_agents_for_user(user: User) -> List[Dict[str, Any]]:
    enabled = is_ai_enabled()
    items = []
    for item in AGENT_CATALOG:
        row = dict(item)
        row["enabled"] = bool(item["enabled"] and enabled)
        items.append(row)
    return items


def _resolve_crm_context(business_type: str = "", business_id: str = "", context: Optional[dict] = None) -> Dict[str, str]:
    ctx = context or {}
    bt = (business_type or ctx.get("business_type") or "client").strip()
    bid = (business_id or ctx.get("business_id") or "").strip()
    client_id = (ctx.get("client_id") or "").strip()
    label = "CRM 跟进助手"
    number = ""

    if bt == "opportunity" and bid:
        opp = CrmOpportunity.objects.filter(id=bid, is_deleted=False).select_related("client").first()
        if opp:
            client_id = str(opp.client_id) if opp.client_id else client_id
            number = opp.name or ""
            label = f"CRM助手 · {opp.name}"
    elif bid:
        client = Client.objects.filter(id=bid, is_deleted=False).first()
        if client:
            client_id = str(client.id)
            number = client.name or client.number or ""
            label = f"CRM助手 · {client.name}"
            bt = "client"

    return {
        "business_type": bt if bt in {"client", "opportunity", "lead"} else "client",
        "business_id": bid or client_id,
        "business_number": number,
        "client_id": client_id or bid,
        "title": label,
    }


def _resolve_purchase_context(business_id: str = "", context: Optional[dict] = None) -> Dict[str, str]:
    ctx = context or {}
    oid = (business_id or ctx.get("business_id") or "").strip()
    number = (ctx.get("business_number") or "").strip()
    order = None
    if oid:
        order = PurchaseOrder.objects.filter(id=oid, is_deleted=False).first()
    if not order and number:
        order = PurchaseOrder.objects.filter(number=number, is_deleted=False).first()
    if order:
        return {
            "business_id": str(order.id),
            "business_number": order.number or "",
            "title": f"采购助手 · {order.number}",
        }
    return {
        "business_id": oid,
        "business_number": number,
        "title": "采购异常助手",
    }


def _resolve_approval_context(
    business_type: str = "",
    business_id: str = "",
    context: Optional[dict] = None,
) -> Dict[str, str]:
    ctx = context or {}
    bt = (business_type or ctx.get("business_type") or "").strip()
    bid = (business_id or ctx.get("business_id") or "").strip()
    number = (ctx.get("business_number") or "").strip()
    ticket_id = (ctx.get("ticket_id") or "").strip()
    title = "审批辅助助手"

    ticket = None
    if ticket_id:
        ticket = TicketRecord.objects.filter(id=ticket_id).first()
    if not ticket and bt and bid:
        type_ids = TicketCustomField.objects.filter(
            field_key="business_type", text_value=bt
        ).values_list("ticket_id", flat=True)
        ticket_ids = TicketCustomField.objects.filter(
            field_key="business_id",
            text_value=str(bid),
            ticket_id__in=type_ids,
        ).values_list("ticket_id", flat=True)
        ticket = (
            TicketRecord.objects.filter(id__in=ticket_ids)
            .order_by("-sys_create_datetime")
            .first()
        )

    if ticket:
        custom = {
            r["field_key"]: (r["text_value"] or "")
            for r in TicketCustomField.objects.filter(ticket_id=ticket.id).values(
                "field_key", "text_value"
            )
        }
        bt = custom.get("business_type") or bt
        bid = custom.get("business_id") or bid
        number = custom.get("business_number") or number
        ticket_id = str(ticket.id)
        title = f"审批助手 · {ticket.title or number or ticket.sn}"
    elif number:
        title = f"审批助手 · {number}"

    return {
        "business_type": bt,
        "business_id": bid,
        "business_number": number,
        "ticket_id": ticket_id,
        "title": title,
    }


@transaction.atomic
def create_session(user: User, agent_key: str, business_type: str = "", business_id: str = "",
                   title: str = "", context: Optional[dict] = None) -> AiSession:
    if not is_ai_enabled():
        raise_business_error(ErrorCode.AI_DISABLED, "AI 助手未启用")
    agent_key = (agent_key or "").strip()
    catalog = {a["key"]: a for a in AGENT_CATALOG}
    if agent_key not in catalog or not catalog[agent_key]["enabled"]:
        raise_business_error(ErrorCode.AI_AGENT_UNAVAILABLE, f"助手不可用：{agent_key}")

    business_type = (business_type or "").strip()
    business_id = (business_id or "").strip()
    ctx = dict(context or {})
    business_number = ""
    session_title = title or catalog[agent_key]["name"]

    if agent_key == "purchase":
        if not business_type:
            business_type = "purchase_order"
        resolved = _resolve_purchase_context(business_id, ctx)
        business_id = resolved["business_id"]
        business_number = resolved["business_number"]
        session_title = title or resolved["title"]
        ctx.update({"business_id": business_id, "business_number": business_number})
    elif agent_key == "crm":
        resolved = _resolve_crm_context(business_type, business_id, ctx)
        business_type = resolved["business_type"]
        business_id = resolved["business_id"]
        business_number = resolved["business_number"]
        session_title = title or resolved["title"]
        ctx.update(
            {
                "business_type": business_type,
                "business_id": business_id,
                "business_number": business_number,
                "client_id": resolved["client_id"],
            }
        )
    elif agent_key == "approval":
        resolved = _resolve_approval_context(business_type, business_id, ctx)
        business_type = resolved["business_type"]
        business_id = resolved["business_id"]
        business_number = resolved["business_number"]
        session_title = title or resolved["title"]
        ctx.update(
            {
                "business_type": business_type,
                "business_id": business_id,
                "business_number": business_number,
                "ticket_id": resolved["ticket_id"],
            }
        )

    session = AiSession.objects.create(
        agent_key=agent_key,
        user=user,
        title=session_title[:128],
        business_type=business_type,
        business_id=business_id,
        business_number=business_number,
        context=ctx,
        sys_creator=user,
    )
    AiAuditLog.objects.create(
        user=user,
        session=session,
        agent_key=agent_key,
        action="create_session",
        business_type=business_type,
        business_id=business_id,
        request_summary=session_title[:200],
        success=True,
        sys_creator=user,
    )
    return session


def get_session_for_user(session_id: str, user: User) -> AiSession:
    session = get_object_or_404(AiSession, id=session_id, is_deleted=False)
    if str(session.user_id) != str(user.id) and not getattr(user, "is_superuser", False):
        raise_business_error(ErrorCode.COMMON_FORBIDDEN, "无权访问该会话")
    return session


def serialize_message(msg: AiMessage) -> Dict[str, Any]:
    return {
        "id": str(msg.id),
        "role": msg.role,
        "content": msg.content or "",
        "structured": msg.structured or {},
        "tool_traces": msg.tool_traces or [],
        "usage": msg.usage or {},
        "created_at": msg.sys_create_datetime.isoformat() if msg.sys_create_datetime else None,
    }


def serialize_session(session: AiSession, include_messages: bool = True) -> Dict[str, Any]:
    data = {
        "id": str(session.id),
        "agent_key": session.agent_key,
        "title": session.title,
        "business_type": session.business_type,
        "business_id": session.business_id,
        "business_number": session.business_number,
        "context": session.context or {},
        "status": session.status,
        "created_at": session.sys_create_datetime.isoformat() if session.sys_create_datetime else None,
        "messages": [],
    }
    if include_messages:
        data["messages"] = [
            serialize_message(m)
            for m in session.messages.filter(is_deleted=False).order_by("sys_create_datetime")
        ]
    return data


@transaction.atomic
def chat(session: AiSession, user: User, content: str) -> Dict[str, Any]:
    if not is_ai_enabled():
        raise_business_error(ErrorCode.AI_DISABLED, "AI 助手未启用")
    content = (content or "").strip()
    if not content:
        raise_business_error(ErrorCode.COMMON_BAD_REQUEST, "消息不能为空")

    quota_key, _used = _check_quota(str(user.id))
    started = time.time()

    AiMessage.objects.create(
        session=session,
        role="user",
        content=content,
        sys_creator=user,
    )

    history = list(
        session.messages.filter(is_deleted=False, role__in=["user", "assistant"])
        .order_by("sys_create_datetime")
        .values("role", "content")
    )

    try:
        if session.agent_key == "purchase":
            result = run_purchase_agent(
                question=content,
                business_id=session.business_id,
                business_number=session.business_number,
                history=history[:-1],
            )
        elif session.agent_key == "crm":
            ctx = session.context or {}
            result = run_crm_agent(
                question=content,
                business_type=session.business_type or ctx.get("business_type") or "client",
                business_id=session.business_id,
                client_id=ctx.get("client_id") or "",
                history=history[:-1],
            )
        elif session.agent_key == "approval":
            ctx = session.context or {}
            result = run_approval_agent(
                question=content,
                ticket_id=ctx.get("ticket_id") or "",
                business_type=session.business_type or ctx.get("business_type") or "",
                business_id=session.business_id,
                business_number=session.business_number or ctx.get("business_number") or "",
                history=history[:-1],
            )
        else:
            raise_business_error(ErrorCode.AI_AGENT_UNAVAILABLE, f"助手尚未开放：{session.agent_key}")
    except Exception as exc:
        if hasattr(exc, "code"):
            raise
        latency = int((time.time() - started) * 1000)
        AiAuditLog.objects.create(
            user=user,
            session=session,
            agent_key=session.agent_key,
            action="message",
            business_type=session.business_type,
            business_id=session.business_id,
            request_summary=content[:200],
            success=False,
            latency_ms=latency,
            error_message=str(exc)[:500],
            sys_creator=user,
        )
        raise_business_error(ErrorCode.AI_RUNTIME_ERROR, f"助手执行失败：{exc}")

    usage = result.get("usage") or {}
    prompt_tokens = int(usage.get("prompt_tokens") or 0)
    completion_tokens = int(usage.get("completion_tokens") or 0)
    token_cost = max(prompt_tokens + completion_tokens, 50)
    _consume_quota(quota_key, token_cost)

    reply = AiMessage.objects.create(
        session=session,
        role="assistant",
        content=result.get("content") or "",
        structured=result.get("structured") or {},
        tool_traces=result.get("tool_traces") or [],
        usage=usage,
        sys_creator=user,
    )
    latency = int((time.time() - started) * 1000)
    AiAuditLog.objects.create(
        user=user,
        session=session,
        agent_key=session.agent_key,
        action="message",
        business_type=session.business_type,
        business_id=session.business_id,
        request_summary=content[:200],
        success=True,
        latency_ms=latency,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        extra={"mode": result.get("mode")},
        sys_creator=user,
    )
    return {
        "session_id": str(session.id),
        "reply": serialize_message(reply),
        "mode": result.get("mode") or "llm",
    }
