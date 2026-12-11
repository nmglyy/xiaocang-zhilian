"""Optional cache warm-up on app start."""
from __future__ import annotations

import logging

from common.cache.constants import CacheKeyPrefix, CacheStrategy
from common.cache.dict_cache import DictCacheManager
from common.cache.manager import CacheManager

logger = logging.getLogger(__name__)


class CacheWarmer:
    """缓存预热工具，在应用启动时加载关键数据。"""

    @staticmethod
    def warm_dict_cache() -> None:
        try:
            from core.dict.dict_model import Dict
            from core.dict_item.dict_item_model import DictItem

            dicts = Dict.objects.filter(status=True)
            for dict_obj in dicts:
                DictCacheManager.set_dict(
                    dict_obj, dict_id=str(dict_obj.id), dict_code=dict_obj.code
                )
                items = list(DictItem.objects.filter(dict=dict_obj, status=True))
                DictCacheManager.set_dict_items(
                    items, dict_id=str(dict_obj.id), dict_code=dict_obj.code
                )
            logger.info("字典缓存预热完成: %s 个字典", dicts.count())
        except Exception as e:
            logger.error("字典缓存预热失败: %s", e)

    @staticmethod
    def warm_menu_cache() -> None:
        try:
            from core.menu.menu_model import Menu

            root_menus = Menu.objects.filter(parent__isnull=True, hideInMenu=False)
            CacheManager.set(
                f"{CacheKeyPrefix.MENU}:root",
                list(root_menus),
                CacheStrategy.MENU_CACHE,
            )
            logger.info("菜单缓存预热完成")
        except Exception as e:
            logger.error("菜单缓存预热失败: %s", e)

    @staticmethod
    def warm_all_cache() -> None:
        logger.info("开始预热所有缓存...")
        CacheWarmer.warm_dict_cache()
        CacheWarmer.warm_menu_cache()
        logger.info("缓存预热完成")
