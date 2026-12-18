# LearnFlow AI - Generate Free Recall Skill Models
# Pydantic models for free-recall prompt generation skill

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class GenerateFreeRecallInput(BaseModel):
    """Input for free-recall prompt generation skill."""

    concept_ids: list[str] = Field(
        ...,
        min_length=1,
        max_length=5,
        description="Concept IDs to generate free-recall prompts for",
    )
    prompt_type: str = Field(
        default="broad",
        pattern="^(broad|specific|application|teaching)$",
        description="Type of free-recall prompt",
    )
    time_limit_minutes: int = Field(
        default=10, ge=3, le=30, description="Time limit for free-recall in minutes"
    )
    include_cues: bool = Field(False, description="Whether to include retrieval cues")
    model_id: str = Field(default="gpt-4o-mini")

    model_config = ConfigDict(extra="forbid")


class FreeRecallPrompt(BaseModel):
    """Free-recall prompt for a concept."""

    concept_id: str
    prompt_md: str
    prompt_type: str
    time_limit_minutes: int
    expected_elements: list[str] = []
    retrieval_cues: list[str] = []

    model_config = ConfigDict(extra="forbid")


class EvaluationRubric(BaseModel):
    """Rubric for evaluating free-recall responses."""

    completeness: dict[str, Any] = Field(
        ..., description="Completeness criteria with weight and description"
    )
    accuracy: dict[str, Any] = Field(
        ..., description="Accuracy criteria with weight and description"
    )
    depth: dict[str, Any] = Field(..., description="Depth criteria with weight and description")
    connections: dict[str, Any] = Field(
        ..., description="Connections criteria with weight and description"
    )

    model_config = ConfigDict(extra="forbid")


class GenerateFreeRecallOutput(BaseModel):
    """Output from free-recall prompt generation skill."""

    prompts: list[dict[str, Any]]
    evaluation_rubric: dict[str, Any]
    model_id: str
    metadata: dict[str, Any] = {}

    model_config = ConfigDict(extra="forbid")
