#!/usr/bin/env python
# -*- coding: utf-8 -*-

from decimal import Decimal
from typing import Any, Optional

from ninja import Router, Schema

from .api_common import current_user_id, success
from .pos_model import PosSystemConfig
from .pos_service import PosSecondaryAuthService

router = Router()


def _normalize_level_points_rules(value: Any) -> list[dict]:
    if not isinstance(value, list):
        return []
    rules: list[dict] = []
    default_labels = {
        "normal": "普通会员",
        "silver": "银卡会员",
        "gold": "金卡会员",
        "platinum": "白金会员",
        "diamond": "钻石会员",
    }
    for item in value:
        if not isinstance(item, dict):
            continue
        level = str(item.get("level") or "").strip()
        if not level:
            continue
        label = str(item.get("label") or default_labels.get(level) or level).strip()
        try:
            ratio = float(item.get("ratio") or 1)
        except Exception:
            ratio = 1
        rules.append({"level": level, "label": label, "ratio": max(ratio, 0)})
    return rules


def _serialize_pos_config(config: PosSystemConfig) -> dict:
    walk_in = None
    if config.walk_in_client_id:
        walk_in = config.walk_in_client
    return {
        "id": str(config.id),
        "code": config.code,
        "name": config.name,
        "enable_member_discount": bool(config.enable_member_discount),
        "enable_coupon": bool(config.enable_coupon),
        "enable_points": bool(config.enable_points),
        "enable_refund": bool(config.enable_refund),
        "default_tax_rate": float(config.default_tax_rate or 0),
        "enable_inventory_check": bool(config.enable_inventory_check),
        "amount_per_point": float(config.amount_per_point or 1),
        "deduction_amount_per_point": float(config.deduction_amount_per_point or 1),
        "points_rounding_rule": config.points_rounding_rule or "floor",
        "enable_level_points_ratio": bool(config.enable_level_points_ratio),
        "level_points_rules": _normalize_level_points_rules(config.level_points_rules),
        "require_auth_price_change": bool(config.require_auth_price_change),
        "price_change_auth_min_diff": float(config.price_change_auth_min_diff or 0),
        "require_auth_large_refund": bool(config.require_auth_large_refund),
        "large_refund_auth_amount": float(config.large_refund_auth_amount or 0),
        "walk_in_client_id": str(config.walk_in_client_id) if config.walk_in_client_id else None,
        "walk_in_client_name": getattr(walk_in, "name", None) or None,
    }


class PosSystemConfigSchema(Schema):
    id: str
    code: str
    name: str
    enable_member_discount: bool
    enable_coupon: bool
    enable_points: bool
    enable_refund: bool
    default_tax_rate: float
    enable_inventory_check: bool
    amount_per_point: float
    deduction_amount_per_point: float
    points_rounding_rule: str
    enable_level_points_ratio: bool
    level_points_rules: list[dict]
    require_auth_price_change: bool = True
    price_change_auth_min_diff: float = 0.01
    require_auth_large_refund: bool = True
    large_refund_auth_amount: float = 100
    walk_in_client_id: Optional[str] = None
    walk_in_client_name: Optional[str] = None


class PosSystemConfigUpdateSchema(Schema):
    name: str = "POS Default Config"
    enable_member_discount: bool = True
    enable_coupon: bool = True
    enable_points: bool = True
    enable_refund: bool = True
    default_tax_rate: float = 0
    enable_inventory_check: bool = True
    amount_per_point: float = 1
    deduction_amount_per_point: float = 1
    points_rounding_rule: str = "floor"
    enable_level_points_ratio: bool = False
    level_points_rules: list[dict] = []
    require_auth_price_change: bool = True
    price_change_auth_min_diff: float = 0.01
    require_auth_large_refund: bool = True
    large_refund_auth_amount: float = 100
    walk_in_client_id: Optional[str] = None


@router.get("/erp/config", response=dict, summary="ERP config")
def get_erp_config(request):
    current_user_id(request)
    config = PosSystemConfig.get_solo()
    PosSystemConfig.ensure_walk_in_client()
    config.refresh_from_db()
    return success(
        {
            "pos_config": _serialize_pos_config(config),
            "payment_config": {
                "enable_cash": True,
                "enable_alipay": True,
                "enable_wechat": True,
                "enable_card": True,
                "enable_member_balance": True,
            },
        }
    )


@router.get("/pos-config", response=PosSystemConfigSchema, summary="Get POS system config")
def get_pos_system_config(request):
    current_user_id(request)
    PosSystemConfig.ensure_walk_in_client()
    return _serialize_pos_config(PosSystemConfig.get_solo())


@router.put("/pos-config", response=PosSystemConfigSchema, summary="Update POS system config")
def update_pos_system_config(request, data: PosSystemConfigUpdateSchema):
    user_id = current_user_id(request)
    config = PosSystemConfig.get_solo()
    payload = data.model_dump()

    config.name = (payload.get("name") or "POS Default Config").strip() or "POS Default Config"
    config.enable_member_discount = bool(payload.get("enable_member_discount"))
    config.enable_coupon = bool(payload.get("enable_coupon"))
    config.enable_points = bool(payload.get("enable_points"))
    config.enable_refund = bool(payload.get("enable_refund"))
    config.default_tax_rate = Decimal(str(payload.get("default_tax_rate") or 0))
    config.enable_inventory_check = bool(payload.get("enable_inventory_check"))
    config.amount_per_point = max(Decimal(str(payload.get("amount_per_point") or 1)), Decimal("0.01"))
    config.deduction_amount_per_point = max(Decimal(str(payload.get("deduction_amount_per_point") or 1)), Decimal("0.01"))
    config.points_rounding_rule = payload.get("points_rounding_rule") or "floor"
    config.enable_level_points_ratio = bool(payload.get("enable_level_points_ratio"))
    config.level_points_rules = _normalize_level_points_rules(payload.get("level_points_rules"))
    config.require_auth_price_change = bool(payload.get("require_auth_price_change"))
    config.price_change_auth_min_diff = max(Decimal(str(payload.get("price_change_auth_min_diff") or 0)), Decimal("0"))
    config.require_auth_large_refund = bool(payload.get("require_auth_large_refund"))
    config.large_refund_auth_amount = max(Decimal(str(payload.get("large_refund_auth_amount") or 0)), Decimal("0"))
    walk_in_client_id = payload.get("walk_in_client_id")
    if walk_in_client_id not in (None, "", 0, "0"):
        config.walk_in_client_id = str(walk_in_client_id)
    config.sys_modifier_id = user_id
    config.save()
    return _serialize_pos_config(config)


class SecondaryAuthVerifySchema(Schema):
    auth_account: Optional[str] = None
    manager_account: Optional[str] = None
    account: Optional[str] = None
    auth_password: Optional[str] = None
    manager_password: Optional[str] = None
    auth_code: Optional[str] = None
    password: Optional[str] = None


@router.post("/auth/verify", response=dict, summary="校验店长二次授权")
def verify_secondary_auth(request, data: SecondaryAuthVerifySchema):
    operator_id = current_user_id(request)
    payload = data.model_dump(exclude_none=True) if hasattr(data, "model_dump") else {}
    try:
        authorizer = PosSecondaryAuthService.verify_payload(payload)
    except ValueError as exc:
        return {"code": 400, "msg": str(exc), "data": None}
    PosSecondaryAuthService.log(
        action="verify",
        operator_id=operator_id,
        authorizer=authorizer,
        remark="manual verify",
    )
    return success(
        {
            "authorizer_id": str(authorizer.id),
            "authorizer": authorizer.username,
            "authorizer_name": authorizer.name or authorizer.username,
            "is_manager": True,
        },
        "authorized",
    )
