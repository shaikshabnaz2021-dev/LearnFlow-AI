# LearnFlow AI - Source Schemas
# Pydantic models for Knowledge Bank API

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class SourceCreate(BaseModel):
    """Create source request."""
    type: str = Field(..., pattern="^(youtube|pdf|text|markdown|audio|video)$")
    title: str = Field(..., min_length=1, max_length=500)
    original_url: Optional[HttpUrl] = None
    metadata: Optional[Dict[str, Any]] = None
    language: str = Field(default="en", min_length=2, max_length=10)


class SourceUpdate(BaseModel):
    """Update source request."""
    title: Optional[str] = Field(None, min_length=1, max_length=500)
    metadata: Optional[Dict[str, Any]] = None
    language: Optional[str] = Field(None, min_length=2, max_length=10)


class SourceResponse(BaseModel):
    """Source response."""
    id: UUID
    type: str
    title: str
    original_url: Optional[str] = None
    status: str
    error_message: Optional[str] = None
    language: str
    duration_seconds: Optional[int] = None
    metadata: Dict[str, Any]
    chunk_count: int
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class SourceDetailResponse(SourceResponse):
    """Detailed source response with additional info."""
    s3_key: Optional[str] = None
    s3_bucket: Optional[str] = None
    file_size_bytes: Optional[int] = None
    embedding_model_version: Optional[int] = None


class SourceListResponse(BaseModel):
    """Paginated source list response."""
    items: List[SourceResponse]
    pagination: Dict[str, Any]


class SourceStatusResponse(BaseModel):
    """Source processing status response."""
    id: UUID
    status: str
    error_message: Optional[str] = None
    progress: Optional[Dict[str, Any]] = None
    completed_at: Optional[datetime] = None


class SourceChunkResponse(BaseModel):
    """Source chunk response."""
    id: UUID
    source_id: UUID
    chunk_index: int
    content: str
    token_count: int
    metadata: Dict[str, Any]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SourceChunkListResponse(BaseModel):
    """Paginated source chunk list response."""
    items: List[SourceChunkResponse]
    pagination: Dict[str, Any]


class SearchRequest(BaseModel):
    """Search request."""
    query: str = Field(..., min_length=1, max_length=1000)
    mode: str = Field(default="hybrid", pattern="^(hybrid|vector|fts)$")
    filters: Optional[Dict[str, Any]] = None
    limit: int = Field(default=10, ge=1, le=100)
    cursor: Optional[str] = None


class SearchResultItem(BaseModel):
    """Search result item."""
    type: str
    id: UUID
    title: str
    source_type: Optional[str] = None
    score: float
    highlights: List[str] = []
    matched_fields: List[str] = []


class SearchResponse(BaseModel):
    """Search response."""
    items: List[SearchResultItem]
    pagination: Dict[str, Any]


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