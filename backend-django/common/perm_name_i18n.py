# -*- coding: utf-8 -*-
"""Permission display-name localization for role UI (Accept-Language aware)."""
from __future__ import annotations

import re
from typing import Optional

# Exact English OpenAPI summaries → locale labels
_EXACT: dict[str, dict[str, str]] = {
    "Create warehouse": {"zh-CN": "创建仓库", "zh-TW": "建立倉庫"},
    "Delete warehouse": {"zh-CN": "删除仓库", "zh-TW": "刪除倉庫"},
    "Update warehouse": {"zh-CN": "更新仓库", "zh-TW": "更新倉庫"},
    "List all warehouses": {"zh-CN": "获取全部仓库", "zh-TW": "取得全部倉庫"},
    "Get warehouse detail": {"zh-CN": "获取仓库详情", "zh-TW": "取得倉庫詳情"},
    "List warehouses": {"zh-CN": "获取仓库列表", "zh-TW": "取得倉庫列表"},
    "Create client": {"zh-CN": "创建客户", "zh-TW": "建立客戶"},
    "Delete client": {"zh-CN": "删除客户", "zh-TW": "刪除客戶"},
    "Update client": {"zh-CN": "更新客户", "zh-TW": "更新客戶"},
    "List clients": {"zh-CN": "获取客户列表", "zh-TW": "取得客戶列表"},
    "List all clients": {"zh-CN": "获取全部客户", "zh-TW": "取得全部客戶"},
    "Client options": {"zh-CN": "客户选项", "zh-TW": "客戶選項"},
    "Get client detail": {"zh-CN": "获取客户详情", "zh-TW": "取得客戶詳情"},
    "Create supplier": {"zh-CN": "创建供应商", "zh-TW": "建立供應商"},
    "Delete supplier": {"zh-CN": "删除供应商", "zh-TW": "刪除供應商"},
    "Update supplier": {"zh-CN": "更新供应商", "zh-TW": "更新供應商"},
    "List suppliers": {"zh-CN": "获取供应商列表", "zh-TW": "取得供應商列表"},
    "List all suppliers": {"zh-CN": "获取全部供应商", "zh-TW": "取得全部供應商"},
    "Supplier options": {"zh-CN": "供应商选项", "zh-TW": "供應商選項"},
    "Get supplier detail": {"zh-CN": "获取供应商详情", "zh-TW": "取得供應商詳情"},
    "Create bank account": {"zh-CN": "创建银行账户", "zh-TW": "建立銀行帳戶"},
    "Delete bank account": {"zh-CN": "删除银行账户", "zh-TW": "刪除銀行帳戶"},
    "Update bank account": {"zh-CN": "更新银行账户", "zh-TW": "更新銀行帳戶"},
    "List bank accounts": {"zh-CN": "获取银行账户列表", "zh-TW": "取得銀行帳戶列表"},
    "Get bank account detail": {"zh-CN": "获取银行账户详情", "zh-TW": "取得銀行帳戶詳情"},
    "Create account": {"zh-CN": "创建结算账户", "zh-TW": "建立結算帳戶"},
    "Delete account": {"zh-CN": "删除结算账户", "zh-TW": "刪除結算帳戶"},
    "Update account": {"zh-CN": "更新结算账户", "zh-TW": "更新結算帳戶"},
    "List accounts": {"zh-CN": "获取结算账户列表", "zh-TW": "取得結算帳戶列表"},
    "Get account detail": {"zh-CN": "获取结算账户详情", "zh-TW": "取得結算帳戶詳情"},
    "List all accounts": {"zh-CN": "获取全部结算账户", "zh-TW": "取得全部結算帳戶"},
    "Account options": {"zh-CN": "结算账户选项", "zh-TW": "結算帳戶選項"},
    "Create charge item": {"zh-CN": "创建收支项目", "zh-TW": "建立收支項目"},
    "Delete charge item": {"zh-CN": "删除收支项目", "zh-TW": "刪除收支項目"},
    "Update charge item": {"zh-CN": "更新收支项目", "zh-TW": "更新收支項目"},
    "List charge items": {"zh-CN": "获取收支项目列表", "zh-TW": "取得收支項目列表"},
    "Get charge item detail": {"zh-CN": "获取收支项目详情", "zh-TW": "取得收支項目詳情"},
    "List all charge items": {"zh-CN": "获取全部收支项目", "zh-TW": "取得全部收支項目"},
    "Charge item options": {"zh-CN": "收支项目选项", "zh-TW": "收支項目選項"},
    "Generate document number": {"zh-CN": "生成单据编号", "zh-TW": "產生單據編號"},
    "Get POS system config": {"zh-CN": "获取收银系统配置", "zh-TW": "取得收銀系統配置"},
    "Update POS system config": {"zh-CN": "更新收银系统配置", "zh-TW": "更新收銀系統配置"},
    "Create POS order": {"zh-CN": "创建收银订单", "zh-TW": "建立收銀訂單"},
    "Cancel unpaid POS order": {"zh-CN": "取消未支付收银订单", "zh-TW": "取消未支付收銀訂單"},
    "Build and mock-print POS receipt": {"zh-CN": "打印收银小票", "zh-TW": "列印收銀小票"},
    "Create hang order": {"zh-CN": "创建挂单", "zh-TW": "建立掛單"},
    "Pickup hang order": {"zh-CN": "取回挂单", "zh-TW": "取回掛單"},
    "Hang order list": {"zh-CN": "挂单列表", "zh-TW": "掛單列表"},
    "Hang order detail": {"zh-CN": "挂单详情", "zh-TW": "掛單詳情"},
    "Delete hang order": {"zh-CN": "删除挂单", "zh-TW": "刪除掛單"},
    "Delete hang order alias": {"zh-CN": "删除挂单", "zh-TW": "刪除掛單"},
    "Update refund remark": {"zh-CN": "更新退款备注", "zh-TW": "更新退款備註"},
    "Payment methods": {"zh-CN": "支付方式", "zh-TW": "支付方式"},
    "Cashier coupon list": {"zh-CN": "收银优惠券列表", "zh-TW": "收銀優惠券列表"},
}

# Resource phrases (longer first) for pattern fallback
_RESOURCES: list[tuple[str, dict[str, str]]] = [
    ("charge items", {"zh-CN": "收支项目", "zh-TW": "收支項目"}),
    ("charge item", {"zh-CN": "收支项目", "zh-TW": "收支項目"}),
    ("bank accounts", {"zh-CN": "银行账户", "zh-TW": "銀行帳戶"}),
    ("bank account", {"zh-CN": "银行账户", "zh-TW": "銀行帳戶"}),
    ("warehouses", {"zh-CN": "仓库", "zh-TW": "倉庫"}),
    ("warehouse", {"zh-CN": "仓库", "zh-TW": "倉庫"}),
    ("suppliers", {"zh-CN": "供应商", "zh-TW": "供應商"}),
    ("supplier", {"zh-CN": "供应商", "zh-TW": "供應商"}),
    ("clients", {"zh-CN": "客户", "zh-TW": "客戶"}),
    ("client", {"zh-CN": "客户", "zh-TW": "客戶"}),
    ("accounts", {"zh-CN": "结算账户", "zh-TW": "結算帳戶"}),
    ("account", {"zh-CN": "结算账户", "zh-TW": "結算帳戶"}),
    ("document number", {"zh-CN": "单据编号", "zh-TW": "單據編號"}),
    ("hang order", {"zh-CN": "挂单", "zh-TW": "掛單"}),
    ("POS order", {"zh-CN": "收银订单", "zh-TW": "收銀訂單"}),
    ("POS system config", {"zh-CN": "收银系统配置", "zh-TW": "收銀系統配置"}),
    ("refund remark", {"zh-CN": "退款备注", "zh-TW": "退款備註"}),
]

_PATTERNS: list[tuple[re.Pattern[str], dict[str, str]]] = [
    (re.compile(r"^Create (.+)$", re.I), {"zh-CN": "创建{}", "zh-TW": "建立{}"}),
    (re.compile(r"^Update (.+)$", re.I), {"zh-CN": "更新{}", "zh-TW": "更新{}"}),
    (re.compile(r"^Delete (.+)$", re.I), {"zh-CN": "删除{}", "zh-TW": "刪除{}"}),
    (re.compile(r"^List all (.+)$", re.I), {"zh-CN": "获取全部{}", "zh-TW": "取得全部{}"}),
    (re.compile(r"^List (.+)$", re.I), {"zh-CN": "获取{}列表", "zh-TW": "取得{}列表"}),
    (re.compile(r"^Get (.+) detail$", re.I), {"zh-CN": "获取{}详情", "zh-TW": "取得{}詳情"}),
    (re.compile(r"^Get (.+)$", re.I), {"zh-CN": "获取{}", "zh-TW": "取得{}"}),
    (re.compile(r"^(.+) options$", re.I), {"zh-CN": "{}选项", "zh-TW": "{}選項"}),
    (re.compile(r"^Generate (.+)$", re.I), {"zh-CN": "生成{}", "zh-TW": "產生{}"}),
]


def normalize_locale(raw: Optional[str]) -> str:
    if not raw:
        return "zh-CN"
    first = raw.split(",")[0].strip()
    lower = first.lower().replace("_", "-")
    if lower.startswith("zh-tw") or lower.startswith("zh-hk") or lower == "zh-hant":
        return "zh-TW"
    if lower.startswith("en"):
        return "en-US"
    if lower.startswith("zh"):
        return "zh-CN"
    return first if first in ("zh-CN", "zh-TW", "en-US") else "zh-CN"


def _looks_english(text: str) -> bool:
    if not text:
        return False
    letters = sum(1 for c in text if ("A" <= c <= "Z") or ("a" <= c <= "z"))
    cjk = sum(1 for c in text if "\u4e00" <= c <= "\u9fff")
    return letters > 0 and letters >= cjk


def _resource_zh(resource: str, locale: str) -> str:
    key = resource.strip().lower()
    for eng, mapping in _RESOURCES:
        if key == eng or key.rstrip("s") == eng.rstrip("s"):
            return mapping.get(locale) or mapping.get("zh-CN") or resource
    # soft plural strip
    for eng, mapping in _RESOURCES:
        if key.startswith(eng) or eng.startswith(key):
            return mapping.get(locale) or mapping.get("zh-CN") or resource
    return resource


def localize_permission_name(name: Optional[str], locale: Optional[str] = None) -> str:
    """
    Localize permission display name for role UI.
    - en-US: keep original (usually English OpenAPI summary)
    - zh-CN / zh-TW: translate known English summaries; leave Chinese as-is
    """
    text = (name or "").strip()
    if not text:
        return ""
    loc = normalize_locale(locale)
    if loc == "en-US":
        return text
    if not _looks_english(text):
        # Already Chinese; for zh-TW leave as stored (mostly Simplified in DB)
        return text

    exact = _EXACT.get(text)
    if exact and loc in exact:
        return exact[loc]
    if exact and "zh-CN" in exact:
        return exact["zh-CN"]

    for pattern, templates in _PATTERNS:
        m = pattern.match(text)
        if not m:
            continue
        resource = _resource_zh(m.group(1), loc)
        tpl = templates.get(loc) or templates.get("zh-CN")
        if tpl:
            return tpl.format(resource)
    return text


def chinese_name_for_storage(name: Optional[str]) -> str:
    """Canonical zh-CN name for DB seed / backfill."""
    return localize_permission_name(name, "zh-CN")
