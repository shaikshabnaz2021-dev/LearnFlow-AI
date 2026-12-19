# LearnFlow AI - Generate Mindmap Skill Models
# Pydantic models for mind map generation skill

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class GenerateMindmapInput(BaseModel):
    """Input for mind map generation skill."""

    concepts: list[dict[str, Any]] = Field(
        ..., min_length=1, description="Concepts to include in mind map"
    )
    source_title: str = Field(..., min_length=1, description="Title of the source material")
    style: str = Field(default="hierarchical", pattern="^(hierarchical|radial|organic)$")
    max_depth: int = Field(default=4, ge=1, le=6)
    model_id: str = Field(default="gpt-4o-mini")

    model_config = ConfigDict(extra="forbid")


class MindmapNode(BaseModel):
    """Mind map node."""

    id: str
    label: str
    parent_id: str | None = None
    level: int = 0
    concept_id: str | None = None

    model_config = ConfigDict(extra="forbid")


class MindmapEdge(BaseModel):
    """Mind map edge connecting nodes."""

    source: str
    target: str
    label: str | None = None

    model_config = ConfigDict(extra="forbid")


class GenerateMindmapOutput(BaseModel):
    """Output from mind map generation skill."""

    mermaid_code: str
    svg_output: str | None = None
    nodes: list[MindmapNode]
    edges: list[MindmapEdge]
    metadata: dict[str, Any] = {}

    model_config = ConfigDict(extra="forbid")
