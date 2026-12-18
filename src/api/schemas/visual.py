# LearnFlow AI - Visual Schemas (P1)
# Pydantic models for Visual Learning Studio API

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class MindmapCreate(BaseModel):
    """Create mind map request."""

    concepts: list[dict[str, Any]] = Field(
        ..., min_length=1, description="Concepts to include in mind map"
    )
    source_title: str = Field(..., min_length=1, description="Title of the source material")
    style: str = Field(default="hierarchical", pattern="^(hierarchical|radial|organic)$")
    max_depth: int = Field(default=4, ge=1, le=6)
    model_id: str = Field(default="gpt-4o-mini")


class MindmapResponse(BaseModel):
    """Mind map response."""

    id: UUID
    mermaid_code: str
    svg_output: str | None = None
    nodes: list[dict[str, Any]]
    edges: list[dict[str, Any]]
    metadata: dict[str, Any]
    source_title: str
    style: str
    max_depth: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MindmapListResponse(BaseModel):
    """Paginated mind map list response."""

    items: list[MindmapResponse]
    pagination: dict[str, Any]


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


class InfographicCreate(BaseModel):
    """Create infographic request."""

    concept_sets: list[dict[str, Any]] = Field(
        ..., min_length=1, max_length=6, description="Concept sets for 6 panels"
    )
    source_title: str = Field(..., min_length=1, description="Title of the source material")
    theme: str = Field(default="educational", pattern="^(light|dark|educational|minimal)$")
    model_id: str = Field(default="gpt-4o-mini")


class InfographicPanelOutput(BaseModel):
    """Single infographic panel output."""

    panel_index: int
    title: str
    visual_type: str
    mermaid_code: str
    svg_output: str | None = None
    content_summary: str


class InfographicLayout(BaseModel):
    """Infographic layout specification."""

    grid: str = Field(default="2x3", pattern="^(2x3|3x2|1x6)$")
    theme: str = Field(default="educational", pattern="^(light|dark|educational|minimal)$")


class InfographicResponse(BaseModel):
    """Infographic response."""

    id: UUID
    infographic_panels: list[dict[str, Any]]
    layout: dict[str, Any]
    metadata: dict[str, Any]
    source_title: str
    theme: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InfographicListResponse(BaseModel):
    """Paginated infographic list response."""

    items: list[InfographicResponse]
    pagination: dict[str, Any]


class VisualExportRequest(BaseModel):
    """Visual export request."""

    format: str = Field(default="png", pattern="^(png|svg|pdf)$")
    mindmap_ids: list[UUID] | None = None
    infographic_ids: list[UUID] | None = None


class VisualExportResponse(BaseModel):
    """Visual export response."""

    job_id: UUID
    status: str
    download_url: str | None = None
    expires_at: datetime | None = None
