# LearnFlow AI - Memory Schemas
# Pydantic models for Memory Coach API

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class MemoryCardCreate(BaseModel):
    """Create memory card request."""

    concept_id: UUID | None = None
    source_id: UUID | None = None
    chunk_id: UUID | None = None
    card_type: str = Field(default="basic", pattern="^(basic|cloze|reversed)$")
    front_md: str = Field(..., min_length=1, max_length=5000)
    back_md: str = Field(..., min_length=1, max_length=5000)
    extra_data: dict[str, Any] | None = None


class MemoryCardUpdate(BaseModel):
    """Update memory card request."""

    front_md: str | None = Field(None, min_length=1, max_length=5000)
    back_md: str | None = Field(None, min_length=1, max_length=5000)
    extra_data: dict[str, Any] | None = None
    status: str | None = Field(None, pattern="^(new|learning|review|suspended|buried)$")


class MemoryCardResponse(BaseModel):
    """Memory card response."""

    id: UUID
    card_type: str
    front_md: str
    back_md: str
    extra_data: dict[str, Any]
    status: str
    fsrs_due: datetime
    fsrs_stability: int
    fsrs_difficulty: int
    fsrs_reps: int
    fsrs_lapses: int
    fsrs_scheduled_days: int = 0
    fsrs_last_review: datetime | None = None
    concept_id: UUID | None = None
    source_id: UUID | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MemoryCardListResponse(BaseModel):
    """Paginated memory card list response."""

    items: list[MemoryCardResponse]
    pagination: dict[str, Any]


class MemoryCardStatsResponse(BaseModel):
    """Counts of a learner's memory cards by status."""

    total: int
    new: int
    learning: int
    review: int
    suspended: int


class MemoryCardDueResponse(BaseModel):
    """Due cards for review response."""

    items: list[MemoryCardResponse]
    total_due: int
    by_status: dict[str, int]


class CardReviewRequest(BaseModel):
    """Submit card review (FSRS)."""

    rating: int = Field(..., ge=1, le=4, description="1=Again, 2=Hard, 3=Good, 4=Easy")
    elapsed_ms: int = Field(default=0, ge=0)


class CardReviewResponse(BaseModel):
    """Card review response with FSRS updates."""

    card: MemoryCardResponse
    next_due: datetime
    stability_change: float
    difficulty_change: float
    interval_days: int


class ReviewLogResponse(BaseModel):
    """Review log response."""

    id: UUID
    card_id: UUID
    rating: int
    elapsed_ms: int
    reviewed_at: datetime
    fsrs_stability_before: int
    fsrs_difficulty_before: int
    fsrs_stability_after: int
    fsrs_difficulty_after: int
    fsrs_due_before: datetime
    fsrs_due_after: datetime

    model_config = ConfigDict(from_attributes=True)


class ReviewLogListResponse(BaseModel):
    """Paginated review log list response."""

    items: list[ReviewLogResponse]
    pagination: dict[str, Any]


class ReviewStatsResponse(BaseModel):
    """Review statistics response."""

    total_reviews: int
    successful_reviews: int
    avg_rating: float
    reviews_today: int
    cards_due_today: int
    current_streak: int
    longest_streak: int


class MasteryResponse(BaseModel):
    """Concept mastery response."""

    concept_id: UUID
    concept_name: str
    mastery_score: float | None  # None when no reviews exist (OD-2)
    total_reviews: int
    successful_reviews: int
    last_reviewed: datetime | None = None
    trend: str  # improving, stable, declining


class MasteryListResponse(BaseModel):
    """Mastery list response."""

    items: list[MasteryResponse]
    weak_concepts_count: int
    strong_concepts_count: int


class WeakConceptsResponse(BaseModel):
    """Weak concepts response."""

    items: list[MasteryResponse]
    total: int
