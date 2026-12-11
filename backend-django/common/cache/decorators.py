"""Result/list caching decorators."""
from __future__ import annotations

import logging
from functools import wraps
from typing import Any, Callable

from django.core.cache import cache

logger = logging.getLogger(__name__)


def cache_result(timeout: int = 300, key_prefix: str = "cache:default"):
    """Cache a function return value keyed by args/kwargs."""

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            cache_key = f"{key_prefix}:{func.__name__}"
            if args:
                cache_key += f":{'_'.join(str(arg) for arg in args)}"
            if kwargs:
                cache_key += f":{'_'.join(f'{k}_{v}' for k, v in sorted(kwargs.items()))}"

            result = cache.get(cache_key)
            if result is not None:
                logger.debug("缓存命中: %s", cache_key)
                return result

            result = func(*args, **kwargs)
            cache.set(cache_key, result, timeout)
            logger.debug("缓存设置: %s (超时: %ss)", cache_key, timeout)
            return result

        return wrapper

    return decorator


def cache_list(timeout: int = 300, key_prefix: str = "cache:list"):
    """Cache a list-producing function (forces ``list(...)``)."""

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            cache_key = f"{key_prefix}:{func.__name__}"
            if kwargs:
                cache_key += f":{'_'.join(f'{k}_{v}' for k, v in sorted(kwargs.items()))}"

            result = cache.get(cache_key)
            if result is not None:
                logger.debug("缓存命中: %s", cache_key)
                return result

            result = list(func(*args, **kwargs))
            cache.set(cache_key, result, timeout)
            logger.debug("缓存设置: %s (超时: %ss)", cache_key, timeout)
            return result

        return wrapper

    return decorator
