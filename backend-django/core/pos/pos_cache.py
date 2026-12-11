#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""POS cache helpers."""

from typing import Any, Dict, Optional

from common.fu_cache import CacheManager, CacheStrategy


class PosCacheKeyPrefix:
    """Cache key prefixes for the POS module."""

    GOODS = "pos:goods"
    GOODS_LIST = "pos:goods_list"
    GOODS_CATEGORY = "pos:goods_category"
    POS_STORE = "pos:store"
    POS_STORE_LIST = "pos:store_list"
    CURRENT_STORE = "pos:current_store"
    CUSTOMER = "pos:customer"
    CUSTOMER_LIST = "pos:customer_list"
    PRICE_RULE = "pos:price_rule"
    SCAN_CODE = "pos:scan_code"


class PosCacheManager:
    """Cache access helpers for the POS module."""

    @staticmethod
    def get_goods_cache_key(goods_id: str) -> str:
        return f"{PosCacheKeyPrefix.GOODS}:{goods_id}"

    @staticmethod
    def get_goods_list_cache_key(
        keyword: str = "",
        category_id: str = "",
        page: int = 1,
        limit: int = 20,
        warehouse_id: str = "",
    ) -> str:
        key_suffix = f"kw_{keyword}_cat_{category_id}_wh_{warehouse_id or 'all'}_page_{page}_limit_{limit}"
        return f"{PosCacheKeyPrefix.GOODS_LIST}:{key_suffix}"

    @staticmethod
    def get_current_store_cache_key(user_id: str) -> str:
        return f"{PosCacheKeyPrefix.CURRENT_STORE}:{user_id}"

    @staticmethod
    def get_current_store_id(user_id: str) -> Optional[str]:
        if not user_id:
            return None
        value = CacheManager.get(PosCacheManager.get_current_store_cache_key(str(user_id)))
        return str(value) if value else None

    @staticmethod
    def set_current_store_id(user_id: str, store_id: str) -> None:
        if not user_id or not store_id:
            return
        CacheManager.set(
            PosCacheManager.get_current_store_cache_key(str(user_id)),
            str(store_id),
            CacheStrategy.DATA_CACHE_LONG,
        )

    @staticmethod
    def clear_current_store_id(user_id: str) -> None:
        if not user_id:
            return
        CacheManager.delete(PosCacheManager.get_current_store_cache_key(str(user_id)))

    @staticmethod
    def get_category_cache_key(category_id: str) -> str:
        return f"{PosCacheKeyPrefix.GOODS_CATEGORY}:{category_id}"

    @staticmethod
    def get_scan_code_cache_key(code: str) -> str:
        return f"{PosCacheKeyPrefix.SCAN_CODE}:{code}"

    @staticmethod
    def get_cached_goods(goods_id: str) -> Optional[Dict[str, Any]]:
        cache_key = PosCacheManager.get_goods_cache_key(goods_id)
        return CacheManager.get(cache_key)

    @staticmethod
    def set_cached_goods(goods_id: str, goods_data: Dict[str, Any]) -> None:
        cache_key = PosCacheManager.get_goods_cache_key(goods_id)
        CacheManager.set(cache_key, goods_data, CacheStrategy.DATA_CACHE_MEDIUM)

    @staticmethod
    def invalidate_goods_cache(goods_id: str) -> None:
        cache_key = PosCacheManager.get_goods_cache_key(goods_id)
        CacheManager.delete(cache_key)

    @staticmethod
    def get_cached_goods_list(
        keyword: str = "",
        category_id: str = "",
        page: int = 1,
        limit: int = 20,
        warehouse_id: str = "",
    ) -> Optional[Any]:
        cache_key = PosCacheManager.get_goods_list_cache_key(keyword, category_id, page, limit, warehouse_id)
        return CacheManager.get(cache_key)

    @staticmethod
    def set_cached_goods_list(
        keyword: str = "",
        category_id: str = "",
        page: int = 1,
        limit: int = 20,
        goods_payload: Optional[Dict[str, Any]] = None,
        warehouse_id: str = "",
    ) -> None:
        cache_key = PosCacheManager.get_goods_list_cache_key(keyword, category_id, page, limit, warehouse_id)
        CacheManager.set(cache_key, goods_payload, CacheStrategy.DATA_CACHE_SHORT)

    @staticmethod
    def invalidate_goods_list_cache(
        keyword: str = "",
        category_id: str = "",
        page: int = 1,
        limit: int = 20,
        warehouse_id: str = "",
    ) -> None:
        cache_key = PosCacheManager.get_goods_list_cache_key(keyword, category_id, page, limit, warehouse_id)
        CacheManager.delete(cache_key)

    @staticmethod
    def invalidate_all_goods_cache() -> None:
        CacheManager.clear_by_prefix(PosCacheKeyPrefix.GOODS)
        CacheManager.clear_by_prefix(PosCacheKeyPrefix.GOODS_LIST)
        CacheManager.clear_by_prefix(PosCacheKeyPrefix.SCAN_CODE)

    @staticmethod
    def get_cached_category(category_id: str) -> Optional[Dict[str, Any]]:
        cache_key = PosCacheManager.get_category_cache_key(category_id)
        return CacheManager.get(cache_key)

    @staticmethod
    def set_cached_category(category_id: str, category_data: Dict[str, Any]) -> None:
        cache_key = PosCacheManager.get_category_cache_key(category_id)
        CacheManager.set(cache_key, category_data, CacheStrategy.DATA_CACHE_LONG)

    @staticmethod
    def invalidate_category_cache(category_id: str) -> None:
        cache_key = PosCacheManager.get_category_cache_key(category_id)
        CacheManager.delete(cache_key)

    @staticmethod
    def get_cached_scan_code(code: str) -> Optional[Dict[str, Any]]:
        cache_key = PosCacheManager.get_scan_code_cache_key(code)
        return CacheManager.get(cache_key)

    @staticmethod
    def set_cached_scan_code(code: str, result: Optional[Dict[str, Any]] = None) -> None:
        cache_key = PosCacheManager.get_scan_code_cache_key(code)
        CacheManager.set(cache_key, result, CacheStrategy.DATA_CACHE_SHORT)

    @staticmethod
    def invalidate_scan_code_cache(code: str) -> None:
        cache_key = PosCacheManager.get_scan_code_cache_key(code)
        CacheManager.delete(cache_key)


class PosCacheWarmer:
    """Warm frequently used POS cache entries."""

    @staticmethod
    def warm_popular_goods_cache(limit: int = 100) -> None:
        try:
            from core.erp.goods_model import Goods
            from .pos_service import PosProductService

            popular_goods = Goods.objects.filter(is_deleted=False, is_active=True)[:limit]
            for goods in popular_goods:
                goods_detail = PosProductService.serialize_product_card(goods)
                PosCacheManager.set_cached_goods(str(goods.id), goods_detail)

            print(f"POS goods cache warmed: {popular_goods.count()} items")
        except Exception as exc:
            print(f"POS goods cache warm failed: {exc}")


def warm_pos_cache() -> None:
    """Warm POS cache entries."""
    print("Starting POS cache warmup...")
    PosCacheWarmer.warm_popular_goods_cache()
    print("POS cache warmup finished")
