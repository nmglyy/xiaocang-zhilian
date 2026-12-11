#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""CRM 标签规则 / 分群 / POS 发券（C-20）。"""
from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Optional

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone
from ninja.errors import HttpError

from core.crm.crm_model import CrmAccountProfile, CrmSegment, CrmTagRule
from core.pos.pos_model import PosCoupon, PosCustomer


DEFAULT_TAG_RULES = [
    {
        "code": "dormant_60",
        "name": "60天无消费/跟进→沉睡",
        "rule_type": "dormant_days",
        "tag": "沉睡",
        "params": {"days": 60},
        "also_set_stage": "dormant",
        "remove_if_unmatched": False,
        "sort": 100,
    },
    {
        "code": "high_value_5k",
        "name": "累计消费≥5000→高价值",
        "rule_type": "min_consumption",
        "tag": "高价值",
        "params": {"min": 5000},
        "also_set_stage": None,
        "remove_if_unmatched": True,
        "sort": 90,
    },
    {
        "code": "loyal_5_orders",
        "name": "订单≥5→忠诚客户",
        "rule_type": "min_orders",
        "tag": "忠诚客户",
        "params": {"min": 5},
        "also_set_stage": None,
        "remove_if_unmatched": True,
        "sort": 80,
    },
    {
        "code": "high_aov_200",
        "name": "客单价≥200→高客单",
        "rule_type": "avg_order",
        "tag": "高客单",
        "params": {"min": 200},
        "also_set_stage": None,
        "remove_if_unmatched": True,
        "sort": 70,
    },
]


def ensure_default_tag_rules(request=None) -> list[CrmTagRule]:
    creator_id = getattr(getattr(request, "auth", None), "id", None)
    out = []
    for item in DEFAULT_TAG_RULES:
        rule, created = CrmTagRule.objects.get_or_create(
            code=item["code"],
            defaults={
                "name": item["name"],
                "rule_type": item["rule_type"],
                "tag": item["tag"],
                "params": item["params"],
                "also_set_stage": item.get("also_set_stage"),
                "remove_if_unmatched": item.get("remove_if_unmatched", False),
                "is_active": True,
                "sort": item.get("sort", 0),
                "sys_creator_id": creator_id,
            },
        )
        if created:
            pass
        out.append(rule)
    return out


def _pos_metrics(client_id: str) -> dict[str, Any]:
    pc = PosCustomer.objects.filter(client_id=client_id, is_deleted=False).first()
    if not pc:
        return {
            "total_consumption": Decimal("0"),
            "total_orders": 0,
            "last_purchase_date": None,
            "level": None,
            "avg_order": Decimal("0"),
        }
    orders = int(pc.total_orders or 0)
    consumption = Decimal(str(pc.total_consumption or 0))
    avg = (consumption / orders) if orders > 0 else Decimal("0")
    return {
        "total_consumption": consumption,
        "total_orders": orders,
        "last_purchase_date": pc.last_purchase_date,
        "level": pc.level,
        "avg_order": avg,
    }


def _dormant_anchor(profile: CrmAccountProfile, metrics: dict[str, Any]) -> Optional[datetime]:
    candidates = []
    if profile.last_follow_at:
        candidates.append(profile.last_follow_at)
    if metrics.get("last_purchase_date"):
        candidates.append(metrics["last_purchase_date"])
    if profile.sys_create_datetime:
        candidates.append(profile.sys_create_datetime)
    if not candidates:
        return None
    return max(candidates)


def evaluate_rule(profile: CrmAccountProfile, rule: CrmTagRule, metrics: dict[str, Any] | None = None) -> bool:
    metrics = metrics or _pos_metrics(str(profile.client_id))
    params = rule.params or {}
    rtype = rule.rule_type

    if rtype == "dormant_days":
        days = int(params.get("days") or 60)
        anchor = _dormant_anchor(profile, metrics)
        if not anchor:
            return True
        return anchor < timezone.now() - timedelta(days=days)

    if rtype == "min_orders":
        return metrics["total_orders"] >= int(params.get("min") or 0)

    if rtype == "min_consumption":
        return metrics["total_consumption"] >= Decimal(str(params.get("min") or 0))

    if rtype == "avg_order":
        return metrics["avg_order"] >= Decimal(str(params.get("min") or 0))

    if rtype == "stage":
        return profile.stage == (params.get("stage") or "")

    return False


def _normalize_tags(tags: Any) -> list[str]:
    if not tags:
        return []
    out = []
    for t in tags:
        s = str(t).strip()
        if s and s not in out:
            out.append(s)
    return out


def apply_tag_rules(
    *,
    dry_run: bool = False,
    limit: int = 5000,
    sync_wecom: bool = False,
    wecom_push_limit: int = 200,
) -> dict[str, Any]:
    """
    执行全部启用规则，回写 profile.tags（及可选 stage）。
    sync_wecom=True 时，将有映射且已绑企微的客户标签 diff 尽力 mark_tag（限制条数防超时）。
    """
    ensure_default_tag_rules()
    rules = list(
        CrmTagRule.objects.filter(is_deleted=False, is_active=True)
        .exclude(rule_type="manual_only")
        .order_by("-sort", "sys_create_datetime")
    )
    rule_tag_names = sorted(
        {(r.tag or "").strip() for r in rules if (r.tag or "").strip()}
    )
    from core.crm.wecom_tag_service import mapped_local_names, push_tag_jobs

    mapped = mapped_local_names()
    unmapped_rule_tags = [t for t in rule_tag_names if t not in mapped]

    qs = CrmAccountProfile.objects.filter(is_deleted=False).select_related("client")[:limit]
    tagged = 0
    removed = 0
    stage_changed = 0
    scanned = 0
    samples = []
    push_jobs: list[dict[str, Any]] = []
    unbound_for_push = 0

    with transaction.atomic():
        for profile in qs:
            scanned += 1
            metrics = _pos_metrics(str(profile.client_id))
            tags = _normalize_tags(profile.tags)
            original = list(tags)
            stage = profile.stage
            changed = False
            added_tags: list[str] = []
            removed_tags: list[str] = []

            for rule in rules:
                matched = evaluate_rule(profile, rule, metrics)
                tag = (rule.tag or "").strip()
                if not tag:
                    continue
                if matched:
                    if tag not in tags:
                        tags.append(tag)
                        tagged += 1
                        added_tags.append(tag)
                        changed = True
                    if rule.also_set_stage and rule.also_set_stage != stage:
                        stage = rule.also_set_stage
                        stage_changed += 1
                        changed = True
                elif rule.remove_if_unmatched and tag in tags:
                    tags = [t for t in tags if t != tag]
                    removed += 1
                    removed_tags.append(tag)
                    changed = True

            if changed and not dry_run:
                from core.crm.crm_tag_meta import (
                    ORIGIN_RULE,
                    apply_tags_with_meta,
                    clear_tags_origin,
                    mark_tags_origin,
                )

                meta = mark_tags_origin(profile.tag_meta, added_tags, origin=ORIGIN_RULE, overwrite=True)
                meta = clear_tags_origin(meta, removed_tags)
                profile.stage = stage
                apply_tags_with_meta(
                    profile,
                    tags=tags,
                    meta=meta,
                    save=True,
                    extra_fields=["stage"],
                )
                if sync_wecom and (added_tags or removed_tags):
                    if (profile.wecom_external_userid or "").strip():
                        # 只推有映射的，无映射的留给 unmapped_rule_tags 提示
                        add_m = [t for t in added_tags if t in mapped]
                        rem_m = [t for t in removed_tags if t in mapped]
                        if add_m or rem_m:
                            push_jobs.append(
                                {
                                    "profile_id": str(profile.id),
                                    "add": add_m,
                                    "remove": rem_m,
                                }
                            )
                    else:
                        unbound_for_push += 1
            if changed and len(samples) < 20:
                samples.append(
                    {
                        "client_id": str(profile.client_id),
                        "client_name": profile.client.name if profile.client_id else None,
                        "before": original,
                        "after": tags,
                        "stage": stage,
                        "added": added_tags,
                        "removed": removed_tags,
                    }
                )

    wecom_result: dict[str, Any] = {
        "enabled": bool(sync_wecom and not dry_run),
        "jobs": len(push_jobs),
        "unbound_profiles": unbound_for_push,
        "unmapped_rule_tags": unmapped_rule_tags,
    }
    if sync_wecom and not dry_run and push_jobs:
        wecom_result.update(
            push_tag_jobs(push_jobs, max_push=min(int(wecom_push_limit or 200), 1000))
        )

    return {
        "dry_run": dry_run,
        "sync_wecom": bool(sync_wecom),
        "scanned": scanned,
        "rules": len(rules),
        "tagged": tagged,
        "removed": removed,
        "stage_changed": stage_changed,
        "samples": samples,
        "unmapped_rule_tags": unmapped_rule_tags,
        "wecom": wecom_result,
    }


def apply_manual_tags(request, profile: CrmAccountProfile, *, add: list[str] | None = None, remove: list[str] | None = None) -> CrmAccountProfile:
    from core.crm.crm_tag_meta import (
        ORIGIN_MANUAL,
        apply_tags_with_meta,
        clear_tags_origin,
        mark_tags_origin,
    )

    tags = _normalize_tags(profile.tags)
    added: list[str] = []
    for t in add or []:
        s = str(t).strip()
        if s and s not in tags:
            tags.append(s)
            added.append(s)
    removed: list[str] = []
    if remove:
        rem = {str(t).strip() for t in remove}
        removed = [t for t in tags if t in rem]
        tags = [t for t in tags if t not in rem]
    meta = mark_tags_origin(profile.tag_meta, added, origin=ORIGIN_MANUAL, overwrite=True)
    meta = clear_tags_origin(meta, removed)
    profile.sys_modifier_id = getattr(getattr(request, "auth", None), "id", None)
    apply_tags_with_meta(
        profile,
        tags=tags,
        meta=meta,
        save=True,
        extra_fields=["sys_modifier_id"] if profile.sys_modifier_id else None,
    )
    if (added or removed) and (profile.wecom_external_userid or "").strip():
        from core.crm.wecom_tag_service import push_profile_tags_best_effort

        push_profile_tags_best_effort(profile, add_local=added, remove_local=removed)
    return profile


def query_segment_profiles(filters: dict[str, Any] | None = None) -> QuerySet:
    """按分群条件筛选 CrmAccountProfile（标签/POS 指标在内存再筛）。"""
    filters = filters or {}
    qs = CrmAccountProfile.objects.filter(is_deleted=False).select_related("client", "owner")

    stages = filters.get("stages") or []
    if stages:
        qs = qs.filter(stage__in=stages)

    pool_status = filters.get("pool_status")
    if pool_status:
        qs = qs.filter(pool_status=pool_status)

    return qs


def filter_segment_members(profiles: list[CrmAccountProfile], filters: dict[str, Any]) -> list[CrmAccountProfile]:
    tags_any = [str(t).strip() for t in (filters.get("tags_any") or []) if str(t).strip()]
    tags_all = [str(t).strip() for t in (filters.get("tags_all") or []) if str(t).strip()]
    min_consumption = filters.get("min_consumption")
    min_orders = filters.get("min_orders")
    dormant_days_gte = filters.get("dormant_days_gte")
    levels = filters.get("levels") or []
    max_members = int(filters.get("limit") or 500)

    need_pos = any(v is not None and v != "" for v in (min_consumption, min_orders, dormant_days_gte)) or bool(levels)
    out = []
    now = timezone.now()
    for profile in profiles:
        if len(out) >= max_members:
            break
        tags = _normalize_tags(profile.tags)
        if tags_all and not all(t in tags for t in tags_all):
            continue
        if tags_any and not any(t in tags for t in tags_any):
            continue

        metrics = _pos_metrics(str(profile.client_id)) if need_pos else None
        if need_pos and metrics is not None:
            if min_consumption is not None and min_consumption != "":
                if metrics["total_consumption"] < Decimal(str(min_consumption)):
                    continue
            if min_orders is not None and min_orders != "":
                if metrics["total_orders"] < int(min_orders):
                    continue
            if levels and metrics.get("level") not in levels:
                continue
            if dormant_days_gte is not None and dormant_days_gte != "":
                anchor = _dormant_anchor(profile, metrics)
                if not anchor or anchor >= now - timedelta(days=int(dormant_days_gte)):
                    continue
        out.append(profile)
    return out


def preview_segment(filters: dict[str, Any] | None = None, *, limit: int = 100) -> dict[str, Any]:
    filters = dict(filters or {})
    filters["limit"] = limit
    qs = query_segment_profiles(filters)
    prefetched = list(qs[: max(limit * 10, 500)])
    members = filter_segment_members(prefetched, filters)
    items = []
    for p in members[:limit]:
        metrics = _pos_metrics(str(p.client_id))
        items.append(
            {
                "profile_id": str(p.id),
                "client_id": str(p.client_id),
                "client_name": p.client.name if p.client_id else None,
                "client_phone": p.client.phone if p.client_id else None,
                "stage": p.stage,
                "tags": p.tags or [],
                "owner_name": (p.owner.name or p.owner.username) if p.owner_id else None,
                "total_consumption": metrics["total_consumption"],
                "total_orders": metrics["total_orders"],
                "level": metrics["level"],
            }
        )
    return {"count": len(items), "items": items, "truncated": len(prefetched) >= max(limit * 10, 500)}


def preview_segment_by_id(segment_id: str, *, limit: int = 100) -> dict[str, Any]:
    segment = CrmSegment.objects.filter(id=segment_id, is_deleted=False).first()
    if not segment:
        raise HttpError(404, "分群不存在")
    result = preview_segment(segment.filters, limit=limit)
    segment.last_run_at = timezone.now()
    segment.last_member_count = result["count"]
    segment.save(update_fields=["last_run_at", "last_member_count", "sys_update_datetime"])
    result["segment_id"] = str(segment.id)
    result["segment_name"] = segment.name
    return result


def issue_coupons_to_clients(
    request,
    *,
    client_ids: list[str],
    name: str,
    coupon_type: str = "cash",
    discount_value: Decimal | float | int,
    min_amount: Decimal | float | int = 0,
    start_date: datetime,
    end_date: datetime,
    max_usage: int = 1,
) -> dict[str, Any]:
    """复用 POS 批量发券逻辑（直接写 PosCoupon，不改库存）。"""
    ids = [str(c) for c in client_ids if c]
    if not ids:
        raise HttpError(400, "没有可发券的客户")
    if not name:
        raise HttpError(400, "请填写优惠券名称")
    if start_date >= end_date:
        raise HttpError(400, "有效期结束时间必须晚于开始时间")

    creator_id = getattr(getattr(request, "auth", None), "id", None)
    created = []
    for cid in ids:
        coupon = PosCoupon.objects.create(
            name=name,
            coupon_type=coupon_type or "cash",
            discount_value=Decimal(str(discount_value)),
            min_amount=Decimal(str(min_amount or 0)),
            client_id=cid,
            start_date=start_date,
            end_date=end_date,
            max_usage=int(max_usage or 1),
            is_active=True,
            sys_creator_id=creator_id,
        )
        created.append(str(coupon.id))
    return {"count": len(created), "ids": created, "client_ids": ids}


def issue_segment_coupons(request, segment_id: str, coupon_payload: dict[str, Any], *, limit: int = 500) -> dict[str, Any]:
    preview = preview_segment_by_id(segment_id, limit=limit)
    client_ids = [i["client_id"] for i in preview["items"] if i.get("client_id")]
    result = issue_coupons_to_clients(
        request,
        client_ids=client_ids,
        name=coupon_payload.get("name") or "",
        coupon_type=coupon_payload.get("coupon_type") or "cash",
        discount_value=coupon_payload.get("discount_value") or 0,
        min_amount=coupon_payload.get("min_amount") or 0,
        start_date=coupon_payload["start_date"],
        end_date=coupon_payload["end_date"],
        max_usage=coupon_payload.get("max_usage") or 1,
    )
    result["segment_id"] = segment_id
    result["member_count"] = preview["count"]
    return result
