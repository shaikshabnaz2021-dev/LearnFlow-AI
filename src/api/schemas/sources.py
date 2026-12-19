# LearnFlow AI - Source Schemas
# Pydantic models for Knowledge Bank API

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class SourceCreate(BaseModel):
    """Create source request."""

    type: str = Field(..., pattern="^(youtube|pdf|text|markdown|audio|video)$")
    title: str = Field(..., min_length=1, max_length=500)
    original_url: HttpUrl | None = None
    metadata: dict[str, Any] | None = None
    language: str = Field(default="en", min_length=2, max_length=10)


class SourceUpdate(BaseModel):
    """Update source request."""

    title: str | None = Field(None, min_length=1, max_length=500)
    metadata: dict[str, Any] | None = None
    language: str | None = Field(None, min_length=2, max_length=10)


class SourceResponse(BaseModel):
    """Source response."""

    id: UUID
    type: str
    title: str
    original_url: str | None = None
    status: str
    error_message: str | None = None
    language: str
    duration_seconds: int | None = None
    metadata: dict[str, Any]
    chunk_count: int
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class SourceDetailResponse(SourceResponse):
    """Detailed source response with additional info."""

    s3_key: str | None = None
    s3_bucket: str | None = None
    file_size_bytes: int | None = None
    embedding_model_version: int | None = None


class SourceListResponse(BaseModel):
    """Paginated source list response."""

    items: list[SourceResponse]
    pagination: dict[str, Any]


class SourceStatusResponse(BaseModel):
    """Source processing status response."""

    id: UUID
    status: str
    error_message: str | None = None
    progress: dict[str, Any] | None = None
    completed_at: datetime | None = None


class SourceChunkResponse(BaseModel):
    """Source chunk response."""

    id: UUID
    source_id: UUID
    chunk_index: int
    content: str
    token_count: int
    metadata: dict[str, Any]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SourceChunkListResponse(BaseModel):
    """Paginated source chunk list response."""

    items: list[SourceChunkResponse]
    pagination: dict[str, Any]


class SearchRequest(BaseModel):
    """Search request."""

    query: str = Field(..., min_length=1, max_length=1000)
    mode: str = Field(default="hybrid", pattern="^(hybrid|vector|fts)$")
    filters: dict[str, Any] | None = None
    limit: int = Field(default=10, ge=1, le=100)
    cursor: str | None = None


class SearchResultItem(BaseModel):
    """Search result item."""

    type: str
    id: UUID
    title: str
    source_type: str | None = None
    score: float
    highlights: list[str] = []
    matched_fields: list[str] = []


class SearchResponse(BaseModel):
    """Search response."""

    items: list[SearchResultItem]
    pagination: dict[str, Any]


class SourceRetryRequest(BaseModel):
    """Retry failed source import."""

    force: bool = False


class SourceImportResponse(BaseModel):
    """Source import response (async)."""

    id: UUID
    job_id: UUID
    status: str
    message: str

    model_config = ConfigDict(from_attributes=True)
