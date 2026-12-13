from __future__ import annotations

import json
import logging
import time
from collections import OrderedDict
from typing import Any

from redis.asyncio import Redis

from app.config.settings import get_settings

logger = logging.getLogger(__name__)


class CacheService:
    """
    Redis-backed cache with deterministic in-memory LRU fallback.

    Keeps short-lived state and query cache entries tenant-scoped and
    tracks cache hit/miss counters for observability.
    """

    def __init__(
        self,
        redis_url: str | None = None,
        default_ttl_seconds: int = 300,
        max_memory_entries: int = 512,
    ) -> None:
        self.redis_url = redis_url
        self.default_ttl_seconds = default_ttl_seconds
        self.max_memory_entries = max_memory_entries
        self._memory: OrderedDict[str, tuple[float, str]] = OrderedDict()
        self._redis: Redis | None = None
        self.hits = 0
        self.misses = 0

        if redis_url:
            self._redis = Redis.from_url(redis_url, decode_responses=True)

    async def get_json(self, key: str) -> Any | None:
        if self._redis is not None:
            try:
                raw = await self._redis.get(key)
                if raw is not None:
                    self.hits += 1
                    return json.loads(raw)
                self.misses += 1
                return None
            except Exception as exc:
                logger.warning("redis_get_failed fallback=memory error=%s", exc)

        entry = self._memory.get(key)
        if entry is None:
            self.misses += 1
            return None

        expires_at, raw = entry
        if time.monotonic() > expires_at:
            self._memory.pop(key, None)
            self.misses += 1
            return None

        self._memory.move_to_end(key)
        self.hits += 1
        return json.loads(raw)

    async def set_json(
        self,
        key: str,
        value: Any,
        ttl_seconds: int | None = None,
    ) -> None:
        ttl = ttl_seconds or self.default_ttl_seconds
        serialized = json.dumps(value, default=str)

        if self._redis is not None:
            try:
                await self._redis.set(key, serialized, ex=ttl)
                return
            except Exception as exc:
                logger.warning("redis_set_failed fallback=memory error=%s", exc)

        if key in self._memory:
            self._memory.move_to_end(key)
        self._memory[key] = (time.monotonic() + ttl, serialized)
        while len(self._memory) > self.max_memory_entries:
            self._memory.popitem(last=False)

    async def delete(self, key: str) -> None:
        self._memory.pop(key, None)
        if self._redis is not None:
            try:
                await self._redis.delete(key)
            except Exception as exc:
                logger.warning("redis_delete_failed error=%s", exc)

    def stats(self) -> dict[str, Any]:
        total = self.hits + self.misses
        return {
            "backend": "redis" if self._redis is not None else "memory",
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": round(self.hits / total, 4) if total > 0 else 0.0,
            "entries": len(self._memory),
        }


_cache_instance: CacheService | None = None


def get_cache_service() -> CacheService:
    global _cache_instance
    if _cache_instance is None:
        settings = get_settings()
        _cache_instance = CacheService(
            redis_url=settings.redis_url,
            default_ttl_seconds=settings.cache_ttl_seconds,
        )
    return _cache_instance
