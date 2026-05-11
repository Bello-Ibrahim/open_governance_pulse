"""
Redis caching utilities.
"""

import os
import json
import hashlib
from typing import Optional, Any, Callable
from functools import wraps
import pickle

import redis

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6380/0")


class RedisCache:
    _instance: Optional["RedisCache"] = None
    _client: Optional[redis.Redis] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if self._client is None:
            self._client = redis.from_url(REDIS_URL, decode_responses=False)

    @property
    def client(self) -> redis.Redis:
        return self._client

    def get(self, key: str) -> Optional[Any]:
        value = self._client.get(key)
        if value:
            try:
                return json.loads(value.decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                return pickle.loads(value)
        return None

    def set(
        self,
        key: str,
        value: Any,
        ttl: int = 300,
        use_pickle: bool = False,
    ) -> bool:
        try:
            if use_pickle:
                serialized = pickle.dumps(value)
            else:
                serialized = json.dumps(value, default=str).encode("utf-8")
            return self._client.setex(key, ttl, serialized)
        except Exception:
            return False

    def delete(self, key: str) -> bool:
        return bool(self._client.delete(key))

    def delete_pattern(self, pattern: str) -> int:
        keys = self._client.keys(pattern)
        if keys:
            return self._client.delete(*keys)
        return 0

    def exists(self, key: str) -> bool:
        return bool(self._client.exists(key))

    def ttl(self, key: str) -> int:
        return self._client.ttl(key)

    def incr(self, key: str, amount: int = 1) -> int:
        return self._client.incrby(key, amount)

    def health_check(self) -> bool:
        try:
            return self._client.ping()
        except Exception:
            return False


_cache: Optional[RedisCache] = None


def get_cache() -> RedisCache:
    global _cache
    if _cache is None:
        _cache = RedisCache()
    return _cache


def cached(
    prefix: str,
    ttl: int = 300,
    key_builder: Optional[Callable] = None,
):
    def decorator(func: Callable):
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            cache = get_cache()

            if key_builder:
                cache_key = f"{prefix}:{key_builder(*args, **kwargs)}"
            else:
                key_parts = [str(arg) for arg in args] + [f"{k}={v}" for k, v in sorted(kwargs.items())]
                key_hash = hashlib.md5(":".join(key_parts).encode()).hexdigest()[:16]
                cache_key = f"{prefix}:{key_hash}"

            cached_value = cache.get(cache_key)
            if cached_value is not None:
                return cached_value

            result = await func(*args, **kwargs)

            if result is not None:
                cache.set(cache_key, result, ttl=ttl)

            return result

        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            cache = get_cache()

            if key_builder:
                cache_key = f"{prefix}:{key_builder(*args, **kwargs)}"
            else:
                key_parts = [str(arg) for arg in args] + [f"{k}={v}" for k, v in sorted(kwargs.items())]
                key_hash = hashlib.md5(":".join(key_parts).encode()).hexdigest()[:16]
                cache_key = f"{prefix}:{key_hash}"

            cached_value = cache.get(cache_key)
            if cached_value is not None:
                return cached_value

            result = func(*args, **kwargs)

            if result is not None:
                cache.set(cache_key, result, ttl=ttl)

            return result

        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    return decorator


def invalidate_cache(pattern: str) -> int:
    cache = get_cache()
    return cache.delete_pattern(pattern)
