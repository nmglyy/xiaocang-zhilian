#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""企微客户继承：在职 transfer_customer / 离职 resigned/transfer_customer（P1-2 / P1-3）。"""
from __future__ import annotations

import logging
from typing import Any, Optional

import requests
from django.db.models import Q
from django.utils import timezone
from ninja.errors import HttpError

from core.crm.crm_model import CrmAccountProfile, CrmWecomTransferLog
from core.crm.wecom_contact_service import _wecom_customer_token
from core.user.user_model import User

logger = logging.getLogger("django")


def _norm_userid(value: str, label: str) -> str:
    uid = (value or "").strip()
    if not uid:
        raise HttpError(400, f"请选择{label}")
    if len(uid) > 64:
        raise HttpError(400, f"{label}过长")
    return uid


def _inactive_user_q() -> Q:
    return Q(is_active=False) | Q(user_status__in=[0, 2])


def _apply_local_takeover(
    profile: CrmAccountProfile,
    *,
    handover: str,
    takeover: str,
    takeover_user: Optional[User],
    update_local_owner: bool,
    modifier_id,
) -> None:
    follows = list(profile.wecom_follow_userids or [])
    if isinstance(follows, str):
        follows = [x.strip() for x in follows.replace("，", ",").split(",") if x.strip()]
    follows = [str(x).strip() for x in follows if str(x).strip()]
    follows = [u for u in follows if u != handover]
    if takeover not in follows:
        follows.append(takeover)
    fields = ["wecom_follow_userids", "sys_update_datetime"]
    profile.wecom_follow_userids = follows
    if update_local_owner and takeover_user:
        profile.owner_id = takeover_user.id
        fields.append("owner_id")
    if modifier_id:
        profile.sys_modifier_id = modifier_id
        fields.append("sys_modifier_id")
    profile.save(update_fields=list(dict.fromkeys(fields)))


def _do_transfer(
    request,
    *,
    kind: str,
    handover_userid: str,
    takeover_userid: str,
    profile_ids: list[str],
    transfer_success_msg: Optional[str] = None,
    update_local_owner: bool = True,
) -> dict[str, Any]:
    handover = _norm_userid(handover_userid, "原跟进员工")
    takeover = _norm_userid(takeover_userid, "接替员工")
    if handover == takeover:
        raise HttpError(400, "原跟进与接替员工不能相同")

    ids = [str(x).strip() for x in (profile_ids or []) if str(x).strip()]
    if not ids:
        raise HttpError(400, "请选择客户")
    if len(ids) > 100:
        raise HttpError(400, "单次最多继承 100 个客户")

    profiles = list(
        CrmAccountProfile.objects.filter(id__in=ids, is_deleted=False).select_related("client", "owner")
    )
    if not profiles:
        raise HttpError(400, "未找到有效客户档案")

    ready: list[CrmAccountProfile] = []
    skipped: list[dict[str, str]] = []
    for p in profiles:
        ext = (p.wecom_external_userid or "").strip()
        if not ext:
            skipped.append({"profile_id": str(p.id), "reason": "未绑定企微外部联系人"})
            continue
        ready.append(p)
    if not ready:
        raise HttpError(400, "所选客户均未绑定企微外部联系人")

    external_ids = [(p.wecom_external_userid or "").strip() for p in ready]
    msg = (transfer_success_msg or "").strip() or None
    if msg and len(msg) > 200:
        msg = msg[:200]

    token = _wecom_customer_token()
    if kind == CrmWecomTransferLog.KIND_RESIGNED:
        path = "externalcontact/resigned/transfer_customer"
    else:
        path = "externalcontact/transfer_customer"
    url = f"https://qyapi.weixin.qq.com/cgi-bin/{path}?access_token={token}"
    payload: dict[str, Any] = {
        "handover_userid": handover,
        "takeover_userid": takeover,
        "external_userid": external_ids,
    }
    # 在职继承支持成功提示语；离职接口通常不带该字段
    if kind == CrmWecomTransferLog.KIND_ON_JOB and msg:
        payload["transfer_success_msg"] = msg

    label = "离职继承" if kind == CrmWecomTransferLog.KIND_RESIGNED else "在职继承"
    try:
        resp = requests.post(url, json=payload, timeout=30)
        data = resp.json()
    except Exception as exc:
        raise HttpError(400, f"企微{label}接口请求失败: {exc}") from exc

    errcode = int(data.get("errcode") or 0)
    customer_results = data.get("customer") if isinstance(data.get("customer"), list) else []
    fail_items: list[dict[str, Any]] = []
    ok_externals: set[str] = set()

    if errcode != 0:
        fail_items = [{"errcode": errcode, "errmsg": data.get("errmsg")}]
    elif customer_results:
        for item in customer_results:
            ext = str(item.get("external_userid") or "").strip()
            item_code = int(item.get("errcode") or 0)
            if item_code == 0 and ext:
                ok_externals.add(ext)
            else:
                fail_items.append(
                    {
                        "external_userid": ext,
                        "errcode": item_code,
                        "errmsg": item.get("errmsg"),
                    }
                )
    else:
        ok_externals = set(external_ids)

    takeover_user = User.objects.filter(wecom_userid=takeover).first()
    modifier_id = getattr(getattr(request, "auth", None), "id", None)
    local_updated = 0
    for p in ready:
        ext = (p.wecom_external_userid or "").strip()
        if ext not in ok_externals:
            continue
        _apply_local_takeover(
            p,
            handover=handover,
            takeover=takeover,
            takeover_user=takeover_user,
            update_local_owner=update_local_owner,
            modifier_id=modifier_id,
        )
        local_updated += 1

    if errcode != 0:
        status = CrmWecomTransferLog.STATUS_FAILED
    elif fail_items and ok_externals:
        status = CrmWecomTransferLog.STATUS_PARTIAL
    elif fail_items and not ok_externals:
        status = CrmWecomTransferLog.STATUS_FAILED
    else:
        status = CrmWecomTransferLog.STATUS_SUBMITTED

    log = CrmWecomTransferLog.objects.create(
        transfer_kind=kind,
        handover_userid=handover,
        takeover_userid=takeover,
        external_userids=external_ids,
        profile_ids=[str(p.id) for p in ready],
        transfer_success_msg=(msg or "") if kind == CrmWecomTransferLog.KIND_ON_JOB else "",
        status=status,
        success_count=len(ok_externals),
        fail_count=len(fail_items),
        wecom_response=data if isinstance(data, dict) else {"raw": str(data)},
        result_detail={"skipped": skipped, "fail_items": fail_items},
        sys_creator_id=modifier_id,
    )

    if errcode != 0 and local_updated == 0:
        raise HttpError(400, f"企微{label}失败: {data.get('errmsg') or data}")

    return {
        "log_id": str(log.id),
        "transfer_kind": kind,
        "status": status,
        "handover_userid": handover,
        "takeover_userid": takeover,
        "requested": len(ready),
        "wecom_success": len(ok_externals),
        "wecom_fail": len(fail_items),
        "local_updated": local_updated,
        "skipped": skipped,
        "takeover_user_id": str(takeover_user.id) if takeover_user else None,
        "takeover_user_bound": bool(takeover_user),
        "submitted_at": timezone.now().isoformat(),
    }


def transfer_customers_on_job(
    request,
    *,
    handover_userid: str,
    takeover_userid: str,
    profile_ids: list[str],
    transfer_success_msg: Optional[str] = None,
    update_local_owner: bool = True,
) -> dict[str, Any]:
    return _do_transfer(
        request,
        kind=CrmWecomTransferLog.KIND_ON_JOB,
        handover_userid=handover_userid,
        takeover_userid=takeover_userid,
        profile_ids=profile_ids,
        transfer_success_msg=transfer_success_msg,
        update_local_owner=update_local_owner,
    )


def transfer_customers_resigned(
    request,
    *,
    handover_userid: str,
    takeover_userid: str,
    profile_ids: list[str],
    update_local_owner: bool = True,
) -> dict[str, Any]:
    return _do_transfer(
        request,
        kind=CrmWecomTransferLog.KIND_RESIGNED,
        handover_userid=handover_userid,
        takeover_userid=takeover_userid,
        profile_ids=profile_ids,
        transfer_success_msg=None,
        update_local_owner=update_local_owner,
    )


def list_resigned_queue(
    *,
    handover_userid: Optional[str] = None,
    limit: int = 200,
) -> dict[str, Any]:
    """
    本地待离职继承队列：
    - 已绑企微外部联系人
    - 负责人已停用/锁定，或跟进人列表含指定离职员工 userid
    """
    limit = max(1, min(int(limit or 200), 500))
    handover = (handover_userid or "").strip() or None

    qs = (
        CrmAccountProfile.objects.filter(is_deleted=False)
        .exclude(wecom_external_userid__isnull=True)
        .exclude(wecom_external_userid="")
        .select_related("client", "owner")
    )

    inactive_ids = list(
        User.objects.filter(_inactive_user_q()).values_list("id", flat=True)
    )
    inactive_wecom = {
        (u or "").strip()
        for u in User.objects.filter(_inactive_user_q())
        .exclude(wecom_userid__isnull=True)
        .exclude(wecom_userid="")
        .values_list("wecom_userid", flat=True)
        if (u or "").strip()
    }

    rows: list[CrmAccountProfile] = []
    if handover:
        owner_ids = {
            str(x)
            for x in User.objects.filter(wecom_userid=handover).values_list("id", flat=True)
        }
        for p in qs.order_by("-sys_update_datetime")[:2000]:
            follows = p.wecom_follow_userids or []
            if isinstance(follows, str):
                follows = [x.strip() for x in follows.replace("，", ",").split(",") if x.strip()]
            if handover in follows or (p.owner_id and str(p.owner_id) in owner_ids):
                rows.append(p)
            if len(rows) >= limit:
                break
    else:
        rows = list(qs.filter(owner_id__in=inactive_ids).order_by("-sys_update_datetime")[:limit])
        if len(rows) < limit:
            seen = {str(p.id) for p in rows}
            for p in qs.exclude(id__in=list(seen)).order_by("-sys_update_datetime")[:1500]:
                follows = p.wecom_follow_userids or []
                if isinstance(follows, str):
                    follows = [x.strip() for x in follows.replace("，", ",").split(",") if x.strip()]
                if any(u in inactive_wecom for u in follows):
                    rows.append(p)
                if len(rows) >= limit:
                    break

    items = []
    for p in rows[:limit]:
        owner = p.owner
        owner_inactive = bool(
            owner
            and (not getattr(owner, "is_active", True) or getattr(owner, "user_status", 1) in (0, 2))
        )
        items.append(
            {
                "id": str(p.id),
                "client_id": str(p.client_id) if p.client_id else None,
                "client_name": p.client.name if p.client_id else None,
                "client_phone": p.client.phone if p.client_id else None,
                "owner_id": str(p.owner_id) if p.owner_id else None,
                "owner_name": (owner.name or owner.username) if owner else None,
                "owner_wecom_userid": (owner.wecom_userid or None) if owner else None,
                "owner_inactive": owner_inactive,
                "wecom_external_userid": p.wecom_external_userid,
                "wecom_follow_userids": list(p.wecom_follow_userids or []),
                "wecom_friend_status": p.wecom_friend_status,
                "stage": p.stage,
            }
        )

    inactive_owners = [
        {
            "id": str(u.id),
            "name": u.name or u.username,
            "wecom_userid": u.wecom_userid,
            "user_status": u.user_status,
        }
        for u in User.objects.filter(_inactive_user_q())
        .exclude(wecom_userid__isnull=True)
        .exclude(wecom_userid="")
        .order_by("name")[:100]
    ]

    return {
        "count": len(items),
        "items": items,
        "inactive_owners": inactive_owners,
        "handover_userid": handover,
    }


def pull_wecom_unassigned(*, page_id: int = 0, page_size: int = 100) -> dict[str, Any]:
    """调用企微 get_unassigned_list（可选对照）。"""
    token = _wecom_customer_token()
    url = f"https://qyapi.weixin.qq.com/cgi-bin/externalcontact/get_unassigned_list?access_token={token}"
    payload = {
        "page_id": max(0, int(page_id or 0)),
        "page_size": max(1, min(int(page_size or 100), 1000)),
    }
    try:
        resp = requests.post(url, json=payload, timeout=20)
        data = resp.json()
    except Exception as exc:
        raise HttpError(400, f"拉取企微待分配客户失败: {exc}") from exc
    if int(data.get("errcode") or 0) != 0:
        raise HttpError(400, f"企微待分配列表失败: {data.get('errmsg') or data}")
    info = data.get("info") or []
    return {
        "is_last": bool(data.get("is_last")),
        "count": len(info),
        "info": info,
    }


def list_transfer_logs(*, limit: int = 50, kind: Optional[str] = None) -> list[dict[str, Any]]:
    limit = max(1, min(int(limit or 50), 200))
    qs = CrmWecomTransferLog.objects.filter(is_deleted=False)
    if kind in (CrmWecomTransferLog.KIND_ON_JOB, CrmWecomTransferLog.KIND_RESIGNED):
        qs = qs.filter(transfer_kind=kind)
    rows = qs.order_by("-sys_create_datetime")[:limit]
    return [
        {
            "id": str(r.id),
            "transfer_kind": r.transfer_kind,
            "handover_userid": r.handover_userid,
            "takeover_userid": r.takeover_userid,
            "status": r.status,
            "success_count": r.success_count,
            "fail_count": r.fail_count,
            "profile_count": len(r.profile_ids or []),
            "transfer_success_msg": r.transfer_success_msg,
            "created_at": r.sys_create_datetime.isoformat() if r.sys_create_datetime else None,
        }
        for r in rows
    ]
