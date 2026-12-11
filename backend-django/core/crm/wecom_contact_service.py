#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""企微外部联系人绑定（C-15）与侧边栏摘要（C-16）。"""
from __future__ import annotations

import logging
from typing import Any, Optional

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja.errors import HttpError

from core.crm.crm_model import CrmAccountProfile, CrmLead, CrmWecomContactWay, CrmWecomMaterial
from core.crm import crm_service as svc
from core.erp.base_model import Client
from core.user.user_model import User

logger = logging.getLogger("django")


def lookup_contact_way_by_state(state: Optional[str]) -> Optional[CrmWecomContactWay]:
    if not state:
        return None
    return CrmWecomContactWay.objects.filter(state=state.strip(), is_deleted=False, is_active=True).first()


def _norm_userid_list(raw) -> list[str]:
    if not raw:
        return []
    if isinstance(raw, str):
        return [x.strip() for x in raw.replace("，", ",").split(",") if x.strip()]
    return [str(u).strip() for u in raw if str(u).strip()]


def _today_str() -> str:
    """
    当前日期字符串。

    项目 USE_TZ=False，timezone.now() 返回朴素 datetime，直接调
    timezone.localdate() 会抛 ValueError: localtime() cannot be applied to a
    naive datetime，导致活码接待轮询整个不可用。
    """
    now = timezone.now()
    return (timezone.localdate() if timezone.is_aware(now) else now.date()).isoformat()


def _reception_counts(way: CrmWecomContactWay) -> dict[str, int]:
    stats = way.reception_daily_stats if isinstance(way.reception_daily_stats, dict) else {}
    if stats.get("date") != _today_str():
        return {}
    counts = stats.get("counts") or {}
    return {str(k): int(v or 0) for k, v in counts.items()}


def _bump_reception_count(way: CrmWecomContactWay, wecom_userid: Optional[str]) -> None:
    if not wecom_userid:
        return
    uid = wecom_userid.strip()
    if not uid:
        return
    today = _today_str()
    stats = way.reception_daily_stats if isinstance(way.reception_daily_stats, dict) else {}
    if stats.get("date") != today:
        stats = {"date": today, "counts": {}}
    counts = dict(stats.get("counts") or {})
    counts[uid] = int(counts.get(uid) or 0) + 1
    way.reception_daily_stats = {"date": today, "counts": counts}
    way.save(update_fields=["reception_daily_stats", "sys_update_datetime"])


def resolve_sync_userids(way: CrmWecomContactWay) -> list[str]:
    """按接待策略决定同步到企微 contact_way 的 userid 列表。"""
    userids = _norm_userid_list(way.wecom_userids)
    if not userids:
        return []
    strategy = (way.reception_strategy or CrmWecomContactWay.RECEPTION_ASSIGNED).strip()
    if strategy != CrmWecomContactWay.RECEPTION_ROUND_ROBIN:
        return userids

    limit = way.reception_daily_limit
    counts = _reception_counts(way)
    n = len(userids)
    start = int(way.rr_cursor or 0) % n
    for offset in range(n):
        uid = userids[(start + offset) % n]
        if limit and int(counts.get(uid) or 0) >= int(limit):
            continue
        return [uid]
    # 全部达上限时仍挂当前游标，避免活码失效
    return [userids[start]]


def advance_round_robin(way: CrmWecomContactWay, *, resync: bool = True) -> None:
    """轮询策略：推进游标，并尽力把下一任接待人同步到企微。"""
    userids = _norm_userid_list(way.wecom_userids)
    if not userids:
        return
    if (way.reception_strategy or "") != CrmWecomContactWay.RECEPTION_ROUND_ROBIN:
        return
    way.rr_cursor = (int(way.rr_cursor or 0) + 1) % len(userids)
    way.save(update_fields=["rr_cursor", "sys_update_datetime"])
    if not resync or not way.config_id:
        return
    try:
        sync_contact_way_to_wecom(way)
    except Exception as exc:  # noqa: BLE001 — 回调内不可因同步失败回滚主流程
        logger.warning("round_robin resync contact_way failed: %s", exc)


def pick_reception_owner(
    way: Optional[CrmWecomContactWay],
    *,
    follow_userid: Optional[str] = None,
) -> Optional[User]:
    """选择线索/客户负责人：跟进人映射优先，轮询时按策略选系统用户。"""
    if follow_userid:
        owner = resolve_owner_by_wecom_userid(follow_userid)
        if owner:
            return owner
    if not way:
        return None
    if (way.reception_strategy or "") == CrmWecomContactWay.RECEPTION_ROUND_ROBIN:
        for uid in resolve_sync_userids(way):
            owner = resolve_owner_by_wecom_userid(uid)
            if owner:
                return owner
    if way.owner_id:
        return way.owner
    return None


def resolve_welcome_content(way: CrmWecomContactWay) -> dict[str, Any]:
    """素材优先，否则用活码自定义字段。"""
    text = (way.welcome_text or "").strip()
    link_title = (way.welcome_link_title or "").strip()
    link_url = (way.welcome_link_url or "").strip()
    link_picurl = (way.welcome_link_picurl or "").strip()
    link_desc = (way.welcome_link_desc or "").strip()
    image_url = ""
    image_pic_url = ""
    material = None

    if way.welcome_material_id:
        material = getattr(way, "welcome_material", None)
        if material is None:
            material = CrmWecomMaterial.objects.filter(
                id=way.welcome_material_id, is_deleted=False, is_active=True
            ).first()
        elif material.is_deleted or not material.is_active:
            material = None

    if material:
        msg_type = (material.msg_type or CrmWecomMaterial.TYPE_TEXT).strip()
        text = (material.text or "").strip() or text
        if msg_type == CrmWecomMaterial.TYPE_IMAGE:
            image_url = (material.image_url or "").strip()
            image_pic_url = (material.image_pic_url or "").strip()
            link_url = ""
            link_title = ""
            link_picurl = ""
            link_desc = ""
        elif msg_type == CrmWecomMaterial.TYPE_LINK and (material.link_url or "").strip():
            link_url = (material.link_url or "").strip()
            link_title = (material.link_title or "").strip() or link_title or material.name
            link_picurl = (material.link_picurl or "").strip() or link_picurl
            link_desc = (material.link_desc or "").strip() or link_desc
        elif msg_type == CrmWecomMaterial.TYPE_TEXT:
            link_url = ""
            link_title = ""
            link_picurl = ""
            link_desc = ""

    return {
        "text": text,
        "link_title": link_title,
        "link_url": link_url,
        "link_picurl": link_picurl,
        "link_desc": link_desc,
        "image_url": image_url,
        "image_pic_url": image_pic_url,
        "material": material,
    }


def ensure_material_wecom_image_url(material: CrmWecomMaterial, token: str) -> str:
    """
    将素材源图上传到企微 media/uploadimg，缓存永久 pic_url。
    欢迎语 image 附件只能用该接口返回的链接（或临时 media_id）。
    """
    import requests

    cached = (material.image_pic_url or "").strip()
    if cached:
        return cached
    src = (material.image_url or "").strip()
    if not src:
        raise HttpError(400, "图片素材缺少图片地址")

    try:
        img_resp = requests.get(src, timeout=12)
        img_resp.raise_for_status()
        content = img_resp.content
        content_type = (img_resp.headers.get("Content-Type") or "image/jpeg").split(";")[0].strip()
    except Exception as exc:  # noqa: BLE001
        logger.warning("welcome image download failed: %s", exc)
        raise HttpError(400, f"下载图片失败: {exc}") from exc

    if not content:
        raise HttpError(400, "图片内容为空")
    if len(content) > 2 * 1024 * 1024:
        raise HttpError(400, "图片超过 2MB，企微 uploadimg 限制")

    ext = "jpg"
    if "png" in content_type:
        ext = "png"
    elif "gif" in content_type:
        ext = "gif"
    elif "webp" in content_type:
        ext = "jpg"
    filename = f"material_{material.id}.{ext}"
    upload_url = f"https://qyapi.weixin.qq.com/cgi-bin/media/uploadimg?access_token={token}"
    try:
        resp = requests.post(
            upload_url,
            files={"media": (filename, content, content_type or "image/jpeg")},
            timeout=15,
        )
        data = resp.json() if resp is not None else {}
    except Exception as exc:  # noqa: BLE001
        logger.warning("welcome uploadimg failed: %s", exc)
        raise HttpError(400, f"上传图片到企微失败: {exc}") from exc

    if data.get("errcode") not in (0, None) or not data.get("url"):
        logger.warning("welcome uploadimg api error: %s", data)
        raise HttpError(400, f"企微 uploadimg 失败: {data.get('errmsg') or data}")

    pic_url = str(data["url"]).strip()
    material.image_pic_url = pic_url[:512]
    material.save(update_fields=["image_pic_url", "sys_update_datetime"])
    return pic_url


def build_welcome_payload(
    way: CrmWecomContactWay,
    welcome_code: str,
    *,
    token: Optional[str] = None,
) -> dict[str, Any]:
    content = resolve_welcome_content(way)
    payload: dict[str, Any] = {"welcome_code": welcome_code}
    text = content["text"]
    if text:
        payload["text"] = {"content": text[:4000]}

    attachments: list[dict[str, Any]] = []
    image_url = (content.get("image_url") or "").strip()
    if image_url:
        pic = (content.get("image_pic_url") or "").strip()
        material = content.get("material")
        if not pic and token and material is not None:
            pic = ensure_material_wecom_image_url(material, token)
        if not pic:
            raise HttpError(400, "图片欢迎语需先配置企微并完成图片上传")
        attachments.append({"msgtype": "image", "image": {"pic_url": pic[:2048]}})
    else:
        link_url = content["link_url"]
        if link_url:
            attachments.append(
                {
                    "msgtype": "link",
                    "link": {
                        "title": (content["link_title"] or way.name or "查看详情")[:128],
                        "picurl": (content["link_picurl"] or "")[:512],
                        "desc": (content["link_desc"] or "")[:512],
                        "url": link_url[:2048],
                    },
                }
            )
    if attachments:
        payload["attachments"] = attachments
    return payload


def run_add_friend_sop(
    *,
    contact_way: Optional[CrmWecomContactWay],
    lead: Optional[CrmLead] = None,
    profile: Optional[CrmAccountProfile] = None,
    owner_id: Optional[str] = None,
    creator_id: Optional[str] = None,
) -> dict[str, Any]:
    """
    加好友最短 SOP（无画布）：
    1) 写入下次跟进时间
    2) 可选创建一条未完成跟进待办（24h 内同关联不重复）
    """
    from datetime import timedelta

    from core.crm.crm_model import CrmActivity

    if not contact_way or not getattr(contact_way, "sop_enabled", True):
        return {"skipped": True, "reason": "sop_disabled"}

    hours = int(getattr(contact_way, "sop_follow_hours", None) or 24)
    hours = max(1, min(hours, 720))
    due_at = timezone.now() + timedelta(hours=hours)
    title = (getattr(contact_way, "sop_task_title", None) or "").strip() or "企微新好友首跟"
    channel_name = contact_way.name or contact_way.code or ""

    related_type = None
    related_id = None
    owner = owner_id
    if lead is not None:
        related_type = "lead"
        related_id = str(lead.id)
        owner = owner or (str(lead.owner_id) if lead.owner_id else None)
        lead.next_follow_at = due_at
        lead.save(update_fields=["next_follow_at", "sys_update_datetime"])
    elif profile is not None and profile.client_id:
        related_type = "client"
        related_id = str(profile.client_id)
        owner = owner or (str(profile.owner_id) if profile.owner_id else None)
        profile.next_follow_at = due_at
        profile.save(update_fields=["next_follow_at", "sys_update_datetime"])
    else:
        return {"skipped": True, "reason": "no_related"}

    result: dict[str, Any] = {
        "sop_enabled": True,
        "follow_hours": hours,
        "next_follow_at": due_at.isoformat(),
        "related_type": related_type,
        "related_id": related_id,
        "task_id": None,
    }

    if not getattr(contact_way, "sop_create_task", True):
        result["task"] = {"skipped": True, "reason": "create_task_off"}
        return result

    since = timezone.now() - timedelta(hours=hours)
    exists = CrmActivity.objects.filter(
        is_deleted=False,
        activity_type="task",
        status="open",
        related_type=related_type,
        related_id=related_id,
        channel="wecom",
        sys_create_datetime__gte=since,
        title=title[:128],
    ).exists()
    if exists:
        result["task"] = {"skipped": True, "reason": "duplicate_open_task"}
        return result

    act = CrmActivity.objects.create(
        activity_type="task",
        related_type=related_type,
        related_id=related_id,
        title=title[:128],
        content=f"来自活码「{channel_name}」加好友自动 SOP，请在 {hours} 小时内完成首跟。",
        owner_id=owner,
        status="open",
        due_at=due_at,
        next_follow_at=due_at,
        channel="wecom",
        extra={
            "sop": "add_friend",
            "contact_way_id": str(contact_way.id),
            "contact_way_code": contact_way.code,
        },
        sys_creator_id=creator_id,
    )
    result["task_id"] = str(act.id)
    result["task"] = {"created": True}
    return result


def send_welcome_message(way: Optional[CrmWecomContactWay], welcome_code: Optional[str]) -> dict[str, Any]:
    """
    使用回调 WelcomeCode 发送欢迎语（约 20 秒内有效，且通常需免验证添加）。
    """
    import requests

    code = (welcome_code or "").strip()
    if not way or not way.welcome_enabled or not code:
        return {"skipped": True, "reason": "disabled_or_no_code"}
    content = resolve_welcome_content(way)
    if not content["text"] and not content["link_url"] and not content.get("image_url"):
        return {"skipped": True, "reason": "empty_welcome"}

    try:
        token = _wecom_customer_token()
    except HttpError as exc:
        logger.warning("welcome msg skipped (token): %s", exc)
        return {"ok": False, "error": str(exc)}

    try:
        payload = build_welcome_payload(way, code, token=token)
    except HttpError as exc:
        logger.warning("welcome payload failed: %s", exc)
        return {"ok": False, "error": str(exc)}

    url = f"https://qyapi.weixin.qq.com/cgi-bin/externalcontact/send_welcome_msg?access_token={token}"
    try:
        resp = requests.post(url, json=payload, timeout=8)
        data = resp.json() if resp is not None else {}
    except Exception as exc:  # noqa: BLE001
        logger.warning("welcome msg request failed: %s", exc)
        return {"ok": False, "error": str(exc)}

    if data.get("errcode") not in (0, None):
        logger.warning("welcome msg api error: %s", data)
        return {"ok": False, "errcode": data.get("errcode"), "errmsg": data.get("errmsg")}
    return {"ok": True}


def _bump_contact_way_stats(way: CrmWecomContactWay) -> None:
    way.lead_count = int(way.lead_count or 0) + 1
    way.last_lead_at = timezone.now()
    way.save(update_fields=["lead_count", "last_lead_at", "sys_update_datetime"])


def _bump_contact_way_lost(way: Optional[CrmWecomContactWay]) -> None:
    if not way:
        return
    way.lost_count = int(way.lost_count or 0) + 1
    way.last_lost_at = timezone.now()
    way.save(update_fields=["lost_count", "last_lost_at", "sys_update_datetime"])


def _append_follow_userid(profile: CrmAccountProfile, wecom_userid: Optional[str]) -> None:
    if not wecom_userid:
        return
    uid = wecom_userid.strip()
    if not uid:
        return
    users = list(profile.wecom_follow_userids or [])
    if uid not in users:
        users.append(uid)
        profile.wecom_follow_userids = users
        profile.save(update_fields=["wecom_follow_userids", "sys_update_datetime"])


def _notify_wecom_ops(
    intent: str,
    *,
    recipient_id: Optional[str],
    title: str,
    content: str,
    link_type: str = "crm_account",
    link_id: Optional[str] = None,
) -> None:
    if not recipient_id:
        return
    try:
        from core.crm.crm_notify_service import notify_by_intent

        notify_by_intent(
            intent,
            recipient_ids=[str(recipient_id)],
            title=title,
            content=content,
            link_type=link_type,
            link_id=link_id,
        )
    except Exception:  # noqa: BLE001
        pass


def _mark_profile_wecom_lost(
    request,
    profile: CrmAccountProfile,
    *,
    wecom_userid: Optional[str],
    change_type: str,
) -> dict[str, Any]:
    """删好友：标记流失、写跟进、通知负责人、累加活码流失。"""
    from core.crm.crm_model import CrmActivity

    now = timezone.now()
    tags = list(profile.tags or [])
    if "企微流失" not in tags:
        tags.append("企微流失")
    profile.tags = tags
    profile.wecom_friend_status = "lost"
    profile.wecom_lost_at = now
    profile.wecom_lost_by_userid = (wecom_userid or "")[:64] or None
    # 潜客/意向自动沉睡，已成交客户只打标签不改阶段
    if profile.stage in ("prospect", "intent"):
        profile.stage = "dormant"
    update_fields = [
        "tags",
        "wecom_friend_status",
        "wecom_lost_at",
        "wecom_lost_by_userid",
        "stage",
        "sys_update_datetime",
    ]
    profile.sys_modifier_id = getattr(getattr(request, "auth", None), "id", None)
    if profile.sys_modifier_id:
        update_fields.append("sys_modifier_id")
    profile.save(update_fields=update_fields)

    way = None
    if profile.wecom_contact_way_code:
        way = CrmWecomContactWay.objects.filter(
            code=profile.wecom_contact_way_code, is_deleted=False
        ).first()
    _bump_contact_way_lost(way)

    client_name = profile.client.name if profile.client_id else str(profile.client_id)
    CrmActivity.objects.create(
        activity_type="follow",
        related_type="client",
        related_id=str(profile.client_id),
        title="企微好友流失",
        content=f"ChangeType={change_type}; userid={wecom_userid or '-'}",
        owner_id=profile.owner_id,
        status="done",
        done_at=now,
        channel="wecom",
        sys_creator_id=getattr(getattr(request, "auth", None), "id", None),
    )
    _notify_wecom_ops(
        "crm_wecom_lost",
        recipient_id=str(profile.owner_id) if profile.owner_id else None,
        title=f"企微流失：{client_name}",
        content=f"客户已删除企微好友（{change_type}），请及时回访挽回。",
        link_id=str(profile.client_id),
    )
    return {
        "action": "marked_lost",
        "client_id": str(profile.client_id),
        "profile_id": str(profile.id),
        "wecom_friend_status": "lost",
        "contact_way_code": profile.wecom_contact_way_code,
    }


def _apply_contact_way_to_profile(
    profile: CrmAccountProfile,
    contact_way: Optional[CrmWecomContactWay],
    *,
    bump_stats: bool = False,
) -> None:
    if not contact_way:
        return
    from core.crm.crm_tag_meta import ORIGIN_CHANNEL, apply_tags_with_meta, mark_tags_origin

    tags = list(profile.tags or [])
    tag = (contact_way.lead_tag or "").strip()
    added_channel = False
    if tag and tag not in tags:
        tags.append(tag)
        added_channel = True
    fields = ["source", "sys_update_datetime"]
    profile.source = contact_way.lead_source or profile.source or "wecom"
    first_way = False
    if contact_way.code and not profile.wecom_contact_way_code:
        profile.wecom_contact_way_code = contact_way.code
        fields.append("wecom_contact_way_code")
        first_way = True
    recovered = False
    if profile.wecom_friend_status == "lost":
        profile.wecom_friend_status = "active"
        profile.wecom_lost_at = None
        profile.wecom_lost_by_userid = None
        fields.extend(["wecom_friend_status", "wecom_lost_at", "wecom_lost_by_userid"])
        if "企微流失" in tags:
            tags = [t for t in tags if t != "企微流失"]
        recovered = True
    meta = profile.tag_meta
    if added_channel and tag:
        meta = mark_tags_origin(meta, [tag], origin=ORIGIN_CHANNEL, overwrite=True)
    apply_tags_with_meta(profile, tags=tags, meta=meta, save=False)
    fields.extend(["tags", "tag_meta"])
    profile.save(update_fields=list(dict.fromkeys(fields)))
    if bump_stats or first_way or recovered:
        _bump_contact_way_stats(contact_way)
    # 活码自动标签尽力回写企微（需已映射）
    if tag and (profile.wecom_external_userid or "").strip():
        from core.crm.wecom_tag_service import push_profile_tags_best_effort

        push_profile_tags_best_effort(profile, add_local=[tag])


def _wecom_customer_token() -> str:
    """优先 sync_wecom，其次 oauth_wecom。"""
    from core.system_config.system_config_service import SystemConfigService
    from core.system_config.sync_service import OrgSyncService

    for group in ("sync_wecom", "oauth_wecom", "notify_wecom"):
        raw = SystemConfigService.get_group_raw(group)
        corp_id = (raw.get("corp_id") or "").strip()
        corp_secret = (raw.get("corp_secret") or raw.get("secret") or "").strip()
        if corp_id and corp_secret and "***" not in corp_secret:
            return OrgSyncService._wecom_token(corp_id, corp_secret)
    raise HttpError(400, "未配置企微 CorpId/CorpSecret，无法调用活码 API；可先本地保存并手工粘贴二维码")


def sync_contact_way_to_wecom(way: CrmWecomContactWay) -> CrmWecomContactWay:
    """调用企微 add/update_contact_way；失败则保留本地记录。"""
    import requests

    userids = resolve_sync_userids(way)
    if not userids:
        raise HttpError(400, "同步企微需至少配置一个接待员工 userid")

    token = _wecom_customer_token()
    if way.config_id:
        url = f"https://qyapi.weixin.qq.com/cgi-bin/externalcontact/update_contact_way?access_token={token}"
        payload = {
            "config_id": way.config_id,
            "remark": (way.name or "")[:30],
            "skip_verify": bool(way.skip_verify),
            "state": way.state,
            "user": userids,
        }
    else:
        url = f"https://qyapi.weixin.qq.com/cgi-bin/externalcontact/add_contact_way?access_token={token}"
        payload = {
            "type": 1,
            "scene": 2,
            "remark": (way.name or "")[:30],
            "skip_verify": bool(way.skip_verify),
            "state": way.state,
            "user": userids,
        }

    resp = requests.post(url, json=payload, timeout=20)
    data = resp.json() if resp is not None else {}
    if data.get("errcode") not in (0, None):
        raise HttpError(400, f"企微活码接口失败: {data.get('errmsg') or data}")

    if data.get("config_id"):
        way.config_id = data["config_id"]
    if data.get("qr_code"):
        way.qr_code = data["qr_code"]
    way.save(update_fields=["config_id", "qr_code", "sys_update_datetime"])
    return way


def create_contact_way(request, data) -> CrmWecomContactWay:
    code = (getattr(data, "code", None) or "").strip()
    state = (getattr(data, "state", None) or code or "").strip()
    name = (getattr(data, "name", None) or "").strip()
    if not name:
        raise HttpError(400, "请填写活码名称")
    if not code:
        raise HttpError(400, "请填写渠道编码")
    if not state:
        raise HttpError(400, "请填写企微 State")
    if CrmWecomContactWay.objects.filter(code=code, is_deleted=False).exists():
        raise HttpError(400, f"渠道编码已存在: {code}")
    if CrmWecomContactWay.objects.filter(state=state, is_deleted=False).exists():
        raise HttpError(400, f"State 已存在: {state}")

    userids = _norm_userid_list(getattr(data, "wecom_userids", None) or [])
    strategy = (getattr(data, "reception_strategy", None) or CrmWecomContactWay.RECEPTION_ASSIGNED).strip()
    if strategy not in {
        CrmWecomContactWay.RECEPTION_ASSIGNED,
        CrmWecomContactWay.RECEPTION_ROUND_ROBIN,
    }:
        strategy = CrmWecomContactWay.RECEPTION_ASSIGNED

    material_id = getattr(data, "welcome_material_id", None) or None
    if material_id:
        if not CrmWecomMaterial.objects.filter(id=material_id, is_deleted=False).exists():
            raise HttpError(400, "欢迎语素材不存在")

    way = CrmWecomContactWay.objects.create(
        name=name,
        code=code,
        state=state,
        qr_code=(getattr(data, "qr_code", None) or None),
        wecom_userids=list(userids),
        reception_strategy=strategy,
        reception_daily_limit=getattr(data, "reception_daily_limit", None),
        owner_id=getattr(data, "owner_id", None) or getattr(getattr(request, "auth", None), "id", None),
        lead_source=(getattr(data, "lead_source", None) or "wecom"),
        lead_tag=(getattr(data, "lead_tag", None) or None),
        skip_verify=bool(getattr(data, "skip_verify", True)),
        welcome_enabled=bool(getattr(data, "welcome_enabled", False)),
        welcome_material_id=material_id,
        welcome_text=(getattr(data, "welcome_text", None) or "") or "",
        welcome_link_title=getattr(data, "welcome_link_title", None) or None,
        welcome_link_url=getattr(data, "welcome_link_url", None) or None,
        welcome_link_picurl=getattr(data, "welcome_link_picurl", None) or None,
        welcome_link_desc=getattr(data, "welcome_link_desc", None) or None,
        sop_enabled=bool(getattr(data, "sop_enabled", True)),
        sop_create_task=bool(getattr(data, "sop_create_task", True)),
        sop_follow_hours=max(1, min(int(getattr(data, "sop_follow_hours", None) or 24), 720)),
        sop_task_title=(getattr(data, "sop_task_title", None) or "") or "",
        is_active=bool(getattr(data, "is_active", True)),
        remark=getattr(data, "remark", None),
        sys_creator_id=getattr(getattr(request, "auth", None), "id", None),
    )
    if getattr(data, "sync_wecom", False):
        sync_contact_way_to_wecom(way)
    return way


def _unique_contact_way_field(field: str, base: str) -> str:
    """为 code / state 生成不冲突的副本值。"""
    base = (base or "way").strip() or "way"
    suffix = "_copy"
    candidate = (base[: max(1, 64 - len(suffix))] + suffix)[:64]
    n = 2
    while CrmWecomContactWay.objects.filter(**{field: candidate, "is_deleted": False}).exists():
        suffix = f"_copy{n}"
        candidate = (base[: max(1, 64 - len(suffix))] + suffix)[:64]
        n += 1
        if n > 999:
            raise HttpError(400, f"无法生成唯一{field}")
    return candidate


def copy_contact_way(request, way_id: str) -> CrmWecomContactWay:
    """复制活码配置（不含企微 config/二维码与统计计数）。"""
    src = get_object_or_404(CrmWecomContactWay, id=way_id, is_deleted=False)
    code = _unique_contact_way_field("code", src.code)
    state = _unique_contact_way_field("state", src.state or src.code)
    name = (src.name or "活码")[:120]
    if not name.endswith("（副本）"):
        name = f"{name}（副本）"[:128]

    way = CrmWecomContactWay.objects.create(
        name=name,
        code=code,
        state=state,
        qr_code=None,
        config_id=None,
        wecom_userids=list(src.wecom_userids or []),
        reception_strategy=src.reception_strategy or CrmWecomContactWay.RECEPTION_ASSIGNED,
        reception_daily_limit=src.reception_daily_limit,
        rr_cursor=0,
        reception_daily_stats={},
        owner_id=src.owner_id,
        lead_source=src.lead_source or "wecom",
        lead_tag=src.lead_tag,
        skip_verify=bool(src.skip_verify),
        welcome_enabled=bool(src.welcome_enabled),
        welcome_material_id=src.welcome_material_id,
        welcome_text=src.welcome_text or "",
        welcome_link_title=src.welcome_link_title,
        welcome_link_url=src.welcome_link_url,
        welcome_link_picurl=src.welcome_link_picurl,
        welcome_link_desc=src.welcome_link_desc,
        sop_enabled=bool(getattr(src, "sop_enabled", True)),
        sop_create_task=bool(getattr(src, "sop_create_task", True)),
        sop_follow_hours=int(getattr(src, "sop_follow_hours", None) or 24),
        sop_task_title=getattr(src, "sop_task_title", None) or "",
        is_active=True,
        lead_count=0,
        lost_count=0,
        last_lead_at=None,
        last_lost_at=None,
        remark=src.remark,
        sys_creator_id=getattr(getattr(request, "auth", None), "id", None),
    )
    return way


def batch_set_contact_way_active(request, ids: list, is_active: bool) -> dict:
    """批量启用 / 停用活码。"""
    clean_ids = [str(x).strip() for x in (ids or []) if str(x).strip()]
    if not clean_ids:
        raise HttpError(400, "请选择活码")
    qs = CrmWecomContactWay.objects.filter(id__in=clean_ids, is_deleted=False)
    updated = qs.update(
        is_active=bool(is_active),
        sys_modifier_id=getattr(getattr(request, "auth", None), "id", None),
        sys_update_datetime=timezone.now(),
    )
    return {"updated": int(updated), "is_active": bool(is_active), "ids": clean_ids}


def _norm_external_userid(value: str) -> str:
    uid = (value or "").strip()
    if not uid:
        raise HttpError(400, "external_userid 不能为空")
    if len(uid) > 128:
        raise HttpError(400, "external_userid 过长")
    return uid


def lookup_by_external_userid(external_userid: str) -> dict[str, Any]:
    """按 external_userid 查找已绑定档案 / 待转化线索。"""
    uid = _norm_external_userid(external_userid)
    profile = (
        CrmAccountProfile.objects.filter(wecom_external_userid=uid, is_deleted=False)
        .select_related("client", "owner")
        .first()
    )
    if profile:
        return {
            "bound": True,
            "external_userid": uid,
            "client_id": str(profile.client_id),
            "profile_id": str(profile.id),
            "client_name": profile.client.name if profile.client_id else None,
            "client_phone": profile.client.phone if profile.client_id else None,
            "owner_id": str(profile.owner_id) if profile.owner_id else None,
            "owner_name": (profile.owner.name or profile.owner.username) if profile.owner_id else None,
            "stage": profile.stage,
            "pool_status": profile.pool_status,
            "lead_id": None,
        }

    lead = (
        CrmLead.objects.filter(
            is_deleted=False,
            source="wecom",
            status="open",
            remark__contains=f"wecom:{uid}",
        )
        .order_by("-sys_create_datetime")
        .first()
    )
    return {
        "bound": False,
        "external_userid": uid,
        "client_id": None,
        "profile_id": None,
        "client_name": None,
        "client_phone": None,
        "owner_id": str(lead.owner_id) if lead and lead.owner_id else None,
        "owner_name": None,
        "stage": None,
        "pool_status": None,
        "lead_id": str(lead.id) if lead else None,
        "lead_name": lead.name if lead else None,
    }


@transaction.atomic
def bind_external_userid(
    request,
    *,
    client_id: str,
    external_userid: str,
    force: bool = False,
) -> CrmAccountProfile:
    """将企微 external_userid 绑定到 CRM 客户档案。"""
    uid = _norm_external_userid(external_userid)
    client = Client.objects.filter(id=client_id, is_deleted=False).first()
    if not client:
        raise HttpError(404, "客户不存在")

    existing = CrmAccountProfile.objects.filter(wecom_external_userid=uid, is_deleted=False).first()
    if existing and str(existing.client_id) != str(client.id):
        if not force:
            raise HttpError(400, f"该外部联系人已绑定客户 {existing.client.name}")
        existing.wecom_external_userid = None
        existing.sys_modifier_id = getattr(getattr(request, "auth", None), "id", None)
        existing.save(update_fields=["wecom_external_userid", "sys_modifier_id", "sys_update_datetime"])

    profile = CrmAccountProfile.objects.filter(client_id=client.id, is_deleted=False).first()
    creator_id = getattr(getattr(request, "auth", None), "id", None)
    if not profile:
        profile = CrmAccountProfile.objects.create(
            client_id=client.id,
            owner_id=creator_id,
            source="wecom",
            stage="prospect",
            pool_status="private",
            wecom_external_userid=uid,
            sys_creator_id=creator_id,
        )
    else:
        if not getattr(getattr(request, "auth", None), "is_superuser", False):
            if profile.owner_id and str(profile.owner_id) != str(creator_id):
                raise HttpError(403, "无权绑定该客户")
        profile.wecom_external_userid = uid
        if profile.source in ("manual", "other", None, ""):
            profile.source = "wecom"
        profile.sys_modifier_id = creator_id
        profile.save(
            update_fields=[
                "wecom_external_userid",
                "source",
                "sys_modifier_id",
                "sys_update_datetime",
            ]
        )
    return profile


@transaction.atomic
def unbind_external_userid(request, *, client_id: Optional[str] = None, external_userid: Optional[str] = None) -> dict:
    """解绑企微外部联系人。"""
    profile = None
    if client_id:
        profile = CrmAccountProfile.objects.filter(client_id=client_id, is_deleted=False).first()
    elif external_userid:
        uid = _norm_external_userid(external_userid)
        profile = CrmAccountProfile.objects.filter(wecom_external_userid=uid, is_deleted=False).first()
    if not profile:
        raise HttpError(404, "未找到绑定关系")

    creator_id = getattr(getattr(request, "auth", None), "id", None)
    if not getattr(getattr(request, "auth", None), "is_superuser", False):
        if profile.owner_id and str(profile.owner_id) != str(creator_id):
            raise HttpError(403, "无权解绑")

    old = profile.wecom_external_userid
    profile.wecom_external_userid = None
    profile.sys_modifier_id = creator_id
    profile.save(update_fields=["wecom_external_userid", "sys_modifier_id", "sys_update_datetime"])
    return {"client_id": str(profile.client_id), "unbound_external_userid": old}


def resolve_owner_by_wecom_userid(wecom_userid: Optional[str]) -> Optional[User]:
    if not wecom_userid:
        return None
    return User.objects.filter(wecom_userid=wecom_userid.strip(), is_deleted=False).first()


def handle_external_contact_event(request, payload: dict[str, Any]) -> dict[str, Any]:
    """企微客户联系事件入口：写事件日志后处理。"""
    from core.crm.crm_model import CrmWecomEventLog

    change_type = (payload.get("ChangeType") or payload.get("change_type") or "").strip()
    external_userid = (payload.get("ExternalUserID") or payload.get("external_userid") or "").strip()
    wecom_userid = (payload.get("UserID") or payload.get("userid") or "").strip()
    state = (payload.get("State") or payload.get("state") or "").strip() or None

    log = CrmWecomEventLog.objects.create(
        change_type=change_type or "unknown",
        external_userid=external_userid or None,
        wecom_userid=wecom_userid or None,
        state=state,
        payload=payload if isinstance(payload, dict) else {"raw": str(payload)},
        status="ok",
        sys_creator_id=getattr(getattr(request, "auth", None), "id", None),
    )
    try:
        result = _handle_external_contact_event_impl(request, payload)
        status = "ignored" if str(result.get("action", "")).startswith("ignored") else "ok"
        log.result = result
        log.status = status
        log.save(update_fields=["result", "status", "sys_update_datetime"])
        return result
    except Exception as exc:  # noqa: BLE001
        log.status = "error"
        log.error_message = str(exc)[:512]
        log.result = {"error": str(exc)}
        log.save(update_fields=["status", "error_message", "result", "sys_update_datetime"])
        raise


@transaction.atomic
def _handle_external_contact_event_impl(request, payload: dict[str, Any]) -> dict[str, Any]:
    """
    处理企微客户联系事件（MVP 可先由内部调用 / 网关转发）。

    支持 ChangeType:
    - add_external_contact / add_half_external_contact: 添加好友 → 绑定或建线索
    - edit_external_contact: 企微侧改客户资料/标签 → 回流 CRM tags（merge_add）
    - del_external_contact / del_follow_user: 标记流失（不解绑 external_userid，便于再加回）
    - 客户群 Event=change_external_chat（create/update/dismiss）→ 群同步
    """
    change_type = (payload.get("ChangeType") or payload.get("change_type") or "").strip()
    event_name = (payload.get("Event") or payload.get("event") or "").strip()
    chat_id = (payload.get("ChatId") or payload.get("chat_id") or "").strip()
    if event_name == "change_external_chat" or (chat_id and change_type in ("create", "update", "dismiss")):
        from core.crm.wecom_group_service import handle_group_chat_event

        return handle_group_chat_event(payload)

    external_userid = (payload.get("ExternalUserID") or payload.get("external_userid") or "").strip()
    wecom_userid = (payload.get("UserID") or payload.get("userid") or "").strip()
    welcome_code = (payload.get("WelcomeCode") or payload.get("welcome_code") or "").strip() or None
    name = (payload.get("Name") or payload.get("name") or "").strip() or "企微客户"
    phone = (payload.get("Phone") or payload.get("phone") or "").strip() or None
    state = (payload.get("State") or payload.get("state") or "").strip() or None

    if not external_userid:
        raise HttpError(400, "缺少 ExternalUserID")

    # 企微侧编辑客户（含打标签）→ 回流本地 tags，不回写企微，避免环路
    if change_type == "edit_external_contact":
        profile = (
            CrmAccountProfile.objects.filter(wecom_external_userid=external_userid, is_deleted=False)
            .select_related("client")
            .first()
        )
        if not profile:
            return {
                "action": "ignored_edit_unbound",
                "external_userid": external_userid,
            }
        if wecom_userid:
            _append_follow_userid(profile, wecom_userid)
        from core.crm.wecom_tag_service import sync_tags_from_wecom

        sync_result = sync_tags_from_wecom(profile, mode="merge_add")
        return {
            "action": "tags_synced_from_wecom",
            "client_id": str(profile.client_id),
            "profile_id": str(profile.id),
            "sync": sync_result,
        }

    contact_way = lookup_contact_way_by_state(state)
    owner = pick_reception_owner(contact_way, follow_userid=wecom_userid or None)
    fallback_owner_id = (
        owner.id
        if owner
        else (
            contact_way.owner_id
            if contact_way and contact_way.owner_id
            else getattr(getattr(request, "auth", None), "id", None)
        )
    )
    from core.crm.crm_assign_service import resolve_assign

    assign = resolve_assign(
        source=(contact_way.lead_source if contact_way else None) or "wecom",
        contact_way_code=contact_way.code if contact_way else None,
        lead_tag=contact_way.lead_tag if contact_way else None,
        fallback_owner_id=str(fallback_owner_id) if fallback_owner_id else None,
    )
    owner_id = assign.get("owner_id")
    assign_pool = assign.get("pool_status") or "private"

    def _after_add_success(result: dict[str, Any]) -> dict[str, Any]:
        # 计数在事务内；欢迎语 / 轮询改码 / SOP 放到 commit 后
        if contact_way and wecom_userid:
            _bump_reception_count(contact_way, wecom_userid)

        way_id = str(contact_way.id) if contact_way else None
        welcome_snapshot = welcome_code
        strategy = (contact_way.reception_strategy or "") if contact_way else ""
        lead_id = result.get("lead_id")
        profile_id = result.get("profile_id")
        creator_id = getattr(getattr(request, "auth", None), "id", None)

        # SOP 在事务内执行（写库），欢迎语仍 post_commit
        sop_result: dict[str, Any] = {"skipped": True, "reason": "no_contact_way"}
        if contact_way:
            lead_obj = (
                CrmLead.objects.filter(id=lead_id, is_deleted=False).first() if lead_id else None
            )
            profile_obj = (
                CrmAccountProfile.objects.filter(id=profile_id, is_deleted=False).first()
                if profile_id
                else None
            )
            try:
                sop_result = run_add_friend_sop(
                    contact_way=contact_way,
                    lead=lead_obj,
                    profile=profile_obj,
                    owner_id=str(owner_id) if owner_id else None,
                    creator_id=str(creator_id) if creator_id else None,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("add_friend sop failed: %s", exc)
                sop_result = {"ok": False, "error": str(exc)}
        result["sop"] = sop_result

        def _post_commit():
            way_obj = None
            if way_id:
                way_obj = CrmWecomContactWay.objects.filter(id=way_id, is_deleted=False).first()
            welcome_result = send_welcome_message(way_obj, welcome_snapshot)
            if way_obj and strategy == CrmWecomContactWay.RECEPTION_ROUND_ROBIN:
                advance_round_robin(way_obj, resync=True)
            result["welcome"] = welcome_result

        transaction.on_commit(_post_commit)
        result["welcome"] = {"queued": True}
        return result

    if change_type in ("del_external_contact", "del_follow_user"):
        profile = (
            CrmAccountProfile.objects.filter(wecom_external_userid=external_userid, is_deleted=False)
            .select_related("client")
            .first()
        )
        if profile:
            return _mark_profile_wecom_lost(
                request, profile, wecom_userid=wecom_userid, change_type=change_type
            )
        looked = lookup_by_external_userid(external_userid)
        return {"action": "ignored_delete_unbound", **looked}

    if change_type in ("add_external_contact", "add_half_external_contact", ""):
        existing = CrmAccountProfile.objects.filter(
            wecom_external_userid=external_userid, is_deleted=False
        ).first()
        if existing:
            _append_follow_userid(existing, wecom_userid)
            _apply_contact_way_to_profile(existing, contact_way)
            if existing.wecom_friend_status != "active" and not contact_way:
                existing.wecom_friend_status = "active"
                existing.wecom_lost_at = None
                existing.wecom_lost_by_userid = None
                tags = [t for t in (existing.tags or []) if t != "企微流失"]
                existing.tags = tags
                existing.save(
                    update_fields=[
                        "wecom_friend_status",
                        "wecom_lost_at",
                        "wecom_lost_by_userid",
                        "tags",
                        "sys_update_datetime",
                    ]
                )
            return _after_add_success(
                {
                    "action": "already_bound",
                    "client_id": str(existing.client_id),
                    "profile_id": str(existing.id),
                    "lead_id": None,
                    "contact_way_id": str(contact_way.id) if contact_way else None,
                    "contact_way_code": contact_way.code if contact_way else None,
                    "wecom_friend_status": existing.wecom_friend_status,
                }
            )

        if phone:
            client = Client.objects.filter(phone=phone, is_deleted=False).first()
            if client:
                profile = bind_external_userid(
                    request,
                    client_id=str(client.id),
                    external_userid=external_userid,
                    force=False,
                )
                if not profile.owner_id:
                    profile.owner_id = owner_id
                    profile.pool_status = assign_pool
                    if assign_pool == "public":
                        profile.pool_entered_at = timezone.now()
                    profile.save(
                        update_fields=[
                            "owner_id",
                            "pool_status",
                            "pool_entered_at",
                            "sys_update_datetime",
                        ]
                    )
                _append_follow_userid(profile, wecom_userid)
                _apply_contact_way_to_profile(profile, contact_way, bump_stats=True)
                _notify_wecom_ops(
                    "crm_wecom_new_friend",
                    recipient_id=str(profile.owner_id or owner_id) if (profile.owner_id or owner_id) else None,
                    title=f"企微新好友：{client.name}",
                    content="已按手机号自动绑定客户档案，请及时跟进。",
                    link_id=str(client.id),
                )
                return _after_add_success(
                    {
                        "action": "bound_by_phone",
                        "client_id": str(client.id),
                        "profile_id": str(profile.id),
                        "lead_id": None,
                        "contact_way_id": str(contact_way.id) if contact_way else None,
                        "contact_way_code": contact_way.code if contact_way else None,
                        "assign_rule_id": assign.get("rule_id"),
                        "pool_status": profile.pool_status,
                    }
                )

        remark_parts = [f"wecom:{external_userid}"]
        if wecom_userid:
            remark_parts.append(f"follow_userid:{wecom_userid}")
        if state:
            remark_parts.append(f"state:{state}")
        if contact_way:
            remark_parts.append(f"contact_way:{contact_way.code}")
            remark_parts.append(f"channel:{contact_way.name}")

        lead_name = name[:64]
        if contact_way and contact_way.name and name == "企微客户":
            lead_name = f"{contact_way.name}-新客户"[:64]

        lead = CrmLead.objects.create(
            name=lead_name,
            phone=phone,
            source=(contact_way.lead_source if contact_way else None) or "wecom",
            status="open",
            owner_id=owner_id,
            intent_category=(contact_way.lead_tag if contact_way else None),
            remark="; ".join(remark_parts),
            sys_creator_id=getattr(getattr(request, "auth", None), "id", None),
        )
        if contact_way:
            _bump_contact_way_stats(contact_way)
        _notify_wecom_ops(
            "crm_wecom_new_friend",
            recipient_id=str(lead.owner_id) if lead.owner_id else None,
            title=f"企微新线索：{lead.name}",
            content="新外部联系人未匹配客户，已创建线索，请尽快转化。",
            link_type="crm_lead",
            link_id=str(lead.id),
        )
        return _after_add_success(
            {
                "action": "lead_created",
                "client_id": None,
                "profile_id": None,
                "lead_id": str(lead.id),
                "contact_way_id": str(contact_way.id) if contact_way else None,
                "contact_way_code": contact_way.code if contact_way else None,
                "assign_rule_id": assign.get("rule_id"),
                "pool_status": assign_pool,
            }
        )

    return {"action": "ignored", "change_type": change_type, "external_userid": external_userid}


def _sidebar_materials() -> list[dict[str, Any]]:
    """侧边栏话术快捷插入：启用中的文本/链接/图片素材（文本可直接插入）。"""
    rows = list(
        CrmWecomMaterial.objects.filter(is_deleted=False, is_active=True)
        .order_by("-sys_create_datetime")
        .values(
            "id",
            "name",
            "msg_type",
            "text",
            "link_title",
            "link_url",
            "image_url",
        )[:40]
    )
    out: list[dict[str, Any]] = []
    for r in rows:
        msg_type = r.get("msg_type") or "text"
        insert_text = (r.get("text") or "").strip()
        if not insert_text and msg_type == "link":
            title = (r.get("link_title") or r.get("name") or "").strip()
            url = (r.get("link_url") or "").strip()
            insert_text = f"{title} {url}".strip() if title or url else ""
        elif not insert_text and msg_type == "image":
            insert_text = (r.get("image_url") or "").strip()
        out.append(
            {
                "id": str(r["id"]),
                "name": r.get("name") or "",
                "msg_type": msg_type,
                "insert_text": insert_text,
                "text": r.get("text") or "",
                "link_title": r.get("link_title"),
                "link_url": r.get("link_url"),
                "image_url": r.get("image_url"),
            }
        )
    return out


def get_sidebar_payload(request, external_userid: str) -> dict[str, Any]:
    """企微侧边栏 H5 摘要（C-16 + P1-4 画像/跟进/话术）。"""
    from core.crm.crm_model import CrmActivity, CrmOpportunity, CrmTicket
    from core.crm.crm_service import TICKET_OPEN_STATUSES

    materials = _sidebar_materials()
    stage_labels = dict(CrmAccountProfile.STAGE_CHOICES)
    source_labels = dict(CrmAccountProfile.SOURCE_CHOICES)
    pool_labels = dict(CrmAccountProfile.POOL_CHOICES)

    looked = lookup_by_external_userid(external_userid)
    if looked.get("bound") and looked.get("client_id"):
        profile = CrmAccountProfile.objects.filter(id=looked["profile_id"], is_deleted=False).first()
        user = getattr(request, "auth", None)
        if profile and user and not svc.user_can_access_profile(user, profile):
            raise HttpError(403, "无权查看该客户")
        overview = svc.build_customer_360(looked["client_id"])
        client_id = looked["client_id"]
        open_tickets = list(
            CrmTicket.objects.filter(
                is_deleted=False,
                client_id=client_id,
                status__in=list(TICKET_OPEN_STATUSES),
            )
            .order_by("-sys_create_datetime")
            .values("id", "ticket_no", "subject", "status", "ticket_type", "priority")[:8]
        )
        open_opps = list(
            CrmOpportunity.objects.filter(is_deleted=False, client_id=client_id, status="open")
            .order_by("-sys_create_datetime")
            .values("id", "name", "amount", "stage_id", "status")[:5]
        )
        recent_follow_qs = list(
            CrmActivity.objects.filter(
                is_deleted=False,
                related_type="client",
                related_id=client_id,
                activity_type__in=["follow", "visit", "task"],
            )
            .select_related("owner")
            .order_by("-sys_create_datetime")[:10]
        )
        recent_follows = [
            {
                "id": str(a.id),
                "activity_type": a.activity_type,
                "title": a.title,
                "content": a.content,
                "status": a.status,
                "channel": a.channel,
                "owner_name": (a.owner.name or a.owner.username) if a.owner_id else None,
                "sys_create_datetime": a.sys_create_datetime.isoformat() if a.sys_create_datetime else None,
            }
            for a in recent_follow_qs
        ]
        tickets = (overview.get("tickets") or [])[:5]
        timeline = (overview.get("timeline") or [])[:8]
        profile_data = overview.get("profile") or {}
        portrait = {
            "stage": getattr(profile, "stage", None),
            "stage_label": stage_labels.get(getattr(profile, "stage", None) or "", getattr(profile, "stage", None)),
            "source": getattr(profile, "source", None),
            "source_label": source_labels.get(getattr(profile, "source", None) or "", getattr(profile, "source", None)),
            "pool_status": getattr(profile, "pool_status", None),
            "pool_label": pool_labels.get(
                getattr(profile, "pool_status", None) or "", getattr(profile, "pool_status", None)
            ),
            "tags": list(getattr(profile, "tags", None) or [])[:20],
            "owner_name": profile_data.get("owner_name"),
            "remark": (getattr(profile, "remark", None) or "")[:200],
            "open_opp_count": len(open_opps),
            "open_ticket_count": len(open_tickets),
            "wecom_follow_userids": list(getattr(profile, "wecom_follow_userids", None) or [])[:10],
            "notify_preference": getattr(profile, "notify_preference", None),
        }
        return {
            "mode": "bound",
            "external_userid": looked["external_userid"],
            "client_id": looked["client_id"],
            "profile": overview.get("profile"),
            "portrait": portrait,
            "client": overview.get("client"),
            "pos_customer": overview.get("pos_customer"),
            "opportunities": open_opps or (overview.get("opportunities") or [])[:5],
            "tickets": tickets,
            "open_tickets": open_tickets,
            "open_ticket_count": len(open_tickets),
            "recent_follows": recent_follows,
            "timeline": timeline,
            "materials": materials,
            "wecom_friend_status": getattr(profile, "wecom_friend_status", None) or "active",
            "wecom_lost_at": profile.wecom_lost_at.isoformat() if profile and profile.wecom_lost_at else None,
            "wecom_contact_way_code": getattr(profile, "wecom_contact_way_code", None),
            "next_follow_at": profile.next_follow_at.isoformat() if profile and profile.next_follow_at else None,
            "last_follow_at": profile.last_follow_at.isoformat() if profile and profile.last_follow_at else None,
            "lead": None,
            "server_time": timezone.now().isoformat(),
        }

    lead = None
    if looked.get("lead_id"):
        lead_obj = CrmLead.objects.filter(id=looked["lead_id"], is_deleted=False).first()
        if lead_obj:
            lead = {
                "id": str(lead_obj.id),
                "name": lead_obj.name,
                "phone": lead_obj.phone,
                "status": lead_obj.status,
                "owner_id": str(lead_obj.owner_id) if lead_obj.owner_id else None,
                "remark": lead_obj.remark,
            }
    return {
        "mode": "unbound",
        "external_userid": looked["external_userid"],
        "client_id": None,
        "profile": None,
        "portrait": None,
        "client": None,
        "pos_customer": None,
        "opportunities": [],
        "tickets": [],
        "open_tickets": [],
        "open_ticket_count": 0,
        "recent_follows": [],
        "timeline": [],
        "materials": materials,
        "wecom_friend_status": None,
        "wecom_lost_at": None,
        "wecom_contact_way_code": None,
        "next_follow_at": None,
        "last_follow_at": None,
        "lead": lead,
        "server_time": timezone.now().isoformat(),
    }


def build_wecom_ops_summary(request, days: int = 30) -> dict[str, Any]:
    """企微运营看板：获客、绑定、流失、活码归因。"""
    from datetime import timedelta

    from django.db.models import Count

    days = max(1, min(int(days or 30), 365))
    since = timezone.now() - timedelta(days=days)
    user = getattr(request, "auth", None)
    is_admin = bool(user and getattr(user, "is_superuser", False))

    profile_qs = CrmAccountProfile.objects.filter(is_deleted=False)
    if not is_admin and user:
        profile_qs = profile_qs.filter(owner_id=user.id)

    bound_qs = profile_qs.filter(wecom_external_userid__isnull=False).exclude(wecom_external_userid="")
    lost_qs = bound_qs.filter(wecom_friend_status="lost")
    lost_period = lost_qs.filter(wecom_lost_at__gte=since)
    new_bound = bound_qs.filter(sys_create_datetime__gte=since)

    lead_qs = CrmLead.objects.filter(is_deleted=False, source="wecom")
    if not is_admin and user:
        lead_qs = lead_qs.filter(owner_id=user.id)
    new_leads = lead_qs.filter(sys_create_datetime__gte=since)
    converted_leads = new_leads.filter(status="converted")

    ways = list(
        CrmWecomContactWay.objects.filter(is_deleted=False)
        .order_by("-lead_count", "-sys_create_datetime")
        .values(
            "id",
            "name",
            "code",
            "state",
            "is_active",
            "lead_count",
            "lost_count",
            "last_lead_at",
            "last_lost_at",
            "lead_tag",
            "reception_strategy",
            "welcome_enabled",
        )[:50]
    )
    by_way_period = list(
        bound_qs.filter(sys_create_datetime__gte=since, wecom_contact_way_code__isnull=False)
        .exclude(wecom_contact_way_code="")
        .values("wecom_contact_way_code")
        .annotate(count=Count("id"))
        .order_by("-count")[:20]
    )
    period_bound_map = {
        str(row["wecom_contact_way_code"]): int(row["count"] or 0) for row in by_way_period
    }
    period_lost_map = {
        str(row["wecom_contact_way_code"]): int(row["count"] or 0)
        for row in lost_period.exclude(wecom_contact_way_code__isnull=True)
        .exclude(wecom_contact_way_code="")
        .values("wecom_contact_way_code")
        .annotate(count=Count("id"))
    }
    for w in ways:
        leads = int(w.get("lead_count") or 0)
        lost = int(w.get("lost_count") or 0)
        code = str(w.get("code") or "")
        w["id"] = str(w["id"])
        w["retain_rate"] = round(((leads - lost) / leads) * 100, 2) if leads else 0.0
        # 周期获客：档案上带渠道编码的新绑定数（与看板「周期新绑定」口径一致）
        w["period_leads"] = int(period_bound_map.get(code) or 0)
        w["period_lost"] = int(period_lost_map.get(code) or 0)
        if w.get("last_lead_at"):
            w["last_lead_at"] = w["last_lead_at"].isoformat()
        if w.get("last_lost_at"):
            w["last_lost_at"] = w["last_lost_at"].isoformat()

    recent_lost = []
    for p in (
        lost_period.select_related("client", "owner")
        .order_by("-wecom_lost_at")[:30]
    ):
        recent_lost.append(
            {
                "id": str(p.id),
                "client_id": str(p.client_id),
                "client_name": p.client.name if p.client_id else None,
                "owner_id": str(p.owner_id) if p.owner_id else None,
                "owner_name": (p.owner.name or p.owner.username) if p.owner_id else None,
                "wecom_lost_at": p.wecom_lost_at.isoformat() if p.wecom_lost_at else None,
                "wecom_lost_by_userid": p.wecom_lost_by_userid,
                "wecom_contact_way_code": p.wecom_contact_way_code,
                "stage": p.stage,
            }
        )

    return {
        "days": days,
        "since": since.isoformat(),
        "summary": {
            "bound_accounts": bound_qs.count(),
            "active_friends": bound_qs.filter(wecom_friend_status="active").count(),
            "lost_friends": lost_qs.count(),
            "lost_in_period": lost_period.count(),
            "new_bound_in_period": new_bound.count(),
            "new_leads_in_period": new_leads.count(),
            "converted_leads_in_period": converted_leads.count(),
            "lead_convert_rate": round(
                (converted_leads.count() / new_leads.count()) * 100, 2
            )
            if new_leads.count()
            else 0.0,
            "contact_way_active": CrmWecomContactWay.objects.filter(
                is_deleted=False, is_active=True
            ).count(),
        },
        "contact_ways": ways,
        "new_bound_by_way": by_way_period,
        "recent_lost": recent_lost,
    }
