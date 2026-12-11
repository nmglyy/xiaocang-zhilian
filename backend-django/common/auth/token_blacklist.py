"""JWT access-token blacklist (logout / password change)."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from django.core.cache import cache

logger = logging.getLogger(__name__)


class TokenBlacklist:
    BLACKLIST_KEY = "token_blacklist_{}"

    @classmethod
    def _key(cls, user_id: str) -> str:
        from saas.tenant_context import cache_scope

        return cls.BLACKLIST_KEY.format(f"{cache_scope()}:{user_id}")

    @classmethod
    def add_to_blacklist(cls, token: str, user_id: str, exp_time: int):
        key = cls._key(user_id)
        blacklist = cache.get(key, {})
        remaining_time = exp_time - int(datetime.now(timezone.utc).timestamp())
        if remaining_time > 0:
            blacklist[token] = exp_time
            cache.set(key, blacklist, remaining_time)
            logger.info("令牌已加入黑名单: 用户 %s", user_id)

    @classmethod
    def is_blacklisted(cls, token: str, user_id: str) -> bool:
        key = cls._key(user_id)
        blacklist = cache.get(key, {})
        return token in blacklist

    @classmethod
    def revoke_user_tokens(cls, user_id: str):
        cache.delete(cls._key(user_id))
        logger.info("已撤销用户 %s 的所有令牌", user_id)
