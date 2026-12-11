#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""企微企业客户标签：拉取、本地映射、回写 mark_tag（P1-1）。"""
from __future__ import annotations

import logging
from typing import Any, Optional

import requests
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja.errors import HttpError

from core.crm.crm_model import CrmAccountProfile, CrmWecomCorpTag
from core.crm.wecom_contact_service import _wecom_customer_token

logger = logging.getLogger("django")


def pull_corp_tags(request=None) -> dict[str, Any]:
    """从企微拉取企业标签组，upsert 到 CrmWecomCorpTag。"""
    token = _wecom_customer_token()
    url = f"https://qyapi.weixin.qq.com/cgi-bin/externalcontact/get_corp_tag_list?access_token={token}"
    try:
        resp = requests.post(url, json={}, timeout=20)
        data = resp.json()
    except Exception as exc:
        raise HttpError(400, f"拉取企微标签失败: {exc}") from exc
    if int(data.get("errcode") or 0) != 0:
        raise HttpError(400, f"企微标签接口失败: {data.get('errmsg') or data}")

    now = timezone.now()
    creator_id = getattr(getattr(request, "auth", None), "id", None)
    seen_ids: set[str] = set()
    created = 0
    updated = 0
    for group in data.get("tag_group") or []:
        if group.get("deleted"):
            continue
        group_id = str(group.get("group_id") or "").strip()
        group_name = str(group.get("group_name") or "").strip()
        for tag in group.get("tag") or []:
            if tag.get("deleted"):
                continue
            tag_id = str(tag.get("id") or "").strip()
            tag_name = str(tag.get("name") or "").strip()
            if not tag_id or not tag_name:
                continue
            seen_ids.add(tag_id)
            order = int(tag.get("order") or 0)
            obj = CrmWecomCorpTag.objects.filter(wecom_tag_id=tag_id, is_deleted=False).first()
            if obj:
                fields = ["wecom_group_id", "wecom_group_name", "wecom_tag_name", "order", "is_active", "last_synced_at"]
                obj.wecom_group_id = group_id
                obj.wecom_group_name = group_name
                obj.wecom_tag_name = tag_name
                obj.order = order
                obj.is_active = True
                obj.last_synced_at = now
                if not (obj.local_name or "").strip():
                    obj.local_name = tag_name[:64]
                    fields.append("local_name")
                obj.save(update_fields=fields)
                updated += 1
            else:
                CrmWecomCorpTag.objects.create(
                    wecom_group_id=group_id,
                    wecom_group_name=group_name,
                    wecom_tag_id=tag_id,
                    wecom_tag_name=tag_name,
                    local_name=tag_name[:64],
                    order=order,
                    is_active=True,
                    last_synced_at=now,
                    sys_creator_id=creator_id,
                )
                created += 1

    # 本次未出现的标签标记停用（不删，避免历史映射丢失）
    deactivated = 0
    if seen_ids:
        deactivated = (
            CrmWecomCorpTag.objects.filter(is_deleted=False, is_active=True)
            .exclude(wecom_tag_id__in=seen_ids)
            .update(is_active=False, sys_update_datetime=now)
        )

    return {
        "created": created,
        "updated": updated,
        "deactivated": int(deactivated),
        "total_active": CrmWecomCorpTag.objects.filter(is_deleted=False, is_active=True).count(),
    }


def update_tag_mapping(tag_id: str, *, local_name: str | None = None, is_active: bool | None = None, remark: str | None = None):
    obj = get_object_or_404(CrmWecomCorpTag, id=tag_id, is_deleted=False)
    fields = ["sys_update_datetime"]
    if local_name is not None:
        name = (local_name or "").strip()
        if not name:
            raise HttpError(400, "本地标签名不能为空")
        obj.local_name = name[:64]
        fields.append("local_name")
    if is_active is not None:
        obj.is_active = bool(is_active)
        fields.append("is_active")
    if remark is not None:
        obj.remark = (remark or None)
        fields.append("remark")
    obj.save(update_fields=fields)
    return obj


def _resolve_tag_ids_by_local_names(names: list[str]) -> list[str]:
    clean = [str(n).strip() for n in names if str(n).strip()]
    if not clean:
        return []
    qs = CrmWecomCorpTag.objects.filter(
        is_deleted=False, is_active=True, local_name__in=clean
    ).values_list("wecom_tag_id", flat=True)
    return list(qs)


def _pick_follow_userid(profile: CrmAccountProfile, prefer: str | None = None) -> Optional[str]:
    if prefer and str(prefer).strip():
        return str(prefer).strip()
    follows = profile.wecom_follow_userids or []
    if isinstance(follows, str):
        follows = [x.strip() for x in follows.replace("，", ",").split(",") if x.strip()]
    for uid in follows:
        if str(uid).strip():
            return str(uid).strip()
    return None


def mark_tags_on_wecom(
    profile: CrmAccountProfile,
    *,
    add_local: list[str] | None = None,
    remove_local: list[str] | None = None,
    follow_userid: str | None = None,
) -> dict[str, Any]:
    """按本地标签名解析企微 tag_id 并 mark_tag。失败不抛，返回结果供前端提示。"""
    external = (profile.wecom_external_userid or "").strip()
    if not external:
        return {"skipped": True, "reason": "未绑定企微外部联系人"}

    add_ids = _resolve_tag_ids_by_local_names(add_local or [])
    remove_ids = _resolve_tag_ids_by_local_names(remove_local or [])
    if not add_ids and not remove_ids:
        return {
            "skipped": True,
            "reason": "无可映射的企微标签（请先拉取并配置本地名称）",
            "add_local": add_local or [],
            "remove_local": remove_local or [],
        }

    userid = _pick_follow_userid(profile, prefer=follow_userid)
    if not userid:
        return {"skipped": True, "reason": "缺少跟进员工 userid，无法回写企微标签"}

    try:
        token = _wecom_customer_token()
    except HttpError as exc:
        return {"skipped": True, "reason": str(exc)}

    url = f"https://qyapi.weixin.qq.com/cgi-bin/externalcontact/mark_tag?access_token={token}"
    payload = {
        "userid": userid,
        "external_userid": external,
        "add_tag": add_ids,
        "remove_tag": remove_ids,
    }
    try:
        resp = requests.post(url, json=payload, timeout=15)
        data = resp.json()
    except Exception as exc:
        logger.warning("mark_tag request failed: %s", exc)
        return {"ok": False, "error": str(exc)}

    if int(data.get("errcode") or 0) != 0:
        logger.warning("mark_tag failed: %s", data)
        return {"ok": False, "error": data.get("errmsg") or str(data), "errcode": data.get("errcode")}

    return {
        "ok": True,
        "userid": userid,
        "external_userid": external,
        "add_tag": add_ids,
        "remove_tag": remove_ids,
    }


def push_profile_tags_best_effort(
    profile: CrmAccountProfile,
    *,
    add_local: list[str] | None = None,
    remove_local: list[str] | None = None,
    follow_userid: str | None = None,
) -> dict[str, Any]:
    """本地打标后尽力回写企微，异常只记日志。"""
    try:
        result = mark_tags_on_wecom(
            profile,
            add_local=add_local,
            remove_local=remove_local,
            follow_userid=follow_userid,
        )
        if result.get("ok"):
            logger.info("wecom mark_tag ok profile=%s %s", profile.id, result)
        elif not result.get("skipped"):
            logger.warning("wecom mark_tag fail profile=%s %s", profile.id, result)
        return result
    except Exception as exc:
        logger.warning("wecom mark_tag exception profile=%s: %s", profile.id, exc)
        return {"ok": False, "error": str(exc)}


def mapped_local_names() -> set[str]:
    """启用中的本地映射名集合。"""
    names = CrmWecomCorpTag.objects.filter(is_deleted=False, is_active=True).values_list(
        "local_name", flat=True
    )
    return {str(n).strip() for n in names if str(n).strip()}


def _tag_id_to_local_map() -> dict[str, str]:
    rows = CrmWecomCorpTag.objects.filter(is_deleted=False, is_active=True).values_list(
        "wecom_tag_id", "local_name"
    )
    out: dict[str, str] = {}
    for tid, local in rows:
        tid_s = str(tid or "").strip()
        local_s = str(local or "").strip()
        if tid_s and local_s:
            out[tid_s] = local_s
    return out


def fetch_wecom_follow_tag_ids(external_userid: str) -> dict[str, Any]:
    """
    拉取外部联系人详情，汇总所有跟进人身上的企业标签 tag_id。
    返回 {"ok": True, "tag_ids": [...], "follow_userids": [...]} 或跳过/失败结构。
    """
    external = (external_userid or "").strip()
    if not external:
        return {"skipped": True, "reason": "缺少 external_userid"}

    try:
        token = _wecom_customer_token()
    except HttpError as exc:
        return {"skipped": True, "reason": str(exc)}

    url = f"https://qyapi.weixin.qq.com/cgi-bin/externalcontact/get?access_token={token}"
    try:
        resp = requests.post(url, json={"external_userid": external}, timeout=15)
        data = resp.json() if resp is not None else {}
    except Exception as exc:
        logger.warning("externalcontact/get failed: %s", exc)
        return {"ok": False, "error": str(exc)}

    if int(data.get("errcode") or 0) != 0:
        return {
            "ok": False,
            "error": data.get("errmsg") or str(data),
            "errcode": data.get("errcode"),
        }

    tag_ids: list[str] = []
    follow_userids: list[str] = []
    for fu in data.get("follow_user") or []:
        uid = str(fu.get("userid") or "").strip()
        if uid and uid not in follow_userids:
            follow_userids.append(uid)
        for tag in fu.get("tags") or []:
            # type=1 企业标签；兼容无 type 字段
            ttype = tag.get("type")
            if ttype is not None and int(ttype) not in (1,):
                continue
            tid = str(tag.get("tag_id") or "").strip()
            if tid and tid not in tag_ids:
                tag_ids.append(tid)
    return {
        "ok": True,
        "tag_ids": tag_ids,
        "follow_userids": follow_userids,
        "external_userid": external,
    }


def sync_tags_from_wecom(
    profile: CrmAccountProfile,
    *,
    mode: str = "merge_add",
) -> dict[str, Any]:
    """
    企微客户标签 → CRM profile.tags。

    mode:
      - merge_add: 只把可映射的企微标签并入本地（默认，回调用，避免误删规则标签）
      - align_mapped: 可映射集合与企微对齐；无映射本地标签保留；
        origin=rule/channel 的标签即使企微没有也不删（P2 保护）
    入站写库不回写企微，避免环路。
    """
    from core.crm.crm_tag_meta import (
        ORIGIN_WECOM,
        apply_tags_with_meta,
        is_protected_tag,
        mark_tags_origin,
        normalize_tag_meta,
    )

    external = (profile.wecom_external_userid or "").strip()
    if not external:
        return {"skipped": True, "reason": "未绑定企微外部联系人", "profile_id": str(profile.id)}

    fetched = fetch_wecom_follow_tag_ids(external)
    if fetched.get("skipped") or not fetched.get("ok"):
        return {**fetched, "profile_id": str(profile.id)}

    id_to_local = _tag_id_to_local_map()
    wecom_locals = []
    for tid in fetched.get("tag_ids") or []:
        name = id_to_local.get(tid)
        if name and name not in wecom_locals:
            wecom_locals.append(name)

    mapped = set(id_to_local.values())
    current = [str(t).strip() for t in (profile.tags or []) if str(t).strip()]
    meta = normalize_tag_meta(getattr(profile, "tag_meta", None))
    crm_only = [t for t in current if t not in mapped]
    mode_norm = (mode or "merge_add").strip().lower()
    protected_kept: list[str] = []
    if mode_norm == "align_mapped":
        # 映射标签里：企微有的 + 受保护来源（rule/channel）即使企微没有也保留
        kept_mapped = list(wecom_locals)
        for t in current:
            if t not in mapped:
                continue
            if t in wecom_locals:
                continue
            if is_protected_tag(meta, t):
                protected_kept.append(t)
                kept_mapped.append(t)
        new_tags = list(dict.fromkeys(crm_only + kept_mapped))
    else:
        # merge_add
        new_tags = list(dict.fromkeys(current + wecom_locals))

    added = [t for t in new_tags if t not in current]
    removed = [t for t in current if t not in new_tags]
    changed = bool(added or removed)

    # 补全跟进人
    follows = list(profile.wecom_follow_userids or [])
    follow_changed = False
    for uid in fetched.get("follow_userids") or []:
        if uid not in follows:
            follows.append(uid)
            follow_changed = True

    now = timezone.now()
    if changed or follow_changed:
        fields = ["wecom_tags_synced_at", "sys_update_datetime"]
        profile.wecom_tags_synced_at = now
        if follow_changed:
            profile.wecom_follow_userids = follows
            fields.append("wecom_follow_userids")
        if changed:
            # 新增的企微标签标记 origin=wecom（不覆盖已有 rule/channel/manual）
            meta = mark_tags_origin(meta, added, origin=ORIGIN_WECOM, overwrite=False)
            # 从企微并入但本来就在列表里的，若无 origin 也记 wecom
            for t in wecom_locals:
                if t in new_tags and t not in meta:
                    meta = mark_tags_origin(meta, [t], origin=ORIGIN_WECOM, overwrite=False)
            apply_tags_with_meta(profile, tags=new_tags, meta=meta, save=False)
            fields.extend(["tags", "tag_meta"])
        profile.save(update_fields=list(dict.fromkeys(fields)))
    else:
        profile.wecom_tags_synced_at = now
        profile.save(update_fields=["wecom_tags_synced_at", "sys_update_datetime"])

    return {
        "ok": True,
        "profile_id": str(profile.id),
        "mode": mode_norm,
        "changed": changed,
        "before": current,
        "after": new_tags if changed else current,
        "added": added,
        "removed": removed,
        "protected_kept": protected_kept,
        "wecom_locals": wecom_locals,
        "unmapped_wecom_tag_ids": [
            tid for tid in (fetched.get("tag_ids") or []) if tid not in id_to_local
        ],
    }


def compensate_tags_from_wecom(
    *,
    mode: str = "merge_add",
    limit: int = 200,
    stale_hours: int = 24,
    only_stale: bool = True,
) -> dict[str, Any]:
    """
    定时补偿：对已绑企微的客户批量从企微拉标签。
    only_stale=True 时优先从未同步或超过 stale_hours 的档案。
    """
    from datetime import timedelta

    from django.db.models import Q

    qs = CrmAccountProfile.objects.filter(
        is_deleted=False,
        wecom_external_userid__isnull=False,
    ).exclude(wecom_external_userid="")
    if only_stale:
        cutoff = timezone.now() - timedelta(hours=max(1, int(stale_hours or 24)))
        qs = qs.filter(Q(wecom_tags_synced_at__isnull=True) | Q(wecom_tags_synced_at__lt=cutoff))
    qs = qs.order_by("wecom_tags_synced_at", "sys_create_datetime")[: max(1, min(int(limit or 200), 1000))]

    stats = {
        "mode": (mode or "merge_add").strip().lower(),
        "scanned": 0,
        "ok": 0,
        "changed": 0,
        "skipped": 0,
        "failed": 0,
        "samples": [],
    }
    for profile in qs:
        stats["scanned"] += 1
        try:
            result = sync_tags_from_wecom(profile, mode=stats["mode"])
        except Exception as exc:  # noqa: BLE001
            stats["failed"] += 1
            logger.warning("compensate sync tags fail profile=%s: %s", profile.id, exc)
            continue
        if result.get("skipped") or not result.get("ok"):
            stats["skipped"] += 1
        else:
            stats["ok"] += 1
            if result.get("changed"):
                stats["changed"] += 1
        if len(stats["samples"]) < 20:
            stats["samples"].append(
                {
                    "profile_id": str(profile.id),
                    "changed": result.get("changed"),
                    "added": result.get("added"),
                    "removed": result.get("removed"),
                    "protected_kept": result.get("protected_kept"),
                    "skipped": result.get("skipped"),
                    "reason": result.get("reason") or result.get("error"),
                }
            )
    return stats


def push_tag_jobs(
    jobs: list[dict[str, Any]],
    *,
    max_push: int = 200,
) -> dict[str, Any]:
    """
    批量回写企微。jobs 项: {profile_id, add, remove}
    超出 max_push 的记为 truncated。
    """
    stats = {
        "jobs": len(jobs),
        "pushed": 0,
        "skipped": 0,
        "failed": 0,
        "truncated": 0,
        "samples": [],
    }
    if not jobs:
        return stats

    to_run = jobs[: max(0, int(max_push))]
    stats["truncated"] = max(0, len(jobs) - len(to_run))
    profile_ids = [str(j.get("profile_id")) for j in to_run if j.get("profile_id")]
    profiles = {
        str(p.id): p
        for p in CrmAccountProfile.objects.filter(id__in=profile_ids, is_deleted=False)
    }

    for job in to_run:
        pid = str(job.get("profile_id") or "")
        profile = profiles.get(pid)
        if not profile:
            stats["skipped"] += 1
            continue
        result = push_profile_tags_best_effort(
            profile,
            add_local=list(job.get("add") or []),
            remove_local=list(job.get("remove") or []),
        )
        if result.get("ok"):
            stats["pushed"] += 1
        elif result.get("skipped"):
            stats["skipped"] += 1
        else:
            stats["failed"] += 1
        if len(stats["samples"]) < 15:
            stats["samples"].append(
                {
                    "profile_id": pid,
                    "add": job.get("add") or [],
                    "remove": job.get("remove") or [],
                    "result": {
                        k: result.get(k)
                        for k in ("ok", "skipped", "reason", "error", "errcode")
                        if k in result
                    },
                }
            )
    return stats
