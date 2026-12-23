# LearnFlow AI - Rate Limiting Middleware
# Three-layer rate limiting: Edge (ALB) -> API Middleware -> Application Metering

import time
from datetime import datetime
from typing import TYPE_CHECKING, Any

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from src.shared import get_logger

try:
    import redis.asyncio as redis_async
except ImportError:  # optional: local fallback cache is used when Redis is absent
    redis_async = None  # type: ignore[assignment]

if TYPE_CHECKING:
    from redis.asyncio import Redis as RedisAsync
else:
    RedisAsync = redis_async.Redis if redis_async else None  # type: ignore[assignment]

logger = get_logger("rate_limit")


class RateLimitConfig:
    """Rate limit configuration per tier."""

    TIERS: dict = {
        "free": {
            "requests_per_minute": 60,
            "endpoint_limits": {
                "auth": 10,
                "sources": 30,
                "search": 20,
                "memory": 60,
                "plans": 30,
                "exercises": 10,
                "analytics": 30,
                "jobs": 20,
                "integrations": 10,
                "webhooks": 100,
                "admin": 0,
            },
        },
        "pro": {
            "requests_per_minute": 200,
            "endpoint_limits": {
                "auth": 20,
                "sources": 100,
                "search": 60,
                "memory": 200,
                "plans": 100,
                "exercises": 50,
                "analytics": 100,
                "jobs": 60,
                "integrations": 30,
                "webhooks": 200,
                "admin": 0,
            },
        },
        "admin": {"requests_per_minute": 1000, "endpoint_limits": {}},
        "anonymous": {"requests_per_minute": 20, "endpoint_limits": {"auth": 10}},
    }


class RateLimitResult:
    def __init__(
        self,
        allowed: bool,
        limit: int,
        remaining: int,
        reset_at: int,
        retry_after: int | None = None,
    ):
        self.allowed = allowed
        self.limit = limit
        self.remaining = remaining
        self.reset_at = reset_at
        self.retry_after = retry_after


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware with per-tier, per-endpoint limits."""

    def __init__(self, app: Any, redis_client: RedisAsync | None = None):
        super().__init__(app)
        self.redis = redis_client
        self.config = RateLimitConfig()
        self._local_cache: dict[str, RateLimitResult] = {}  # Fallback if Redis unavailable

    async def dispatch(self, request: Request, call_next) -> Response:
        # Skip rate limiting for health checks
        if request.url.path in ["/health", "/ready", "/metrics"]:
            return await call_next(request)

        # Extract user_id from request state (set by auth middleware)
        user_id = getattr(request.state, "user_id", None)
        if not user_id:
            # Unauthenticated endpoints - use IP-based limiting
            user_id = f"ip:{request.client.host}"
            tier = "anonymous"
        else:
            # Get user tier from request state (set by auth middleware)
            tier = getattr(request.state, "user_tier", "free")

        # Determine endpoint group
        endpoint_group = self._get_endpoint_group(request.url.path)

        # Check rate limits
        limit_result = await self._check_limits(user_id, tier, endpoint_group)

        if not limit_result.allowed:
            return self._rate_limit_response(limit_result)

        # Add rate limit headers to response
        response = await call_next(request)
        self._add_rate_limit_headers(response, limit_result)
        return response

    def _get_endpoint_group(self, path: str) -> str:
        """Map path to endpoint group for tiered limits."""
        if path.startswith("/api/v1/auth"):
            return "auth"
        if path.startswith("/api/v1/sources"):
            return "sources"
        if path.startswith("/api/v1/search"):
            return "search"
        if path.startswith("/api/v1/memory"):
            return "memory"
        if path.startswith(("/api/v1/plans", "/api/v1/sessions")):
            return "plans"
        if path.startswith("/api/v1/exercises"):
            return "exercises"
        if path.startswith("/api/v1/analytics"):
            return "analytics"
        if path.startswith("/api/v1/jobs"):
            return "jobs"
        if path.startswith("/api/v1/admin"):
            return "admin"
        if path.startswith("/api/v1/integrations"):
            return "integrations"
        if path.startswith("/api/v1/webhooks"):
            return "webhooks"
        return "other"

    async def _check_limits(self, user_id: str, tier: str, endpoint_group: str) -> RateLimitResult:
        tier_config = self.config.TIERS.get(tier, self.config.TIERS["free"])
        window = "minute"
        now = int(time.time())
        window_start = now - (now % 60)

        # Global limit for user
        global_key = f"ratelimit:api:{user_id}:global:{window}:{window_start}"
        global_limit = tier_config["requests_per_minute"]

        # Endpoint-group limit
        group_key = f"ratelimit:api:{user_id}:{endpoint_group}:{window}:{window_start}"
        group_limit = tier_config["endpoint_limits"].get(endpoint_group, global_limit)

        # Try Redis first, fall back to local cache
        if self.redis:
            try:
                pipe = self.redis.pipeline()
                pipe.incr(global_key)
                pipe.expire(global_key, 120)
                pipe.incr(group_key)
                pipe.expire(group_key, 120)
                results = await pipe.execute()

                global_count = results[0]
                group_count = results[2]
            except Exception:
                # Fallback to local cache
                return await self._check_local_cache(
                    user_id, tier, endpoint_group, global_limit, group_limit
                )
        else:
            return await self._check_local_cache(
                user_id, tier, endpoint_group, global_limit, group_limit
            )

        allowed = global_count <= global_limit and group_count <= group_limit
        remaining_global = max(0, global_limit - global_count)
        remaining_group = max(0, group_limit - group_count)
        reset_at = window_start + 60

        return RateLimitResult(
            allowed=allowed,
            limit=min(global_limit, group_limit),
            remaining=min(remaining_global, remaining_group),
            reset_at=reset_at,
            retry_after=reset_at - now if not allowed else None,
        )

    async def _check_local_cache(
        self,
        user_id: str,
        tier: str,
        endpoint_group: str,
        global_limit: int,
        group_limit: int,
    ) -> RateLimitResult:
        """Fallback local cache rate limiting (not distributed)."""
        key = f"{user_id}:{endpoint_group}"
        now = int(time.time())
        window_start = now - (now % 60)
        cache_key = f"{key}:{window_start}"

        if cache_key not in self._local_cache:
            self._local_cache[cache_key] = RateLimitResult(
                allowed=True,
                limit=min(global_limit, group_limit),
                remaining=min(global_limit, group_limit) - 1,
                reset_at=int(time.time()) + 60,
            )

        result = self._local_cache[cache_key]
        if result.remaining <= 0:
            return RateLimitResult(
                allowed=False,
                limit=result.limit,
                remaining=0,
                reset_at=result.reset_at,
                retry_after=result.reset_at - int(time.time()),
            )

        result.remaining -= 1
        return RateLimitResult(
            allowed=True,
            limit=result.limit,
            remaining=result.remaining,
            reset_at=result.reset_at,
        )

    def _add_rate_limit_headers(self, response: Response, result: RateLimitResult):
        response.headers["X-RateLimit-Limit"] = str(result.limit)
        response.headers["X-RateLimit-Remaining"] = str(result.remaining)
        response.headers["X-RateLimit-Reset"] = str(result.reset_at)
        if result.retry_after:
            response.headers["Retry-After"] = str(result.retry_after)

    def _rate_limit_response(self, result: RateLimitResult) -> JSONResponse:
        return JSONResponse(
            status_code=429,
            content={
                "type": "https://api.learnflow.ai/errors/rate-limit-exceeded",
                "title": "Rate Limit Exceeded",
                "status": 429,
                "detail": f"Rate limit exceeded. Try again in {result.retry_after} seconds.",
                "error_code": "RATE_LIMIT_EXCEEDED",
                "retry_after": result.retry_after,
            },
            headers={
                "X-RateLimit-Limit": str(result.limit),
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": str(result.reset_at),
                "Retry-After": str(result.retry_after),
            },
        )


# Dependency to get rate limiter for application-level metering
class ApplicationRateLimiter:
    """Application-level rate limiter for AI generation quotas."""

    def __init__(self, redis_client: Any | None):
        self.redis = redis_client

    async def check_ai_generation_limit(
        self,
        user_id: str,
        generation_type: str,
        user_tier: str = "free",
    ) -> bool:
        """Check if user can perform AI generation."""
        limits = {
            "free": {
                "note_generation": 20,
                "mindmap_generation": 5,
                "infographic_generation": 5,
                "exercise_generation": 5,
            },
            "pro": {
                "note_generation": 300,
                "mindmap_generation": 100,
                "infographic_generation": 100,
                "exercise_generation": 100,
            },
        }

        tier_limits = limits.get(user_tier, limits["free"])
        daily_limit = tier_limits.get(generation_type, 0)

        if daily_limit in (-1, 0):
            return True  # Unlimited or not tracked

        today = datetime.utcnow().date().isoformat()
        key = f"ratelimit:ai_gen:{user_id}:{generation_type}:{today}"

        current = await self.redis.get(key)
        current_count = int(current) if current else 0

        return current_count < daily_limit

    async def record_ai_generation(
        self,
        user_id: str,
        generation_type: str,
        count: int = 1,
    ) -> int:
        """Record AI generation usage."""
        today = datetime.utcnow().date().isoformat()
        key = f"ratelimit:ai_gen:{user_id}:{generation_type}:{today}"

        pipe = self.redis.pipeline()
        pipe.incrby(key, count)
        pipe.expire(key, 86400 * 2)  # 2 days TTL
        results = await pipe.execute()

        return results[0]
