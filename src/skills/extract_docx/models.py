# LearnFlow AI - DOCX Extraction Skill Models
# Pydantic models for DOCX extraction skill

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ExtractDocxInput(BaseModel):
    """Input for DOCX extraction skill."""

    file_path: str = Field(..., min_length=1, description="Local file path to DOCX file")
    s3_key: str | None = Field(None, description="S3 key if file is in S3")
    s3_bucket: str | None = Field(None, description="S3 bucket if file is in S3")
    extract_images: bool = Field(False, description="Whether to extract images")

    model_config = ConfigDict(extra="forbid")


class DocxParagraph(BaseModel):
    """DOCX paragraph with style."""

    index: int
    text: str
    style: str | None = None

    model_config = ConfigDict(extra="forbid")


class DocxTable(BaseModel):
    """DOCX table."""

    index: int
    rows: list[list[str]] = []

    model_config = ConfigDict(extra="forbid")


class ExtractDocxOutput(BaseModel):
    """Output from DOCX extraction skill."""

    title: str
    content: str
    chunks: list[dict[str, Any]]
    paragraphs: list[DocxParagraph] = []
    tables: list[DocxTable] = []

    model_config = ConfigDict(extra="forbid")
