"""Dictionary / dict-item cache helpers."""
from __future__ import annotations

import logging

from common.cache.constants import CacheKeyPrefix, CacheStrategy
from common.cache.manager import CacheManager

logger = logging.getLogger(__name__)


class DictCacheManager:
    """字典缓存管理，专门处理字典数据的缓存。"""

    @staticmethod
    def get_dict_cache_key(
        dict_id: str = None, dict_code: str = None, suffix: str = ""
    ) -> str:
        if dict_id:
            return f"{CacheKeyPrefix.DICT}:id:{dict_id}{':' + suffix if suffix else ''}"
        if dict_code:
            return f"{CacheKeyPrefix.DICT}:code:{dict_code}{':' + suffix if suffix else ''}"
        return f"{CacheKeyPrefix.DICT}:all{':' + suffix if suffix else ''}"

    @staticmethod
    def get_dict_items_cache_key(dict_id: str = None, dict_code: str = None) -> str:
        if dict_id:
            return f"{CacheKeyPrefix.DICT_ITEMS}:dict_id:{dict_id}"
        if dict_code:
            return f"{CacheKeyPrefix.DICT_ITEMS}:dict_code:{dict_code}"
        return f"{CacheKeyPrefix.DICT_ITEMS}:all"

    @staticmethod
    def get_dict(dict_id: str = None, dict_code: str = None):
        cache_key = DictCacheManager.get_dict_cache_key(
            dict_id=dict_id, dict_code=dict_code
        )
        return CacheManager.get(cache_key)

    @staticmethod
    def set_dict(dict_obj, dict_id: str = None, dict_code: str = None) -> None:
        if dict_id:
            cache_key = DictCacheManager.get_dict_cache_key(dict_id=dict_id)
            CacheManager.set(cache_key, dict_obj, CacheStrategy.DICT_CACHE)
        if dict_code:
            cache_key = DictCacheManager.get_dict_cache_key(dict_code=dict_code)
            CacheManager.set(cache_key, dict_obj, CacheStrategy.DICT_CACHE)

    @staticmethod
    def get_dict_items(dict_id: str = None, dict_code: str = None):
        cache_key = DictCacheManager.get_dict_items_cache_key(
            dict_id=dict_id, dict_code=dict_code
        )
        return CacheManager.get(cache_key)

    @staticmethod
    def set_dict_items(items_list, dict_id: str = None, dict_code: str = None) -> None:
        if dict_id:
            cache_key = DictCacheManager.get_dict_items_cache_key(dict_id=dict_id)
            CacheManager.set(cache_key, items_list, CacheStrategy.DICT_CACHE)
        if dict_code:
            cache_key = DictCacheManager.get_dict_items_cache_key(dict_code=dict_code)
            CacheManager.set(cache_key, items_list, CacheStrategy.DICT_CACHE)

    @staticmethod
    def invalidate_dict(dict_id: str = None, dict_code: str = None) -> None:
        if dict_id:
            CacheManager.delete(DictCacheManager.get_dict_cache_key(dict_id=dict_id))
            CacheManager.delete(
                DictCacheManager.get_dict_items_cache_key(dict_id=dict_id)
            )
        if dict_code:
            CacheManager.delete(DictCacheManager.get_dict_cache_key(dict_code=dict_code))
            CacheManager.delete(
                DictCacheManager.get_dict_items_cache_key(dict_code=dict_code)
            )
        logger.info("字典缓存已清除: dict_id=%s, dict_code=%s", dict_id, dict_code)

    @staticmethod
    def invalidate_all() -> None:
        CacheManager.clear_by_prefix(CacheKeyPrefix.DICT)
        CacheManager.clear_by_prefix(CacheKeyPrefix.DICT_ITEMS)
        logger.info("所有字典缓存已清除")
