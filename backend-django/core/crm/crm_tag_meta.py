#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""客户标签来源 meta：保护规则/活码标签不被企微对齐误删。"""
from __future__ import annotations

from typing import Any, Iterable, Optional

from django.utils import timezone

# origin 取值
ORIGIN_RULE = "rule"
ORIGIN_CHANNEL = "channel"
ORIGIN_MANUAL = "manual"
ORIGIN_WECOM = "wecom"
ORIGIN_UNKNOWN = "unknown"

# align_mapped 时不可被企微侧缺失而删除的来源
PROTECTED_ORIGINS = frozenset({ORIGIN_RULE, ORIGIN_CHANNEL})


def _now_iso() -> str:
    return timezone.now().isoformat()


def normalize_tag_meta(raw: Any) -> dict[str, dict[str, Any]]:
    """
    tag_meta 结构: { "高价值": {"origin": "rule", "updated_at": "..."}, ... }
    """
    if not isinstance(raw, dict):
        return {}
    out: dict[str, dict[str, Any]] = {}
    for k, v in raw.items():
        name = str(k).strip()
        if not name:
            continue
        if isinstance(v, dict):
            origin = str(v.get("origin") or ORIGIN_UNKNOWN).strip() or ORIGIN_UNKNOWN
            entry = {"origin": origin}
            if v.get("updated_at"):
                entry["updated_at"] = str(v["updated_at"])
            out[name] = entry
        elif isinstance(v, str) and v.strip():
            out[name] = {"origin": v.strip()}
    return out


def mark_tags_origin(
    meta: Any,
    names: Iterable[str],
    *,
    origin: str,
    overwrite: bool = True,
) -> dict[str, dict[str, Any]]:
    """给标签写入/更新来源。overwrite=False 时已有 origin 不覆盖。"""
    data = normalize_tag_meta(meta)
    origin_s = (origin or ORIGIN_UNKNOWN).strip() or ORIGIN_UNKNOWN
    now = _now_iso()
    for raw in names:
        name = str(raw).strip()
        if not name:
            continue
        if not overwrite and name in data and data[name].get("origin"):
            continue
        data[name] = {"origin": origin_s, "updated_at": now}
    return data


def clear_tags_origin(meta: Any, names: Iterable[str]) -> dict[str, dict[str, Any]]:
    data = normalize_tag_meta(meta)
    for raw in names:
        name = str(raw).strip()
        if name in data:
            del data[name]
    return data


def prune_tag_meta_to_tags(meta: Any, tags: Iterable[str]) -> dict[str, dict[str, Any]]:
    """meta 只保留仍在 tags 列表中的项。"""
    data = normalize_tag_meta(meta)
    keep = {str(t).strip() for t in tags if str(t).strip()}
    return {k: v for k, v in data.items() if k in keep}


def tag_origin(meta: Any, name: str) -> str:
    data = normalize_tag_meta(meta)
    entry = data.get(str(name).strip()) or {}
    return str(entry.get("origin") or ORIGIN_UNKNOWN)


def is_protected_tag(meta: Any, name: str) -> bool:
    return tag_origin(meta, name) in PROTECTED_ORIGINS


def apply_tags_with_meta(
    profile,
    *,
    tags: list[str],
    meta: Optional[dict] = None,
    save: bool = True,
    extra_fields: Optional[list[str]] = None,
) -> None:
    """写 tags + tag_meta（并 prune），可选 save。"""
    clean_tags = [str(t).strip() for t in tags if str(t).strip()]
    # 去重保序
    seen = set()
    uniq: list[str] = []
    for t in clean_tags:
        if t not in seen:
            seen.add(t)
            uniq.append(t)
    profile.tags = uniq
    profile.tag_meta = prune_tag_meta_to_tags(meta if meta is not None else profile.tag_meta, uniq)
    if save:
        fields = ["tags", "tag_meta", "sys_update_datetime"]
        if extra_fields:
            fields.extend(extra_fields)
        profile.save(update_fields=list(dict.fromkeys(fields)))
