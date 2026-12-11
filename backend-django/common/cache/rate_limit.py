"""API rate-limit counters in cache."""
from __future__ import annotations

from django.core.cache import cache

from common.cache.constants import CacheKeyPrefix


class RateLimitManager:
    """API 速率限制管理。"""

    @staticmethod
    def check_rate_limit(key: str, limit: int, window: int) -> tuple[bool, dict]:
        cache_key = f"{CacheKeyPrefix.API_RATE_LIMIT}:{key}"
        current = cache.get(cache_key, 0)

        if current >= limit:
            return False, {
                "limit": limit,
                "current": current,
                "window": window,
                "message": f"请求过于频繁，请在 {window} 秒后重试",
            }

        cache.set(cache_key, current + 1, window)
        return True, {
            "limit": limit,
            "current": current + 1,
            "remaining": limit - (current + 1),
            "window": window,
        }
