# LearnFlow AI - Generate Infographic Skill Models
# Pydantic models for infographic generation skill

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class InfographicPanelInput(BaseModel):
    """Input for a single infographic panel."""

    concept_id: str
    name: str
    key_points: list[str] = []
    visual_type: str = Field(
        default="concept_map",
        pattern="^(process|comparison|timeline|hierarchy|statistics|concept_map)$",
    )
    priority: int = Field(default=1, ge=1, le=6)

    model_config = ConfigDict(extra="forbid")


class GenerateInfographicInput(BaseModel):
    """Input for infographic generation skill."""

    concept_sets: list[InfographicPanelInput] = Field(..., min_length=1, max_length=6)
    source_title: str = Field(..., min_length=1, description="Title of the source material")
    theme: str = Field(default="educational", pattern="^(light|dark|educational|minimal)$")
    model_id: str = Field(default="gpt-4o-mini")

    model_config = ConfigDict(extra="forbid")


class InfographicPanelOutput(BaseModel):
    """Single infographic panel output."""

    panel_index: int
    title: str
    visual_type: str
    mermaid_code: str
    svg_output: str | None = None
    content_summary: str

    model_config = ConfigDict(extra="forbid")


class InfographicLayout(BaseModel):
    """Infographic layout specification."""

    grid: str = Field(default="2x3", pattern="^(2x3|3x2|1x6)$")
    theme: str = Field(default="educational", pattern="^(light|dark|educational|minimal)$")

    model_config = ConfigDict(extra="forbid")


class GenerateInfographicOutput(BaseModel):
    """Output from infographic generation skill."""

    infographic_panels: list[dict[str, Any]]
    layout: InfographicLayout
    metadata: dict[str, Any] = {}

    model_config = ConfigDict(extra="forbid")
