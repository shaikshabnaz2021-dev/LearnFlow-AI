# LearnFlow AI - Auth Schemas
# Pydantic models for authentication API

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class TokenBase(BaseModel):
    """Base token response."""

    access_token: str
    token_type: str = "Bearer"
    expires_in: int


class TokenResponse(TokenBase):
    """Token response with optional refresh token."""

    refresh_token: str | None = None
    id_token: str | None = None


class TokenRefreshRequest(BaseModel):
    """Request to refresh access token."""

    refresh_token: str = Field(..., min_length=1)


class TokenRevokeRequest(BaseModel):
    """Request to revoke a token."""

    token: str = Field(..., min_length=1)
    token_type_hint: str = Field(default="refresh_token", pattern="^(access_token|refresh_token)$")


class UserLoginRequest(BaseModel):
    """User login request."""

    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        return v


class LocalDevPasswordResetRequest(BaseModel):
    """Set a new password for an existing local-development account."""

    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)


class UserSignupRequest(BaseModel):
    """User signup request.

    Optional profile fields mirror the ``users`` table server defaults
    (timezone='UTC', locale='en-IN', weekly_time_budget_minutes=300) so the
    signup route and the database schema stay in agreement (LEARNFLOW-21).
    """

    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str | None = Field(None, max_length=200)
    timezone: str = Field(default="UTC", max_length=64)
    locale: str = Field(default="en-IN", max_length=16)
    weekly_time_budget_minutes: int = Field(default=300, ge=0, le=10080)

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        # Could add more complexity requirements here
        return v


class UserProfileResponse(BaseModel):
    """User profile response."""

    id: str
    email: EmailStr
    full_name: str | None = None
    avatar_url: str | None = None
    timezone: str
    locale: str
    weekly_time_budget_minutes: int
    learning_goals: list[dict[str, Any]] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    preferred_depth: str
    created_at: datetime
    is_active: bool

    @field_validator("learning_goals", mode="before")
    @classmethod
    def unpack_goals(cls, value: Any) -> Any:
        # The sessions route also stores active_topic in this JSON column.
        return value.get("goals", []) if isinstance(value, dict) else value

    model_config = ConfigDict(from_attributes=True)


class StudyPreferences(BaseModel):
    """Editable learning preferences backed by existing user columns."""

    weekly_time_budget_minutes: int | None = Field(None, ge=0, le=10080)
    preferred_depth: str | None = Field(None, pattern="^(summary|standard|deep)$")

    model_config = ConfigDict(extra="forbid")


class UserProfileUpdateRequest(StudyPreferences):
    """Request to update user profile."""

    preferences: StudyPreferences | None = None

    full_name: str | None = Field(None, max_length=200)
    avatar_url: str | None = None
    timezone: str | None = None
    locale: str | None = None
    learning_goals: list[dict[str, Any]] | None = None
    interests: list[str] | None = None


class SubscriptionResponse(BaseModel):
    """Current subscription response."""

    id: str
    plan: str
    provider: str
    current_period_start: datetime
    current_period_end: datetime
    cancelled_at: datetime | None = None
    cancel_at_period_end: bool

    model_config = ConfigDict(from_attributes=True)


class SubscriptionCreateRequest(BaseModel):
    """Request to create/update subscription (checkout)."""

    plan: str = Field(..., pattern="^(pro)$")
    provider: str = Field(default="razorpay", pattern="^(razorpay|stripe)$")
    success_url: str
    cancel_url: str


class SubscriptionPortalRequest(BaseModel):
    """Request to create billing portal session."""

    return_url: str


class UsageMeterResponse(BaseModel):
    """Usage meter response."""

    period_start: datetime
    period_end: datetime
    sources_imported: int
    storage_bytes: int
    ai_note_generations: int
    mind_maps_generated: int
    infographics_generated: int
    memory_cards_created: int
    active_recall_sessions: int
    application_exercises: int

    model_config = ConfigDict(from_attributes=True)


class PlanLimitResponse(BaseModel):
    """Plan limits response."""

    plan: str
    limits: dict[str, int]
    current_usage: dict[str, int]
    usage_percentage: dict[str, float]


class AuthErrorResponse(BaseModel):
    """Authentication error response."""

    error: str
    error_description: str
    error_code: str | None = None


class MagicLinkRequest(BaseModel):
    """Request for magic link login."""

    email: EmailStr
    redirect_url: str | None = None


class PasswordResetRequest(BaseModel):
    """Password reset request."""

    email: EmailStr
    redirect_url: str | None = None


class PasswordResetConfirmRequest(BaseModel):
    """Password reset confirmation."""

    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    confirmation_code: str

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        return v


class EmailVerificationRequest(BaseModel):
    """Email verification request."""

    email: EmailStr
    code: str = Field(..., min_length=6, max_length=6)
