# LearnFlow AI - DOCX Extraction Skill
# Extracts content from DOCX documents using python-docx

import asyncio
from io import BytesIO

import docx
from docx.document import Document

from src.shared import get_logger
from src.shared.exceptions import SkillExecutionError
from src.skills.extract_docx.models import (
    ExtractDocxInput,
)

logger = get_logger("extract_docx")


class DocxExtractionError(SkillExecutionError):
    """DOCX extraction specific error."""


class DocxExtractor:
    """DOCX document content extraction using python-docx."""

    def __init__(self):
        pass

    async def extract(self, input_data: dict) -> dict:
        """Extract content from DOCX file."""
        input_model = ExtractDocxInput(**input_data)

        logger.info("Starting DOCX extraction", file_path=input_model.file_path)

        try:
            # Get file content
            docx_content = await self._get_file_content(input_model)

            # Parse DOCX
            doc = docx.Document(BytesIO(docx_content))

            # Extract title from core properties or first heading
            title = self._extract_title(doc)

            # Extract paragraphs
            paragraphs = []
            full_text_parts = []

            for i, para in enumerate(doc.paragraphs):
                text = para.text.strip()
                if text:
                    style_name = para.style.name if para.style else "Normal"
                    paragraphs.append(
                        {
                            "index": i,
                            "text": text,
                            "style": style_name,
                        }
                    )
                    full_text_parts.append(text)

            # Extract tables
            tables = []
            for i, table in enumerate(doc.tables):
                rows = []
                for row in table.rows:
                    row_data = []
                    for cell in row.cells:
                        row_data.append(cell.text.strip())
                    rows.append(row_data)

                if rows:
                    tables.append(
                        {
                            "index": i,
                            "rows": rows,
                        }
                    )

            # Combine full text
            full_text = "\n\n".join(full_text_parts)

            # Chunk the full text
            chunks = self._chunk_text(
                text=full_text,
                target_tokens=500,
                overlap_ratio=0.15,
            )

            # Build chunks output
            chunks_output = []
            for i, chunk_text in enumerate(chunks):
                chunks_output.append(
                    {
                        "chunk_index": i,
                        "content": chunk_text,
                        "token_count": self._estimate_tokens(chunk_text),
                        "metadata": {"extractor": "python-docx"},
                    }
                )

            logger.info(
                "DOCX extraction completed",
                title=title,
                paragraphs=len(paragraphs),
                tables=len(tables),
                chunks=len(chunks_output),
            )

            return {
                "title": title,
                "content": "\n\n".join(full_text_parts) if full_text_parts else "",
                "chunks": chunks_output,
                "paragraphs": paragraphs,
                "tables": tables,
            }

        except Exception as e:
            logger.error("DOCX extraction failed", error=str(e))
            raise DocxExtractionError(f"DOCX extraction failed: {e!s}")

    def _extract_title(self, doc: Document) -> str:
        """Extract document title from core properties or first heading."""
        # Try core properties first
        core_props = doc.core_properties
        if core_props.title:
            return core_props.title

        # Fallback: first heading paragraph
        for para in doc.paragraphs:
            if para.style.name.startswith("Heading"):
                return para.text.strip()

        # Fallback: first non-empty paragraph
        for para in doc.paragraphs:
            if para.text.strip():
                return para.text.strip()[:100]

        return "Untitled Document"

    def _chunk_text(
        self,
        text: str,
        target_tokens: int = 500,
        overlap_ratio: float = 0.15,
    ) -> list[str]:
        """Split text into chunks with overlap."""
        if not text or not text.strip():
            return []

        words = text.split()
        if not words:
            return []

        words_per_token = 1.3  # rough approximation
        target_words = int(target_tokens / words_per_token)
        overlap_words = int(target_words * overlap_ratio)
        min_words = int(50 / 1.3)  # ~38 words minimum

        chunks = []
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

            if chunk_text.strip():
                chunks.append(chunk_text)

            if end >= len(words):
                break

            # Move start with overlap
            start = end - overlap_words
            start = max(start, 0)

        return chunks

    def _estimate_tokens(self, text: str) -> int:
        """Estimate token count (rough approximation: words * 1.3)."""
        return int(len(text.split()) * 1.3)


# Skill entry point
async def execute(input_data: dict) -> dict:
    """Skill entry point for LangGraph invocation."""
    extractor = DocxExtractor()
    try:
        return await extractor.extract(input_data)
    except Exception:
        raise


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        print("DOCX Extractor - Ready for integration")
        print("Requires: file_path to DOCX file")

    asyncio.run(test())
