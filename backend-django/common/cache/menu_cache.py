"""Menu tree / user-menu cache helpers."""
from __future__ import annotations

import logging

from common.cache.constants import CacheKeyPrefix, CacheStrategy
from common.cache.manager import CacheManager

logger = logging.getLogger(__name__)


class MenuCacheManager:
    """菜单缓存管理，专门处理菜单树和用户菜单的缓存。"""

    @staticmethod
    def get_all_menus():
        return CacheManager.get(f"{CacheKeyPrefix.MENU}:all")

    @staticmethod
    def set_all_menus(menus):
        CacheManager.set(f"{CacheKeyPrefix.MENU}:all", menus, CacheStrategy.MENU_CACHE)
        logger.debug("菜单列表已缓存: %s 个菜单", len(menus))

    @staticmethod
    def get_menu_tree():
        return CacheManager.get(f"{CacheKeyPrefix.MENU}:tree")

    @staticmethod
    def set_menu_tree(tree):
        CacheManager.set(f"{CacheKeyPrefix.MENU}:tree", tree, CacheStrategy.MENU_CACHE)
        logger.debug("菜单树已缓存")

    @staticmethod
    def get_root_menus():
        return CacheManager.get(f"{CacheKeyPrefix.MENU}:root")

    @staticmethod
    def set_root_menus(menus):
        CacheManager.set(f"{CacheKeyPrefix.MENU}:root", menus, CacheStrategy.MENU_CACHE)
        logger.debug("根菜单已缓存: %s 个", len(menus))

    @staticmethod
    def get_user_menus(user_id: str):
        return CacheManager.get(f"{CacheKeyPrefix.USER_MENUS}:{user_id}")

    @staticmethod
    def set_user_menus(user_id: str, menus):
        CacheManager.set(
            f"{CacheKeyPrefix.USER_MENUS}:{user_id}",
            menus,
            CacheStrategy.PERMISSION_CACHE,
        )
        logger.debug("用户菜单已缓存: %s (%s 个)", user_id, len(menus))

    @staticmethod
    def get_user_menu_route(user_id: str):
        return CacheManager.get(f"{CacheKeyPrefix.MENU}:route:{user_id}")

    @staticmethod
    def set_user_menu_route(user_id: str, route):
        CacheManager.set(
            f"{CacheKeyPrefix.MENU}:route:{user_id}",
            route,
            CacheStrategy.PERMISSION_CACHE,
        )
        logger.debug("用户菜单路由已缓存: %s", user_id)

    @staticmethod
    def invalidate_menu_cache() -> None:
        CacheManager.delete(f"{CacheKeyPrefix.MENU}:all")
        CacheManager.delete(f"{CacheKeyPrefix.MENU}:tree")
        CacheManager.delete(f"{CacheKeyPrefix.MENU}:root")
        CacheManager.clear_by_prefix(f"{CacheKeyPrefix.USER_MENUS}")
        CacheManager.clear_by_prefix(f"{CacheKeyPrefix.MENU}:route")
        logger.info("所有菜单缓存已清除")

    @staticmethod
    def invalidate_user_menu_cache(user_id: str) -> None:
        for key in (
            f"{CacheKeyPrefix.USER_MENUS}:{user_id}",
            f"{CacheKeyPrefix.MENU}:route:{user_id}",
        ):
            CacheManager.delete(key)
        logger.info("用户菜单缓存已清除: %s", user_id)
