# LearnFlow AI - Plan Schemas
# Pydantic models for Study Coach API

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TimeSlotCreate(BaseModel):
    """Create time slot request."""

    day_of_week: int = Field(..., ge=0, le=6, description="0=Monday, 6=Sunday")
    start_time: str = Field(..., pattern=r"^([01]\d|2[0-3]):([0-5]\d)$")
    end_time: str = Field(..., pattern=r"^([01]\d|2[0-3]):([0-5]\d)$")

    @field_validator("end_time")
    @classmethod
    def validate_end_after_start(cls, v: "datetime", info: "Any") -> "datetime":
        if "start_time" in info.data:
            start = info.data["start_time"]
            if v <= start:
                raise ValueError("end_time must be after start_time")
        return v


class TimeSlotResponse(BaseModel):
    """Time slot response."""

    day_of_week: int
    start_time: str
    end_time: str
    duration_minutes: int


class WeeklyAvailabilityCreate(BaseModel):
    """Create weekly availability request."""

    slots: dict[str, list[TimeSlotCreate]] = Field(default_factory=dict)


class WeeklyAvailabilityResponse(BaseModel):
    """Weekly availability response."""

    slots: dict[str, list[TimeSlotResponse]]


class StudyPlanCreate(BaseModel):
    """Create study plan request."""

    name: str = Field(..., min_length=1, max_length=200)
    description: str | None = None
    goals: list[dict[str, Any]] = Field(default_factory=list)
    start_date: datetime
    end_date: datetime | None = None
    weekly_availability: WeeklyAvailabilityCreate
    session_duration_minutes: int = Field(default=30, ge=15, le=180)


class StudyPlanUpdate(BaseModel):
    """Update study plan request."""

    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None
    goals: list[dict[str, Any]] | None = None
    end_date: datetime | None = None
    weekly_availability: WeeklyAvailabilityCreate | None = None
    session_duration_minutes: int | None = Field(None, ge=15, le=180)
    status: str | None = Field(None, pattern="^(active|paused|completed|archived)$")


class StudyPlanResponse(BaseModel):
    """Study plan response."""

    id: UUID
    name: str
    description: str | None = None
    goals: list[dict[str, Any]]
    start_date: datetime
    end_date: datetime | None = None
    weekly_availability: WeeklyAvailabilityResponse
    session_duration_minutes: int
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class StudyPlanListResponse(BaseModel):
    """Paginated study plan list response."""

    items: list[StudyPlanResponse]
    pagination: dict[str, Any]


class PlanItemCreate(BaseModel):
    """Create plan item request."""

    plan_id: UUID
    concept_id: UUID | None = None
    source_id: UUID | None = None
    item_type: str = Field(..., pattern="^(study|review|focus|break)$")
    title: str = Field(..., min_length=1, max_length=200)
    description: str | None = None
    scheduled_start: datetime
    scheduled_end: datetime
    priority: int = Field(default=3, ge=1, le=5)


class PlanItemUpdate(BaseModel):
    """Update plan item request."""

    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    priority: int | None = Field(None, ge=1, le=5)
    status: str | None = Field(
        None, pattern="^(planned|in_progress|completed|skipped|rescheduled)$"
    )


class PlanItemResponse(BaseModel):
    """Plan item response."""

    id: UUID
    plan_id: UUID
    concept_id: UUID | None = None
    source_id: UUID | None = None
    item_type: str
    title: str
    description: str | None = None
    scheduled_start: datetime
    scheduled_end: datetime
    priority: int
    status: str
    actual_session_id: UUID | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PlanItemListResponse(BaseModel):
    """Paginated plan item list response."""

    items: list[PlanItemResponse]
    pagination: dict[str, Any]


class TodayPlanResponse(BaseModel):
    """Today's merged plan response."""

    date: str
    plan_items: list[PlanItemResponse]
    due_reviews: list[dict[str, Any]]
    total_estimated_minutes: int


class RescheduleProposalRequest(BaseModel):
    """Reschedule proposal request."""

    missed_item_ids: list[UUID]


class RescheduleProposalResponse(BaseModel):
    """Reschedule proposal response."""

    proposed_items: list[dict[str, Any]]
    conflicts: list[str]
    warnings: list[str]


class RescheduleApplyRequest(BaseModel):
    """Apply reschedule request."""

    proposal_id: UUID


class FocusSessionCreate(BaseModel):
    """Create focus session request."""

    plan_item_id: UUID | None = None
    concept_id: UUID | None = None
    session_type: str = Field(default="free", pattern="^(pomodoro|deep_work|review|free)$")
    planned_duration_minutes: int | None = Field(None, ge=5, le=480)


class FocusSessionUpdate(BaseModel):
    """Update focus session request."""

    ended_at: datetime | None = None
    metrics: dict[str, Any] | None = None


class FocusSessionResponse(BaseModel):
    """Focus session response."""

    id: UUID
    plan_item_id: UUID | None = None
    concept_id: UUID | None = None
    started_at: datetime
    ended_at: datetime | None = None
    planned_duration_minutes: int | None = None
    actual_duration_minutes: int | None = None
    session_type: str
    metrics: dict[str, Any]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FocusSessionListResponse(BaseModel):
    """Paginated focus session list response."""

    items: list[FocusSessionResponse]
    pagination: dict[str, Any]


class SessionStatsResponse(BaseModel):
    """Session statistics response."""

    total_sessions: int
    total_minutes: int
    avg_session_minutes: float
    sessions_this_week: int
    minutes_this_week: int
