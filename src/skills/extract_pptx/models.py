# LearnFlow AI - PPTX Extraction Skill Models
# Pydantic models for PPTX extraction skill

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ExtractPptxInput(BaseModel):
    """Input for PPTX extraction skill."""

    file_path: str = Field(..., min_length=1, description="Local file path to PPTX file")
    s3_key: str | None = Field(None, description="S3 key if file is in S3")
    s3_bucket: str | None = Field(None, description="S3 bucket if file is in S3")
    extract_notes: bool = Field(True, description="Whether to extract speaker notes")
    extract_images: bool = Field(False, description="Whether to extract images")

    model_config = ConfigDict(extra="forbid")


class PptxShape(BaseModel):
    """PPTX shape with text and position."""

    shape_type: str
    text: str
    left: int
    top: int
    width: int
    height: int

    model_config = ConfigDict(extra="forbid")


class PptxSlide(BaseModel):
    """PPTX slide with content and layout."""

    slide_index: int
    title: str
    content: str
    notes: str
    shapes: list[PptxShape] = []

    model_config = ConfigDict(extra="forbid")


class ExtractPptxOutput(BaseModel):
    """Output from PPTX extraction skill."""

    title: str
    slides: list[PptxSlide]
    chunks: list[dict[str, Any]]

    model_config = ConfigDict(extra="forbid")
