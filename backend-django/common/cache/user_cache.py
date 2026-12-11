"""User-related cache invalidation helpers."""
from __future__ import annotations

import logging

from common.cache.constants import CacheKeyPrefix, CacheStrategy
from common.cache.manager import CacheManager

logger = logging.getLogger(__name__)


class UserCacheManager:
    """用户相关缓存管理。"""

    @staticmethod
    def get_user_permissions(user_id: str):
        cache_key = f"{CacheKeyPrefix.USER_PERMISSION}:{user_id}"
        return CacheManager.get(cache_key)

    @staticmethod
    def set_user_permissions(user_id: str, permissions) -> None:
        cache_key = f"{CacheKeyPrefix.USER_PERMISSION}:{user_id}"
        CacheManager.set(cache_key, permissions, CacheStrategy.PERMISSION_CACHE)

    @staticmethod
    def invalidate_user_cache(user_id: str) -> None:
        keys_to_delete = [
            f"{CacheKeyPrefix.USER}:{user_id}",
            f"{CacheKeyPrefix.USER_PERMISSION}:{user_id}",
            f"{CacheKeyPrefix.USER_ROLES}:{user_id}",
            f"{CacheKeyPrefix.USER_MENUS}:{user_id}",
        ]
        for key in keys_to_delete:
            CacheManager.delete(key)

        try:
            from common.data_scope import invalidate_data_scope_cache

            invalidate_data_scope_cache(str(user_id))
        except Exception:
            logger.exception("清除用户数据范围缓存失败: %s", user_id)

        logger.info("用户缓存已清除: %s", user_id)
