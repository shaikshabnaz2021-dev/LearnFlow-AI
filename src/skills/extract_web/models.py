# LearnFlow AI - Web Extraction Skill Models
# Pydantic models for web/article extraction skill

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class ExtractWebInput(BaseModel):
    """Input for web extraction skill."""

    url: HttpUrl = Field(..., description="Web URL to extract content from")
    include_images: bool = Field(False, description="Whether to extract image URLs")
    include_links: bool = Field(False, description="Whether to extract link URLs")
    timeout_seconds: int = Field(30, ge=5, le=120, description="Request timeout in seconds")
    max_retries: int = Field(2, ge=0, le=5, description="Maximum retry attempts")

    model_config = ConfigDict(extra="forbid")


class WebChunk(BaseModel):
    """Extracted web chunk with metadata."""

    chunk_index: int
    content: str
    token_count: int
    metadata: dict[str, Any] = {}

    model_config = ConfigDict(extra="forbid")


class ExtractWebOutput(BaseModel):
    """Output from web extraction skill."""

    title: str
    author: str | None = None
    date_published: str | None = None
    content: str
    chunks: list[WebChunk]
    metadata: dict[str, Any] = {}
    extraction_method: str

    model_config = ConfigDict(extra="forbid")
