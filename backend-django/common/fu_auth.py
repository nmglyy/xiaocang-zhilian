#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
JWT 鉴权与权限校验（兼容入口）。

实现已拆到 ``common.auth`` 子包；业务代码可继续 ``from common.fu_auth import ...``。
"""

from common.auth import (
    HTTP_METHOD_MAP,
    ApiKey,
    BearerAuth,
    LoginAttemptProtection,
    TokenBlacklist,
    create_token,
    get_db_style_route,
    get_user_by_token,
    is_in_white_list,
    is_pos_cashier_api,
    verify_token,
)

__all__ = [
    "HTTP_METHOD_MAP",
    "ApiKey",
    "BearerAuth",
    "LoginAttemptProtection",
    "TokenBlacklist",
    "create_token",
    "get_db_style_route",
    "get_user_by_token",
    "is_in_white_list",
    "is_pos_cashier_api",
    "verify_token",
]
