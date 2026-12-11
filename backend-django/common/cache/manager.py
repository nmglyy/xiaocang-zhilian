"""Low-level cache get/set/clear helpers."""
from __future__ import annotations

import logging
from typing import Any

from django.core.cache import cache

logger = logging.getLogger(__name__)


class CacheManager:
    """统一缓存操作接口。"""

    @staticmethod
    def get(key: str, default: Any = None) -> Any:
        value = cache.get(key, default)
        if value is not None:
            logger.debug("缓存命中: %s", key)
        else:
            logger.debug("缓存未命中: %s", key)
        return value

    @staticmethod
    def set(key: str, value: Any, timeout: int = 300) -> None:
        cache.set(key, value, timeout)
        logger.debug("缓存设置: %s (超时: %ss)", key, timeout)

    @staticmethod
    def delete(key: str) -> None:
        cache.delete(key)
        logger.debug("缓存删除: %s", key)

    @staticmethod
    def clear_by_prefix(prefix: str) -> int:
        from django_redis import get_redis_connection

        try:
            count = cache.delete_pattern(f"{prefix}*")
            if count:
                logger.info("清除缓存前缀: %s (删除 %s 项)", prefix, count)
            return count or 0
        except AttributeError:
            redis_conn = get_redis_connection("default")
            keys = redis_conn.keys(f":1:{prefix}*")
            count = len(keys)
            if keys:
                redis_conn.delete(*keys)
                logger.info("清除缓存前缀: %s (删除 %s 项)", prefix, count)
            return count

    @staticmethod
    def clear_all() -> None:
        cache.clear()
        logger.info("所有缓存已清除")

    @staticmethod
    def exists(key: str) -> bool:
        from django_redis import get_redis_connection

        redis_conn = get_redis_connection("default")
        return redis_conn.exists(key) > 0

    @staticmethod
    def get_stats() -> dict:
        from django_redis import get_redis_connection

        try:
            redis_conn = get_redis_connection("default")
            info = redis_conn.info()
            return {
                "used_memory": info.get("used_memory_human", "N/A"),
                "used_memory_bytes": info.get("used_memory", 0),
                "connected_clients": info.get("connected_clients", 0),
                "total_commands_processed": info.get("total_commands_processed", 0),
                "expired_keys": info.get("expired_keys", 0),
                "evicted_keys": info.get("evicted_keys", 0),
            }
        except Exception as e:
            logger.error("获取缓存统计信息失败: %s", e)
            return {}
