# LearnFlow AI - Notion Extraction Skill Models
# Pydantic models for Notion extraction skill

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ExtractNotionInput(BaseModel):
    """Input for Notion extraction skill."""

    page_id: str | None = Field(None, description="Notion page ID to extract")
    database_id: str | None = Field(None, description="Notion database ID to extract")
    access_token: str = Field(..., min_length=1, description="Notion OAuth access token")
    recursive: bool = Field(True, description="Recursively extract child pages")
    max_depth: int = Field(5, ge=1, le=10, description="Maximum recursion depth for child pages")

    model_config = ConfigDict(extra="forbid")


class NotionPageChunk(BaseModel):
    """Notion page content chunk."""

    chunk_index: int
    content: str
    token_count: int
    metadata: dict[str, Any] = {}

    model_config = ConfigDict(extra="forbid")


class NotionPageOutput(BaseModel):
    """Extracted Notion page."""

    page_id: str
    title: str
    content: str
    chunks: list[NotionPageChunk]
    metadata: dict[str, Any] = {}

    model_config = ConfigDict(extra="forbid")


class NotionDatabaseRow(BaseModel):
    """Notion database row."""

    row_id: str
    properties: dict[str, Any] = {}

    model_config = ConfigDict(extra="forbid")


class NotionDatabaseOutput(BaseModel):
    """Extracted Notion database."""

    database_id: str
    title: str
    rows: list[dict[str, Any]] = []

    model_config = ConfigDict(extra="forbid")


class ExtractNotionOutput(BaseModel):
    """Output from Notion extraction skill."""

    pages: list[NotionPageOutput] = []
    databases: list[NotionDatabaseOutput] = []
    metadata: dict[str, Any] = {}

    model_config = ConfigDict(extra="forbid")
