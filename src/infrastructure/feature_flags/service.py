# LearnFlow AI - Feature Flag Service
# Feature flag management for P1 rollout and gradual feature releases

import asyncio
import json
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

import redis.asyncio as redis

from src.shared import get_logger, settings

logger = get_logger("feature_flags")


class FeatureFlagStatus(StrEnum):
    """Feature flag status."""

    DISABLED = "disabled"
    ENABLED = "enabled"
    GRADUAL_ROLLOUT = "gradual_rollout"
    USER_OPT_IN = "user_opt_in"


@dataclass
class FeatureFlag:
    """Feature flag definition."""

    name: str
    description: str
    status: FeatureFlagStatus = FeatureFlagStatus.DISABLED
    rollout_percentage: int = 0  # 0-100 for gradual rollout
    allowed_users: set[UUID] = field(default_factory=set)  # For user_opt_in
    excluded_users: set[UUID] = field(default_factory=set)  # Explicit exclusions
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    metadata: dict[str, Any] = field(default_factory=dict)


class FeatureFlagService:
    """
    Feature flag service with Redis-backed storage and in-memory caching.
    Supports gradual rollout, user targeting, and audit logging.
    """

    # P1 Feature Flags (from Wave 0.7 decisions D-044 through D-049)
    # Stored as constructor-kwargs tuples to ensure each service instance
    # starts from a clean, immutable default state.
    _P1_FLAG_DEFAULTS: list[dict] = [
        {
            "name": "visual_studio",
            "description": "Visual Learning Studio: mind maps, infographics, gallery",
            "status": FeatureFlagStatus.GRADUAL_ROLLOUT,
            "rollout_percentage": 0,
            "metadata": {"wave": "0.7", "decision": "D-044"},
        },
        {
            "name": "application_coach",
            "description": "Application Coach: applied exercises, rubric evaluation",
            "status": FeatureFlagStatus.GRADUAL_ROLLOUT,
            "rollout_percentage": 0,
            "metadata": {"wave": "0.7", "decision": "D-044"},
        },
        {
            "name": "expanded_analytics",
            "description": "Expanded Analytics: weak concept reports, retention curves",
            "status": FeatureFlagStatus.GRADUAL_ROLLOUT,
            "rollout_percentage": 0,
            "metadata": {"wave": "0.7", "decision": "D-049"},
        },
        {
            "name": "dark_mode",
            "description": "Dark mode UI support",
            "status": FeatureFlagStatus.GRADUAL_ROLLOUT,
            "rollout_percentage": 0,
            "metadata": {"wave": "0.7", "decision": "D-049"},
        },
    ]

    # Legacy alias kept for any external code that inspects P1_FLAGS directly.
    # It is rebuilt on demand from _P1_FLAG_DEFAULTS and must NOT be mutated.
    @classmethod
    def _build_p1_flags(cls) -> dict[str, "FeatureFlag"]:
        return {
            d["name"]: FeatureFlag(
                name=d["name"],
                description=d["description"],
                status=d["status"],
                rollout_percentage=d["rollout_percentage"],
                metadata=dict(d["metadata"]),
            )
            for d in cls._P1_FLAG_DEFAULTS
        }

    P1_FLAGS = property(lambda self: self._build_p1_flags())  # type: ignore[assignment]

    def __init__(self):
        self._flags: dict[str, FeatureFlag] = {}
        self._redis: redis.Redis | None = None
        self._cache: dict[str, bool] = {}
        self._cache_ttl = 60  # seconds
        self._initialized = False

    async def initialize(self):
        """Initialize feature flags from Redis or defaults."""
        if self._initialized:
            return

        # Build fresh FeatureFlag instances from the immutable defaults each time,
        # so each service instance starts from a clean slate.
        for d in self._P1_FLAG_DEFAULTS:
            self._flags[d["name"]] = FeatureFlag(
                name=d["name"],
                description=d["description"],
                status=d["status"],
                rollout_percentage=d["rollout_percentage"],
                allowed_users=set(),
                excluded_users=set(),
                metadata=dict(d["metadata"]),
            )

        # Try to load from Redis if configured
        if settings.REDIS_URL:
            try:
                self._redis = redis.from_url(settings.REDIS_URL, decode_responses=True)
                await self._load_from_redis()
            except Exception as e:
                logger.warning("Failed to connect to Redis for feature flags", error=str(e))

        self._initialized = True
        logger.info("Feature flag service initialized", flags=list(self._flags.keys()))

    async def _load_from_redis(self):
        """Load feature flags from Redis."""
        for name in self._flags:
            key = f"feature_flag:{name}"
            data = await self._redis.get(key)
            if data:
                try:
                    flag_data = json.loads(data)
                    self._flags[name] = FeatureFlag(**flag_data)
                except Exception as e:
                    logger.warning(
                        "Failed to parse feature flag from Redis", flag=name, error=str(e)
                    )

    async def _save_to_redis(self, flag: FeatureFlag):
        """Save feature flag to Redis."""
        if not self._redis:
            return
        try:
            key = f"feature_flag:{flag.name}"
            await self._redis.set(key, json.dumps(flag.__dict__, default=str))
        except Exception as e:
            logger.warning("Failed to save feature flag to Redis", flag=flag.name, error=str(e))

    def is_enabled(self, flag_name: str, user_id: UUID | None = None) -> bool:
        """
        Check if feature flag is enabled for a user.
        """
        flag = self._flags.get(flag_name)
        if not flag:
            return False

        if flag.status == FeatureFlagStatus.DISABLED:
            return False

        if flag.status == FeatureFlagStatus.ENABLED:
            return True

        # Normalise user_id to str for membership tests (sets store str values)
        uid_str: str | None = str(user_id) if user_id is not None else None

        if flag.status == FeatureFlagStatus.USER_OPT_IN:
            return uid_str in flag.allowed_users and uid_str not in flag.excluded_users

        if flag.status == FeatureFlagStatus.GRADUAL_ROLLOUT:
            # Check explicit exclusions first
            if uid_str and uid_str in flag.excluded_users:
                return False

            # Check explicit inclusions
            if uid_str and uid_str in flag.allowed_users:
                return True

            # Check rollout percentage using consistent hashing
            if flag.rollout_percentage > 0 and uid_str:
                # Use consistent hashing for stable rollout
                hash_value = hash(f"{flag.name}:{uid_str}") % 100
                return hash_value < flag.rollout_percentage

            # If no user_id provided, check global rollout
            if flag.rollout_percentage >= 100:
                return True

        return False

    async def set_flag_status(
        self,
        flag_name: str,
        status: FeatureFlagStatus,
        rollout_percentage: int | None = None,
    ) -> bool:
        """Update feature flag status."""
        flag = self._flags.get(flag_name)
        if not flag:
            return False

        flag.status = status
        flag.updated_at = datetime.utcnow()

        if rollout_percentage is not None:
            flag.rollout_percentage = max(0, min(100, rollout_percentage))

        await self._save_to_redis(flag)
        logger.info(
            "Feature flag updated",
            flag=flag_name,
            status=status.value,
            rollout=flag.rollout_percentage,
        )
        return True

    async def add_user_to_flag(self, flag_name: str, user_id: UUID) -> bool:
        """Add user to feature flag allow list (for USER_OPT_IN or GRADUAL_ROLLOUT)."""
        flag = self._flags.get(flag_name)
        if not flag:
            return False

        flag.allowed_users.add(str(user_id))
        flag.excluded_users.discard(str(user_id))
        flag.updated_at = datetime.utcnow()

        await self._save_to_redis(flag)
        logger.info("User added to feature flag", flag=flag_name, user_id=str(user_id))
        return True

    async def remove_user_from_flag(self, flag_name: str, user_id: UUID) -> bool:
        """Remove user from feature flag allow list."""
        flag = self._flags.get(flag_name)
        if not flag:
            return False

        flag.allowed_users.discard(str(user_id))
        flag.updated_at = datetime.utcnow()

        await self._save_to_redis(flag)
        logger.info("User removed from feature flag", flag=flag_name, user_id=str(user_id))
        return True

    async def exclude_user_from_flag(self, flag_name: str, user_id: UUID) -> bool:
        """Explicitly exclude user from feature flag."""
        flag = self._flags.get(flag_name)
        if not flag:
            return False

        flag.excluded_users.add(str(user_id))
        flag.allowed_users.discard(str(user_id))
        flag.updated_at = datetime.utcnow()

        await self._save_to_redis(flag)
        logger.info("User excluded from feature flag", flag=flag_name, user_id=str(user_id))
        return True

    def get_flag(self, flag_name: str) -> FeatureFlag | None:
        """Get feature flag by name."""
        return self._flags.get(flag_name)

    def list_flags(self) -> list[FeatureFlag]:
        """List all feature flags."""
        return list(self._flags.values())

    async def get_user_flags(self, user_id: UUID) -> dict[str, bool]:
        """Get all feature flag states for a user."""
        return {name: self.is_enabled(name, user_id) for name in self._flags}


# Global instance
_feature_flag_service: FeatureFlagService | None = None


def get_feature_flag_service() -> FeatureFlagService:
    """Get or create FeatureFlagService singleton."""
    global _feature_flag_service
    if _feature_flag_service is None:
        _feature_flag_service = FeatureFlagService()
    return _feature_flag_service


# Dependency for FastAPI
async def get_feature_flags(user_id: UUID | None = None) -> dict[str, bool]:
    """FastAPI dependency to get feature flags for current user."""
    service = get_feature_flag_service()
    await service.initialize()
    return (
        service.get_user_flags(user_id)
        if user_id
        else {name: service.is_enabled(name) for name in service.list_flags()}
    )


# Decorator for feature-gated endpoints
def require_feature_flag(flag_name: str):
    """Decorator to gate endpoint behind feature flag."""

    def decorator(func):
        async def wrapper(*args, **kwargs):
            # Extract user_id from request (would be set by auth middleware)
            # This is a placeholder - actual implementation depends on auth setup
            user_id = None  # Would extract from request state

            service = get_feature_flag_service()
            await service.initialize()

            if not service.is_enabled(flag_name, user_id):
                from fastapi import HTTPException, status

                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Feature '{flag_name}' not available",
                )

            return await func(*args, **kwargs)

        return wrapper

    return decorator


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        service = FeatureFlagService()
        await service.initialize()

        test_user = UUID("550e8400-e29b-41d4-a716-446655440000")

        # Test default state (disabled)
        assert not service.is_enabled("visual_studio", test_user)

        # Enable for specific user
        await service.set_flag_status("visual_studio", FeatureFlagStatus.USER_OPT_IN)
        await service.add_user_to_flag("visual_studio", test_user)
        assert service.is_enabled("visual_studio", test_user)

        # Test gradual rollout
        await service.set_flag_status(
            "application_coach", FeatureFlagStatus.GRADUAL_ROLLOUT, rollout_percentage=50
        )
        # With consistent hashing, same user gets same result
        enabled_1 = service.is_enabled("application_coach", test_user)
        enabled_2 = service.is_enabled("application_coach", test_user)
        assert enabled_1 == enabled_2  # Deterministic

        print("Feature flag tests passed!")

    asyncio.run(test())
