#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
缓存工具（兼容入口）。

实现已拆到 ``common.cache`` 子包；业务代码可继续 ``from common.fu_cache import ...``。
"""

from common.cache import (
    CacheKeyPrefix,
    CacheManager,
    CacheStrategy,
    CacheWarmer,
    DictCacheManager,
    MenuCacheManager,
    PermissionCacheManager,
    RateLimitManager,
    UserCacheManager,
    cache_list,
    cache_result,
)

__all__ = [
    "CacheKeyPrefix",
    "CacheManager",
    "CacheStrategy",
    "CacheWarmer",
    "DictCacheManager",
    "MenuCacheManager",
    "PermissionCacheManager",
    "RateLimitManager",
    "UserCacheManager",
    "cache_list",
    "cache_result",
]
