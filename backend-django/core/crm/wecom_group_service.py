#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""企微客户群同步（P2-1）。"""
from __future__ import annotations

import logging
from datetime import datetime, timezone as dt_timezone
from typing import Any, Optional

from django.utils import timezone
from ninja.errors import HttpError

from core.crm.crm_model import CrmWecomGroupChat
from core.crm.wecom_contact_service import _wecom_customer_token

logger = logging.getLogger("django")


def _parse_create_time(ts) -> Optional[datetime]:
    try:
        val = int(ts)
    except (TypeError, ValueError):
        return None
    if val <= 0:
        return None
    return datetime.fromtimestamp(val, tz=dt_timezone.utc)


def _upsert_group_from_detail(detail: dict[str, Any], *, status: int = 0) -> CrmWecomGroupChat:
    chat_id = (detail.get("chat_id") or "").strip()
    if not chat_id:
        raise HttpError(400, "群详情缺少 chat_id")

    members = detail.get("member_list") or []
    external_count = sum(1 for m in members if int(m.get("type") or 0) == 2)
    snapshot = []
    for m in members[:200]:
        snapshot.append(
            {
                "userid": m.get("userid"),
                "type": m.get("type"),
                "name": m.get("name"),
                "join_time": m.get("join_time"),
                "join_scene": m.get("join_scene"),
            }
        )

    defaults = {
        "name": (detail.get("name") or "")[:128],
        "owner_userid": (detail.get("owner") or "")[:64],
        "notice": (detail.get("notice") or "")[:4000],
        "member_count": len(members),
        "external_member_count": external_count,
        "create_time": _parse_create_time(detail.get("create_time")),
        "status": int(status or 0),
        "member_snapshot": snapshot,
        "last_synced_at": timezone.now(),
        "is_active": True,
        "is_deleted": False,
    }
    obj, _created = CrmWecomGroupChat.objects.update_or_create(
        chat_id=chat_id,
        defaults=defaults,
    )
    return obj


def fetch_group_detail(chat_id: str, *, token: Optional[str] = None) -> dict[str, Any]:
    import requests

    token = token or _wecom_customer_token()
    url = f"https://qyapi.weixin.qq.com/cgi-bin/externalcontact/groupchat/get?access_token={token}"
    resp = requests.post(url, json={"chat_id": chat_id, "need_name": 1}, timeout=12)
    data = resp.json() if resp is not None else {}
    if data.get("errcode") not in (0, None):
        raise HttpError(400, f"企微群详情失败: {data.get('errmsg') or data}")
    return data.get("group_chat") or {}


def sync_group_chats(
    request=None,
    *,
    owner_userids: Optional[list[str]] = None,
    max_pages: int = 20,
) -> dict[str, Any]:
    """拉取客户群列表并刷新详情。"""
    import requests

    token = _wecom_customer_token()
    cursor = ""
    listed = 0
    upserted = 0
    errors: list[str] = []
    pages = 0

    while pages < max(1, min(int(max_pages or 20), 50)):
        pages += 1
        body: dict[str, Any] = {"status_filter": 0, "limit": 100}
        if cursor:
            body["cursor"] = cursor
        owners = [str(x).strip() for x in (owner_userids or []) if str(x).strip()]
        if owners:
            body["owner_filter"] = {"userid_list": owners[:100]}

        url = f"https://qyapi.weixin.qq.com/cgi-bin/externalcontact/groupchat/list?access_token={token}"
        try:
            resp = requests.post(url, json=body, timeout=15)
            data = resp.json() if resp is not None else {}
        except Exception as exc:  # noqa: BLE001
            raise HttpError(400, f"拉取客户群列表失败: {exc}") from exc

        if data.get("errcode") not in (0, None):
            raise HttpError(400, f"企微群列表失败: {data.get('errmsg') or data}")

        for item in data.get("group_chat_list") or []:
            listed += 1
            chat_id = (item.get("chat_id") or "").strip()
            if not chat_id:
                continue
            try:
                detail = fetch_group_detail(chat_id, token=token)
                _upsert_group_from_detail(detail, status=int(item.get("status") or 0))
                upserted += 1
            except Exception as exc:  # noqa: BLE001
                logger.warning("sync group %s failed: %s", chat_id, exc)
                errors.append(f"{chat_id}: {exc}")

        cursor = (data.get("next_cursor") or "").strip()
        if not cursor:
            break

    return {
        "pages": pages,
        "listed": listed,
        "upserted": upserted,
        "error_count": len(errors),
        "errors": errors[:20],
    }


def sync_one_group(chat_id: str) -> CrmWecomGroupChat:
    detail = fetch_group_detail(chat_id)
    return _upsert_group_from_detail(detail, status=0)


def _run_group_join_sop(group: CrmWecomGroupChat, external_userids: list[str]) -> dict[str, Any]:
    """入群简易 SOP：对已绑定客户写下次跟进 + 建待办。"""
    from datetime import timedelta

    from core.crm.crm_model import CrmAccountProfile, CrmActivity

    if not group.sop_enabled or not external_userids:
        return {"skipped": True, "reason": "disabled_or_empty"}

    hours = max(1, min(int(group.sop_follow_hours or 24), 720))
    due_at = timezone.now() + timedelta(hours=hours)
    title = (group.sop_task_title or "").strip() or "客户群新成员首跟"
    created = 0
    for ext in external_userids:
        profile = (
            CrmAccountProfile.objects.filter(
                is_deleted=False, wecom_external_userid=ext
            )
            .select_related("owner")
            .first()
        )
        if not profile or not profile.client_id:
            continue
        profile.next_follow_at = due_at
        profile.save(update_fields=["next_follow_at", "sys_update_datetime"])
        exists = CrmActivity.objects.filter(
            is_deleted=False,
            related_type="client",
            related_id=str(profile.client_id),
            activity_type="task",
            status="open",
            title=title,
            channel="wecom_group",
            due_at__gte=timezone.now() - timedelta(hours=1),
        ).exists()
        if exists:
            continue
        CrmActivity.objects.create(
            activity_type="task",
            related_type="client",
            related_id=str(profile.client_id),
            title=title,
            content=f"客户群「{group.name or group.chat_id}」新成员，请在 {hours}h 内首跟",
            owner_id=profile.owner_id,
            status="open",
            due_at=due_at,
            next_follow_at=due_at,
            channel="wecom_group",
            sys_creator_id=profile.owner_id,
        )
        created += 1
    return {"skipped": False, "task_created": created, "hours": hours}


def handle_group_chat_event(payload: dict[str, Any]) -> dict[str, Any]:
    """
    处理 change_external_chat 类事件（可被回调网关转发）。
    UpdateDetail: add_member / del_member / change_owner / change_name / change_notice / dismiss
    """
    chat_id = (payload.get("ChatId") or payload.get("chat_id") or "").strip()
    update_detail = (payload.get("UpdateDetail") or payload.get("update_detail") or "").strip()
    if not chat_id:
        return {"action": "ignored", "reason": "no_chat_id"}

    if update_detail == "dismiss":
        CrmWecomGroupChat.objects.filter(chat_id=chat_id).update(
            is_active=False,
            status=3,
            sys_update_datetime=timezone.now(),
        )
        return {"action": "dismissed", "chat_id": chat_id}

    try:
        obj = sync_one_group(chat_id)
    except Exception as exc:  # noqa: BLE001
        logger.warning("group event sync failed: %s", exc)
        return {"action": "error", "chat_id": chat_id, "error": str(exc)}

    sop_result = None
    if update_detail == "add_member":
        mem_list = payload.get("MemChangeList") or payload.get("mem_change_list") or []
        external_ids = []
        for item in mem_list:
            if isinstance(item, str):
                uid = item.strip()
            elif isinstance(item, dict):
                uid = (item.get("Item") or item.get("UserId") or item.get("userid") or "").strip()
            else:
                uid = ""
            # 外部联系人 userid 通常以 wo/wm 等开头；企业成员一般较短且无此前缀，尽力匹配档案
            if uid:
                external_ids.append(uid)
        if external_ids:
            sop_result = _run_group_join_sop(obj, external_ids)

    return {
        "action": "synced",
        "chat_id": chat_id,
        "group_id": str(obj.id),
        "update_detail": update_detail or None,
        "sop": sop_result,
    }
