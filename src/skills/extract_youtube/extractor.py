# LearnFlow AI - YouTube Extraction Skill
# Extracts transcript and metadata from YouTube videos

import re
import logging
from typing import List, Dict, Any, Optional
from urllib.parse import urlparse, parse_qs

from src.skills.extract_youtube.models import ExtractYouTubeInput, ExtractYouTubeOutput, YouTubeChunk
from src.shared import get_logger
from src.shared.exceptions import SkillExecutionError, DomainValidationError

logger = get_logger("extract_youtube")


class YouTubeExtractionError(SkillExecutionError):
    """YouTube extraction specific error."""
    pass


class YouTubeExtractor:
    """YouTube transcript and metadata extraction."""

    def __init__(self):
        self._youtube_dl = None
        self._transcript_api = None

    async def extract(self, input_data: dict) -> dict:
        """Extract transcript and metadata from YouTube video."""
        from src.skills.extract_youtube.models import ExtractYouTubeInput
        input_model = ExtractYouTubeInput(**input_data)

        logger.info("Starting YouTube extraction", url=str(input_model.url))

        try:
            # Extract video ID from URL
            video_id = self._extract_video_id(str(input_model.url))
            logger.info("Extracted video ID", video_id=video_id)

            # Try to get transcript
            transcript_data = await self._get_transcript(
                video_id,
                prefer_captions=input_data.get("prefer_captions", True),
                languages=input_data.get("languages", ["en", "en-US", "en-GB"]),
            )

            # Get video metadata
            metadata = await self._get_video_metadata(video_id)

            # Combine transcript into full text
            full_transcript = " ".join([c["text"] for c in transcript_data["chunks"]])

            # Chunk transcript with timestamps
            chunks = self._chunk_transcript(
                transcript_data["chunks"],
                target_tokens=500,
                overlap_ratio=0.15,
            )

            logger.info("YouTube extraction completed", video_id=video_id, chunks=len(chunks))

            return {
                "video_id": video_id,
                "title": metadata.get("title", ""),
                "duration_seconds": metadata.get("duration", 0),
                "channel_name": metadata.get("channel", ""),
                "transcript": " ".join([c["text"] for c in transcript_data["chunks"]]),
                "chunks": chunks,
                "language": transcript_data.get("language", "en"),
                "caption_source": transcript_data.get("source", "unknown"),
                "extraction_method": "youtube-transcript-api",
            }

        except Exception as e:
            logger.error("YouTube extraction failed", error=str(e))
            raise YouTubeExtractionError(f"YouTube extraction failed: {str(e)}")

    def _extract_video_id(self, url: str) -> str:
        """Extract video ID from YouTube URL."""
        # Handle various YouTube URL formats
        patterns = [
            r"(?:youtube\.com/watch\?v=)([^&]+)",
            r"(?:youtu\.be/)([^?]+)",
            r"(?:youtube\.com/embed/)([^?]+)",
            r"(?:youtube\.com/v/)([^?]+)",
            r"(?:youtube\.com/shorts/)([^?]+)",
        ]

        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)

        # Try parsing as query parameter
        parsed = urlparse(url)
        if parsed.netloc in ("youtube.com", "www.youtube.com", "m.youtube.com"):
            query_params = parse_qs(parsed.query)
            if "v" in query_params:
                return query_params["v"][0]

        raise DomainValidationError(
            code="INVALID_YOUTUBE_URL",
            message=f"Could not extract video ID from URL: {url}",
            field="url",
        )

    async def _get_transcript(
        self,
        video_id: str,
        prefer_captions: bool = True,
        languages: List[str] = None,
    ) -> Dict[str, Any]:
        """Get transcript using youtube-transcript-api."""
        # Lazy import to avoid dependency issues at import time
        try:
            from youtube_transcript_api import YouTubeTranscriptApi
            from youtube_transcript_api._errors import (
                TranscriptsDisabled,
                NoTranscriptFound,
                VideoUnavailable,
            )
        except ImportError:
            raise YouTubeExtractionError("youtube-transcript-api not installed")

        languages = languages or ["en", "en-US", "en-GB"]

        try:
            # Get transcript list
            transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)

            # Try to find preferred transcript
            transcript = None
            caption_source = "unknown"

            if prefer_captions:
                # Try manual captions first
                try:
                    transcript = transcript_list.find_manually_created_transcript(languages)
                    caption_source = "official"
                except NoTranscriptFound:
                    pass

            if not transcript:
                # Try auto-generated
                try:
                    transcript = transcript_list.find_generated_transcript(languages)
                    caption_source = "auto-generated"
                except NoTranscriptFound:
                    pass

            if not transcript:
                # Try any available transcript
                try:
                    transcript = transcript_list.find_transcript(languages)
                    caption_source = "translated"
                except NoTranscriptFound:
                    pass

            if not transcript:
                raise NoTranscriptFound(video_id, languages)

            # Fetch transcript data
            transcript_data = transcript.fetch()

            # Convert to our format
            chunks = []
            for item in transcript_data:
                chunks.append({
                    "text": item["text"],
                    "start": item["start"],
                    "duration": item["duration"],
                })

            return {
                "chunks": chunks,
                "language": transcript.language_code,
                "source": caption_source,
            }

        except TranscriptsDisabled:
            raise YouTubeExtractionError(f"Transcripts disabled for video {video_id}")
        except VideoUnavailable:
            raise YouTubeExtractionError(f"Video unavailable: {video_id}")
        except NoTranscriptFound:
            raise YouTubeExtractionError(f"No transcript found for video {video_id} in languages {languages}")
        except Exception as e:
            logger.error("Transcript extraction failed", error=str(e))
            raise YouTubeExtractionError(f"Transcript extraction failed: {str(e)}")

    async def _get_video_metadata(self, video_id: str) -> Dict[str, Any]:
        """Get video metadata using yt-dlp."""
        # Lazy import
        try:
            import yt_dlp
        except ImportError:
            logger.warning("yt-dlp not installed, returning minimal metadata")
            return {"title": "", "duration": 0, "channel": ""}

        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": False,
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)

                return {
                    "title": info.get("title", ""),
                    "duration": info.get("duration", 0),
                    "channel": info.get("uploader", ""),
                    "description": info.get("description", ""),
                    "view_count": info.get("view_count", 0),
                    "upload_date": info.get("upload_date", ""),
                }
        except Exception as e:
            logger.warning("Failed to fetch video metadata", video_id=video_id, error=str(e))
            return {"title": "", "duration": 0, "channel": ""}

    def _chunk_transcript(
        self,
        transcript_chunks: List[Dict],
        target_tokens: int = 500,
        overlap_ratio: float = 0.15,
    ) -> List[Dict]:
        """Chunk transcript with timestamps preserved."""
        if not transcript_chunks:
            return []

        # Combine all text for token estimation
        full_text = " ".join([c["text"] for c in transcript_chunks])
        words = full_text.split()
        target_words = int(500 / 1.3)  # ~500 tokens
        overlap_words = int(target_words * 0.15)

        chunks = []
        chunk_index = 0
        start_word_idx = 0
        char_offset = 0

        # We need to map word indices back to timestamp chunks
        # Build word-to-timestamp mapping
        word_timestamps = []
        for chunk in chunks:
            chunk_text = chunk["text"]
            chunk_words = chunk_text.split()
            chunk_start = chunk["start"]
            chunk_duration = chunk["duration"]
            word_duration = chunk_duration / len(chunk_words) if chunk_words else 0

            for i, word in enumerate(chunk_words):
                word_start = chunk_start + (i * word_duration)
                word_timestamps.append({
                    "word": word,
                    "start": word_start,
                    "end": word_start + word_duration,
                })

        # Now chunk by words
        total_words = len(word_timestamps)
        start_idx = 0

        while start_idx < total_words:
            end_idx = min(start_idx + int(500 / 1.3), total_words)
            chunk_words = word_timestamps[start_idx:end_idx]

            if not chunk_words:
                break

            chunk_text = " ".join([w["word"] for w in chunk_words])
            chunk_start_time = chunk_words[0]["start"]
            chunk_end_time = chunk_words[-1]["end"]

            chunks.append({
                "chunk_index": len(chunks),
                "content": " ".join([w["word"] for w in chunk_words]),
                "token_count": int(len(chunk_words) * 1.3),
                "start_seconds": round(chunk_start_time, 2),
                "end_seconds": round(chunk_end_time, 2),
                "metadata": {"extractor": "youtube-transcript-api"},
            })

            # Move with overlap
            start_idx = end_idx - int(len(chunk_words) * 0.15)
            if start_idx < 0:
                start_idx = 0

            if end_idx >= len(word_timestamps):
                break

        return chunks


# Skill entry point
async def execute(input_data: dict) -> dict:
    """Skill entry point for LangGraph invocation."""
    extractor = YouTubeExtractor()
    result = await extractor.extract(input_data)
    return result


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        test_input = {
            "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "prefer_captions": True,
            "languages": ["en", "en-US"],
            "fallback_to_audio": False,
        }
        try:
            result = await execute(test_input)
            print(f"Video ID: {result['video_id']}")
            print(f"Title: {result['title']}")
            print(f"Duration: {result['duration_seconds']}s")
            print(f"Chunks: {len(result['chunks'])}")
            for chunk in result['chunks'][:3]:
                print(f"  Chunk {chunk['chunk_index']}: {chunk['content'][:50]}... ({chunk['start_seconds']}s-{chunk['end_seconds']}s)")
        except Exception as e:
            print(f"Error: {e}")

    asyncio.run(test())