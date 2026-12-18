# 06 — LearnFlow AI — Rate Limiting Design

- **Status:** Wave 0.6 — Draft
- **Version:** 0.1
- **Dependencies:** NFR-14, 05-MCP-INTEGRATION-SPEC §4, 06-API-RESOURCE-DESIGN.md, PRD FR-PL-4

## 1. Rate Limiting Requirements

### 1.1 NFR-14 Requirements

| Requirement | Target |
|-------------|--------|
| Per-user API limits | 100 req/min (configurable per plan) |
| Per-plan AI generation limits | Free: 20/day, Pro: 300/day |
| Graceful 429 with Retry-After | Required |
| Rate limit headers | X-RateLimit-Limit, X-RateLimit-Remaining, X-RateLimit-Reset |

### 1.2 Rate Limit Tiers

| Tier | Requests/Min | AI Generations/Day | Storage | Notes |
|------|--------------|-------------------|---------|-------|
| **Free** | 60 | 20 | 500 MB | Core memory loop free |
| **Pro** | 200 | 300 | 10 GB | Full AI generation access |
| **Admin** | 1000 | Unlimited | Unlimited | Internal use only |

## 2. Rate Limiting Architecture

### 2.1 Three-Layer Rate Limiting

```
┌─────────────────────────────────────────────────────────────┐
│                    Client Request                            │
└─────────────────────────┬───────────────────────────────────┘
                          ▼
┌─────────────────────────────────────────────────────────────┐
│  Layer 1: Edge (ALB / CloudFront)                           │
│  - DDoS protection, basic IP throttling                     │
│  - 10,000 req/min per IP (AWS managed)                      │
└─────────────────────────┬───────────────────────────────────┘
                          ▼
┌─────────────────────────────────────────────────────────────┐
│  Layer 2: API Gateway Middleware (FastAPI)                  │
│  - Per-user, per-endpoint, per-plan limits                  │
│  - Redis-backed sliding window                              │
│  - Returns 429 with headers                                 │
└─────────────────────────┬───────────────────────────────────┘
                          ▼
┌─────────────────────────────────────────────────────────────┐
│  Layer 3: Application Logic (Domain Services)               │
│  - AI generation metering (usage_meters table)              │
│  - Job dispatch gating                                      │
│  - Plan limit enforcement                                   │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 Rate Limit Key Design

```
# Layer 2 (API) keys:
ratelimit:api:{user_id}:{endpoint_group}:{window}
ratelimit:api:{user_id}:global:{window}

# Layer 3 (Application) keys:
ratelimit:ai_gen:{user_id}:{date}
ratelimit:storage:{user_id}
ratelimit:imports:{user_id}:{date}

# Window format: minute, hour, day
# Endpoint groups: auth, sources, search, memory, plans, exercises, analytics, jobs, admin
```

## 3. Layer 2: API Middleware Implementation

### 3.1 FastAPI Middleware

```python
# src/api/middleware/rate_limit.py
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response, JSONResponse
import redis.asyncio as redis
import time
from typing import Optional

class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, redis_client: redis.Redis, config: RateLimitConfig):
        super().__init__(app)
        self.redis = redis_client
        self.config = config
    
    async def dispatch(self, request: Request, call_next):
        # Skip rate limiting for health checks
        if request.url.path in ["/health", "/ready", "/metrics"]:
            return await call_next(request)
        
        # Extract user_id from request state (set by auth middleware)
        user_id = getattr(request.state, "user_id", None)
        if not user_id:
            # Unauthenticated endpoints (login, refresh) - use IP-based limiting
            user_id = f"ip:{request.client.host}"
            tier = "anonymous"
        else:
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
        elif path.startswith("/api/v1/sources"):
            return "sources"
        elif path.startswith("/api/v1/search"):
            return "search"
        elif path.startswith("/api/v1/memory"):
            return "memory"
        elif path.startswith("/api/v1/plans") or path.startswith("/api/v1/sessions"):
            return "plans"
        elif path.startswith("/api/v1/exercises"):
            return "exercises"
        elif path.startswith("/api/v1/analytics"):
            return "analytics"
        elif path.startswith("/api/v1/jobs"):
            return "jobs"
        elif path.startswith("/api/v1/admin"):
            return "admin"
        elif path.startswith("/api/v1/integrations"):
            return "integrations"
        elif path.startswith("/api/v1/webhooks"):
            return "webhooks"
        else:
            return "other"
    
    async def _check_limits(self, user_id: str, tier: str, endpoint_group: str) -> RateLimitResult:
        tier_config = self.config.tiers[tier]
        window = "minute"
        now = int(time.time())
        window_start = now - (now % 60)
        
        # Global limit for user
        global_key = f"ratelimit:api:{user_id}:global:{window}:{window_start}"
        global_limit = tier_config.requests_per_minute
        
        # Endpoint-group limit
        group_key = f"ratelimit:api:{user_id}:{endpoint_group}:{window}:{window_start}"
        group_limit = tier_config.endpoint_limits.get(endpoint_group, global_limit)
        
        # Use Redis pipeline for atomic increments
        pipe = self.redis.pipeline()
        pipe.incr(global_key)
        pipe.expire(global_key, 120)  # 2-minute TTL
        pipe.incr(group_key)
        pipe.expire(group_key, 120)
        results = await pipe.execute()
        
        global_count = results[0]
        group_count = results[2]
        
        allowed = global_count <= global_limit and group_count <= group_limit
        remaining_global = max(0, global_limit - global_count)
        remaining_group = max(0, group_limit - group_count)
        reset_at = window_start + 60
        
        return RateLimitResult(
            allowed=allowed,
            limit=min(global_limit, group_limit),
            remaining=min(remaining_global, remaining_group),
            reset_at=reset_at,
            retry_after=reset_at - now if not allowed else None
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
                "type": "https://api.learnflow.ai/errors/rate-limited",
                "title": "Rate Limit Exceeded",
                "status": 429,
                "detail": f"Rate limit exceeded. Try again in {result.retry_after} seconds.",
                "error_code": "RATE_LIMIT_EXCEEDED",
                "retry_after": result.retry_after
            },
            headers={
                "X-RateLimit-Limit": str(result.limit),
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": str(result.reset_at),
                "Retry-After": str(result.retry_after)
            }
        )


class RateLimitResult:
    def __init__(self, allowed: bool, limit: int, remaining: int, reset_at: int, retry_after: Optional[int]):
        self.allowed = allowed
        self.limit = limit
        self.remaining = remaining
        self.reset_at = reset_at
        self.retry_after = retry_after


class RateLimitConfig:
    def __init__(self):
        self.tiers = {
            "free": TierConfig(
                requests_per_minute=60,
                endpoint_limits={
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
                }
            ),
            "pro": TierConfig(
                requests_per_minute=200,
                endpoint_limits={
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
                }
            ),
            "admin": TierConfig(
                requests_per_minute=1000,
                endpoint_limits={}
            ),
            "anonymous": TierConfig(
                requests_per_minute=20,
                endpoint_limits={"auth": 10}
            )
        }


class TierConfig:
    def __init__(self, requests_per_minute: int, endpoint_limits: dict):
        self.requests_per_minute = requests_per_minute
        self.endpoint_limits = endpoint_limits
```

### 3.2 Sliding Window Algorithm (More Accurate)

```python
# Alternative: Sliding window log (more precise, higher Redis cost)
async def _check_sliding_window(self, key: str, limit: int, window_seconds: int) -> RateLimitResult:
    now = time.time()
    window_start = now - window_seconds
    
    # Remove expired entries
    await self.redis.zremrangebyscore(key, 0, window_start)
    
    # Count current requests
    count = await self.redis.zcard(key)
    
    if count >= limit:
        # Get oldest entry to calculate retry_after
        oldest = await self.redis.zrange(key, 0, 0, withscores=True)
        if oldest:
            retry_after = int(oldest[0][1] + window_seconds - now) + 1
        else:
            retry_after = window_seconds
        return RateLimitResult(False, limit, 0, int(now) + window_seconds, retry_after)
    
    # Add current request
    await self.redis.zadd(key, {str(now): now})
    await self.redis.expire(key, window_seconds + 1)
    
    return RateLimitResult(True, limit, limit - count - 1, int(now) + window_seconds, None)
```

## 4. Layer 3: Application-Level Metering

### 4.1 Usage Metering (Deterministic Domain Service)

```python
# src/domain/metering/service.py
from datetime import date, datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
import uuid

class UsageMeteringService:
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def check_ai_generation_limit(self, user_id: uuid.UUID, generation_type: str) -> bool:
        """Check if user can perform AI generation. Returns True if allowed."""
        # Get user's current plan
        plan = await self._get_user_plan(user_id)
        daily_limit = self._get_daily_limit(plan, generation_type)
        
        if daily_limit == -1:  # Unlimited
            return True
        
        # Check current usage
        today = date.today()
        usage = await self._get_today_usage(user_id, today)
        current_count = getattr(usage, f"{generation_type}_count", 0)
        
        return current_count < daily_limit
    
    async def record_ai_generation(self, user_id: uuid.UUID, generation_type: str, count: int = 1):
        """Record AI generation usage atomically."""
        today = date.today()
        period_start = today
        period_end = today  # Daily periods
        
        # Upsert usage meter
        await self.session.execute(
            text("""
                INSERT INTO usage_meters (user_id, period_start, period_end, {field})
                VALUES (:user_id, :period_start, :period_end, :count)
                ON CONFLICT (user_id, period_start, period_end)
                DO UPDATE SET {field} = usage_meters.{field} + :count,
                              updated_at = now()
            """).format(field=f"{generation_type}_count"),
            {"user_id": user_id, "period_start": period_start, "period_end": period_end, "count": count}
        )
        await self.session.commit()
    
    async def check_storage_limit(self, user_id: uuid.UUID, additional_bytes: int) -> bool:
        """Check if user has storage quota for additional bytes."""
        plan = await self._get_user_plan(user_id)
        limit_bytes = self._get_storage_limit(plan)
        
        if limit_bytes == -1:
            return True
        
        usage = await self._get_current_period_usage(user_id)
        return (usage.storage_bytes + additional_bytes) <= limit_bytes
    
    def _get_daily_limit(self, plan: str, generation_type: str) -> int:
        limits = {
            "free": {
                "note_generation": 20,
                "mindmap_generation": 5,
                "infographic_generation": 5,
                "card_generation": 500,  # Total cards, not daily
                "exercise_generation": 5,
            },
            "pro": {
                "note_generation": 300,
                "mindmap_generation": 100,
                "infographic_generation": 100,
                "card_generation": -1,  # Unlimited
                "exercise_generation": 100,
            }
        }
        return limits.get(plan, {}).get(generation_type, 0)
    
    def _get_storage_limit(self, plan: str) -> int:
        return {"free": 500 * 1024 * 1024, "pro": 10 * 1024 * 1024 * 1024}.get(plan, 0)
```

### 4.2 Job Dispatch Gating

```python
# src/workers/job_dispatcher.py
async def dispatch_job(job_type: str, user_id: uuid.UUID, payload: dict, session: AsyncSession):
    """Dispatch job only if user has quota."""
    metering = UsageMeteringService(session)
    
    # Map job types to generation types
    generation_map = {
        "generate_notes": "note_generation",
        "generate_mindmap": "mindmap_generation",
        "generate_infographic": "infographic_generation",
        "generate_cards": "card_generation",
        "generate_exercise": "exercise_generation",
    }
    
    generation_type = generation_map.get(job_type)
    if generation_type:
        allowed = await metering.check_ai_generation_limit(user_id, generation_type)
        if not allowed:
            raise QuotaExceededError(f"Daily {generation_type} limit reached")
    
    # Create job with idempotency key
    job = await create_job(job_type, user_id, payload, session)
    
    # Record usage optimistically (will be rolled back if job fails)
    if generation_type:
        await metering.record_ai_generation(user_id, generation_type)
    
    # Publish to outbox
    await publish_outbox_event(job.id, job_type, payload, session)
    
    return job
```

## 5. External Provider Rate Limiting (05-MCP-INTEGRATION-SPEC §4)

### 5.1 Adapter-Level Rate Limiting

```python
# src/infrastructure/integrations/base.py
import asyncio
from abc import ABC, abstractmethod
from typing import Optional
import redis.asyncio as redis

class RateLimitedAdapter(ABC):
    def __init__(self, redis_client: redis.Redis, provider: str, user_id: uuid.UUID):
        self.redis = redis_client
        self.provider = provider
        self.user_id = user_id
        self.limits = self._get_provider_limits(provider)
    
    @abstractmethod
    def _get_provider_limits(self, provider: str) -> dict:
        """Return {requests_per_minute, requests_per_day, burst_allowance}"""
        pass
    
    async def _check_rate_limit(self, operation: str) -> bool:
        """Check provider-level rate limit for this user."""
        limits = self.limits
        minute_key = f"ratelimit:provider:{self.provider}:{self.user_id}:minute:{int(time.time())//60}"
        day_key = f"ratelimit:provider:{self.provider}:{self.user_id}:day:{date.today().isoformat()}"
        
        pipe = self.redis.pipeline()
        pipe.incr(minute_key)
        pipe.expire(minute_key, 120)
        pipe.incr(day_key)
        pipe.expire(day_key, 86400 * 2)
        minute_count, day_count = (await pipe.execute())[::2]
        
        return minute_count <= limits["requests_per_minute"] and day_count <= limits["requests_per_day"]
    
    async def _wait_for_rate_limit(self, operation: str, max_wait: int = 60):
        """Wait until rate limit allows request."""
        for _ in range(max_wait):
            if await self._check_rate_limit(operation):
                return
            await asyncio.sleep(1)
        raise ProviderRateLimitError(f"{self.provider} rate limit exceeded")

# Provider-specific limits
class GoogleDriveAdapter(RateLimitedAdapter):
    def _get_provider_limits(self, provider: str) -> dict:
        return {
            "requests_per_minute": 10,
            "requests_per_day": 1000,
            "burst_allowance": 20
        }

class YouTubeAdapter(RateLimitedAdapter):
    def _get_provider_limits(self, provider: str) -> dict:
        return {
            "requests_per_minute": 5,
            "requests_per_day": 100,
            "burst_allowance": 10
        }

class NotionAdapter(RateLimitedAdapter):
    def _get_provider_limits(self, provider: str) -> dict:
        return {
            "requests_per_minute": 3,
            "requests_per_day": 500,
            "burst_allowance": 5
        }
```

## 6. MCP Client Rate Limiting (P2+)

```python
# For internal MCP server (P2+)
MCP_RATE_LIMITS = {
    "requests_per_minute": 60,
    "requests_per_hour": 1000,
    "burst_allowance": 10
}

# Per user + per client (identified by client_id in delegated token)
async def check_mcp_rate_limit(user_id: uuid.UUID, client_id: str) -> bool:
    key = f"ratelimit:mcp:{user_id}:{client_id}:{int(time.time())//60}"
    count = await redis.incr(key)
    await redis.expire(key, 120)
    return count <= MCP_RATE_LIMITS["requests_per_minute"]
```

## 7. Rate Limit Headers Specification

### 7.1 Standard Headers (All 429 Responses)

| Header | Value | Example |
|--------|-------|---------|
| `X-RateLimit-Limit` | Request limit in current window | `60` |
| `X-RateLimit-Remaining` | Remaining requests | `0` |
| `X-RateLimit-Reset` | Unix timestamp when window resets | `1702944000` |
| `Retry-After` | Seconds until next request allowed | `45` |

### 7.2 Successful Response Headers

| Header | Value | Example |
|--------|-------|---------|
| `X-RateLimit-Limit` | Request limit in current window | `60` |
| `X-RateLimit-Remaining` | Remaining requests | `45` |
| `X-RateLimit-Reset` | Unix timestamp when window resets | `1702944000` |

### 7.3 Multiple Limit Headers (Draft Spec)

```
# For endpoints with multiple limits
X-RateLimit-Limit: global=60, endpoint=30
X-RateLimit-Remaining: global=45, endpoint=22
X-RateLimit-Reset: global=1702944000, endpoint=1702944000
```

## 8. Configuration & Feature Flags

### 8.1 Dynamic Configuration

```python
# src/config/rate_limits.py
from pydantic import BaseModel
from typing import Dict

class RateLimitSettings(BaseModel):
    # Tier configurations (can be updated via feature flags)
    free_requests_per_minute: int = 60
    pro_requests_per_minute: int = 200
    
    # Endpoint group multipliers (fraction of tier limit)
    endpoint_multipliers: Dict[str, float] = {
        "auth": 0.15,
        "sources": 0.5,
        "search": 0.33,
        "memory": 1.0,
        "plans": 0.5,
        "exercises": 0.15,
        "analytics": 0.5,
        "jobs": 0.33,
        "integrations": 0.15,
        "webhooks": 2.0,  # Higher for webhooks
        "admin": 0.0,
    }
    
    # AI generation daily limits
    ai_limits: Dict[str, Dict[str, int]] = {
        "free": {"note_generation": 20, "mindmap_generation": 5, "infographic_generation": 5, "exercise_generation": 5},
        "pro": {"note_generation": 300, "mindmap_generation": 100, "infographic_generation": 100, "exercise_generation": 100},
    }
    
    # Storage limits (bytes)
    storage_limits: Dict[str, int] = {
        "free": 500 * 1024 * 1024,
        "pro": 10 * 1024 * 1024 * 1024,
    }
    
    # Provider limits
    provider_limits: Dict[str, Dict[str, int]] = {
        "google_drive": {"rpm": 10, "rpd": 1000},
        "google_calendar": {"rpm": 10, "rpd": 1000},
        "notion": {"rpm": 3, "rpd": 500},
        "youtube": {"rpm": 5, "rpd": 100},
    }
```

### 8.2 Feature Flag Integration

```python
# Rate limits can be adjusted via feature flags without deploy
async def get_effective_rate_limit(user_id: uuid.UUID, endpoint_group: str) -> int:
    base_limit = await get_tier_base_limit(user_id)
    multiplier = await feature_flag_service.get_float(f"ratelimit.multiplier.{endpoint_group}", 
                                                       default=RATE_LIMIT_SETTINGS.endpoint_multipliers[endpoint_group])
    return int(base_limit * multiplier)
```

## 9. Monitoring & Alerting

### 9.1 Key Metrics

| Metric | Query | Alert |
|--------|-------|-------|
| Rate limit hits (429 rate) | `rate_limit_exceeded_total` | > 5% of requests |
| Users hitting limits | `users_at_rate_limit` | > 10% of active users |
| Redis rate limit latency | `redis_ratelimit_latency_p99` | > 10ms |
| Quota exhaustion events | `quota_exhausted_total` | Any for Pro users |

### 9.2 Dashboards

- Per-tier rate limit utilization
- Per-endpoint group limit consumption
- Top users by rate limit consumption
- Provider API quota usage

## 10. Testing Strategy

### 10.1 Unit Tests

- Middleware correctly extracts user_id and tier
- Sliding window algorithm accuracy
- Header values match specification
- Tier configuration loading

### 10.2 Integration Tests

```python
# tests/api/test_rate_limiting.py
class TestRateLimiting:
    async def test_free_user_global_limit(self, client_free, free_user):
        # Make 61 requests in a minute
        for i in range(61):
            response = await client_free.get("/api/v1/sources")
            if i < 60:
                assert response.status_code == 200
            else:
                assert response.status_code == 429
                assert "Retry-After" in response.headers
    
    async def test_pro_user_higher_limit(self, client_pro, pro_user):
        # Pro users get 200/min
        for i in range(201):
            response = await client_pro.get("/api/v1/sources")
            if i < 200:
                assert response.status_code == 200
            else:
                assert response.status_code == 429
    
    async def test_endpoint_group_limits(self, client_free):
        # Auth endpoint has stricter limit (10/min for free)
        for i in range(11):
            response = await client_free.post("/api/v1/auth/login", json={...})
            if i < 10:
                assert response.status_code in [200, 401]  # Valid/invalid creds
            else:
                assert response.status_code == 429
    
    async def test_rate_limit_headers(self, client_free):
        response = await client_free.get("/api/v1/sources")
        assert "X-RateLimit-Limit" in response.headers
        assert "X-RateLimit-Remaining" in response.headers
        assert "X-RateLimit-Reset" in response.headers
    
    async def test_cross_tenant_rate_limit_isolation(self, client_a, client_b):
        # User A hitting limit doesn't affect User B
        for _ in range(60):
            await client_a.get("/api/v1/sources")
        
        # User B should still have full quota
        response = await client_b.get("/api/v1/sources")
        assert response.status_code == 200
        assert int(response.headers["X-RateLimit-Remaining"]) > 50
```

### 10.3 Load Tests

- Simulate 100 concurrent free users at limit
- Simulate 100 concurrent Pro users at limit
- Mixed workload with burst patterns
- Verify Redis connection pool handles load

## 11. Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `RATE_LIMIT_EXCEEDED` | 429 | API rate limit exceeded |
| `QUOTA_EXHAUSTED` | 429 | Daily AI generation quota exhausted |
| `STORAGE_QUOTA_EXCEEDED` | 429 | Storage limit reached |
| `PROVIDER_RATE_LIMITED` | 503 | External provider rate limit (retryable) |
| `MCP_RATE_LIMIT_EXCEEDED` | 429 | MCP client rate limit exceeded |

## 12. Future Extensions

| Extension | Trigger |
|-----------|---------|
| Distributed rate limiting (Redis Cluster) | >10K concurrent users |
| Adaptive rate limiting (ML-based) | Abuse pattern detection |
| Per-endpoint custom limits | Granular control for premium features |
| Rate limit budgets (token bucket) | Burst handling for interactive UI |