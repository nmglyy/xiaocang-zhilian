"""Permission data cache + versioned invalidation."""
from __future__ import annotations

import logging

from django.core.cache import cache

from common.cache.constants import CacheKeyPrefix, CacheStrategy
from common.cache.manager import CacheManager
from common.cache.menu_cache import MenuCacheManager

logger = logging.getLogger(__name__)


class PermissionCacheManager:
    """权限缓存管理，含版本号即时失效。"""

    USER_VERSION_KEY = "user_permission_version:{}"
    ROLE_VERSION_KEY = "role_permission_version:{}"
    GLOBAL_VERSION_KEY = "global_permission_version"
    VERSION_EXPIRE_TIME = 86400

    @staticmethod
    def get_user_version(user_id: str) -> int:
        key = PermissionCacheManager.USER_VERSION_KEY.format(user_id)
        return cache.get(key, 0)

    @staticmethod
    def invalidate_user_permissions(user_id: str) -> None:
        key = PermissionCacheManager.USER_VERSION_KEY.format(user_id)
        current_version = cache.get(key, 0)
        cache.set(
            key,
            current_version + 1,
            PermissionCacheManager.VERSION_EXPIRE_TIME,
        )
        MenuCacheManager.invalidate_user_menu_cache(user_id)
        logger.info(
            "已清除用户 %s 的权限缓存，版本号: %s",
            user_id,
            current_version + 1,
        )

    @staticmethod
    def invalidate_global_permissions() -> None:
        current_version = cache.get(PermissionCacheManager.GLOBAL_VERSION_KEY, 0)
        cache.set(
            PermissionCacheManager.GLOBAL_VERSION_KEY,
            current_version + 1,
            PermissionCacheManager.VERSION_EXPIRE_TIME,
        )
        logger.info("已清除全局权限缓存，版本号: %s", current_version + 1)

    @staticmethod
    def get_cache_version_key(user_id: str) -> str:
        user_version = PermissionCacheManager.get_user_version(user_id)
        global_version = cache.get(PermissionCacheManager.GLOBAL_VERSION_KEY, 0)
        return f"v{user_version}_{global_version}"

    @staticmethod
    def get_all_permissions():
        return CacheManager.get(f"{CacheKeyPrefix.PERMISSION}:all")

    @staticmethod
    def set_all_permissions(permissions):
        CacheManager.set(
            f"{CacheKeyPrefix.PERMISSION}:all",
            permissions,
            CacheStrategy.ROLE_CACHE,
        )
        logger.debug("权限列表已缓存: %s 个权限", len(permissions))

    @staticmethod
    def get_permission(permission_id: str):
        return CacheManager.get(f"{CacheKeyPrefix.PERMISSION}:{permission_id}")

    @staticmethod
    def set_permission(permission_id: str, permission):
        CacheManager.set(
            f"{CacheKeyPrefix.PERMISSION}:{permission_id}",
            permission,
            CacheStrategy.ROLE_CACHE,
        )
        logger.debug("权限已缓存: %s", permission_id)

    @staticmethod
    def get_role_permissions(role_id: str):
        return CacheManager.get(f"{CacheKeyPrefix.PERMISSION}:role:{role_id}")

    @staticmethod
    def set_role_permissions(role_id: str, permissions):
        CacheManager.set(
            f"{CacheKeyPrefix.PERMISSION}:role:{role_id}",
            permissions,
            CacheStrategy.ROLE_CACHE,
        )
        logger.debug("角色权限已缓存: %s (%s 个)", role_id, len(permissions))

    @staticmethod
    def get_menu_permissions(menu_id: str):
        return CacheManager.get(f"{CacheKeyPrefix.PERMISSION}:menu:{menu_id}")

    @staticmethod
    def set_menu_permissions(menu_id: str, permissions):
        CacheManager.set(
            f"{CacheKeyPrefix.PERMISSION}:menu:{menu_id}",
            permissions,
            CacheStrategy.ROLE_CACHE,
        )
        logger.debug("菜单权限已缓存: %s (%s 个)", menu_id, len(permissions))

    @staticmethod
    def invalidate_permission_cache() -> None:
        CacheManager.delete(f"{CacheKeyPrefix.PERMISSION}:all")
        CacheManager.clear_by_prefix(f"{CacheKeyPrefix.PERMISSION}")
        CacheManager.clear_by_prefix(f"{CacheKeyPrefix.USER_PERMISSION}")
        logger.info("所有权限缓存已清除")

    @staticmethod
    def invalidate_role_permissions(role_id: str) -> None:
        CacheManager.delete(f"{CacheKeyPrefix.PERMISSION}:role:{role_id}")
        PermissionCacheManager.invalidate_global_permissions()
        CacheManager.clear_by_prefix(f"{CacheKeyPrefix.USER_MENUS}")
        CacheManager.clear_by_prefix(f"{CacheKeyPrefix.MENU}:route")
        logger.info("角色权限缓存已清除: %s", role_id)

    @staticmethod
    def invalidate_menu_permissions(menu_id: str) -> None:
        CacheManager.delete(f"{CacheKeyPrefix.PERMISSION}:menu:{menu_id}")
        logger.info("菜单权限缓存已清除: %s", menu_id)
