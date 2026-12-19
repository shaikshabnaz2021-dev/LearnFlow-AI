# LearnFlow AI - Text Extraction Skill Models
# Pydantic models for text extraction skill

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ExtractTextInput(BaseModel):
    """Input for text extraction skill."""

    content: str = Field(..., min_length=1, description="Raw text or markdown content")
    source_type: str = Field(
        default="text", pattern="^(text|markdown)$", description="Type of text content"
    )
    metadata: dict[str, Any] | None = Field(default_factory=dict, description="Additional metadata")

    model_config = ConfigDict(extra="forbid")


class TextChunk(BaseModel):
    """Text chunk with metadata."""

    chunk_index: int
    content: str
    token_count: int
    metadata: dict[str, Any] = {}

    model_config = ConfigDict(extra="forbid")


class ExtractTextOutput(BaseModel):
    """Output from text extraction skill."""

    chunks: list[dict[str, Any]]
    total_chunks: int
    cleaning_applied: list[str]

    model_config = ConfigDict(extra="forbid")
