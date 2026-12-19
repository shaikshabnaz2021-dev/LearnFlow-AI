# LearnFlow AI - YouTube Extraction Skill Models
# Pydantic models for YouTube extraction skill

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class ExtractYouTubeInput(BaseModel):
    """Input for YouTube extraction skill."""

    url: HttpUrl = Field(..., description="YouTube video URL")
    prefer_captions: bool = Field(True, description="Prefer official captions")
    languages: list[str] = Field(
        default=["en", "en-US", "en-GB"], description="Preferred caption languages"
    )
    fallback_to_audio: bool = Field(
        False, description="If no captions, download audio for transcription"
    )

    model_config = ConfigDict(extra="forbid")


class YouTubeChunk(BaseModel):
    """YouTube transcript chunk with timestamps."""

    chunk_index: int
    content: str
    token_count: int
    start_seconds: float
    end_seconds: float
    metadata: dict[str, Any] = {}

    model_config = ConfigDict(extra="forbid")


class ExtractYouTubeOutput(BaseModel):
    """Output from YouTube extraction skill."""

    video_id: str
    title: str
    duration_seconds: int
    channel_name: str
    transcript: str
    chunks: list[dict[str, Any]]
    language: str
    caption_source: str
    extraction_method: str

    model_config = ConfigDict(extra="forbid")
