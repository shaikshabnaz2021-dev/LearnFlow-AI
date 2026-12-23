# LearnFlow AI - Skill Unit Tests
# Tests for individual skills and their integration


import pytest

from src.skills import (
    execute_skill,
    list_skills,
)

pytestmark = pytest.mark.unit


class TestSkillRegistry:
    """Test skill registry and discovery."""

    def test_list_skills(self):
        skills = list_skills()
        expected = [
            "extract_pdf",
            "extract_text",
            "extract_youtube",
            "chunk_text",
            "embed_text",
            "generate_notes",
            "generate_concepts",
            "generate_mindmap",
            "generate_infographic",
            "generate_exercise",
            "evaluate_exercise",
        ]
        assert set(skills) == set(expected)

    @pytest.mark.asyncio
    async def test_execute_unknown_skill(self):
        with pytest.raises(ValueError, match="Unknown skill"):
            await execute_skill("unknown_skill", {})


class TestTextChunker:
    """Test text chunking skill."""

    @pytest.mark.asyncio
    async def test_basic_chunking(self):
        from src.skills.chunk_text.extractor import TextChunker

        chunker = TextChunker()
        text = "This is a test document. " * 50  # ~500 words

        result = await chunker.chunk(
            {
                "text": text,
                "target_tokens": 300,
                "overlap_ratio": 0.15,
            }
        )

        assert result["total_chunks"] > 1
        assert result["total_tokens"] > 0
        assert all(c["token_count"] > 0 for c in result["chunks"])

    @pytest.mark.asyncio
    async def test_chunking_short_text(self):
        from src.skills.chunk_text.extractor import TextChunker

        chunker = TextChunker()
        text = "Short text."

        result = await chunker.chunk(
            {
                "text": text,
                "target_tokens": 300,
            }
        )

        assert result["total_chunks"] == 1
        assert result["chunks"][0]["content"] == "Short text."

    @pytest.mark.asyncio
    async def test_chunking_empty_text(self):
        from src.skills.chunk_text.extractor import ChunkingError, TextChunker

        chunker = TextChunker()

        with pytest.raises((ValueError, ChunkingError), match=r"[Ee]mpty|empty"):
            await chunker.chunk({"text": ""})

    @pytest.mark.asyncio
    async def test_chunking_overlap(self):
        from src.skills.chunk_text.extractor import TextChunker

        chunker = TextChunker()
        text = "word " * 200  # 200 words

        result = await chunker.chunk(
            {
                "text": text,
                "target_tokens": 100,
                "overlap_ratio": 0.2,
            }
        )

        # Should have multiple chunks due to overlap
        assert result["total_chunks"] >= 2


class TestTextExtractor:
    """Test text extraction skill."""

    @pytest.mark.asyncio
    async def test_basic_text_extraction(self):
        from src.skills.extract_text.extractor import TextExtractor

        extractor = TextExtractor()
        result = await extractor.extract(
            {
                "content": "This is a test document.\n\nIt has multiple paragraphs.\n\n# Heading\n\nSome content.",
                "source_type": "markdown",
            }
        )

        assert result["total_chunks"] > 0
        assert "cleaning_applied" in result
        assert all(c["token_count"] > 0 for c in result["chunks"])

    @pytest.mark.asyncio
    async def test_text_extraction_removes_null_bytes(self):
        from src.skills.extract_text.extractor import TextExtractor

        extractor = TextExtractor()
        content = "Test\x00with\x00null\x00bytes"
        result = await extractor.extract(
            {
                "content": content,
                "source_type": "text",
            }
        )

        assert "\x00" not in result["chunks"][0]["content"]
        assert "removed_null_bytes" in result["cleaning_applied"]


class TestPDFExtractor:
    """Test PDF extraction skill (mocked)."""

    @pytest.mark.asyncio
    async def test_pdf_extraction_interface(self):
        from src.skills.extract_pdf.extractor import PDFExtractor

        extractor = PDFExtractor()

        # Test input validation
        with pytest.raises(Exception):
            await extractor.extract({"file_path": "nonexistent.pdf"})


class TestSkillIntegration:
    """Test skill pipeline integration."""

    @pytest.mark.asyncio
    async def test_extract_then_chunk_pipeline(self):
        """Test extract -> chunk pipeline."""
        from src.skills.chunk_text.extractor import TextChunker
        from src.skills.extract_text.extractor import TextExtractor

        # Extract
        extractor = TextExtractor()
        extract_result = await extractor.extract(
            {
                "content": "This is a test document. " * 100,
                "source_type": "text",
            }
        )

        # Chunk
        chunker = TextChunker()
        chunk_result = await chunker.chunk(
            {
                "text": extract_result["chunks"][0]["content"],
                "target_tokens": 200,
            }
        )

        assert chunk_result["total_chunks"] >= 1


# Pytest configuration
def pytest_configure(config):
    config.addinivalue_line("markers", "unit: Unit tests")
    config.addinivalue_line("markers", "integration: Integration tests")
    config.addinivalue_line("markers", "golden: Golden evaluation tests")
    config.addinivalue_line("markers", "cross_tenant: Cross-tenant isolation tests")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
