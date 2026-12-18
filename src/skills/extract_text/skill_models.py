# LearnFlow AI - Text Extraction Skill Models
# Pydantic models for text extraction skill

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class ExtractTextInput(BaseModel):
    """Input for text extraction skill."""
    content: str = Field(..., min_length=1, description="Raw text or markdown content")
    source_type: str = Field(default="text", pattern="^(text|markdown)$", description="Type of text content")
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional metadata")

    model_config = ConfigDict(extra="forbid")


class TextChunk(BaseModel):
    """Text chunk with metadata."""
    chunk_index: int
    content: str
    token_count: int
    metadata: Dict[str, Any] = {}

    model_config = ConfigDict(extra="forbid")


class ExtractTextOutput(BaseModel):
    """Output from text extraction skill."""
    chunks: List[Dict[str, Any]]
    total_chunks: int
    cleaning_applied: List[str]

    model_config = ConfigDict(extra="forbid")