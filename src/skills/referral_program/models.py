# LearnFlow AI - Referral Program Skill Models
# Pydantic models for referral program with viral coefficient tracking

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ReferralAction(str, Enum):
    CREATE_CODE = "create_code"
    REDEEM_CODE = "redeem_code"
    GET_STATS = "get_stats"
    TRACK_CONVERSION = "track_conversion"


class RewardType(str, Enum):
    WEEK_PRO = "week_pro"
    MONTH_PRO = "month_pro"
    QUARTER_PRO = "quarter_pro"
    YEAR_PRO = "year_pro"


class ReferralProgramInput(BaseModel):
    """Input for referral program skill."""

    action: str = Field(..., pattern="^(create_code|redeem_code|get_stats|track_conversion)$")
    user_id: str = Field(..., description="User ID performing the action")
    referral_code: str | None = Field(None, description="Referral code for redemption")
    referrer_id: str | None = Field(None, description="Referrer user ID (for tracking conversions)")

    model_config = ConfigDict(extra="forbid")


class RewardTier(BaseModel):
    """Reward tier definition."""

    threshold: int = Field(..., description="Number of referrals required")
    reward: str = Field(
        ..., description="Reward type", pattern="^(week_pro|month_pro|quarter_pro|year_pro)$"
    )
    description: str = Field(default="", description="Human-readable description")

    model_config = ConfigDict(extra="forbid")


class PendingReward(BaseModel):
    """Pending reward for referrer."""

    threshold: int = Field(..., description="Referral count threshold")
    reward: str = Field(..., description="Reward type")
    progress: int = Field(..., description="Current progress toward threshold")
    remaining: int = Field(..., description="Referrals needed to unlock")

    model_config = ConfigDict(extra="forbid")


class ReferralCodeOutput(BaseModel):
    """Output for referral code creation."""

    referral_code: str = Field(..., description="Generated referral code")
    referral_url: str = Field(..., description="Shareable referral URL")
    expires_at: datetime | None = None

    model_config = ConfigDict(extra="forbid")


class ReferralStats(BaseModel):
    """Referrer statistics."""

    total_invites: int = Field(default=0, description="Total invites sent")
    successful_conversions: int = Field(default=0, description="Successful referrals")
    viral_coefficient: float = Field(default=0.0, description="Viral coefficient (K-factor)")
    rewards_earned: list[dict[str, Any]] = Field(default_factory=list, description="Rewards earned")
    pending_rewards: list[dict[str, Any]] = Field(
        default_factory=list, description="Pending rewards"
    )

    model_config = ConfigDict(extra="forbid")


class ConversionEvent(BaseModel):
    """Conversion event details."""

    referrer_id: str = Field(..., description="Referrer user ID")
    referee_id: str = Field(..., description="Referee user ID")
    referral_code: str = Field(..., description="Referral code used")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Conversion timestamp")
    reward_triggered: bool = Field(default=False, description="Whether reward was triggered")
    reward_type: str | None = Field(None, description="Type of reward triggered")

    model_config = ConfigDict(extra="forbid")


class ReferralProgramStats(BaseModel):
    """Aggregate referral program statistics."""

    total_users: int = Field(default=0, description="Total users in program")
    total_invites_sent: int = Field(default=0, description="Total invites sent")
    total_conversions: int = Field(default=0, description="Total successful conversions")
    viral_coefficient: float = Field(default=0.0, description="Viral coefficient (K-factor)")
    conversion_rate: float = Field(default=0.0, description="Conversion rate (conversions/invites)")
    avg_invites_per_user: float = Field(default=0.0, description="Average invites per user")

    model_config = ConfigDict(extra="forbid")


class ReferralProgramInput(BaseModel):
    """Input for referral program skill."""

    action: str = Field(..., pattern="^(create_code|redeem_code|get_stats|track_conversion)$")
    user_id: str = Field(..., description="User ID performing the action")
    referral_code: str | None = Field(None, description="Referral code for redemption")
    referrer_id: str | None = Field(None, description="Referrer user ID (for tracking conversions)")

    model_config = ConfigDict(extra="forbid")


class ReferralProgramOutput(BaseModel):
    """Output from referral program skill."""

    referral_code: str | None = Field(None, description="Generated referral code")
    referral_url: str | None = Field(None, description="Shareable referral URL")
    referrer_stats: dict[str, Any] | None = Field(None, description="Referrer statistics")
    conversion_event: dict[str, Any] | None = Field(None, description="Conversion event details")
    stats: dict[str, Any] | None = Field(None, description="Aggregate referral program statistics")
    referral_code_output: dict | None = Field(None, description="Referral code output details")

    model_config = ConfigDict(extra="forbid")


class ReferralCodeOutput(BaseModel):
    """Referral code output details."""

    referral_code: str
    referral_url: str
    expires_at: datetime | None = None

    model_config = ConfigDict(extra="forbid")


class ConversionEvent(BaseModel):
    """Conversion event details."""

    referrer_id: str = Field(..., description="Referrer user ID")
    referee_id: str = Field(..., description="Referee user ID")
    referral_code: str = Field(..., description="Referral code used")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Conversion timestamp")
    reward_triggered: bool = Field(default=False, description="Whether reward was triggered")
    reward_type: str | None = Field(None, description="Type of reward triggered")

    model_config = ConfigDict(extra="forbid")


class ReferralProgramStats(BaseModel):
    """Aggregate referral program statistics."""

    total_users: int = Field(default=0, description="Total users in program")
    total_invites_sent: int = Field(default=0, description="Total invites sent")
    total_conversions: int = Field(default=0, description="Total successful conversions")
    viral_coefficient: float = Field(default=0.0, description="Viral coefficient (K-factor)")
    conversion_rate: float = Field(default=0.0, description="Conversion rate (conversions/invites)")
    avg_invites_per_user: float = Field(default=0.0, description="Average invites per user")

    model_config = ConfigDict(extra="forbid")
