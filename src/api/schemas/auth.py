# LearnFlow AI - Auth Schemas
# Pydantic models for authentication API

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class TokenBase(BaseModel):
    """Base token response."""
    access_token: str
    token_type: str = "Bearer"
    expires_in: int


class TokenResponse(TokenBase):
    """Token response with optional refresh token."""
    refresh_token: Optional[str] = None
    id_token: Optional[str] = None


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


class UserSignupRequest(BaseModel):
    """User signup request."""
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: Optional[str] = Field(None, max_length=200)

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
    full_name: Optional[str] = None
    avatar_url: Optional[str] = None
    timezone: str
    locale: str
    weekly_time_budget_minutes: int
    learning_goals: List[Dict[str, Any]] = []
    interests: List[str] = []
    preferred_depth: str
    created_at: datetime
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class UserProfileUpdateRequest(BaseModel):
    """Request to update user profile."""
    full_name: Optional[str] = Field(None, max_length=200)
    avatar_url: Optional[str] = None
    timezone: Optional[str] = None
    locale: Optional[str] = None
    weekly_time_budget_minutes: Optional[int] = Field(None, ge=0, le=10080)  # Max 7 days
    learning_goals: Optional[List[Dict[str, Any]]] = None
    interests: Optional[List[str]] = None
    preferred_depth: Optional[str] = Field(None, pattern="^(summary|standard|deep)$")


class SubscriptionResponse(BaseModel):
    """Current subscription response."""
    id: str
    plan: str
    provider: str
    current_period_start: datetime
    current_period_end: datetime
    cancelled_at: Optional[datetime] = None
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
    limits: Dict[str, int]
    current_usage: Dict[str, int]
    usage_percentage: Dict[str, float]


class AuthErrorResponse(BaseModel):
    """Authentication error response."""
    error: str
    error_description: str
    error_code: Optional[str] = None


class MagicLinkRequest(BaseModel):
    """Request for magic link login."""
    email: EmailStr
    redirect_url: Optional[str] = None


class PasswordResetRequest(BaseModel):
    """Password reset request."""
    email: EmailStr
    redirect_url: Optional[str] = None


class PasswordResetConfirmRequest(BaseModel):
    """Password reset confirmation."""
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