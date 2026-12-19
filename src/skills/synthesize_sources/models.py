# LearnFlow AI - Synthesize Sources Skill Models
# Pydantic models for cross-source synthesis skill

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class SynthesizeSourcesInput(BaseModel):
    """Input for cross-source synthesis skill."""

    source_ids: list[str] = Field(
        ..., min_length=2, max_length=10, description="Source IDs to synthesize (2-10 sources)"
    )
    synthesis_type: str = Field(
        ...,
        pattern="^(compare|contrast|integrate|gap_analysis)$",
        description="Type of synthesis to perform",
    )
    model_id: str = Field(default="gpt-4o-mini", description="LLM model to use")
    focus_areas: list[str] | None = Field(
        default=None, description="Specific topics or questions to focus on"
    )

    model_config = ConfigDict(extra="forbid")


class SynthesisCitation(BaseModel):
    """Citation for a claim in the synthesis report."""

    chunk_id: str = Field(..., format="uuid", description="Chunk UUID")
    text: str = Field(..., description="Relevant text excerpt")
    source_id: str = Field(..., format="uuid", description="Source UUID")
    source_title: str = Field(..., description="Source title")

    model_config = ConfigDict(extra="forbid")


class AgreementPoint(BaseModel):
    """Point of agreement between sources."""

    claim: str = Field(..., description="The agreed-upon claim")
    supporting_sources: list[str] = Field(..., description="Source IDs supporting this claim")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score 0.0-1.0")

    model_config = ConfigDict(extra="forbid")


class ContradictionPoint(BaseModel):
    """Point of contradiction between sources."""

    claim: str = Field(..., description="The conflicting claim")
    conflicting_sources: list[str] = Field(
        ..., description="Source IDs with conflicting information"
    )
    resolution: str = Field(..., description="Suggested resolution or note")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence in the contradiction")

    model_config = ConfigDict(extra="forbid")


class GapAnalysisItem(BaseModel):
    """Gap analysis item."""

    topic: str = Field(..., description="Topic with coverage gaps")
    missing_from: list[str] = Field(..., description="Source IDs missing this topic")
    suggestion: str = Field(..., description="Suggestion for filling the gap")

    model_config = ConfigDict(extra="forbid")


class SynthesizeSourcesOutput(BaseModel):
    """Output from cross-source synthesis skill."""

    synthesis_report: str = Field(..., description="Markdown synthesis report")
    key_agreements: list[AgreementPoint] = Field(
        default_factory=list, description="Points where sources agree"
    )
    key_contradictions: list[dict[str, Any]] = Field(
        default_factory=list, description="Points where sources disagree"
    )
    gap_analysis: list[dict[str, Any]] = Field(
        default_factory=list, description="Topics covered by some sources but missing from others"
    )
    citations: list[dict[str, Any]] = Field(
        default_factory=list, description="Citations for all claims in the report"
    )

    model_config = ConfigDict(extra="forbid")
