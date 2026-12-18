# LearnFlow AI - PDF Extraction Skill Models
# Pydantic models for PDF extraction skill

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class ExtractPDFInput(BaseModel):
    """Input for PDF extraction skill."""
    file_path: str = Field(..., min_length=1, description="Local file path or S3 key")
    s3_bucket: Optional[str] = Field(None, description="S3 bucket if file is in S3")
    s3_key: Optional[str] = Field(None, description="S3 key if file is in S3")
    max_pages: int = Field(0, ge=0, description="Maximum pages to extract (0 = all)")
    extract_images: bool = Field(False, description="Whether to extract images")

    model_config = ConfigDict(extra="forbid")


class PDFChunk(BaseModel):
    """Extracted PDF chunk with metadata."""
    chunk_index: int
    content: str
    token_count: int
    page_number: int
    metadata: Dict[str, Any] = {}

    model_config = ConfigDict(extra="forbid")


class ExtractPDFOutput(BaseModel):
    """Output from PDF extraction skill."""
    chunks: List[PDFChunk]
    total_pages: int
    total_chunks: int
    extraction_method: str

    model_config = ConfigDict(extra="forbid")