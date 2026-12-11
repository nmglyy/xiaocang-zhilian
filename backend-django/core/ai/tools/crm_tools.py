#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""CRM 只读 Tools + 离线跟进草稿。"""
from __future__ import annotations

import json
from datetime import timedelta
from decimal import Decimal
from typing import Any, Callable, Dict, List, Optional

from django.core.exceptions import ObjectDoesNotExist
from django.db.models import Q
from django.utils import timezone

from core.crm.crm_model import CrmActivity, CrmContact, CrmOpportunity, CrmTicket
from core.crm.crm_service import build_customer_360
from core.erp.base_model import Client


def _json(data: Any) -> str:
    def default(obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return str(obj)

    return json.dumps(data, ensure_ascii=False, default=default)


def _client_id_from_context(
    *,
    business_type: str = "",
    business_id: str = "",
    client_id: str = "",
) -> str:
    if client_id:
        return client_id.strip()
    bt = (business_type or "").strip()
    bid = (business_id or "").strip()
    if bt in {"client", "crm_client", "customer"} and bid:
        return bid
    if bt == "opportunity" and bid:
        opp = CrmOpportunity.objects.filter(id=bid, is_deleted=False).only("client_id").first()
        return str(opp.client_id) if opp and opp.client_id else ""
    return bid


def build_crm_tool_fns(
    *,
    business_type: str = "",
    business_id: str = "",
    client_id: str = "",
) -> List[Callable]:
    default_client_id = _client_id_from_context(
        business_type=business_type,
        business_id=business_id,
        client_id=client_id,
    )
    default_opp_id = business_id if (business_type or "") == "opportunity" else ""

    def get_customer_360_summary(client_id: str = "") -> str:
        """获取客户 360 摘要：档案、财务、最近订单/商机/工单/跟进。"""
        cid = (client_id or default_client_id or "").strip()
        if not cid:
            return _json({"found": False, "message": "缺少客户 ID"})
        client = Client.objects.filter(id=cid, is_deleted=False).first()
        if not client:
            return _json({"found": False, "message": "客户不存在"})
        try:
            data = build_customer_360(cid)
        except Exception as exc:
            return _json({"found": False, "message": str(exc)})

        profile = data.get("profile") or {}
        finance = data.get("finance") or {}
        timeline = (data.get("timeline") or [])[:12]
        return _json(
            {
                "found": True,
                "client": {
                    "id": str(client.id),
                    "name": client.name,
                    "number": getattr(client, "number", None),
                    "phone": getattr(client, "phone", None),
                    "level": getattr(client, "level", None),
                },
                "profile": {
                    "stage": profile.get("stage"),
                    "pool_status": profile.get("pool_status"),
                    "owner_name": profile.get("owner_name"),
                    "last_follow_at": profile.get("last_follow_at"),
                    "next_follow_at": profile.get("next_follow_at"),
                    "tags": profile.get("tags") or [],
                },
                "finance": {
                    "arrears_amount": finance.get("arrears_amount"),
                    "credit_limit": finance.get("credit_limit"),
                    "over_credit": finance.get("over_credit"),
                    "aging_bucket_label": finance.get("aging_bucket_label"),
                },
                "counts": {
                    "opportunities": len(data.get("opportunities") or []),
                    "tickets": len(data.get("tickets") or []),
                    "timeline": len(data.get("timeline") or []),
                },
                "recent_timeline": timeline,
            }
        )

    def list_recent_activities(
        related_type: str = "client",
        related_id: str = "",
        limit: int = 15,
    ) -> str:
        """列出关联对象的最近跟进/任务/拜访。"""
        rtype = (related_type or "client").strip()
        rid = (related_id or "").strip()
        if not rid:
            if rtype == "opportunity" and default_opp_id:
                rid = default_opp_id
            else:
                rid = default_client_id
                rtype = "client"
        if not rid:
            return _json({"found": False, "message": "缺少关联 ID"})
        limit = max(1, min(int(limit or 15), 30))
        qs = (
            CrmActivity.objects.filter(
                related_type=rtype,
                related_id=rid,
                is_deleted=False,
            )
            .select_related("owner")
            .order_by("-sys_create_datetime")[:limit]
        )
        rows = []
        for act in qs:
            rows.append(
                {
                    "id": str(act.id),
                    "activity_type": act.activity_type,
                    "title": act.title,
                    "content": (act.content or "")[:300],
                    "status": act.status,
                    "owner": getattr(act.owner, "name", None) or getattr(act.owner, "username", None),
                    "due_at": act.due_at.isoformat() if act.due_at else None,
                    "next_follow_at": act.next_follow_at.isoformat() if act.next_follow_at else None,
                    "created_at": act.sys_create_datetime.isoformat() if act.sys_create_datetime else None,
                }
            )
        return _json({"found": True, "count": len(rows), "activities": rows})

    def get_opportunity_summary(opportunity_id: str = "") -> str:
        """获取商机摘要。"""
        oid = (opportunity_id or default_opp_id or "").strip()
        if not oid:
            return _json({"found": False, "message": "缺少商机 ID"})
        opp = (
            CrmOpportunity.objects.filter(id=oid, is_deleted=False)
            .select_related("stage", "owner", "client")
            .first()
        )
        if not opp:
            return _json({"found": False, "message": "商机不存在"})
        return _json(
            {
                "found": True,
                "opportunity": {
                    "id": str(opp.id),
                    "name": opp.name,
                    "status": opp.status,
                    "amount": opp.amount,
                    "stage": opp.stage.name if opp.stage_id else None,
                    "owner": getattr(opp.owner, "name", None) or getattr(opp.owner, "username", None),
                    "client_id": str(opp.client_id) if opp.client_id else None,
                    "client_name": getattr(opp.client, "name", None),
                    "next_follow_at": opp.next_follow_at.isoformat() if getattr(opp, "next_follow_at", None) else None,
                    "last_follow_at": opp.last_follow_at.isoformat() if getattr(opp, "last_follow_at", None) else None,
                    "remark": opp.remark or "",
                },
            }
        )

    def list_open_tickets(client_id: str = "", limit: int = 10) -> str:
        """列出客户未关闭工单。"""
        cid = (client_id or default_client_id or "").strip()
        if not cid:
            return _json({"found": False, "message": "缺少客户 ID"})
        limit = max(1, min(int(limit or 10), 20))
        qs = (
            CrmTicket.objects.filter(client_id=cid, is_deleted=False)
            .exclude(status__in=["closed", "done", "cancelled"])
            .select_related("assignee")
            .order_by("-sys_create_datetime")[:limit]
        )
        rows = [
            {
                "id": str(t.id),
                "ticket_no": t.ticket_no,
                "subject": t.subject,
                "status": t.status,
                "ticket_type": t.ticket_type,
                "assignee": getattr(t.assignee, "name", None) or getattr(t.assignee, "username", None),
            }
            for t in qs
        ]
        return _json({"found": True, "count": len(rows), "tickets": rows})

    def search_clients(keyword: str = "", limit: int = 10) -> str:
        """按名称/编号/手机号/联系人检索客户。先搜再查 360。最多 20 条。"""
        kw = (keyword or "").strip()
        if not kw:
            return _json({"found": False, "message": "请提供客户名称、编号或手机号"})
        limit = max(1, min(int(limit or 10), 20))
        qs = (
            Client.objects.filter(is_deleted=False)
            .filter(
                Q(name__icontains=kw)
                | Q(number__icontains=kw)
                | Q(phone__icontains=kw)
                | Q(contact__icontains=kw)
            )
            .select_related("crm_profile", "crm_profile__owner")
            .order_by("-sys_create_datetime")[:limit]
        )
        rows = []
        for c in qs:
            try:
                profile = c.crm_profile
            except ObjectDoesNotExist:
                profile = None
            owner = getattr(profile, "owner", None) if profile else None
            rows.append(
                {
                    "id": str(c.id),
                    "name": c.name,
                    "number": c.number,
                    "phone": c.phone,
                    "contact": c.contact,
                    "level": c.level,
                    "arrears_amount": c.arrears_amount,
                    "has_arrears": bool(c.has_arrears),
                    "stage": getattr(profile, "stage", None) if profile else None,
                    "pool_status": getattr(profile, "pool_status", None) if profile else None,
                    "owner_name": (getattr(owner, "name", None) or getattr(owner, "username", None))
                    if owner
                    else None,
                }
            )
        return _json({"found": bool(rows), "count": len(rows), "clients": rows, "message": None if rows else "未找到客户"})

    def search_opportunities(
        keyword: str = "",
        client_id: str = "",
        status: str = "open",
        limit: int = 10,
    ) -> str:
        """检索商机。可按名称/客户名关键词、client_id、status(open/won/lost/空=全部)。"""
        limit = max(1, min(int(limit or 10), 20))
        kw = (keyword or "").strip()
        cid = (client_id or default_client_id or "").strip()
        st = (status or "").strip().lower()
        qs = CrmOpportunity.objects.filter(is_deleted=False).select_related(
            "stage", "owner", "client"
        )
        if cid:
            qs = qs.filter(client_id=cid)
        if st and st != "all":
            qs = qs.filter(status=st)
        if kw:
            qs = qs.filter(Q(name__icontains=kw) | Q(client__name__icontains=kw) | Q(client__number__icontains=kw))
        if not cid and not kw and not default_opp_id:
            # 无条件时只返回进行中，避免全表扫
            if not st or st == "all":
                qs = qs.filter(status="open")
        rows = []
        for opp in qs.order_by("-sys_create_datetime")[:limit]:
            rows.append(
                {
                    "id": str(opp.id),
                    "name": opp.name,
                    "status": opp.status,
                    "amount": opp.amount,
                    "stage": opp.stage.name if opp.stage_id else None,
                    "owner": getattr(opp.owner, "name", None) or getattr(opp.owner, "username", None),
                    "client_id": str(opp.client_id) if opp.client_id else None,
                    "client_name": getattr(opp.client, "name", None),
                    "next_follow_at": opp.next_follow_at.isoformat() if getattr(opp, "next_follow_at", None) else None,
                }
            )
        return _json({"found": bool(rows), "count": len(rows), "opportunities": rows})

    def list_contacts(client_id: str = "", limit: int = 20) -> str:
        """列出客户联系人（含主联系人标记）。"""
        cid = (client_id or default_client_id or "").strip()
        if not cid:
            return _json({"found": False, "message": "缺少客户 ID，请先 search_clients"})
        limit = max(1, min(int(limit or 20), 30))
        qs = (
            CrmContact.objects.filter(client_id=cid, is_deleted=False)
            .order_by("-is_primary", "name")[:limit]
        )
        rows = [
            {
                "id": str(c.id),
                "name": c.name,
                "phone": c.phone,
                "email": c.email,
                "title": c.title,
                "role": c.role,
                "is_primary": bool(c.is_primary),
            }
            for c in qs
        ]
        return _json({"found": True, "count": len(rows), "client_id": cid, "contacts": rows})

    def get_ticket(ticket_id: str = "", ticket_no: str = "") -> str:
        """售后工单详情。传 ticket_id 或 ticket_no。"""
        tid = (ticket_id or "").strip()
        tno = (ticket_no or "").strip()
        qs = CrmTicket.objects.filter(is_deleted=False).select_related("client", "assignee")
        ticket = None
        if tid:
            ticket = qs.filter(id=tid).first()
        elif tno:
            ticket = qs.filter(ticket_no=tno).first()
        if not ticket:
            return _json({"found": False, "message": "工单不存在，请提供 ticket_id 或 ticket_no"})
        return _json(
            {
                "found": True,
                "ticket": {
                    "id": str(ticket.id),
                    "ticket_no": ticket.ticket_no,
                    "subject": ticket.subject,
                    "status": ticket.status,
                    "ticket_type": ticket.ticket_type,
                    "priority": ticket.priority,
                    "channel": ticket.channel,
                    "client_id": str(ticket.client_id) if ticket.client_id else None,
                    "client_name": getattr(ticket.client, "name", None),
                    "contact_name": ticket.contact_name,
                    "contact_phone": ticket.contact_phone,
                    "assignee": getattr(ticket.assignee, "name", None)
                    or getattr(ticket.assignee, "username", None),
                    "description": (ticket.description or "")[:500],
                    "goods_name": ticket.goods_name,
                    "warranty_status": ticket.warranty_status,
                    "appointment_at": ticket.appointment_at.isoformat() if ticket.appointment_at else None,
                    "address": ticket.address,
                    "sla_first_response_at": ticket.sla_first_response_at.isoformat()
                    if ticket.sla_first_response_at
                    else None,
                    "sla_resolve_at": ticket.sla_resolve_at.isoformat() if ticket.sla_resolve_at else None,
                    "result_note": (ticket.result_note or "")[:300],
                    "created_at": ticket.sys_create_datetime.isoformat()
                    if ticket.sys_create_datetime
                    else None,
                },
            }
        )

    return [
        search_clients,
        search_opportunities,
        list_contacts,
        get_customer_360_summary,
        list_recent_activities,
        get_opportunity_summary,
        list_open_tickets,
        get_ticket,
    ]


def run_offline_crm_analysis(
    *,
    question: str,
    business_type: str = "",
    business_id: str = "",
    client_id: str = "",
) -> Dict[str, Any]:
    tools = {fn.__name__: fn for fn in build_crm_tool_fns(
        business_type=business_type,
        business_id=business_id,
        client_id=client_id,
    )}
    traces: List[Dict[str, Any]] = []
    cid = _client_id_from_context(
        business_type=business_type,
        business_id=business_id,
        client_id=client_id,
    )

    summary_raw = tools["get_customer_360_summary"](cid)
    traces.append({"name": "get_customer_360_summary", "ok": True})
    summary = json.loads(summary_raw)
    if not summary.get("found"):
        return {
            "content": summary.get("message") or "未找到客户信息，请从客户 360 或商机详情打开助手。",
            "structured": {"summary": "未找到客户", "draft_follow_up": None, "risks": []},
            "tool_traces": traces,
            "mode": "offline",
        }

    client = summary["client"]
    profile = summary.get("profile") or {}
    finance = summary.get("finance") or {}
    acts_raw = tools["list_recent_activities"]("client", cid, 8)
    traces.append({"name": "list_recent_activities", "ok": True})
    acts = json.loads(acts_raw).get("activities") or []

    tickets_raw = tools["list_open_tickets"](cid, 5)
    traces.append({"name": "list_open_tickets", "ok": True})
    tickets = json.loads(tickets_raw).get("tickets") or []

    opp_block = ""
    if (business_type or "") == "opportunity" and business_id:
        opp_raw = tools["get_opportunity_summary"](business_id)
        traces.append({"name": "get_opportunity_summary", "ok": True})
        opp_payload = json.loads(opp_raw)
        if opp_payload.get("found"):
            o = opp_payload["opportunity"]
            opp_block = (
                f"\n### 当前商机\n- {o.get('name')} / 阶段 {o.get('stage') or '-'} / "
                f"金额 {o.get('amount')} / 状态 {o.get('status')}"
            )

    risks = []
    if finance.get("over_credit"):
        risks.append({"level": "high", "title": "超信用", "detail": "客户已超信用额度"})
    if finance.get("arrears_amount") and float(finance.get("arrears_amount") or 0) > 0:
        risks.append(
            {
                "level": "medium",
                "title": "有欠款",
                "detail": f"欠款 {finance.get('arrears_amount')}（{finance.get('aging_bucket_label') or '-'}）",
            }
        )
    if tickets:
        risks.append(
            {
                "level": "medium",
                "title": "未完工单",
                "detail": f"仍有 {len(tickets)} 张未关闭工单",
            }
        )
    last_follow = profile.get("last_follow_at")
    if not last_follow and not acts:
        risks.append({"level": "medium", "title": "缺少跟进", "detail": "暂无跟进记录"})

    next_follow = (timezone.now() + timedelta(days=3)).strftime("%Y-%m-%d")
    related_type = "opportunity" if (business_type or "") == "opportunity" and business_id else "client"
    related_id = business_id if related_type == "opportunity" else cid
    draft_content_parts = [
        f"客户「{client.get('name')}」当前阶段：{profile.get('stage') or '-'}。",
        f"欠款：{finance.get('arrears_amount') or 0}；最近跟进：{last_follow or '无'}。",
    ]
    if acts:
        latest = acts[0]
        draft_content_parts.append(f"最近一条：{latest.get('title')}（{latest.get('created_at') or ''}）")
    if tickets:
        draft_content_parts.append(f"关注未完工单：{tickets[0].get('ticket_no')} {tickets[0].get('subject')}")
    draft_content_parts.append("建议：确认需求/报价进展，并预约下次沟通。")

    draft = {
        "activity_type": "follow",
        "related_type": related_type,
        "related_id": related_id,
        "title": f"跟进建议 · {client.get('name') or ''}"[:64],
        "content": "\n".join(draft_content_parts),
        "next_follow_at": next_follow,
        "status": "done",
        "channel": "ai_draft",
    }

    lines = [
        "### 结论",
        f"客户 **{client.get('name')}**（{client.get('number') or '-'}），"
        f"阶段 **{profile.get('stage') or '-'}**，负责人 **{profile.get('owner_name') or '-'}**。",
        "",
        "### 经营概况",
        f"- 欠款 {finance.get('arrears_amount') or 0} / 信用额度 {finance.get('credit_limit') or '-'}",
        f"- 最近跟进 {last_follow or '无'}；下次跟进 {profile.get('next_follow_at') or '-'}",
        f"- 近期时间线条目 {len(summary.get('recent_timeline') or [])} 条",
    ]
    if opp_block:
        lines.append(opp_block)
    if acts:
        lines.extend(["", "### 最近跟进"])
        for a in acts[:5]:
            lines.append(f"- [{a.get('activity_type')}] {a.get('title')} · {a.get('created_at') or ''}")
    if tickets:
        lines.extend(["", "### 未完工单"])
        for t in tickets[:5]:
            lines.append(f"- {t.get('ticket_no')} {t.get('subject')}（{t.get('status')}）")
    if risks:
        lines.extend(["", "### 风险点"])
        for r in risks:
            lines.append(f"- [{r['level']}] {r['title']}：{r['detail']}")
    lines.extend(
        [
            "",
            "### 跟进草稿（需你确认后才会写入）",
            draft["content"],
            f"建议下次跟进：{next_follow}",
            "",
            f"> 离线模式。问题：{question[:80]}",
        ]
    )

    return {
        "content": "\n".join(lines),
        "structured": {
            "summary": f"{client.get('name')} · {profile.get('stage') or '-'}",
            "draft_follow_up": draft,
            "risks": risks,
            "refs": [{"type": "client", "id": cid, "number": client.get("number")}],
        },
        "tool_traces": traces,
        "mode": "offline",
    }
