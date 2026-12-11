"""API path helpers for permission matching and POS cashier bypass."""
from __future__ import annotations

import re

from django.urls import Resolver404, resolve

HTTP_METHOD_MAP = {
    "GET": 0,
    "POST": 1,
    "PUT": 2,
    "DELETE": 3,
    "PATCH": 4,
}

# POS 管理端资源（后台菜单权限控制）；其余 /api/pos/* 视为收银台接口，登录即可访问
_POS_ADMIN_API_PREFIXES = (
    "/api/pos/pos-store",
    "/api/pos/pos-stores",
    "/api/pos/pos-order",
    "/api/pos/pos-refund",
    "/api/pos/pos-payment",
    "/api/pos/pos-config",
    "/api/pos/pos-coupon",
    "/api/pos/day-close",
    "/api/pos/groupon/deal-map",
)


def is_pos_cashier_api(path: str) -> bool:
    """POS 收银台客户端接口（非后台管理 CRUD）。"""
    if not path.startswith("/api/pos/"):
        return False
    return not any(path.startswith(prefix) for prefix in _POS_ADMIN_API_PREFIXES)


def is_in_white_list(path: str, white_apis: list) -> bool:
    """Check path against whitelist patterns (supports ``*``)."""
    for api in white_apis:
        if "*" not in api:
            if path == api:
                return True
            continue

        if api.endswith("*") and not api.startswith("*"):
            prefix = api[:-1]
            if path.startswith(prefix):
                return True
        elif api.startswith("*") and not api.endswith("*"):
            suffix = api[1:]
            if path.endswith(suffix):
                return True
        elif "*" in api:
            parts = api.split("*")
            if len(parts) == 2:
                prefix, suffix = parts
                if path.startswith(prefix) and path.endswith(suffix):
                    return True
    return False


def get_db_style_route(path: str) -> str:
    """
    Resolve request path to the pattern stored in Permission.api_path.

    Example: ``/api/problem/<uuid>`` -> ``/api/problem/{problem_id}``
    """
    try:
        match = resolve(path)
        route = match.route
        db_route = re.sub(r"<(?:[^:>]+:)?([^>]+)>", r"{\1}", route)
        if not db_route.startswith("/"):
            db_route = "/" + db_route
        return db_route
    except Resolver404:
        return path
