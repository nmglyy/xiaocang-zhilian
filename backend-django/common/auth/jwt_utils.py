"""JWT create / verify helpers."""
from __future__ import annotations

import logging
from calendar import timegm
from datetime import datetime, timedelta

import jwt

from application import settings
from common.auth.token_blacklist import TokenBlacklist

logger = logging.getLogger(__name__)


def create_token(data: dict):
    """
    Create access + refresh tokens.

    Returns ``(access_token, refresh_token, access_token_exp_timestamp)``.
    """
    access_token_timeout = settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
    refresh_token_timeout = settings.JWT_REFRESH_TOKEN_EXPIRE_MINUTES

    if access_token_timeout is None:
        access_token_timeout = 30
    if refresh_token_timeout is None:
        refresh_token_timeout = 7 * 24 * 60

    access_token_expire = datetime.utcnow() + timedelta(minutes=access_token_timeout)
    refresh_token_expire = datetime.utcnow() + timedelta(minutes=refresh_token_timeout)

    access_token_data = data.copy()
    access_token_data.update(
        {
            "exp": access_token_expire,
            "iat": datetime.utcnow(),
            "type": "access",
        }
    )

    refresh_token_data = {
        "id": data.get("id"),
        "username": data.get("username"),
        "exp": refresh_token_expire,
        "iat": datetime.utcnow(),
        "type": "refresh",
        "kind": data.get("kind", "tenant"),
    }
    if data.get("schema_name"):
        refresh_token_data["schema_name"] = data["schema_name"]
    if data.get("tenant_id"):
        refresh_token_data["tenant_id"] = data["tenant_id"]

    access_token = jwt.encode(
        access_token_data,
        settings.JWT_ACCESS_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    refresh_token = jwt.encode(
        refresh_token_data,
        settings.JWT_REFRESH_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    return access_token, refresh_token, timegm(access_token_expire.utctimetuple())


def verify_token(token, token_type="access"):
    """Decode and validate a JWT; return payload or ``None``."""
    try:
        if not token:
            logger.error("令牌为空")
            return None

        if token_type == "refresh":
            secret_key = settings.JWT_REFRESH_SECRET_KEY
        else:
            secret_key = settings.JWT_ACCESS_SECRET_KEY

        payload = jwt.decode(token, secret_key, algorithms=[settings.JWT_ALGORITHM])

        if payload.get("type") != token_type:
            logger.error(
                "令牌类型不匹配: 期望 %s, 实际 %s",
                token_type,
                payload.get("type"),
            )
            return None

        if token_type == "access":
            user_id = payload.get("id")
            if user_id and TokenBlacklist.is_blacklisted(token, user_id):
                logger.warning("令牌已被撤销: 用户 %s", user_id)
                return None

        return payload
    except jwt.ExpiredSignatureError:
        logger.error("令牌已过期")
        return None
    except jwt.InvalidTokenError as e:
        logger.error("无效的令牌: %s", e)
        return None
    except Exception as e:
        logger.error("验证令牌错误: %s", e)
        return None


def get_user_by_token(request, token_type="access"):
    """Resolve tenant User from Authorization Bearer token."""
    try:
        auth_header = request.META.get("HTTP_AUTHORIZATION", "")
        if not auth_header:
            logger.error("未找到授权头")
            return None

        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            logger.error(
                "无效的授权头格式: %s",
                parts[0] if parts else "empty",
            )
            return None

        payload = verify_token(parts[1], token_type)
        if not payload:
            logger.warning("令牌验证失败")
            return None

        user_id = payload.get("id")
        if not user_id:
            logger.error("令牌数据中没有用户ID")
            return None

        try:
            from core.user.user_model import User

            user = User.objects.get(id=user_id)
            if not user.is_active:
                logger.warning("用户 %s 已被禁用", user_id)
                return None
            return user
        except Exception as e:
            logger.error("根据 ID %s 获取用户失败: %s", user_id, e)
            return None
    except Exception as e:
        logger.error("get_user_by_token 错误: %s", e)
        return None
