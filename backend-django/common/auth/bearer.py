"""Ninja HttpBearer / ApiKey authenticators."""
from __future__ import annotations

import logging

from django.core.cache import cache
from django.db import connection
from ninja.errors import HttpError
from ninja.security import APIKeyQuery, HttpBearer

from application import settings
from application.settings import API_WHITE_LIST
from common.auth.jwt_utils import verify_token
from common.auth.path_utils import (
    HTTP_METHOD_MAP,
    get_db_style_route,
    is_in_white_list,
    is_pos_cashier_api,
)
from env import IS_DEMO

logger = logging.getLogger(__name__)


class ApiKey(APIKeyQuery):
    """API Key auth for file stream / proxy query tokens."""

    param_name = "token"

    def authenticate(self, request, key):
        payload = verify_token(key)
        if not payload:
            return None
        path = request.path
        if path.startswith("/api/core/file_manager/stream/") or path.startswith(
            "/api/core/file_manager/proxy/"
        ):
            return key
        return None


class BearerAuth(HttpBearer):
    """Bearer JWT auth + Core Permission checks."""

    def authenticate(self, request, token):
        try:
            path = request.path
            method = request.method

            payload = verify_token(token, token_type="access")
            if not payload:
                raise HttpError(401, "令牌无效或已过期")

            user_id = payload.get("id")
            if not user_id:
                raise HttpError(401, "令牌数据无效")

            kind = payload.get("kind") or "tenant"
            is_platform_path = path.startswith("/api/platform")

            if kind == "platform":
                if not is_platform_path:
                    raise HttpError(403, "平台令牌不能访问租户接口")
                from saas.models import PlatformUser

                try:
                    user = PlatformUser.objects.get(id=user_id)
                except PlatformUser.DoesNotExist:
                    raise HttpError(401, "平台用户不存在")
                if not user.is_active or user.status == 0:
                    raise HttpError(403, "用户账户已被禁用")
                if IS_DEMO and method != "GET":
                    raise HttpError(403, "演示环境不允许修改操作")
                return user

            if is_platform_path:
                raise HttpError(403, "租户令牌不能访问平台接口")

            if getattr(settings, "MULTI_TENANT_ENABLED", False):
                from saas.tenant_context import assert_tenant_active_for_api

                assert_tenant_active_for_api(request)

                token_schema = payload.get("schema_name")
                current_schema = getattr(
                    getattr(request, "tenant", None),
                    "schema_name",
                    None,
                ) or getattr(connection, "schema_name", None)
                if token_schema and current_schema and token_schema != current_schema:
                    raise HttpError(403, "令牌与当前租户不匹配")
                public = getattr(settings, "PUBLIC_SCHEMA_NAME", "public")
                if current_schema and current_schema != public and not token_schema:
                    raise HttpError(401, "令牌缺少租户信息，请重新登录")

            from core.user.user_model import User

            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                raise HttpError(401, "用户不存在")

            if not user.is_active:
                raise HttpError(403, "用户账户已被禁用")

            # S69：供应商门户账号（user_type=2）禁止访问内部 /api/core 等接口
            if getattr(user, "user_type", None) == 2 and not path.startswith("/api/portal"):
                raise HttpError(403, "供应商门户账号不能访问内部接口")

            if IS_DEMO and method != "GET":
                raise HttpError(403, "演示环境不允许修改操作")

            if user.is_superuser:
                logger.debug("超级管理员访问: %s", path)
                return user

            if is_pos_cashier_api(path):
                logger.debug("POS收银台接口放行: %s", path)
                return user

            cached_white_apis = cache.get("white_apis")
            white_apis = (
                API_WHITE_LIST
                if cached_white_apis is None
                else [*cached_white_apis, *API_WHITE_LIST]
            )
            if is_in_white_list(path, white_apis):
                logger.debug("白名单 API 访问: %s", path)
                return user

            if self._check_permission(user, path, method):
                return user

            logger.warning(
                "用户 %s 无权限访问: %s %s",
                user.username,
                method,
                path,
            )
            raise HttpError(403, "无访问权限")

        except HttpError:
            raise
        except Exception as e:
            logger.error("认证失败: %s", e, exc_info=True)
            raise HttpError(401, "认证失败")

    def _check_permission(self, user, path: str, method: str) -> bool:
        try:
            db_route_path = get_db_style_route(path)
            method_code = HTTP_METHOD_MAP.get(method)
            if method_code is None:
                return False

            from common.fu_cache import PermissionCacheManager

            version_key = PermissionCacheManager.get_cache_version_key(user.id)
            cache_key = f"user_perm:{user.id}:{version_key}:{db_route_path}:{method}"
            cached_result = cache.get(cache_key)
            if cached_result is not None:
                return cached_result

            role_ids = list(
                user.core_roles.filter(status=True).values_list("id", flat=True)
            )
            if not role_ids:
                return False

            from core.permission.permission_model import Permission

            has_permission = Permission.objects.filter(
                roles__id__in=role_ids,
                api_path=db_route_path,
                http_method__in=[method_code, 5],
                is_active=True,
            ).exists()

            cache.set(cache_key, has_permission, 300)
            return has_permission
        except Exception as e:
            logger.error("权限检查失败: %s", e, exc_info=True)
            return False
