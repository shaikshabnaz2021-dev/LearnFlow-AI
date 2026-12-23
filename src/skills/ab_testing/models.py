# LearnFlow AI - A/B Testing Framework Models
# Pydantic models for A/B testing framework

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ExperimentStatus(str, Enum):
    DRAFT = "draft"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    STOPPED = "stopped"


class VariantStatus(str, Enum):
    ACTIVE = "active"
    PAUSED = "paused"
    STOPPED = "stopped"


class TestResult(str, Enum):
    IMPLEMENT_VARIANT = "implement_variant"
    KEEP_CONTROL = "keep_control"
    EXTEND_EXPERIMENT = "extend_experiment"
    STOP_EXPERIMENT = "stop_experiment"


class ExperimentConfig(BaseModel):
    """Experiment configuration."""

    name: str
    hypothesis: str
    variants: list[dict[str, Any]]
    primary_metric: str
    success_criteria: dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(extra="forbid")


class VariantConfig(BaseModel):
    """Variant configuration."""

    id: str
    name: str
    weight: float = Field(ge=0, le=1)
    config: dict[str, Any] = {}

    model_config = ConfigDict(extra="forbid")


class SuccessCriteria(BaseModel):
    """Success criteria for experiment."""

    minimum_detectable_effect: float = Field(default=0.05, ge=0.01, le=0.5)
    alpha: float = Field(default=0.05, ge=0.001, le=0.1)
    power: float = Field(default=0.8, ge=0.5, le=0.99)
    minimum_sample_size: int = Field(default=1000, ge=100)

    model_config = ConfigDict(extra="forbid")


class ExperimentConfigInput(BaseModel):
    """Experiment configuration input."""

    name: str
    hypothesis: str
    variants: list[VariantConfig]
    primary_metric: str
    success_criteria: SuccessCriteria = Field(default_factory=SuccessCriteria)

    model_config = ConfigDict(extra="forbid")


class CreateExperimentInput(BaseModel):
    """Input for creating an experiment."""

    experiment_config: ExperimentConfigInput

    model_config = ConfigDict(extra="forbid")


class AssignVariantInput(BaseModel):
    """Input for assigning user to variant."""

    experiment_id: str
    user_id: str

    model_config = ConfigDict(extra="forbid")


class RecordEventInput(BaseModel):
    """Input for recording experiment event."""

    experiment_id: str
    user_id: str
    event_name: str
    event_value: float = 1.0
    properties: dict[str, Any] = {}

    model_config = ConfigDict(extra="forbid")


class ExperimentResultInput(BaseModel):
    """Input for getting experiment results."""

    experiment_id: str
    confidence_level: float = 0.95

    model_config = ConfigDict(extra="forbid")


class StopExperimentInput(BaseModel):
    """Input for stopping an experiment."""

    experiment_id: str
    reason: str

    model_config = ConfigDict(extra="forbid")


# Output models
class VariantAssignmentOutput(BaseModel):
    """Output for variant assignment."""

    variant_id: str
    variant_name: str
    config: dict[str, Any]

    model_config = ConfigDict(extra="forbid")


class ExperimentOutput(BaseModel):
    """Experiment output."""

    experiment_id: str
    name: str
    status: str
    variants: list[dict[str, Any]]
    created_at: datetime

    model_config = ConfigDict(extra="forbid")


class VariantResult(BaseModel):
    """Variant result in experiment."""

    variant_id: str
    sample_size: int
    conversions: int
    conversion_rate: float
    confidence_interval: list[float]

    model_config = ConfigDict(extra="forbid")


class ExperimentResultsOutput(BaseModel):
    """Experiment results output."""

    experiment_id: str
    status: str
    variants: list[dict[str, Any]]
    primary_metric: dict[str, Any]
    recommendation: str
    recommendation_reason: str

    model_config = ConfigDict(extra="forbid")


class StopExperimentOutput(BaseModel):
    experiment_id: str
    status: str
    reason: str

    model_config = ConfigDict(extra="forbid")
