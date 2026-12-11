"""Login brute-force protection."""
from __future__ import annotations

import logging

from django.core.cache import cache

logger = logging.getLogger(__name__)


class LoginAttemptProtection:
    """Limit failed logins per user/IP within a short window."""

    FAILED_ATTEMPT_KEY = "login_attempt_{}"
    FAILED_ATTEMPT_LIMIT = 15
    FAILED_ATTEMPT_TIMEOUT = 5 * 60
    IP_LOCKOUT_KEY = "login_lockout_ip_{}"
    IP_LOCKOUT_DURATION = 15 * 60

    @classmethod
    def _scope_key(cls, raw: str) -> str:
        from saas.tenant_context import cache_scope

        return f"{cache_scope()}:{raw}"

    @classmethod
    def check_login_attempt(cls, username: str, ip_address: str) -> tuple[bool, str]:
        ip_lockout_key = cls.IP_LOCKOUT_KEY.format(cls._scope_key(ip_address))
        if cache.get(ip_lockout_key):
            return False, "登录尝试过多，请稍后再试"

        attempt_key = cls.FAILED_ATTEMPT_KEY.format(cls._scope_key(f"user_{username}"))
        attempts = cache.get(attempt_key, 0)
        if attempts >= cls.FAILED_ATTEMPT_LIMIT:
            cache.set(ip_lockout_key, True, cls.IP_LOCKOUT_DURATION)
            return False, "登录尝试过多，请稍后再试"

        return True, ""

    @classmethod
    def record_login_failure(cls, username: str, ip_address: str):
        attempt_key = cls.FAILED_ATTEMPT_KEY.format(cls._scope_key(f"user_{username}"))
        attempts = cache.get(attempt_key, 0)
        cache.set(attempt_key, attempts + 1, cls.FAILED_ATTEMPT_TIMEOUT)
        logger.warning(
            "登录失败记录: %s from %s, 尝试次数: %s",
            username,
            ip_address,
            attempts + 1,
        )

    @classmethod
    def record_login_success(cls, username: str):
        attempt_key = cls.FAILED_ATTEMPT_KEY.format(cls._scope_key(f"user_{username}"))
        cache.delete(attempt_key)
