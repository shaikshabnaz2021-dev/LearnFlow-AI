# LearnFlow AI - Exercise Schemas (P1)
# Pydantic models for Application Coach API

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ExerciseCreate(BaseModel):
    """Create exercise request."""

    concept_id: UUID
    exercise_type: str = Field(..., pattern="^(scenario|coding|essay|mcq|project)$")
    difficulty: str = Field(default="beginner", pattern="^(beginner|applied|interview)$")
    context: str | None = None


class ExerciseResponse(BaseModel):
    """Exercise response."""

    id: UUID
    exercise_type: str
    prompt_md: str
    rubric: dict[str, Any]
    difficulty: str
    expected_answer_shape: dict[str, Any] | None = None
    concept_id: UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ExerciseListResponse(BaseModel):
    """Paginated exercise list response."""

    items: list[ExerciseResponse]
    pagination: dict[str, Any]


class ExerciseDifficultyLevelsResponse(BaseModel):
    """Available exercise difficulty levels."""

    levels: list[dict[str, Any]]


class ExerciseAttemptCreate(BaseModel):
    """Submit exercise attempt request."""

    answer: dict[str, Any] = Field(..., description="Answer matching expected_answer_shape")


class ExerciseAttemptResponse(BaseModel):
    """Exercise attempt response with evaluation."""

    id: UUID
    exercise_id: UUID
    answer: dict[str, Any]
    evaluation: dict[str, Any]
    mastery_delta: float
    attempted_at: datetime
    duration_seconds: int | None = None

    model_config = ConfigDict(from_attributes=True)


class ExerciseAttemptListResponse(BaseModel):
    """Paginated exercise attempt list response."""

    items: list[ExerciseAttemptResponse]
    pagination: dict[str, Any]


class FreeRecallEvaluateRequest(BaseModel):
    """Request to evaluate free-recall answer."""

    card_id: UUID
    user_answer: str = Field(..., min_length=1, max_length=10000)


class FreeRecallEvaluateResponse(BaseModel):
    """Response from free-recall evaluation."""

    evaluation_status: Literal["evaluated", "unevaluable"] = "evaluated"
    mastery_score: float | None = Field(None, ge=0, le=1)
    score: float = Field(..., ge=0.0, le=1.0, description="Score between 0.0 and 1.0")
    correct: bool = Field(..., description="True if score >= 0.7")
    feedback: str = Field(..., description="Feedback on the answer")
    key_points_hit: list[str] = Field(
        default_factory=list, description="Key points correctly recalled"
    )
    key_points_missed: list[str] = Field(
        default_factory=list, description="Key points not recalled"
    )

    model_config = ConfigDict(from_attributes=True)
