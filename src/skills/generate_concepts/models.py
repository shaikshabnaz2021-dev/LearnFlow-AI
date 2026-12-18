# LearnFlow AI - Extract Concepts Skill Models
# Pydantic models for concept extraction skill

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class ExtractConceptsInput(BaseModel):
    """Input for concept extraction skill."""
    chunks: List[Dict[str, Any]] = Field(..., min_length=1, description="Source chunks")
    source_title: str = Field(..., min_length=1, description="Title of the source")
    source_type: str = Field(..., pattern="^(youtube|pdf|text|markdown|audio|video)$")
    model_id: str = Field(default="gpt-4o-mini")

    model_config = ConfigDict(extra="forbid")


class ExtractedConcept(BaseModel):
    """Extracted concept with metadata."""
    name: str
    definition: str
    description: Optional[str] = None
    aliases: List[str] = []
    relationships: Dict[str, str] = {}
    chunk_indices: List[int] = []
    confidence: float = Field(default=0.9, ge=0.0, le=1.0)

    model_config = ConfigDict(extra="forbid")


class ExtractConceptsOutput(BaseModel):
    """Output from concept extraction skill."""
    concepts: List[ExtractedConcept]
    model_id: str
    extraction_metadata: Dict[str, Any] = {}

    model_config = ConfigDict(extra="forbid")