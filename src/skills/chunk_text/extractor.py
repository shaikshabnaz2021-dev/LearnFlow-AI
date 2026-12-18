# LearnFlow AI - Text Chunking Skill
# Splits text into overlapping chunks with token counting

import logging
from typing import List, Dict, Any, Optional

from src.shared import get_logger
from src.shared.exceptions import SkillExecutionError

logger = get_logger("chunk_text")


class ChunkingError(SkillExecutionError):
    """Text chunking specific error."""
    pass


class TextChunker:
    """Text chunking with configurable token targets and overlap."""

    def __init__(self):
        pass

    async def chunk(self, input_data: dict) -> dict:
        """Chunk text into overlapping segments."""
        logger.info("Starting text chunking")

        try:
            text = input_data.get("text", "")
            if not text or not text.strip():
                raise ValueError("Text cannot be empty")

            target_tokens = input_data.get("target_tokens", 500)
            overlap_ratio = input_data.get("overlap_ratio", 0.15)
            min_chunk_tokens = input_data.get("min_chunk_tokens", 50)
            metadata = input_data.get("metadata", {})

            # Validate parameters
            if target_tokens < 50:
                raise ValueError("target_tokens must be at least 50")
            if not 0 <= overlap_ratio <= 0.5:
                raise ValueError("overlap_ratio must be between 0.0 and 0.5")
            if min_chunk_tokens < 10:
                raise ValueError("min_chunk_tokens must be at least 10")

            # Estimate words per token (rough approximation)
            words_per_token = 1.3
            target_words = int(target_tokens / words_per_token)
            overlap_words = int(target_words * overlap_ratio)
            min_words = int(min_chunk_tokens / words_per_token)

            # Split text into words
            words = text.split()
            if not words:
                return {
                    "chunks": [],
                    "total_chunks": 0,
                    "total_tokens": 0,
                    "average_chunk_tokens": 0,
                }

            chunks = []
            chunk_index = 0
            start = 0

            while start < len(words):
                end = min(start + target_words, len(words))
                chunk_words = words[start:end]
                chunk_text = " ".join(chunk_words)

                # Skip chunks that are too small (unless it's the last chunk)
                chunk_word_count = len(chunk_words)
                if chunk_word_count < min_words and end < len(words):
                    # Extend chunk if possible
                    extended_end = min(start + min_words, len(words))
                    chunk_words = words[start:extended_end]
                    chunk_text = " ".join(chunk_words)
                    end = extended_end

                chunk_text = " ".join(chunk_words)
                chunk_tokens = self._estimate_tokens(chunk_text)

                chunks.append({
                    "chunk_index": chunk_index,
                    "content": chunk_text,
                    "token_count": chunk_tokens,
                    "metadata": {"extractor": "word-based-overlap"},
                })
                chunk_index += 1

                # Move start with overlap
                if end >= len(words):
                    break

                start = end - overlap_words
                if start < 0:
                    start = 0

            total_tokens = sum(c["token_count"] for c in chunks)
            avg_tokens = total_tokens / len(chunks) if chunks else 0

            logger.info(
                "Text chunking completed",
                total_chunks=len(chunks),
                total_tokens=sum(c["token_count"] for c in chunks),
                avg_tokens=round(avg_tokens, 1),
            )

            return {
                "chunks": chunks,
                "total_chunks": len(chunks),
                "total_tokens": sum(c["token_count"] for c in chunks),
                "average_chunk_tokens": round(avg_tokens, 1),
            }

        except Exception as e:
            logger.error("Text chunking failed", error=str(e))
            raise ChunkingError(f"Text chunking failed: {str(e)}")

    def _estimate_tokens(self, text: str) -> int:
        """Estimate token count (rough approximation: words * 1.3)."""
        return int(len(text.split()) * 1.3)


# Skill entry point
async def execute(input_data: dict) -> dict:
    """Skill entry point for LangGraph invocation."""
    chunker = TextChunker()
    result = await chunker.chunk(input_data)
    return result


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        test_text = (
            "This is a test document. " * 50 +  # ~500 words
            "\n\nSecond paragraph with different content. " * 30 +
            "\n\nThird section with more text. " * 40
        )

        test_input = {
            "text": test_text,
            "target_tokens": 300,
            "overlap_ratio": 0.15,
            "min_chunk_tokens": 50,
        }

        result = await execute(test_input)
        print(f"Total chunks: {result['total_chunks']}")
        print(f"Total tokens: {result['total_tokens']}")
        print(f"Avg chunk tokens: {result['average_chunk_tokens']}")
        for chunk in result['chunks'][:3]:
            print(f"  Chunk {chunk['chunk_index']}: {chunk['token_count']} tokens - {chunk['content'][:50]}...")

    import asyncio
    asyncio.run(test())