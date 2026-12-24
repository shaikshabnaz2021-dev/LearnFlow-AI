# Unit tests for QAService
# All retrieval and model calls are mocked.

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from src.application.services.qa_service import QAService
from src.domain.ports.retrieval_port import RetrievalResult
from src.infrastructure.ai.model_gateway import ModelCallResult

USER_ID = uuid4()
SOURCE_ID = uuid4()


def _make_chunk(content: str = "Some content.") -> RetrievalResult:
    return RetrievalResult(
        chunk_id=uuid4(),
        content=content,
        score=0.9,
        source_id=SOURCE_ID,
        metadata={"source_title": "Test Source"},
    )


def _make_model_result(content: str) -> ModelCallResult:
    return ModelCallResult(
        content=content,
        model="gpt-4o-mini",
        input_tokens=100,
        output_tokens=50,
        latency_ms=200,
        cost_usd=0.001,
        finish_reason="stop",
    )


class TestInsufficientEvidencePath:
    @pytest.mark.asyncio
    async def test_returns_insufficient_when_no_chunks(self):
        session = AsyncMock()
        service = QAService(session=session)

        with (
            patch("src.application.services.qa_service.PgvectorRetrievalPort") as MockPort,
            patch("src.application.services.qa_service.get_model_gateway") as MockGW,
        ):
            mock_port = AsyncMock()
            mock_port.hybrid_search = AsyncMock(return_value=[])
            MockPort.return_value = mock_port

            mock_gw = MagicMock()
            mock_gw.embed = AsyncMock(return_value=[[0.1] * 10])
            MockGW.return_value = mock_gw

            result = await service.ask(question="What is X?", user_id=USER_ID, k=10)

        assert result["insufficient_evidence"] is True
        assert result["citations"] == []
        assert result["retrieved_chunk_count"] == 0

    @pytest.mark.asyncio
    async def test_returns_insufficient_when_no_citations_found(self):
        """Model returns answer with no [N] citation markers → insufficient."""
        chunk = _make_chunk("Machine learning is powerful.")
        session = AsyncMock()
        service = QAService(session=session)

        with (
            patch("src.application.services.qa_service.PgvectorRetrievalPort") as MockPort,
            patch("src.application.services.qa_service.get_model_gateway") as MockGW,
        ):
            mock_port = AsyncMock()
            mock_port.hybrid_search = AsyncMock(return_value=[chunk])
            MockPort.return_value = mock_port

            mock_gw = MagicMock()
            mock_gw.embed = AsyncMock(return_value=[[0.1] * 10])
            mock_gw.complete = AsyncMock(
                return_value=_make_model_result("This is an answer with no citations.")
            )
            MockGW.return_value = mock_gw

            result = await service.ask(question="What is ML?", user_id=USER_ID, k=10)

        assert result["insufficient_evidence"] is True
        assert result["citations"] == []


class TestAnswerFoundPath:
    @pytest.mark.asyncio
    async def test_returns_answer_with_citations(self):
        chunk = _make_chunk("Machine learning is a subset of AI.")
        session = AsyncMock()
        service = QAService(session=session)

        with (
            patch("src.application.services.qa_service.PgvectorRetrievalPort") as MockPort,
            patch("src.application.services.qa_service.get_model_gateway") as MockGW,
        ):
            mock_port = AsyncMock()
            mock_port.hybrid_search = AsyncMock(return_value=[chunk])
            MockPort.return_value = mock_port

            mock_gw = MagicMock()
            mock_gw.embed = AsyncMock(return_value=[[0.1] * 10])
            mock_gw.complete = AsyncMock(
                return_value=_make_model_result(
                    "ML is a subset of AI [0]. It learns from data [0]."
                )
            )
            MockGW.return_value = mock_gw

            result = await service.ask(question="What is ML?", user_id=USER_ID, k=10)

        assert result["insufficient_evidence"] is False
        assert len(result["citations"]) == 1
        assert result["retrieved_chunk_count"] == 1
        assert "answer" in result
        assert "question" in result

    @pytest.mark.asyncio
    async def test_citation_validation_strips_invalid_index(self):
        """Citation [99] with no chunk at index 99 is stripped → insufficient."""
        chunk = _make_chunk("Content here.")
        session = AsyncMock()
        service = QAService(session=session)

        with (
            patch("src.application.services.qa_service.PgvectorRetrievalPort") as MockPort,
            patch("src.application.services.qa_service.get_model_gateway") as MockGW,
        ):
            mock_port = AsyncMock()
            mock_port.hybrid_search = AsyncMock(return_value=[chunk])
            MockPort.return_value = mock_port

            mock_gw = MagicMock()
            mock_gw.embed = AsyncMock(return_value=[[0.1] * 10])
            mock_gw.complete = AsyncMock(
                return_value=_make_model_result("Answer cites [99] which doesn't exist.")
            )
            MockGW.return_value = mock_gw

            result = await service.ask(question="What?", user_id=USER_ID, k=10)

        assert result["insufficient_evidence"] is True
        assert result["citations"] == []


class TestFTSFallback:
    @pytest.mark.asyncio
    async def test_falls_back_to_vector_search_on_hybrid_error(self):
        chunk = _make_chunk("Fallback content.")
        session = AsyncMock()
        service = QAService(session=session)

        with (
            patch("src.application.services.qa_service.PgvectorRetrievalPort") as MockPort,
            patch("src.application.services.qa_service.get_model_gateway") as MockGW,
        ):
            mock_port = AsyncMock()
            mock_port.hybrid_search = AsyncMock(
                side_effect=Exception("OD-7: fts_vector column missing")
            )
            mock_port.vector_search = AsyncMock(return_value=[chunk])
            MockPort.return_value = mock_port

            mock_gw = MagicMock()
            mock_gw.embed = AsyncMock(return_value=[[0.1] * 10])
            mock_gw.complete = AsyncMock(return_value=_make_model_result("Fallback answer [0]."))
            MockGW.return_value = mock_gw

            result = await service.ask(question="Fallback?", user_id=USER_ID, k=10)

        # vector_search was called as fallback
        mock_port.vector_search.assert_called_once()
        # Answer found via fallback
        assert result["insufficient_evidence"] is False


class TestSourceIdFiltering:
    @pytest.mark.asyncio
    async def test_non_owned_source_ids_excluded(self):
        other_source_id = uuid4()
        chunk = _make_chunk("Content.")
        chunk2 = RetrievalResult(
            chunk_id=uuid4(),
            content="Other content.",
            score=0.8,
            source_id=other_source_id,
            metadata={},
        )
        session = AsyncMock()
        service = QAService(session=session)

        with (
            patch("src.application.services.qa_service.PgvectorRetrievalPort") as MockPort,
            patch("src.application.services.qa_service.get_model_gateway") as MockGW,
        ):
            mock_port = AsyncMock()
            mock_port.hybrid_search = AsyncMock(return_value=[chunk, chunk2])
            MockPort.return_value = mock_port

            mock_gw = MagicMock()
            mock_gw.embed = AsyncMock(return_value=[[0.1] * 10])
            mock_gw.complete = AsyncMock(return_value=_make_model_result("Answer [0]."))
            MockGW.return_value = mock_gw

            # Request limited to SOURCE_ID only
            result = await service.ask(question="?", user_id=USER_ID, source_ids=[SOURCE_ID], k=10)

        # Only the chunk from SOURCE_ID should be in context (chunk at index 0)
        assert result["retrieved_chunk_count"] == 1


# ---------------------------------------------------------------------------
# Live DB tests (require learnflow_test DB with non-BYPASSRLS role)
# ---------------------------------------------------------------------------
# TODO: The following tests require a live learnflow_test DB with non-BYPASSRLS role
# — out of scope; run after stabilization branch merges.
#
# async def test_qa_pipeline_live_db(): ...
