# -*- coding: utf-8 -*-
"""S106：应用 token 鉴权。参照 PortalBearerAuth（S69）的专用 Bearer 模式。

与门户的差异：门户 token 是**子账号的用户 token**（有 id），本鉴权的
token 是**应用 token**（kind='app'，无 id）——普通 BearerAuth 解析不出
用户，业务 API 天然 401；本鉴权只放行 /api/appauth/*，双向隔离。
"""
from __future__ import annotations

from ninja.errors import HttpError
from ninja.security import HttpBearer

from common.auth.jwt_utils import verify_token


class AppBearerAuth(HttpBearer):
    """仅允许有效的应用 token 访问 /api/appauth/* 读取端点。"""

    def authenticate(self, request, token):
        payload = verify_token(token, token_type='access')
        if not payload or (payload.get('kind') or '') != 'app':
            raise HttpError(401, '无效的应用令牌')
        if not payload.get('grant_id'):
            raise HttpError(401, '应用令牌缺少授权标识')

        if not request.path.startswith('/api/appauth'):
            raise HttpError(403, '应用令牌只能访问 /api/appauth 接口')

        from core.erp.app_auth_service import resolve_app_grant

        grant = resolve_app_grant(payload)
        # 请求对象上挂 grant 与 payload，供端点使用
        request.app_grant = grant
        request.app_token_payload = payload
        return grant
