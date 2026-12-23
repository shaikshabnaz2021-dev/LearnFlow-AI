# LearnFlow AI - EPUB Extraction Skill
# Extracts content from EPUB ebooks using ebooklib

import asyncio
from io import BytesIO

import ebooklib
from bs4 import BeautifulSoup
from ebooklib import epub

from src.shared import get_logger
from src.shared.exceptions import SkillExecutionError
from src.skills.extract_epub.models import EpubChapter, ExtractEpubInput

logger = get_logger("extract_epub")


class EpubExtractionError(SkillExecutionError):
    """EPUB extraction specific error."""


class EpubExtractor:
    """EPUB ebook content extraction using ebooklib."""

    def __init__(self):
        pass

    async def extract(self, input_data: dict) -> dict:
        """Extract content from EPUB file."""
        input_model = ExtractEpubInput(**input_data)

        logger.info("Starting EPUB extraction", file_path=input_model.file_path)

        try:
            # Get file content
            epub_content = await self._get_file_content(input_model)

            # Parse EPUB
            book = epub.read_epub(BytesIO(epub_content))

            # Extract metadata
            title = book.get_metadata("DC", "title")
            author = book.get_metadata("DC", "creator")

            book_title = title[0][0] if title else "Unknown Title"
            book_author = author[0][0] if author else "Unknown Author"

            # Extract metadata
            metadata = {}
            for namespace, values in book.metadata.items():
                for key, vals in values.items():
                    metadata[f"{namespace}:{key}"] = [v[0] for v in vals]

            # Extract chapters/items
            chapters = []
            chapter_index = 0

            for item in book.get_items_of_type(ebooklib.ITEM_DOCUMENT):
                if input_model.max_chapters > 0 and chapter_index >= input_model.max_chapters:
                    break

                content = item.get_content().decode("utf-8", errors="ignore")
                soup = BeautifulSoup(content, "html.parser")

                # Extract text from HTML
                text = soup.get_text(separator="\n", strip=True)

                if not text.strip():
                    continue

                # Get title from HTML
                title_tag = soup.find("title")
                chapter_title = (
                    title_tag.get_text().strip() if title_tag else f"Chapter {chapter_index + 1}"
                )

                # Clean text
                cleaned_text = self._clean_text(text)

                if cleaned_text.strip():
                    chapters.append(
                        EpubChapter(
                            chapter_index=chapter_index,
                            title=chapter_title,
                            content=cleaned_text,
                            token_count=self._estimate_tokens(cleaned_text),
                            metadata={"href": item.get_name()},
                        )
                    )
                    chapter_index += 1

            # Chunk chapters into smaller chunks for embedding
            all_chunks = []
            for chapter in chapters:
                chunks = self._chunk_text(
                    text=chapter.content,
                    target_tokens=500,
                    overlap_ratio=0.15,
                )
                for _i, chunk_text in enumerate(chunks):
                    all_chunks.append(
                        {
                            "chunk_index": len(all_chunks),
                            "content": chunk_text,
                            "token_count": self._estimate_tokens(chunk_text),
                            "metadata": {
                                "chapter_index": chapter.chapter_index,
                                "chapter_title": chapter.title,
                            },
                        }
                    )

            total_chunks = len(all_chunks)
            total_chapters = len(chapters)

            logger.info(
                "EPUB extraction completed",
                title=book_title,
                author=book_author,
                chapters=total_chapters,
                chunks=total_chunks,
            )

            return {
                "title": book_title,
                "author": book_author,
                "chapters": [c.model_dump() for c in chapters],
                "metadata": metadata,
                "total_chapters": len(chapters),
                "total_chunks": total_chunks,
            }

        except Exception as e:
            logger.error("EPUB extraction failed", error=str(e))
            raise EpubExtractionError(f"EPUB extraction failed: {e!s}")

    def _clean_text(self, text: str) -> str:
        """Clean extracted text."""
        import re

        # Remove extra whitespace
        text = re.sub(r"\s+", " ", text)
        # Remove zero-width spaces
        text = text.replace("\u200b", "")
        text = text.replace("\ufeff", "")
        # Normalize line endings
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        return text.strip()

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
        min_words = int(50 / words_per_token)  # ~38 words minimum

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
            else:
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
    extractor = EpubExtractor()
    try:
        return await extractor.extract(input_data)
    except Exception:
        raise


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        print("EPUB Extractor - Ready for integration")
        print("Requires: file_path to EPUB file")

    asyncio.run(test())
