# LearnFlow AI - Analytics Schemas
# Pydantic models for Learning Analytics API

from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class AnalyticsDashboardResponse(BaseModel):
    """Core analytics dashboard response (MVP)."""

    total_reviews: int
    successful_reviews: int
    avg_rating: float
    cards_due: int
    sources_total: int
    sources_ready: int
    current_streak: int
    longest_streak: int
    weak_concepts_count: int


class AnalyticsDashboardExpandedResponse(BaseModel):
    """Expanded analytics dashboard response (P1)."""

    streak_days: int
    total_reviews: int
    total_study_minutes: int
    recall_strength_trend: list[dict[str, Any]]
    concept_mastery_distribution: dict[str, int]
    plan_adherence_rate: float
    weak_concepts_count: int
    reviews_this_week: int
    cards_due_today: int

    # Expanded fields
    daily_review_volume: list[dict[str, Any]]
    weekly_study_time: list[dict[str, Any]]
    concept_mastery_details: list[dict[str, Any]]
    plan_adherence_detail: dict[str, Any]
    retention_curve: list[dict[str, Any]]


class StreakResponse(BaseModel):
    """Streak data response."""

    current_streak: int
    longest_streak: int
    total_days: int
    last_review_date: date | None = None
    streak_start_date: date | None = None


class ConceptMasteryTrendResponse(BaseModel):
    """Concept mastery trend response."""

    concept_id: UUID
    concept_name: str
    mastery_history: list[dict[str, Any]]  # [{date, mastery_score}]
    current_mastery: float
    total_reviews: int
    successful_reviews: int


class ConceptMasteryListResponse(BaseModel):
    """Concept mastery list response."""

    items: list[ConceptMasteryTrendResponse]
    total: int


class ReviewHistoryResponse(BaseModel):
    """Review history response."""

    items: list[dict[str, Any]]  # [{date, count, avg_rating, cards_reviewed}]
    total_reviews: int
    date_range: dict[str, str]


class PlanAdherenceResponse(BaseModel):
    """Plan adherence response."""

    overall_rate: float
    weekly_adherence: list[dict[str, Any]]  # [{week_start, planned, completed, rate}]
    missed_sessions: int
    rescheduled_sessions: int


class AnalyticsExportRequest(BaseModel):
    """Analytics export request."""

    format: str = Field(default="json", pattern="^(json|csv)$")
    start_date: date | None = None
    end_date: date | None = None
    include_reviews: bool = True
    include_sessions: bool = True
    include_mastery: bool = True


class AnalyticsExportResponse(BaseModel):
    """Analytics export response."""

    job_id: UUID
    status: str
    download_url: str | None = None
    expires_at: datetime | None = None


# Task 5: Learning History and Memory Analytics endpoints schemas


class LearningSessionItem(BaseModel):
    """Learning session history item."""

    id: UUID
    date: date
    topic_name: str
    source_id: UUID | None
    cards_reviewed: int
    correct_count: int
    accuracy_pct: float
    duration_minutes: int


class LearningHistoryResponse(BaseModel):
    """Learning history response."""

    items: list[LearningSessionItem]
    total: int
    limit: int
    offset: int


class RecallTrendItem(BaseModel):
    """Recall trend data point."""

    date: date
    recall_rate: float
    reviews: int


class RecallTrendsResponse(BaseModel):
    """Recall trends response."""

    data: list[RecallTrendItem]


class MasterySummaryTopic(BaseModel):
    """Mastery summary per topic."""

    topic_name: str
    mastery_pct: float | None
    total_cards: int
    mature_cards: int
    young_cards: int
    new_cards: int


class MasterySummaryResponse(BaseModel):
    """Mastery summary response."""

    topics: list[MasterySummaryTopic]


class MemoryCardStatsResponse(BaseModel):
    """Memory card stats response."""

    total: int
    new: int
    learning: int
    review: int
    suspended: int
