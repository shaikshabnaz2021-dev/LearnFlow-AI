# LearnFlow AI - Text Extraction Skill
# Extracts and cleans plain text or markdown content

import re
import logging
from typing import List, Dict, Any

from src.skills.extract_text.skill_models import ExtractTextInput, ExtractTextOutput, TextChunk
from src.shared import get_logger
from src.shared.exceptions import SkillExecutionError

logger = get_logger("extract_text")


class TextExtractionError(SkillExecutionError):
    """Text extraction specific error."""
    pass


class TextExtractor:
    """Text/markdown extraction and cleaning."""

    def __init__(self):
        pass

    async def extract(self, input_data: dict) -> dict:
        """Extract and clean text content."""
        from src.skills.extract_text.skill_models import ExtractTextInput
        input_model = ExtractTextInput(**input_data)

        logger.info("Starting text extraction", source_type=input_model.source_type)

        try:
            content = input_data.get("content", "")
            if not content or not content.strip():
                raise ValueError("Content cannot be empty")

            # Clean the text
            cleaned_content, cleaning_ops = self._clean_text(
                content,
                source_type=input_model.source_type,
            )

            # Split into chunks
            chunks = self._chunk_text(
                text=cleaned_content,
                target_tokens=500,
                overlap_ratio=0.15,
            )

            # Create chunk objects
            chunks = []
            for i, chunk_text in enumerate(chunks):
                chunks.append({
                    "chunk_index": i,
                    "content": chunk_text,
                    "token_count": self._estimate_tokens(chunk_text),
                    "metadata": {"source_type": input_model.source_type},
                })

            logger.info("Text extraction completed", total_chunks=len(chunks))

            return {
                "chunks": chunks,
                "total_chunks": len(chunks),
                "cleaning_applied": cleaning_ops,
            }

        except Exception as e:
            logger.error("Text extraction failed", error=str(e))
            raise TextExtractionError(f"Text extraction failed: {str(e)}")

    def _clean_text(self, text: str, source_type: str) -> tuple[str, List[str]]:
        """Clean text content based on source type."""
        cleaning_ops = []
        original_length = len(text)

        # Remove null bytes
        text = text.replace("\x00", "")
        cleaning_ops.append("removed_null_bytes")

        # Normalize line endings
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        cleaning_ops.append("normalized_line_endings")

        # Remove excessive blank lines (more than 2 consecutive)
        text = re.sub(r"\n{3,}", "\n\n", text)
        cleaning_ops.append("removed_excessive_blank_lines")

        # Remove trailing whitespace from lines
        lines = [line.rstrip() for line in text.split("\n")]
        text = "\n".join(lines)
        cleaning_ops.append("trimmed_line_whitespace")

        if source_type == "markdown":
            # Markdown-specific cleaning
            text, md_ops = self._clean_markdown(text)
            cleaning_ops.extend(md_ops)

        # Remove leading/trailing whitespace
        text = text.strip()

        logger.debug("Text cleaned", original_length=original_length, final_length=len(text))
        return text, cleaning_ops

    def _clean_markdown(self, text: str) -> tuple[str, List[str]]:
        """Markdown-specific cleaning operations."""
        ops = []

        # Remove HTML comments
        text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
        ops.append("removed_html_comments")

        # Normalize heading spacing
        text = re.sub(r"^(#{1,6})\s*(.+)$", r"\1 \2", text, flags=re.MULTILINE)
        ops.append("normalized_headings")

        # Fix list formatting
        text = re.sub(r"^(\s*)[-*+]\s+", r"\1- ", text, flags=re.MULTILINE)
        ops.append("normalized_lists")

        # Remove excessive blank lines in code blocks
        text = re.sub(r"(```[^`]*```)", lambda m: m.group(1).replace("\n\n", "\n"), text, flags=re.DOTALL)
        ops.append("cleaned_code_blocks")

        return text, ops

    def _chunk_text(
        self,
        text: str,
        target_tokens: int = 500,
        overlap_ratio: float = 0.15,
    ) -> List[str]:
        """Split text into chunks with target token count and overlap."""
        words = text.split()
        if not words:
            return []

        target_words = int(target_tokens / 1.3)  # Approx tokens/word ratio
        overlap_words = int(target_words * 0.15)

        chunks = []
        start = 0

        while start < len(words):
            end = min(start + target_words, len(words))
            chunk_words = words[start:end]
            chunk_text = " ".join(chunk_words)

            if chunk_text.strip():
                chunks.append(chunk_text)

            if end >= len(words):
                break

            # Move start with overlap
            start = end - overlap_words
            if start < 0:
                start = 0

        return chunks

    def _estimate_tokens(self, text: str) -> int:
        """Estimate token count (rough approximation: words * 1.3)."""
        return int(len(text.split()) * 1.3)


# Skill entry point
async def execute(input_data: dict) -> dict:
    """Skill entry point for LangGraph invocation."""
    extractor = TextExtractor()
    result = await extractor.extract(input_data)
    return result


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        test_input = {
            "content": "This is a test document.\n\nIt has multiple paragraphs.\n\n# Heading\n\nSome content here.",
            "source_type": "markdown",
        }
        result = await execute(test_input)
        print(f"Chunks: {result['total_chunks']}")
        for chunk in result['chunks']:
            print(f"  Chunk {chunk['chunk_index']}: {chunk['content'][:50]}...")

    asyncio.run(test())