# LearnFlow AI - Caching Layer
# Multi-level caching with Redis, in-memory, and CDN integration

import asyncio
import json
import pickle
import time
from collections.abc import Callable
from dataclasses import dataclass
from functools import wraps
from typing import Any, TypeVar

import redis.asyncio as redis
from prometheus_client import Counter, Gauge, Histogram

from src.shared import get_logger

logger = get_logger("caching")

T = TypeVar("T")

# Prometheus metrics
CACHE_HITS = Counter("cache_hits_total", "Total cache hits", ["cache_level", "operation"])
CACHE_MISSES = Counter("cache_misses_total", "Total cache misses", ["cache_level", "operation"])
CACHE_LATENCY = Histogram(
    "cache_operation_latency_seconds", "Cache operation latency", ["cache_level", "operation"]
)
CACHE_SIZE = Gauge("cache_size_bytes", "Cache size in bytes", ["cache_level"])


@dataclass
class CacheConfig:
    """Configuration for a cache level."""

    ttl_seconds: int = 300  # 5 minutes default
    max_size_mb: int = 100  # Max size in MB
    serializer: str = "json"  # json, pickle, msgpack
    compression: bool = False


class CacheLevel:
    """Cache level identifiers."""

    L1_MEMORY = "l1_memory"  # In-process LRU cache
    L2_REDIS = "l2_redis"  # Distributed Redis cache
    L3_CDN = "l3_cdn"  # CDN edge cache


class CacheKey:
    """Cache key builder with namespacing."""

    @staticmethod
    def build(namespace: str, *parts: str) -> str:
        """Build a namespaced cache key."""
        return f"learnflow:{namespace}:{':'.join(str(p) for p in parts)}"

    @staticmethod
    def user(user_id: str, *parts: str) -> str:
        return CacheKey.build("user", user_id, *parts)

    @staticmethod
    def session(session_id: str) -> str:
        return CacheKey.build("session", session_id)

    @staticmethod
    def source(source_id: str) -> str:
        return CacheKey.build("source", source_id)

    @staticmethod
    def embedding(embedding_id: str) -> str:
        return CacheKey.build("embedding", embedding_id)

    @staticmethod
    def retrieval(query_hash: str, user_id: str) -> str:
        return CacheKey.build("retrieval", user_id, query_hash)

    @staticmethod
    def search(query_hash: str, user_id: str) -> str:
        return CacheKey.build("search", user_id, query_hash)

    @staticmethod
    def analytics(event_type: str, user_id: str, period: str) -> str:
        return CacheKey.build("analytics", event_type, user_id, period)


class CacheSerializer:
    """Serialization strategies for cache values."""

    @staticmethod
    def serialize(value: Any, method: str = "json") -> bytes:
        """Serialize value to bytes."""
        if method == "json":
            return json.dumps(value, default=str).encode("utf-8")
        if method == "pickle":
            return pickle.dumps(value)
        if method == "msgpack":
            try:
                import msgpack

                return msgpack.packb(value, use_bin_type=True)
            except ImportError:
                return json.dumps(value, default=str).encode("utf-8")
        else:
            return json.dumps(value, default=str).encode("utf-8")

    @staticmethod
    def deserialize(data: bytes, method: str = "json") -> Any:
        """Deserialize bytes to value."""
        if method == "json":
            return json.loads(data.decode("utf-8"))
        if method == "pickle":
            return pickle.loads(data)  # nosec B301 - internal cache data only
        if method == "msgpack":
            try:
                import msgpack

                return msgpack.unpackb(data, raw=False)
            except ImportError:
                return json.loads(data.decode("utf-8"))
        else:
            return json.loads(data.decode("utf-8"))


class CacheEntry:
    """Cache entry with metadata."""

    def __init__(
        self,
        value: Any,
        ttl_seconds: int,
        created_at: float = None,
        access_count: int = 0,
        last_accessed: float = None,
        size_bytes: int = 0,
    ):
        self.value = value
        self.ttl_seconds = ttl_seconds
        self.created_at = created_at or time.time()
        self.access_count = access_count
        self.last_accessed = last_accessed or time.time()
        self.size_bytes = size_bytes

    def is_expired(self) -> bool:
        return time.time() - self.created_at > self.ttl_seconds

    def touch(self):
        self.access_count += 1
        self.last_accessed = time.time()


class MultiLevelCache:
    """
    Multi-level cache with L1 (memory), L2 (Redis), L3 (CDN) tiers.
    """

    def __init__(self, redis_client: redis.Redis = None):
        # L1: In-memory LRU cache
        self.l1_cache: dict[str, CacheEntry] = {}
        self.l1_max_size = 100 * 1024 * 1024  # 100 MB
        self.l1_current_size = 0

        # L2: Redis distributed cache
        self.redis = redis_client

        # L3: CDN (configured externally)
        self.cdn_enabled = False
        self.cdn_base_url = None

        # Configuration per level
        self.configs = {
            "l1_memory": CacheConfig(ttl_seconds=300, max_size_mb=100, serializer="pickle"),
            "l2_redis": CacheConfig(ttl_seconds=3600, max_size_mb=500, serializer="json"),
            "l3_cdn": CacheConfig(ttl_seconds=86400, max_size_mb=10000, serializer="json"),
        }

        # Stats
        self._stats = {
            "hits": {"l1": 0, "l2": 0, "l3": 0},
            "misses": {"l1": 0, "l2": 0, "l3": 0},
            "evictions": 0,
        }

    async def get(self, key: str, namespace: str = "default") -> Any | None:
        """Get value from cache, checking all levels."""
        start_time = time.time()

        # L1: Memory cache
        cache_key = f"{key}"
        if cache_key in self.l1_cache:
            entry = self.l1_cache[cache_key]
            if not entry.is_expired():
                entry.touch()
                self._stats["hits"]["l1"] += 1
                CACHE_HITS.labels(cache_level="l1_memory", operation="get").inc()
                CACHE_LATENCY.labels(cache_level="l1_memory", operation="get").observe(
                    time.time() - start_time
                )
                return entry.value
            # Expired, remove
            del self.l1_cache[cache_key]

        self._stats["misses"]["l1"] += 1
        CACHE_MISSES.labels(cache_level="l1_memory", operation="get").inc()

        # L2: Redis cache
        if self.redis:
            try:
                redis_key = f"cache:{key}"
                data = await self.redis.get(redis_key)
                if data:
                    value = CacheSerializer.deserialize(data, "json")
                    # Promote to L1
                    await self._set_l1(key, data, ttl_seconds=300)
                    self._stats["hits"]["l2"] += 1
                    CACHE_HITS.labels(cache_level="l2_redis", operation="get").inc()
                    CACHE_LATENCY.labels(cache_level="l2_redis", operation="get").observe(
                        time.time() - start_time
                    )
                    return value
            except Exception as e:
                logger.warning("Redis cache get failed", error=str(e))

        self._stats["misses"]["l2"] += 1
        CACHE_MISSES.labels(cache_level="l2_redis", operation="get").inc()

        # L3: CDN (not implemented in get, only for static assets)
        self._stats["misses"]["l3"] += 1
        CACHE_MISSES.labels(cache_level="l3_cdn", operation="get").inc()

        CACHE_LATENCY.labels(cache_level="overall", operation="get").observe(
            time.time() - start_time
        )
        return None

    async def set(
        self,
        key: str,
        value: Any,
        ttl_seconds: int = 3600,
        namespace: str = "default",
        levels: list[str] = None,
    ) -> bool:
        """Set value in cache at specified levels."""
        if levels is None:
            levels = ["l1_memory", "l2_redis"]

        serialized = CacheSerializer.serialize(value, "json")

        # L1: Memory
        if "l1_memory" in levels:
            await self._set_l1(key, serialized, ttl_seconds)

        # L2: Redis
        if "l2_redis" in levels and self.redis:
            try:
                redis_key = f"cache:{key}"
                await self.redis.setex(f"cache:{key}", ttl_seconds, serialized)
            except Exception as e:
                logger.warning("Redis cache set failed", error=str(e))

        # L3: CDN (for static assets only)
        if "l3_cdn" in levels and self.cdn_enabled:
            await self._set_cdn(key, value, ttl_seconds)

        return True

    async def _set_l1(self, key: str, value: bytes, ttl_seconds: int):
        """Set value in L1 memory cache with LRU eviction."""
        cache_key = f"{key}"
        size_bytes = len(key)

        # Check if we need to evict
        if self.l1_current_size + len(key) > self.l1_max_size:
            await self._evict_l1()

        entry = CacheEntry(
            value=key,
            ttl_seconds=ttl_seconds,
            size_bytes=len(key),
        )
        self.l1_cache[key] = entry
        self.l1_current_size += len(key)

    async def _evict_l1(self, target_ratio: float = 0.8):
        """Evict LRU entries from L1 cache."""
        # Sort by last_accessed (LRU)
        sorted_entries = sorted(self.l1_cache.items(), key=lambda x: x[1].last_accessed)

        # Evict until we're at target ratio
        target_size = int(self.l1_max_size * target_ratio)
        freed = 0
        for key, entry in sorted_entries:
            if self.l1_current_size - freed <= target_size:
                break
            del self.l1_cache[key]
            freed += entry.size_bytes
            self._stats["evictions"] += 1

        self.l1_current_size -= freed

    async def delete(self, key: str) -> bool:
        """Delete key from all cache levels."""
        deleted = False

        # L1
        cache_key = f"{key}"
        if cache_key in self.l1_cache:
            del self.l1_cache[key]
            deleted = True

        # L2
        if self.redis:
            try:
                await self.redis.delete(f"cache:{key}")
                deleted = True
            except Exception:
                pass

        # L3 CDN (would need CDN API)
        return deleted

    async def invalidate_pattern(self, pattern: str) -> int:
        """Invalidate all keys matching pattern."""
        count = 0

        # L1: Scan and delete
        keys_to_delete = [k for k in self.l1_cache if pattern in k]
        for key in keys_to_delete:
            del self.l1_cache[key]
            count += 1

        # L2: Redis SCAN + DEL
        if self.redis:
            try:
                cursor = 0
                while True:
                    cursor, keys = await self.redis.scan(
                        cursor, match=f"cache:*{pattern}*", count=100
                    )
                    if keys:
                        await self.redis.delete(*keys)
                        count += len(keys)
                    if cursor == 0:
                        break
            except Exception as e:
                logger.warning("Redis pattern invalidation failed", error=str(e))

        return count

    async def warm_cache(self, keys: list[str], values: dict[str, Any]):
        """Pre-warm cache with known hot keys."""
        for key in keys:
            if key in values:
                await self.set(key, values[key], ttl_seconds=3600)
        logger.info("Cache warmed", keys=len(keys))

    def get_stats(self) -> dict:
        """Get cache statistics."""
        total_hits = sum(self._stats["hits"].values())
        total_misses = sum(self._stats["misses"].values())
        total = total_hits + total_misses
        hit_rate = total_hits / total if total > 0 else 0

        return {
            "hit_rate": hit_rate,
            "hits": self._stats["hits"],
            "misses": self._stats["misses"],
            "evictions": self._stats["evictions"],
            "l1_size_mb": self.l1_current_size / (1024 * 1024),
            "l1_entries": len(self.l1_cache),
        }

    def get_prometheus_metrics(self) -> str:
        """Export Prometheus metrics."""
        from prometheus_client import generate_latest

        return generate_latest()


# Decorator for easy caching
def cached(
    ttl_seconds: int = 3600,
    key_prefix: str = "",
    cache_levels: list[str] = None,
    key_builder: Callable = None,
):
    """
    Decorator for caching function results.

    Usage:
        @cached(ttl_seconds=3600, key_prefix="user_profile")
        async def get_user_profile(user_id: str) -> UserProfile:
            ...
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            cache = get_multi_level_cache()

            # Build cache key
            if key_builder:
                key = key_builder(*args, **kwargs)
            else:
                # Default: use function name + args
                key_parts = (
                    [func.__name__]
                    + [str(a) for a in args]
                    + [f"{k}={v}" for k, v in sorted(kwargs.items())]
                )
                key = ":".join(key_parts)

            full_key = f"{func.__module__}.{func.__qualname__}:{key}"

            # Try cache
            cached = await cache.get(full_key)
            if cached is not None:
                return cached

            # Execute function
            result = await func(*args, **kwargs)

            # Cache result
            await cache.set(full_key, result, ttl_seconds=3600)

            return result

        return wrapper

    return decorator


# Global cache instance
_multi_level_cache: MultiLevelCache | None = None


def get_multi_level_cache() -> MultiLevelCache:
    """Get or create global multi-level cache."""
    global _multi_level_cache
    if _multi_level_cache is None:
        _multi_level_cache = MultiLevelCache()
    return _multi_level_cache


async def init_cache(redis_url: str = None):
    """Initialize global cache with Redis."""
    global _multi_level_cache
    redis_client = None
    if redis_url:
        redis_client = redis.from_url(redis_url, decode_responses=False)
    _multi_level_cache = MultiLevelCache(redis_client)
    return _multi_level_cache


async def close_cache():
    """Close cache connections."""
    global _multi_level_cache
    if _multi_level_cache and _multi_level_cache.redis:
        await _multi_level_cache.redis.close()
    _multi_level_cache = None


# Specialized cache decorators for common patterns


def cache_user_data(ttl_seconds: int = 300):
    """Cache user-specific data."""
    return cached(
        ttl_seconds=ttl_seconds,
        key_prefix="user_data",
        key_builder=lambda user_id, *args, **kwargs: f"user:{user_id}",
    )


def cache_api_response(ttl_seconds: int = 60):
    """Cache API responses."""
    return cached(
        ttl_seconds=ttl_seconds,
        key_prefix="api_response",
        key_builder=lambda request, *args, **kwargs: (
            f"{request.method}:{request.url.path}:{hash(frozenset(kwargs.items()))}"
        ),
    )


def cache_retrieval_results(ttl_seconds: int = 300):
    """Cache retrieval results."""
    return cached(
        ttl_seconds=ttl_seconds,
        key_prefix="retrieval",
        key_builder=lambda query, user_id, *args, **kwargs: f"retrieval:{user_id}:{hash(query)}",
    )


def cache_embedding(ttl_seconds: int = 86400):
    """Cache embeddings (long TTL since they're stable)."""
    return cached(
        ttl_seconds=ttl_seconds,
        key_prefix="embedding",
        key_builder=lambda text, *args, **kwargs: f"embed:{hash(text)}",
    )


# Cache warming utilities
class CacheWarmer:
    """Utilities for warming up cache with hot data."""

    def __init__(self, cache: MultiLevelCache):
        self.cache = cache

    async def warm_user_cache(self, user_id: str, data: dict[str, Any]):
        """Warm cache with user's hot data."""
        await self.cache.set(f"user:{id}:profile", data.get("profile"), ttl_seconds=3600)
        await self.cache.set(f"user:{id}:sources", data.get("sources"), ttl_seconds=1800)
        await self.cache.set(f"user:{id}:due_cards", data.get("due_cards"), ttl_seconds=300)
        await self.cache.set(f"user:{id}:today_plan", data.get("today_plan"), ttl_seconds=300)

    async def warm_popular_content(self, popular_items: list[dict]):
        """Warm cache with popular content."""
        for item in popular_items:
            await self.cache.set(
                f"content:{item['id']}",
                item,
                ttl_seconds=3600,
            )

    async def warm_search_index(self, popular_queries: list[str]):
        """Warm search cache with popular queries."""
        for query in popular_queries:
            await self.cache.set(
                f"search:{hash(query)}",
                {"query": query, "results": []},  # Would be populated by search service
                ttl_seconds=1800,
            )


# Cache invalidation strategies
class CacheInvalidator:
    """Cache invalidation strategies."""

    def __init__(self, cache: MultiLevelCache):
        self.cache = cache

    async def invalidate_user(self, user_id: str):
        """Invalidate all cache entries for a user."""
        await self.cache.invalidate_pattern(f"user:{user_id}:*")
        await self.cache.delete(f"user:{user_id}:profile")

    async def invalidate_source(self, source_id: str):
        """Invalidate source-related caches."""
        await self.cache.invalidate_pattern(f"source:{source_id}:*")

    async def invalidate_concept(self, concept_id: str):
        """Invalidate concept-related caches."""
        await self.cache.invalidate_pattern(f"concept:{concept_id}:*")

    async def invalidate_search(self, user_id: str):
        """Invalidate search results for user."""
        await self.cache.invalidate_pattern(f"search:{user_id}:*")

    async def invalidate_retrieval(self, user_id: str):
        """Invalidate retrieval caches for user."""
        await self.cache.invalidate_pattern(f"retrieval:{user_id}:*")

    async def invalidate_all(self):
        """Nuclear option - clear all caches."""
        await self.cache.invalidate_pattern("*")


# Cache warming on startup
async def warm_caches_on_startup():
    """Warm caches on application startup."""
    cache = get_multi_level_cache()
    warmer = CacheWarmer(cache)

    # Warm popular content
    # In production, would fetch from analytics
    popular_queries = [
        "machine learning",
        "gradient descent",
        "neural networks",
        "spaced repetition",
        "active recall",
    ]
    await cache.warm_popular_content(popular_queries)

    # Warm popular content
    # popular_content = await get_popular_content(limit=100)
    # await warmer.warm_popular_content(popular_content)

    logger.info("Caches warmed on startup")


# Health check for cache
async def cache_health_check() -> dict[str, Any]:
    """Health check for cache system."""
    cache = get_multi_level_cache()
    stats = cache.get_stats()

    # Test Redis connectivity
    redis_healthy = False
    if _multi_level_cache and _multi_level_cache.redis:
        try:
            await _multi_level_cache.redis.ping()
            redis_healthy = True
        except Exception:
            redis_healthy = False

    return {
        "healthy": redis_healthy,
        "stats": stats,
        "redis_connected": redis_healthy,
    }


if __name__ == "__main__":
    import asyncio

    async def test():
        # Test basic cache operations
        cache = MultiLevelCache()

        # Test set/get
        await cache.set("test_key", {"data": "test_value"}, ttl_seconds=60)
        value = await cache.get("test_key")
        assert value == {"data": "test_value"}

        # Test decorator
        @cached(ttl_seconds=60, key_prefix="test")
        async def expensive_operation(x: int) -> int:
            await asyncio.sleep(0.1)  # Simulate work
            return x * 2

        result1 = await expensive_operation(5)
        result2 = await expensive_operation(5)  # Should be cached
        assert result1 == result2 == 10

        # Test decorator with key builder
        @cached(ttl_seconds=60, key_builder=lambda x, y: f"custom:{x}:{y}")
        async def add(x: int, y: int) -> int:
            await asyncio.sleep(0.01)
            return x + y

        result1 = await add(2, 3)
        result2 = await add(2, 3)  # Cached
        assert result1 == result2 == 5

        print("Cache tests passed!")

    asyncio.run(test())
