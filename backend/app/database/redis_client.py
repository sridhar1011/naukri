"""
Redis Async Client
===================
Manages async Redis connections for:
  - Session storage (JWT blacklist / refresh tokens)
  - OTP caching
  - Rate limiting counters
  - General response caching

Request Flow:
  FastAPI Route → Depends(get_redis) → Redis → Cache / Session Data
"""
import json
from typing import Any, Optional
import redis.asyncio as aioredis
import structlog
from app.config.settings import settings

logger = structlog.get_logger(__name__)

# Module-level connection pool
_redis_pool: aioredis.ConnectionPool | None = None
_redis_client: aioredis.Redis | None = None


async def connect_to_redis() -> None:
    """
    Creates the Redis connection pool.
    Called once during FastAPI application startup via lifespan.
    """
    global _redis_pool, _redis_client

    logger.info("Connecting to Redis...", url=settings.REDIS_URL.split("@")[-1])
    try:
        _redis_pool = aioredis.ConnectionPool.from_url(
            settings.REDIS_URL,
            max_connections=settings.REDIS_MAX_CONNECTIONS,
            decode_responses=True,
        )
        _redis_client = aioredis.Redis(connection_pool=_redis_pool)

        # Verify connection
        await _redis_client.ping()
        logger.info("Redis connected successfully")

    except Exception as e:
        logger.error("Failed to connect to Redis", error=str(e))
        raise


async def close_redis_connection() -> None:
    """
    Closes the Redis connection pool.
    Called once during FastAPI application shutdown via lifespan.
    """
    global _redis_pool, _redis_client
    if _redis_client:
        await _redis_client.aclose()
        _redis_client = None
    if _redis_pool:
        await _redis_pool.aclose()
        _redis_pool = None
    logger.info("Redis connection closed")


def get_redis() -> aioredis.Redis:
    """
    FastAPI dependency — injects the Redis client instance.

    Usage:
        async def my_route(redis: aioredis.Redis = Depends(get_redis)):
            ...
    """
    if _redis_client is None:
        raise RuntimeError(
            "Redis not initialised. "
            "Ensure connect_to_redis() is called during app startup."
        )
    return _redis_client


# ─────────────────────────────────────────────────────────────────────────────
# Convenience Cache Helpers
# ─────────────────────────────────────────────────────────────────────────────

class RedisCache:
    """
    High-level cache helper wrapping the Redis client.
    Handles JSON serialisation/deserialisation transparently.
    """

    def __init__(self, redis: aioredis.Redis):
        self._redis = redis

    async def get(self, key: str) -> Optional[Any]:
        """Get a cached value. Returns None if not found."""
        value = await self._redis.get(key)
        if value is None:
            return None
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value

    async def set(self, key: str, value: Any, ttl: int = settings.CACHE_TTL_SECONDS) -> None:
        """Set a value with optional TTL (seconds)."""
        serialized = json.dumps(value) if not isinstance(value, str) else value
        await self._redis.setex(key, ttl, serialized)

    async def delete(self, key: str) -> None:
        """Delete a cached key."""
        await self._redis.delete(key)

    async def exists(self, key: str) -> bool:
        """Check if a key exists."""
        return bool(await self._redis.exists(key))

    async def expire(self, key: str, ttl: int) -> None:
        """Update TTL on an existing key."""
        await self._redis.expire(key, ttl)

    async def increment(self, key: str, amount: int = 1, ttl: Optional[int] = None) -> int:
        """Atomic increment — used for rate limiting."""
        pipe = self._redis.pipeline()
        pipe.incr(key, amount)
        if ttl:
            pipe.expire(key, ttl)
        results = await pipe.execute()
        return results[0]


# ─────────────────────────────────────────────────────────────────────────────
# Key Namespace Helpers
# ─────────────────────────────────────────────────────────────────────────────

def otp_key(email: str) -> str:
    return f"otp:{email}"


def refresh_token_key(user_id: str) -> str:
    return f"refresh:{user_id}"


def blacklist_token_key(jti: str) -> str:
    return f"blacklist:{jti}"


def rate_limit_key(identifier: str, endpoint: str) -> str:
    return f"ratelimit:{endpoint}:{identifier}"


def job_cache_key(job_id: str) -> str:
    return f"job:{job_id}"


def job_list_cache_key(page: int, filters_hash: str) -> str:
    return f"jobs:list:{page}:{filters_hash}"
