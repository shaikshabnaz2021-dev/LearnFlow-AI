# LearnFlow AI - EPUB Extraction Skill Models
# Pydantic models for EPUB extraction skill

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ExtractEpubInput(BaseModel):
    """Input for EPUB extraction skill."""

    file_path: str = Field(..., min_length=1, description="Local file path to EPUB file")
    s3_key: str | None = Field(None, description="S3 key if file is in S3")
    s3_bucket: str | None = Field(None, description="S3 bucket if file is in S3")
    max_chapters: int = Field(0, ge=0, description="Maximum chapters to extract (0 = all)")

    model_config = ConfigDict(extra="forbid")


class EpubChapter(BaseModel):
    """Extracted EPUB chapter."""

    chapter_index: int
    title: str
    content: str
    token_count: int
    metadata: dict[str, Any] = {}

    model_config = ConfigDict(extra="forbid")


class ExtractEpubOutput(BaseModel):
    """Output from EPUB extraction skill."""

    title: str
    author: str | None = None
    chapters: list[EpubChapter]
    metadata: dict[str, Any] = {}
    total_chapters: int
    total_chunks: int

    model_config = ConfigDict(extra="forbid")
