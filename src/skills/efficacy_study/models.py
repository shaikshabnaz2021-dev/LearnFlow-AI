# LearnFlow AI - Efficacy Study Skill Models
# Pydantic models for efficacy study framework with RCT design

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class StudyDesignType(str, Enum):
    RCT = "rct"
    QUASI_EXPERIMENTAL = "quasi_experimental"
    PRE_POST = "pre_post"
    LONGITUDINAL = "longitudinal"


class StudyStatus(str, Enum):
    DRAFT = "draft"
    RECRUITING = "recruiting"
    ACTIVE = "active"
    COMPLETED = "completed"
    ANALYZED = "analyzed"
    PUBLISHED = "published"


class GroupAssignment(str, Enum):
    TREATMENT = "treatment"
    CONTROL = "control"
    WAITLIST = "waitlist"


class ParticipantStatus(str, Enum):
    ENROLLED = "enrolled"
    ACTIVE = "active"
    COMPLETED = "completed"
    WITHDRAWN = "withdrawn"
    LOST_TO_FOLLOWUP = "lost_to_followup"


class AssessmentType(str, Enum):
    PRE_TEST = "pre_test"
    POST_TEST = "post_test"
    FOLLOWUP = "followup"
    RETENTION = "retention"


class TestType(str, Enum):
    T_TEST = "t_test"
    ANOVA = "anova"
    MIXED_MODEL = "mixed_model"
    SURVIVAL = "survival"


class AdjustmentMethod(str, Enum):
    NONE = "none"
    BONFERRONI = "bonferroni"
    HOLM = "holm"
    FDR = "fdr"


class RandomizationScheme(str, Enum):
    SIMPLE = "simple"
    BLOCK = "block"
    STRATIFIED = "stratified"
    ADAPTIVE = "adaptive"


class TestType(str, Enum):
    T_TEST = "t_test"
    ANOVA = "anova"
    MIXED_MODEL = "mixed_model"
    SURVIVAL = "survival"


# Input models
class StudyDesignInput(BaseModel):
    """Study design configuration."""

    design_type: str = Field(
        default="rct", pattern="^(rct|quasi_experimental|pre_post|longitudinal)$"
    )
    primary_outcome: str = Field(..., description="Primary outcome measure")
    secondary_outcomes: list[str] = Field(default_factory=list)
    sample_size_per_group: int = Field(..., ge=10, le=10000)
    randomization_ratio: float = Field(default=1.0, ge=0.1, le=10.0)
    duration_weeks: int = Field(..., ge=1, le=52)
    inclusion_criteria: list[str] = Field(default_factory=list)
    exclusion_criteria: list[str] = Field(default_factory=list)
    primary_endpoint: str = Field(..., description="Primary endpoint definition")
    statistical_analysis_plan: dict[str, Any] = Field(default_factory=dict)
    randomization_scheme: str = Field(
        default="block", pattern="^(simple|block|stratified|adaptive)$"
    )

    model_config = ConfigDict(extra="forbid")


class StatisticalAnalysisPlanInput(BaseModel):
    """Statistical analysis plan input."""

    alpha: float = Field(default=0.05, ge=0.001, le=0.2)
    power: float = Field(default=0.8, ge=0.5, le=0.99)
    effect_size: float = Field(default=0.5, ge=0.1, le=2.0)
    test_type: str = Field(default="t_test", pattern="^(t_test|anova|mixed_model|survival)$")
    adjustment_method: str = Field(default="holm", pattern="^(none|bonferroni|holm|fdr)$")
    interim_analyses: int = Field(default=0, ge=0, le=5)
    missing_data_strategy: str = Field(
        default="multiple_imputation",
        pattern="^(complete_case|multiple_imputation|last_observation|worst_case)$",
    )

    model_config = ConfigDict(extra="forbid")


class StudyDesignInput(BaseModel):
    """Complete study design input."""

    design_type: str = Field(
        default="rct", pattern="^(rct|quasi_experimental|pre_post|longitudinal)$"
    )
    primary_outcome: str
    secondary_outcomes: list[str] = Field(default_factory=list)
    sample_size_per_group: int = Field(..., ge=10, le=10000)
    randomization_ratio: float = Field(default=1.0, ge=0.1, le=10.0)
    duration_weeks: int = Field(..., ge=1, le=52)
    inclusion_criteria: list[str] = Field(default_factory=list)
    exclusion_criteria: list[str] = Field(default_factory=list)
    primary_endpoint: str
    statistical_analysis_plan: StatisticalAnalysisPlanInput = Field(
        default_factory=StatisticalAnalysisPlanInput
    )
    randomization_scheme: str = Field(
        default="block", pattern="^(simple|block|stratified|adaptive)$"
    )

    model_config = ConfigDict(extra="forbid")


# Input models
class EfficacyStudyInput(BaseModel):
    """Input for efficacy study skill."""

    action: str = Field(
        ...,
        pattern="^(create_study|enroll_participant|record_assessment|get_results|generate_report)$",
    )
    study_id: str | None = Field(None, description="Study identifier")
    user_id: str | None = Field(None, description="Participant user ID")
    study_design: StudyDesignInput | None = Field(None, description="Study design configuration")

    model_config = ConfigDict(extra="forbid")


class EnrollParticipantInput(BaseModel):
    """Input for enrolling a participant."""

    study_id: str = Field(..., description="Study identifier")
    user_id: str = Field(..., description="Participant user ID")
    group_assignment: str | None = Field(None, pattern="^(treatment|control|waitlist)$")

    model_config = ConfigDict(extra="forbid")


class AssessmentInput(BaseModel):
    """Input for recording assessment results."""

    study_id: str
    participant_id: str
    assessment_type: str = Field(..., pattern="^(pre_test|post_test|followup|retention)$")
    scores: dict[str, float] = Field(..., description="Assessment scores by domain")
    completed_at: datetime | None = Field(default_factory=datetime.utcnow)

    model_config = ConfigDict(extra="forbid")


class GetResultsInput(BaseModel):
    """Input for getting study results."""

    study_id: str
    include_subgroup_analyses: bool = True
    include_safety: bool = True

    model_config = ConfigDict(extra="forbid")


class GenerateReportInput(BaseModel):
    """Input for generating study report."""

    study_id: str
    format: str = Field(default="markdown", pattern="^(markdown|html|pdf)$")
    include_appendices: bool = True

    model_config = ConfigDict(extra="forbid")


# Output models
class StudyOutput(BaseModel):
    """Created study object."""

    study_id: str
    status: str
    design_summary: dict[str, Any]
    enrollment_target: int
    current_enrollment: int
    randomization_scheme: str
    timeline: dict[str, Any]

    model_config = ConfigDict(extra="forbid")


class ParticipantOutput(BaseModel):
    """Enrolled participant."""

    participant_id: str
    study_id: str
    group_assignment: str
    enrollment_date: datetime
    baseline_assessment: dict[str, Any] = {}
    current_status: str = "enrolled"

    model_config = ConfigDict(extra="forbid")


class AssessmentResultOutput(BaseModel):
    """Assessment result for a participant."""

    assessment_id: str
    participant_id: str
    assessment_type: str
    scores: dict[str, float]
    completed_at: datetime

    model_config = ConfigDict(extra="forbid")


class PrimaryOutcomeResult(BaseModel):
    """Primary outcome analysis result."""

    effect_size: float
    confidence_interval: list[float]
    p_value: float
    statistical_significance: bool
    power_achieved: float

    model_config = ConfigDict(extra="forbid")


class SecondaryOutcomeResult(BaseModel):
    """Secondary outcome analysis result."""

    outcome_name: str
    effect_size: float
    confidence_interval: list[float]
    p_value: float
    statistical_significance: bool

    model_config = ConfigDict(extra="forbid")


class SubgroupAnalysis(BaseModel):
    """Subgroup analysis result."""

    subgroup: str
    effect_size: float
    confidence_interval: list[float]
    p_value: float
    sample_size: int

    model_config = ConfigDict(extra="forbid")


class SafetyEvent(BaseModel):
    """Safety event."""

    event_type: str
    severity: str
    related: bool
    description: str
    date: datetime

    model_config = ConfigDict(extra="forbid")


class StudyResultsOutput(BaseModel):
    """Complete study results."""

    study_id: str
    primary_outcome: PrimaryOutcomeResult
    secondary_outcomes: list[SecondaryOutcomeResult] = []
    subgroup_analyses: list[SubgroupAnalysis] = []
    safety_events: list[SafetyEvent] = []
    conclusions: str
    recommendations: list[str] = []
    limitations: list[str] = []

    model_config = ConfigDict(extra="forbid")


class ReportOutput(BaseModel):
    """Formatted study report."""

    study_id: str
    title: str
    abstract: str
    background: str
    methods: str
    results: str
    discussion: str
    conclusions: str
    references: list[str] = []
    tables: list[dict[str, Any]] = []
    figures: list[dict[str, Any]] = []

    model_config = ConfigDict(extra="forbid")


# Input type unions
EfficacyStudyInput = BaseModel
EfficacyStudyInput.__annotations__ = {
    "action": str,
    "study_id": Optional[str],
    "user_id": Optional[str],
    "study_design": Optional[StudyDesignInput],
}


# Make EfficacyStudyInput accept multiple action types
class EfficacyStudyInput(BaseModel):
    action: str = Field(
        ...,
        pattern="^(create_study|enroll_participant|record_assessment|get_results|generate_report)$",
    )
    study_id: str | None = None
    user_id: str | None = None
    study_design: StudyDesignInput | None = None
    participant_data: dict | None = None
    assessment_data: dict | None = None
    report_options: dict | None = None

    model_config = ConfigDict(extra="forbid")


# Update the model_config for all output models
StudyOutput.model_config = ConfigDict(extra="forbid")
ParticipantOutput.model_config = ConfigDict(extra="forbid")
AssessmentResultOutput.model_config = ConfigDict(extra="forbid")
PrimaryOutcomeResult.model_config = ConfigDict(extra="forbid")
SecondaryOutcomeResult.model_config = ConfigDict(extra="forbid")
SubgroupAnalysis.model_config = ConfigDict(extra="forbid")
SafetyEvent.model_config = ConfigDict(extra="forbid")
StudyResultsOutput.model_config = ConfigDict(extra="forbid")
ReportOutput.model_config = ConfigDict(extra="forbid")
