#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""审批待办 IM 卡片推送（企微 textcard / 钉钉 OA 工作通知）。"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from django.db import transaction

logger = logging.getLogger(__name__)

GROUP = "erp_workflow_notify"


def _cfg(key: str, default: str = "") -> str:
    from core.system_config.system_config_service import SystemConfigService

    return str(SystemConfigService.get_value(GROUP, key, default) or "").strip()


def _cfg_allow_empty(key: str, *, missing_default: str = "") -> str:
    """
    读取配置并区分「未配置」与「故意清空」。
    get_value 对空串会回落到 default，白名单「空=全部」必须用 raw。
    """
    from core.system_config.system_config_service import SystemConfigService

    data = SystemConfigService.get_group_raw(GROUP)
    if key not in data:
        return (missing_default or "").strip()
    return str(data.get(key) or "").strip()


def is_workflow_notify_enabled() -> bool:
    return _cfg("enabled", "false").lower() in {"1", "true", "yes", "on"}


def _parse_csv(value: str) -> List[str]:
    return [item.strip() for item in (value or "").split(",") if item.strip()]


def _get_ticket_business_fields(ticket) -> Dict[str, str]:
    from core.workflow.ticket_models import TicketCustomField

    keys = ("business_type", "business_id", "business_number", "business_status")
    return {
        item.field_key: (item.text_value or "")
        for item in TicketCustomField.objects.filter(ticket_id=ticket.id, field_key__in=keys)
    }


def _build_summary_context(ticket, fields: Dict[str, str]) -> Dict[str, str]:
    from core.workflow.workflow_api import (
        BUSINESS_DOCUMENT_LABELS,
        BUSINESS_DOCUMENT_MODELS,
        _get_ticket_creator,
        _get_user_display_name,
    )

    business_type = (fields.get("business_type") or "").strip()
    business_id = (fields.get("business_id") or "").strip()
    number = (fields.get("business_number") or "").strip() or getattr(ticket, "sn", "")
    label = BUSINESS_DOCUMENT_LABELS.get(business_type, business_type or "业务单据")
    amount = ""
    supplier = ""
    client_name = ""

    model = BUSINESS_DOCUMENT_MODELS.get(business_type)
    if model and business_id:
        qs = model.objects.filter(id=business_id)
        related = [rel for rel in ("supplier", "client") if hasattr(model, rel)]
        if related:
            try:
                qs = qs.select_related(*related)
            except Exception:
                pass
        doc = qs.first()
        if doc is not None:
            number = getattr(doc, "number", None) or number
            total = getattr(doc, "total_amount", None)
            if total is not None:
                amount = f"{total}"
            supplier_obj = getattr(doc, "supplier", None)
            if supplier_obj is not None:
                supplier = getattr(supplier_obj, "name", "") or ""
            client_obj = getattr(doc, "client", None)
            if client_obj is not None:
                client_name = getattr(client_obj, "name", "") or ""

    applicant = _get_user_display_name(_get_ticket_creator(ticket)) or ""
    return {
        "label": label,
        "number": number,
        "amount": amount,
        "supplier": supplier or client_name,
        "applicant": applicant,
        "ticket_sn": getattr(ticket, "sn", "") or "",
        "title": getattr(ticket, "title", "") or "",
    }


def _render_title(ctx: Dict[str, str]) -> str:
    tpl = _cfg("card_title_tpl", "【待审批】{label} {number}") or "【待审批】{label} {number}"
    try:
        return tpl.format(**ctx)[:128]
    except Exception:
        return f"【待审批】{ctx.get('label', '')} {ctx.get('number', '')}"[:128]


def _render_summary(ctx: Dict[str, str]) -> str:
    lines = [
        f"单号：{ctx.get('number') or '-'}",
    ]
    if ctx.get("supplier"):
        lines.append(f"往来单位：{ctx['supplier']}")
    if ctx.get("amount"):
        lines.append(f"金额：{ctx['amount']}")
    if ctx.get("applicant"):
        lines.append(f"申请人：{ctx['applicant']}")
    lines.append("请在系统内审批")
    return "\n".join(lines)[:512]


def _build_detail_url(ticket_id: str) -> str:
    prefer = (_cfg("prefer_client", "web") or "web").lower()
    web_base = (_cfg("detail_base_url") or "").rstrip("/")
    h5_base = (_cfg("h5_base_url") or "").rstrip("/")

    if prefer == "h5" and h5_base:
        return f"{h5_base}/#/pages/workflow/detail?id={ticket_id}"
    if prefer == "auto" and h5_base and not web_base:
        return f"{h5_base}/#/pages/workflow/detail?id={ticket_id}"
    if web_base:
        return f"{web_base}/workflow/todo?ticketId={ticket_id}"
    if h5_base:
        return f"{h5_base}/#/pages/workflow/detail?id={ticket_id}"
    from django.conf import settings

    frontend = str(getattr(settings, "FRONTEND_URL", "") or "").rstrip("/")
    if frontend:
        return f"{frontend}/workflow/todo?ticketId={ticket_id}"
    return f"/workflow/todo?ticketId={ticket_id}"


def _resolve_user(username: str):
    from core.user.user_model import User

    if not username:
        return None
    return User.objects.filter(username=username, is_active=True).first()


def _already_sent(approval_record_id: str, channel: str, trigger: str) -> bool:
    from core.workflow.ticket_models import WorkflowApprovalNotifyLog

    if trigger == WorkflowApprovalNotifyLog.TRIGGER_REMIND:
        return False
    if not approval_record_id:
        return False
    return WorkflowApprovalNotifyLog.objects.filter(
        approval_record_id=approval_record_id,
        channel=channel,
        trigger=trigger,
        status=WorkflowApprovalNotifyLog.STATUS_SENT,
        is_deleted=False,
    ).exists()


def _write_log(**kwargs):
    from core.workflow.ticket_models import WorkflowApprovalNotifyLog

    return WorkflowApprovalNotifyLog.objects.create(**kwargs)


def notify_approvers_for_ticket(
    ticket_or_id,
    *,
    trigger: str = "batch_created",
    channels: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    向当前待审人推送 IM 卡片。
    配置关闭或不在白名单时静默跳过；推送失败不影响审批主流程。
    """
    from core.workflow.ticket_models import TicketApprovalRecord, TicketRecord, WorkflowApprovalNotifyLog
    from core.message.message_service import NotifyService

    result = {"enabled": False, "sent": 0, "skipped": 0, "failed": 0, "logs": []}

    try:
        if not is_workflow_notify_enabled():
            return result
        result["enabled"] = True

        if isinstance(ticket_or_id, TicketRecord):
            ticket = ticket_or_id
        else:
            ticket = TicketRecord.objects.filter(id=str(ticket_or_id)).first()
        if not ticket:
            return result

        fields = _get_ticket_business_fields(ticket)
        business_type = (fields.get("business_type") or "").strip()
        # 空串 = 全部业务类型；未配置时默认仅采购订单
        raw_types = _cfg_allow_empty("business_types", missing_default="purchase_order")
        allowed_types = _parse_csv(raw_types)
        if allowed_types:
            if not business_type:
                # 普通工单（无业务类型）在有白名单时不推
                return result
            if business_type not in allowed_types:
                return result

        channel_list = channels or _parse_csv(
            _cfg_allow_empty("channels", missing_default="wecom,dingtalk")
        )
        # 兼容 NotifyService：wecom → wechat
        channel_list = [
            ("wechat" if c == "wecom" else c)
            for c in channel_list
            if c in {"wecom", "wechat", "dingtalk", "site"}
        ]
        if not channel_list:
            return result

        pending = list(
            TicketApprovalRecord.objects.filter(
                ticket=ticket,
                status=TicketApprovalRecord.APPROVAL_STATUS_PENDING,
            )
        )
        if not pending:
            return result

        ctx = _build_summary_context(ticket, fields)
        title = _render_title(ctx)
        summary = _render_summary(ctx)
        detail_url = _build_detail_url(str(ticket.id))

        for record in pending:
            user = _resolve_user(record.approver)
            if not user:
                for ch in channel_list:
                    log_channel = "wecom" if ch == "wechat" else ch
                    _write_log(
                        ticket_id=str(ticket.id),
                        approval_record_id=str(record.id),
                        business_type=business_type,
                        business_id=fields.get("business_id") or "",
                        business_number=ctx.get("number") or "",
                        channel=log_channel,
                        recipient_username=record.approver or "",
                        title=title,
                        summary=summary,
                        detail_url=detail_url,
                        status=WorkflowApprovalNotifyLog.STATUS_SKIPPED,
                        error_message="审批人用户不存在或未激活",
                        trigger=trigger,
                    )
                    result["skipped"] += 1
                continue

            for ch in channel_list:
                log_channel = "wecom" if ch == "wechat" else ch
                if _already_sent(str(record.id), log_channel, trigger):
                    result["skipped"] += 1
                    continue

                send_result = NotifyService.send_action_card(
                    channel=ch,
                    recipient_ids=[str(user.id)],
                    title=title,
                    content=summary,
                    url=detail_url,
                )
                ok = bool(send_result.get("ok"))
                skipped = bool(send_result.get("skipped"))
                status = (
                    WorkflowApprovalNotifyLog.STATUS_SENT
                    if ok
                    else (
                        WorkflowApprovalNotifyLog.STATUS_SKIPPED
                        if skipped
                        else WorkflowApprovalNotifyLog.STATUS_FAILED
                    )
                )
                _write_log(
                    ticket_id=str(ticket.id),
                    approval_record_id=str(record.id),
                    business_type=business_type,
                    business_id=fields.get("business_id") or "",
                    business_number=ctx.get("number") or "",
                    channel=log_channel,
                    recipient_user_id=str(user.id),
                    recipient_username=user.username,
                    ext_userid=send_result.get("ext_userid") or "",
                    title=title,
                    summary=summary,
                    detail_url=detail_url,
                    status=status,
                    error_message=(send_result.get("error") or "")[:512],
                    provider_msg_id=str(send_result.get("provider_msg_id") or "")[:128],
                    trigger=trigger,
                )
                if ok:
                    result["sent"] += 1
                elif skipped:
                    result["skipped"] += 1
                else:
                    result["failed"] += 1

        try:
            from core.workflow.workflow_api import _upsert_ticket_field
            from datetime import datetime

            _upsert_ticket_field(ticket, "notify_last_at", datetime.now().isoformat(timespec="seconds"))
            _upsert_ticket_field(
                ticket,
                "notify_last_channels",
                ",".join("wecom" if c == "wechat" else c for c in channel_list),
            )
        except Exception:
            pass

        return result
    except Exception as exc:
        logger.exception("审批卡片推送异常: %s", exc)
        result["error"] = str(exc)
        return result


def schedule_notify_approvers(ticket_id: str, *, trigger: str = "batch_created"):
    """事务提交后再推送，避免回滚后仍发消息。"""

    def _run():
        try:
            notify_approvers_for_ticket(ticket_id, trigger=trigger)
        except Exception as exc:
            logger.exception("schedule notify failed: %s", exc)

    try:
        transaction.on_commit(_run)
    except Exception:
        _run()
