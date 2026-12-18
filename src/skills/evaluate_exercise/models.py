# LearnFlow AI - Evaluate Exercise Skill Models
# Pydantic models for exercise evaluation skill

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class EvaluateExerciseInput(BaseModel):
    """Input for exercise evaluation skill."""

    exercise_id: str = Field(..., description="Exercise being evaluated")
    exercise_type: str = Field(..., pattern="^(scenario|coding|essay|mcq|project)$")
    rubric: dict[str, Any] = Field(
        ..., description="Exercise rubric with criteria and passing score"
    )
    answer: dict[str, Any] = Field(
        ..., description="Submitted answer matching expected_answer_shape"
    )
    model_id: str = Field(default="gpt-4o-mini")

    model_config = ConfigDict(extra="forbid")


class CriterionEvaluation(BaseModel):
    """Evaluation of a single rubric criterion."""

    criterion_name: str
    score: float = Field(ge=0.0, le=1.0, description="Score 0.0-1.0")
    feedback: str = Field(..., description="Specific feedback for this criterion")
    weight: float = Field(ge=0.0, le=1.0)


class EvaluateExerciseOutput(BaseModel):
    """Output from exercise evaluation skill."""

    evaluation: dict[str, Any] = Field(
        ..., description="Structured evaluation with scores, feedback, and pass/fail"
    )
    mastery_delta: float = Field(
        ge=-1.0, le=1.0, description="Change in concept mastery (-1.0 to 1.0)"
    )
    passed: bool = Field(..., description="Whether the attempt passed")
    feedback_md: str = Field(..., description="Detailed feedback in markdown")

    model_config = ConfigDict(extra="forbid")
