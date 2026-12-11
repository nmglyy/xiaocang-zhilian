#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""CRM 新客分配规则（P1-5）。"""
from __future__ import annotations

from typing import Any, Optional

from django.db import transaction

from core.crm.crm_model import CrmAssignRule
from core.user.user_model import User


def _norm(v: Optional[str]) -> str:
    return (v or "").strip()


def _active_user_ids(raw) -> list[str]:
    ids: list[str] = []
    for x in raw or []:
        uid = str(x or "").strip()
        if uid and uid not in ids:
            ids.append(uid)
    if not ids:
        return []
    existing = set(
        str(x)
        for x in User.objects.filter(id__in=ids, is_active=True).values_list("id", flat=True)
    )
    return [uid for uid in ids if uid in existing]


@transaction.atomic
def resolve_assign(
    *,
    source: Optional[str] = None,
    contact_way_code: Optional[str] = None,
    lead_tag: Optional[str] = None,
    fallback_owner_id: Optional[str] = None,
) -> dict[str, Any]:
    """
    按优先级匹配第一条启用规则。
    无匹配时回退 fallback_owner_id，私海。
    """
    src = _norm(source)
    code = _norm(contact_way_code)
    tag = _norm(lead_tag)
    fallback = _norm(fallback_owner_id) or None

    rules = (
        CrmAssignRule.objects.select_for_update()
        .filter(is_deleted=False, is_active=True)
        .order_by("priority", "sys_create_datetime")
    )
    for rule in rules:
        if _norm(rule.match_source) and _norm(rule.match_source) != src:
            continue
        if _norm(rule.match_contact_way_code) and _norm(rule.match_contact_way_code) != code:
            continue
        if _norm(rule.match_lead_tag) and _norm(rule.match_lead_tag) != tag:
            continue

        strategy = (rule.strategy or CrmAssignRule.STRATEGY_FIXED).strip()
        if strategy == CrmAssignRule.STRATEGY_TO_PUBLIC:
            return {
                "matched": True,
                "rule_id": str(rule.id),
                "rule_name": rule.name,
                "strategy": strategy,
                "owner_id": None,
                "pool_status": "public",
            }

        user_ids = _active_user_ids(rule.assignee_user_ids)
        if strategy == CrmAssignRule.STRATEGY_ROUND_ROBIN:
            if not user_ids:
                return {
                    "matched": True,
                    "rule_id": str(rule.id),
                    "rule_name": rule.name,
                    "strategy": strategy,
                    "owner_id": fallback,
                    "pool_status": "private",
                    "warning": "round_robin_empty",
                }
            idx = int(rule.rr_cursor or 0) % len(user_ids)
            owner_id = user_ids[idx]
            rule.rr_cursor = (idx + 1) % len(user_ids)
            rule.save(update_fields=["rr_cursor", "sys_update_datetime"])
            return {
                "matched": True,
                "rule_id": str(rule.id),
                "rule_name": rule.name,
                "strategy": strategy,
                "owner_id": owner_id,
                "pool_status": "private",
            }

        # fixed
        owner_id = user_ids[0] if user_ids else fallback
        return {
            "matched": True,
            "rule_id": str(rule.id),
            "rule_name": rule.name,
            "strategy": CrmAssignRule.STRATEGY_FIXED,
            "owner_id": owner_id,
            "pool_status": "private",
        }

    return {
        "matched": False,
        "rule_id": None,
        "rule_name": None,
        "strategy": None,
        "owner_id": fallback,
        "pool_status": "private",
    }
