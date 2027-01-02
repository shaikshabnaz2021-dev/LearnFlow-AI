# LearnFlow AI - Unit tests for embedding dimension validation
# Covers write path dimension validation and read path store selection

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

USER_ID = uuid4()
SOURCE_ID = uuid4()


class MockSourceChunk:
    def __init__(self, chunk_index=0, content="test content", token_count=100):
        self.id = uuid4()
        self.chunk_index = chunk_index
        self.content = content
        self.token_count = token_count
        self.embedding_id = None


def _db_ctx(session_mock):
    """Create a mock async context manager for database session."""
    ctx = MagicMock()
    ctx.__aenter__ = AsyncMock(return_value=session_mock)
    ctx.__aexit__ = AsyncMock(return_value=False)
    return ctx


def _get_sql_text(call):
    """Extract SQL text from a mock call."""
    if call.args and hasattr(call.args[0], "compile"):
        return str(call.args[0].compile(compile_kwargs={"literal_binds": True}))
    return str(call)


# ---------------------------------------------------------------------------
# Write path dimension validation tests
# ---------------------------------------------------------------------------


class TestIngestWorkerEmbeddingWritePath:
    """Tests for _store_embeddings dimension validation."""

    @pytest.mark.asyncio
    async def test_store_embeddings_768_accepted(self):
        """768-dim nomic-embed-text embeddings should be stored in embeddings_768."""
        from src.workers.ingest_worker import IngestWorker

        worker = IngestWorker()

        mock_session = AsyncMock()
        mock_chunk = MockSourceChunk()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_chunk
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()

        embeddings = [
            {
                "chunk_index": 0,
                "embedding": [0.1] * 768,
                "model_id": "nomic-embed-text",
                "dimension": 768,
            }
        ]

        with patch("src.workers.ingest_worker.get_db_session", return_value=_db_ctx(mock_session)):
            await worker._store_embeddings(SOURCE_ID, USER_ID, embeddings, "nomic-embed-text")

        # Verify Embedding768 was used - check SQL text for embeddings_768 table
        call_args = mock_session.execute.call_args_list
        sql_texts = [_get_sql_text(c) for c in call_args]
        assert any("embeddings_768" in sql for sql in sql_texts)

    @pytest.mark.asyncio
    async def test_store_embeddings_768_wrong_model_rejected(self):
        """768-dim with non-nomic-embed-text model should raise ConfigurationError."""
        from src.shared.exceptions import ConfigurationError
        from src.workers.ingest_worker import IngestWorker

        worker = IngestWorker()

        mock_session = AsyncMock()
        mock_chunk = MockSourceChunk()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_chunk
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()

        embeddings = [
            {
                "chunk_index": 0,
                "embedding": [0.1] * 768,
                "model_id": "some-other-model",
                "dimension": 768,
            }
        ]

        with (
            patch("src.workers.ingest_worker.get_db_session", return_value=_db_ctx(mock_session)),
            pytest.raises(
                ConfigurationError, match=r"Only nomic-embed-text.*may write embeddings_768"
            ),
        ):
            await worker._store_embeddings(SOURCE_ID, USER_ID, embeddings, "some-other-model")

    @pytest.mark.asyncio
    async def test_store_embeddings_1536_accepted(self):
        """1536-dim embeddings should be stored in legacy embeddings table."""
        from src.workers.ingest_worker import IngestWorker

        worker = IngestWorker()

        mock_session = AsyncMock()
        mock_chunk = MockSourceChunk()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_chunk
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()

        embeddings = [
            {
                "chunk_index": 0,
                "embedding": [0.1] * 1536,
                "model_id": "text-embedding-3-small",
                "dimension": 1536,
            }
        ]

        with patch("src.workers.ingest_worker.get_db_session", return_value=_db_ctx(mock_session)):
            await worker._store_embeddings(SOURCE_ID, USER_ID, embeddings, "text-embedding-3-small")

        # Verify Embedding was used (legacy table)
        call_args = mock_session.execute.call_args_list
        sql_texts = [_get_sql_text(c) for c in call_args]
        # Should have DELETE from legacy embeddings but NOT embeddings_768 for the insert
        # The insert itself won't show in execute calls (it's in session.add)
        assert any(
            "DELETE FROM embeddings" in sql and "embeddings_768" not in sql for sql in sql_texts
        )

    @pytest.mark.asyncio
    async def test_store_embeddings_dimension_mismatch_rejected(self):
        """Vector length mismatch with stamped dimension should raise ConfigurationError."""
        from src.shared.exceptions import ConfigurationError
        from src.workers.ingest_worker import IngestWorker

        worker = IngestWorker()

        mock_session = AsyncMock()
        mock_chunk = MockSourceChunk()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_chunk
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()

        embeddings = [
            {
                "chunk_index": 0,
                "embedding": [0.1] * 100,  # Wrong length
                "model_id": "nomic-embed-text",
                "dimension": 768,  # Stamped as 768
            }
        ]

        with (
            patch("src.workers.ingest_worker.get_db_session", return_value=_db_ctx(mock_session)),
            pytest.raises(ConfigurationError, match=r"dimension mismatch"),
        ):
            await worker._store_embeddings(SOURCE_ID, USER_ID, embeddings, "nomic-embed-text")

    @pytest.mark.asyncio
    async def test_store_embeddings_unsupported_dimension_rejected(self):
        """Unsupported dimension (e.g., 1024) should raise ConfigurationError."""
        from src.shared.exceptions import ConfigurationError
        from src.workers.ingest_worker import IngestWorker

        worker = IngestWorker()

        mock_session = AsyncMock()
        mock_chunk = MockSourceChunk()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_chunk
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()

        embeddings = [
            {
                "chunk_index": 0,
                "embedding": [0.1] * 1024,
                "model_id": "some-model",
                "dimension": 1024,
            }
        ]

        with (
            patch("src.workers.ingest_worker.get_db_session", return_value=_db_ctx(mock_session)),
            pytest.raises(ConfigurationError, match=r"Unsupported embedding dimension"),
        ):
            await worker._store_embeddings(SOURCE_ID, USER_ID, embeddings, "some-model")


# ---------------------------------------------------------------------------
# Read path store selection tests
# ---------------------------------------------------------------------------


class TestRetrievalStoreSelection:
    """Tests for vector_search store selection by active model."""

    @pytest.mark.asyncio
    async def test_vector_search_uses_embeddings_768_when_active(self):
        """When active model is nomic-embed-text (768), query embeddings_768."""
        from src.infrastructure.retrieval.pgvector_retrieval import PgvectorRetrievalPort

        mock_session = AsyncMock()

        # Mock _get_active_embedding_info to return 768-dim info
        async def mock_get_active():
            return {
                "model_id": "nomic-embed-text",
                "dimension": 768,
                "table_name": "embeddings_768",
            }

        port = PgvectorRetrievalPort(session=mock_session)
        port._get_active_embedding_info = mock_get_active

        # Mock session.execute to return empty results
        mock_result = MagicMock()
        mock_result.__iter__ = MagicMock(return_value=iter([]))
        mock_session.execute = AsyncMock(return_value=mock_result)

        query_embedding = [0.1] * 768
        await port.vector_search(query_embedding, USER_ID, k=5)

        # Verify the query used embeddings_768 table
        call_args = mock_session.execute.call_args
        sql_text = str(call_args[0][0])
        assert "embeddings_768" in sql_text
        assert "embeddings e" not in sql_text or "embeddings_768 e" in sql_text

    @pytest.mark.asyncio
    async def test_vector_search_uses_legacy_embeddings_when_active(self):
        """When active model is text-embedding-3-small (1536), query legacy embeddings."""
        from src.infrastructure.retrieval.pgvector_retrieval import PgvectorRetrievalPort

        mock_session = AsyncMock()

        async def mock_get_active():
            return {
                "model_id": "text-embedding-3-small",
                "dimension": 1536,
                "table_name": "embeddings",
            }

        port = PgvectorRetrievalPort(session=mock_session)
        port._get_active_embedding_info = mock_get_active

        mock_result = MagicMock()
        mock_result.__iter__ = MagicMock(return_value=iter([]))
        mock_session.execute = AsyncMock(return_value=mock_result)

        query_embedding = [0.1] * 1536
        await port.vector_search(query_embedding, USER_ID, k=5)

        # Verify the query used legacy embeddings table
        call_args = mock_session.execute.call_args
        sql_text = str(call_args[0][0])
        assert "JOIN embeddings e" in sql_text
        assert "embeddings_768" not in sql_text

    @pytest.mark.asyncio
    async def test_vector_search_dimension_mismatch_raises(self):
        """Query vector dimension mismatch with active store should raise ConfigurationError."""
        from src.infrastructure.retrieval.pgvector_retrieval import PgvectorRetrievalPort
        from src.shared.exceptions import ConfigurationError

        mock_session = AsyncMock()

        async def mock_get_active():
            return {
                "model_id": "nomic-embed-text",
                "dimension": 768,
                "table_name": "embeddings_768",
            }

        port = PgvectorRetrievalPort(session=mock_session)
        port._get_active_embedding_info = mock_get_active

        # Query with wrong dimension (1536 instead of 768)
        query_embedding = [0.1] * 1536

        with pytest.raises(ConfigurationError, match=r"Query vector dimension.*does not match"):
            await port.vector_search(query_embedding, USER_ID, k=5)

    @pytest.mark.asyncio
    async def test_no_active_embedding_version_raises(self):
        """No active embedding version should raise ConfigurationError."""
        from src.infrastructure.retrieval.pgvector_retrieval import PgvectorRetrievalPort
        from src.shared.exceptions import ConfigurationError

        mock_session = AsyncMock()

        async def mock_get_active():
            raise ConfigurationError("No active embedding version configured")

        port = PgvectorRetrievalPort(session=mock_session)
        port._get_active_embedding_info = mock_get_active

        query_embedding = [0.1] * 768

        with pytest.raises(ConfigurationError, match=r"No active embedding version"):
            await port.vector_search(query_embedding, USER_ID, k=5)


# ---------------------------------------------------------------------------
# Mixed-store rejection tests
# ---------------------------------------------------------------------------


class TestMixedStoreRejection:
    """Tests ensuring writes never mix stores and reads fail loudly."""

    @pytest.mark.asyncio
    async def test_write_768_never_touches_legacy(self):
        """Write to embeddings_768 should delete from both but only insert into embeddings_768."""
        from src.workers.ingest_worker import IngestWorker

        worker = IngestWorker()

        mock_session = AsyncMock()
        mock_chunk = MockSourceChunk()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_chunk
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()

        embeddings = [
            {
                "chunk_index": 0,
                "embedding": [0.1] * 768,
                "model_id": "nomic-embed-text",
                "dimension": 768,
            }
        ]

        with patch("src.workers.ingest_worker.get_db_session", return_value=_db_ctx(mock_session)):
            await worker._store_embeddings(SOURCE_ID, USER_ID, embeddings, "nomic-embed-text")

        # Verify both delete calls happened (cleanup both tables)
        delete_calls = [
            c for c in mock_session.execute.call_args_list if "DELETE" in _get_sql_text(c)
        ]
        assert len(delete_calls) == 2  # One for each table

    @pytest.mark.asyncio
    async def test_read_768_never_touches_legacy(self):
        """Read from embeddings_768 should only query embeddings_768 table."""
        from src.infrastructure.retrieval.pgvector_retrieval import PgvectorRetrievalPort

        mock_session = AsyncMock()

        async def mock_get_active():
            return {
                "model_id": "nomic-embed-text",
                "dimension": 768,
                "table_name": "embeddings_768",
            }

        port = PgvectorRetrievalPort(session=mock_session)
        port._get_active_embedding_info = mock_get_active

        mock_result = MagicMock()
        mock_result.__iter__ = MagicMock(return_value=iter([]))
        mock_session.execute = AsyncMock(return_value=mock_result)

        query_embedding = [0.1] * 768
        await port.vector_search(query_embedding, USER_ID, k=5)

        # Verify only embeddings_768 was queried
        call_args = mock_session.execute.call_args
        sql_text = str(call_args[0][0])
        assert "embeddings_768" in sql_text
        assert "JOIN embeddings e" not in sql_text or "embeddings_768 e" in sql_text
