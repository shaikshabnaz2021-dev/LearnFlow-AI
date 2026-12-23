# LearnFlow AI - Google Drive Extraction Skill Models
# Pydantic models for Google Drive extraction skill

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ExtractGDriveInput(BaseModel):
    """Input for Google Drive extraction skill."""

    file_id: str = Field(..., min_length=1, description="Google Drive file ID")
    access_token: str = Field(
        ..., min_length=1, description="OAuth 2.0 access token with drive.readonly scope"
    )
    export_format: str = Field(default="pdf", pattern="^(pdf|docx|csv|txt|html)$")

    model_config = ConfigDict(extra="forbid")


class ExtractGDriveOutput(BaseModel):
    """Output from Google Drive extraction skill."""

    title: str
    mime_type: str
    content: str
    chunks: list[dict[str, Any]]
    file_size: int
    export_format: str
    modified_time: str | None = None

    model_config = ConfigDict(extra="forbid")
