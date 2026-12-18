# LearnFlow AI - PPTX Extraction Skill
# Extracts content from PPTX presentations using python-pptx

import asyncio
from io import BytesIO

from pptx import Presentation

from src.shared import get_logger
from src.shared.exceptions import SkillExecutionError
from src.skills.extract_pptx.models import ExtractPptxInput, PptxSlide

logger = get_logger("extract_pptx")


class PptxExtractionError(SkillExecutionError):
    """PPTX extraction specific error."""


class PptxExtractor:
    """PPTX presentation content extraction using python-pptx."""

    def __init__(self):
        pass

    async def extract(self, input_data: dict) -> dict:
        """Extract content from PPTX file."""
        input_model = ExtractPptxInput(**input_data)

        logger.info("Starting PPTX extraction", file_path=input_model.file_path)

        try:
            # Get file content
            pptx_content = await self._get_file_content(input_model)

            # Parse PPTX
            prs = Presentation(BytesIO(pptx_content))

            # Extract title
            title = self._extract_title(prs)

            # Extract slides
            slides = []
            all_text_parts = []

            for slide_index, slide in enumerate(prs.slides):
                slide_data = await self._extract_slide(
                    slide, slide_index, input_model.extract_notes
                )
                slides.append(slide_data)
                all_text_parts.append(slide_data.content)
                if slide_data.notes:
                    all_text_parts.append(slide_data.notes)

            # Combine all text for chunking
            full_text = "\n\n".join(filter(None, all_text_parts))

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
                        "metadata": {"extractor": "python-pptx"},
                    }
                )

            logger.info(
                "PPTX extraction completed",
                title=title,
                slides=len(slides),
                chunks=len(chunks_output),
            )

            return {
                "title": title,
                "slides": [s.model_dump() for s in slides],
                "chunks": chunks_output,
            }

        except Exception as e:
            logger.error("PPTX extraction failed", error=str(e))
            raise PptxExtractionError(f"PPTX extraction failed: {e!s}")

    def _extract_title(self, prs: Presentation) -> str:
        """Extract presentation title from core properties or first slide."""
        # Try core properties
        core_props = prs.core_properties
        if core_props.title:
            return core_props.title

        # Fallback: first slide title
        if prs.slides:
            first_slide = prs.slides[0]
            for shape in first_slide.shapes:
                if shape.has_text_frame and shape.text_frame.text.strip():
                    return shape.text_frame.text.strip()[:100]

        return "Untitled Presentation"

    async def _extract_slide(self, slide, slide_index: int, extract_notes: bool) -> "PptxSlide":
        """Extract content from a single slide."""
        shapes_data = []
        slide_text_parts = []
        slide_title = ""

        for shape in slide.shapes:
            # Extract shape text
            if shape.has_text_frame:
                text = shape.text_frame.text.strip()
                if text:
                    shape_data = {
                        "shape_type": "text_frame",
                        "text": text,
                        "left": shape.left,
                        "top": shape.top,
                        "width": shape.width,
                        "height": shape.height,
                    }
                    shapes_data.append(shape_data)
                    slide_text_parts.append(text)

                    # First text is likely the title
                    if not slide_title:
                        slide_title = text[:100]

            # Handle tables
            if shape.has_table:
                table = shape.table
                table_text = []
                for row in table.rows:
                    row_text = []
                    for cell in row.cells:
                        row_text.append(cell.text.strip())
                    table_text.append(" | ".join(row_text))

                if table_text:
                    shapes_data.append(
                        {
                            "shape_type": "table",
                            "text": "\n".join(table_text),
                            "left": shape.left,
                            "top": shape.top,
                            "width": shape.width,
                            "height": shape.height,
                        }
                    )
                    slide_text_parts.append("\n".join(table_text))

            # Extract speaker notes
            slide_notes = ""
            if extract_notes and slide.has_notes_slide:
                notes_slide = slide.notes_slide
                for shape in notes_slide.shapes:
                    if shape.has_text_frame:
                        notes_text = shape.text_frame.text.strip()
                        if notes_text:
                            slide_notes = notes_text
                            break

        # Build slide content
        full_content = "\n\n".join(filter(None, slide_text_parts))

        return PptxSlide(
            slide_index=slide_index,
            title=slide_title or f"Slide {slide_index + 1}",
            content=full_content,
            notes=slide_notes,
            shapes=shapes_data,
        )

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
    extractor = PptxExtractor()
    try:
        return await extractor.extract(input_data)
    except Exception:
        raise


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        print("PPTX Extractor - Ready for integration")
        print("Requires: file_path to PPTX file")

    asyncio.run(test())
