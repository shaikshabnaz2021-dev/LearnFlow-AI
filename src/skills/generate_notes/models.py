# LearnFlow AI - Generate Notes Skill Models
# Pydantic models for notes generation skill

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class GenerateNotesInput(BaseModel):
    """Input for notes generation skill."""
    chunks: List[Dict[str, Any]] = Field(..., min_length=1, description="Source chunks")
    source_title: str = Field(..., min_length=1, description="Title of the source")
    source_type: str = Field(..., pattern="^(youtube|pdf|text|markdown|audio|video)$")
    style: str = Field(default="standard", pattern="^(summary|standard|deep)$")
    model_id: str = Field(default="gpt-4o-mini")

    model_config = ConfigDict(extra="forbid")


class KeyConcept(BaseModel):
    """Key concept extracted from source."""
    name: str
    definition: str
    chunk_indices: List[int] = []

    model_config = ConfigDict(extra="forbid")


class GenerateNotesOutput(BaseModel):
    """Output from notes generation skill."""
    title: str
    content_md: str
    citations: Dict[str, int]  # claim_id -> chunk_index
    key_concepts: List[KeyConcept]
    model_id: str
    generation_metadata: Dict[str, Any] = {}

    model_config = ConfigDict(extra="forbid")