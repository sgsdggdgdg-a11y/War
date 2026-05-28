"""
utils/cache.py - Redis cache manager for fast data access
"""

import json
import os
from typing import Any, Optional
import aioredis
from loguru import logger


REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
_redis: Optional[aioredis.Redis] = None


async def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = await aioredis.from_url(REDIS_URL, encoding="utf-8", decode_responses=True)
    return _redis


class Cache:
    """High-level cache interface"""
    
    PREFIX = "warbot:"
    
    @classmethod
    async def get(cls, key: str) -> Optional[Any]:
        try:
            r = await get_redis()
            value = await r.get(f"{cls.PREFIX}{key}")
            if value:
                return json.loads(value)
        except Exception as e:
            logger.warning(f"Cache get error: {e}")
        return None

    @classmethod
    async def set(cls, key: str, value: Any, ttl: int = 300) -> bool:
        try:
            r = await get_redis()
            await r.setex(f"{cls.PREFIX}{key}", ttl, json.dumps(value, default=str))
            return True
        except Exception as e:
            logger.warning(f"Cache set error: {e}")
            return False

    @classmethod
    async def delete(cls, key: str) -> bool:
        try:
            r = await get_redis()
            await r.delete(f"{cls.PREFIX}{key}")
            return True
        except Exception as e:
            logger.warning(f"Cache delete error: {e}")
            return False

    @classmethod
    async def incr(cls, key: str, ttl: int = 60) -> int:
        """Increment counter - used for rate limiting"""
        try:
            r = await get_redis()
            pipe = r.pipeline()
            full_key = f"{cls.PREFIX}{key}"
            await pipe.incr(full_key)
            await pipe.expire(full_key, ttl)
            results = await pipe.execute()
            return results[0]
        except Exception as e:
            logger.warning(f"Cache incr error: {e}")
            return 0

    @classmethod
    async def get_country(cls, country_id: int) -> Optional[dict]:
        return await cls.get(f"country:{country_id}")

    @classmethod
    async def set_country(cls, country_id: int, data: dict, ttl: int = 120) -> bool:
        return await cls.set(f"country:{country_id}", data, ttl)

    @classmethod
    async def invalidate_country(cls, country_id: int):
        await cls.delete(f"country:{country_id}")

    @classmethod
    async def get_world_market(cls) -> Optional[dict]:
        return await cls.get("world_market")

    @classmethod
    async def set_world_market(cls, data: dict) -> bool:
        return await cls.set("world_market", data, ttl=600)

    @classmethod
    async def rate_limit_check(cls, user_id: int, action: str, max_count: int, window: int) -> bool:
        """Returns True if under limit, False if rate limited"""
        key = f"ratelimit:{user_id}:{action}"
        count = await cls.incr(key, ttl=window)
        return count <= max_count
