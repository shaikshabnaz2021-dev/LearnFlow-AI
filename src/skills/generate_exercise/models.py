# LearnFlow AI - Generate Exercise Skill Models
# Pydantic models for exercise generation skill

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class GenerateExerciseInput(BaseModel):
    """Input for exercise generation skill."""

    concept_id: str = Field(..., description="Target concept ID")
    concept_name: str = Field(..., min_length=1, description="Name of the target concept")
    concept_definition: str = Field(..., min_length=1, description="Definition of the concept")
    exercise_type: str = Field(..., pattern="^(scenario|coding|essay|mcq|project)$")
    difficulty: str = Field(default="beginner", pattern="^(beginner|applied|interview)$")
    context: str = Field(default="", description="Additional context or scenario setup")
    model_id: str = Field(default="gpt-4o-mini")

    model_config = ConfigDict(extra="forbid")


class GenerateExerciseOutput(BaseModel):
    """Output from exercise generation skill."""

    exercise_id: str
    exercise_type: str
    prompt_md: str
    rubric: dict[str, Any]
    difficulty: str
    expected_answer_shape: dict[str, Any] | None = None
    metadata: dict[str, Any] = {}

    model_config = ConfigDict(extra="forbid")
