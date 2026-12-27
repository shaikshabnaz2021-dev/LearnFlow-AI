# LearnFlow AI - Session Schemas
# Pydantic models for Sessions API (active topic, today's learning, coach advice)

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


# ---------------------------------------------------------------------------
# Active topic
# ---------------------------------------------------------------------------


class StartTopicRequest(BaseModel):
    """Request body for starting / switching the active learning topic."""

    source_id: str
    topic_name: str | None = None


class ActiveTopicResponse(BaseModel):
    """Response for the active learning topic."""

    source_id: str
    topic_name: str | None = None
    started_at: str
    user_id: str

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# GET /sessions/today sub-schemas
# ---------------------------------------------------------------------------


class StageInfo(BaseModel):
    """Progress information for a single learning stage."""

    name: str
    status: str  # not_started | in_progress | completed | locked
    score: float | None = None


class StageProgressionResponse(BaseModel):
    """Stage progression for the active topic."""

    current_stage: str | None = None
    stages: list[StageInfo]


class SessionProgressResponse(BaseModel):
    """Today's and this week's session stats."""

    sessions_today: int
    minutes_today: int
    sessions_this_week: int
    minutes_this_week: int
    last_session_at: datetime | None = None


class DueTopicItem(BaseModel):
    """Due-review breakdown per source topic."""

    source_id: UUID
    topic_name: str | None = None
    due_count: int


class DueReviewsResponse(BaseModel):
    """Aggregated due-review information."""

    total_due: int
    cross_topic_due: int
    topics: list[DueTopicItem]
    earliest_overdue_at: datetime | None = None


class TodayLearningResponse(BaseModel):
    """Full payload for GET /sessions/today."""

    active_topic: ActiveTopicResponse
    session_progress: SessionProgressResponse
    due_reviews: DueReviewsResponse
    stage_progression: StageProgressionResponse
    recommended_activities: list[dict]
    plan_items: list[dict]
    total_estimated_minutes: int


# ---------------------------------------------------------------------------
# POST /sessions/coach-advice
# ---------------------------------------------------------------------------


class CoachAdviceRequest(BaseModel):
    """Optional override source for coach advice."""

    source_id: str | None = None


class CoachAdviceResponse(BaseModel):
    """Deterministic coach advice response."""

    advice: str
    stage: str | None = None
    due_count: int
    recommended_method: str
