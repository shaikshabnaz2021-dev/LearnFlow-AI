# LearnFlow AI - Unit tests for PgvectorRetrievalPort SQL construction
# Covers fix B-8: fts_search and hybrid_search must NOT reference sc.fts_vector
# (a nonexistent column); they must use to_tsvector('english', sc.content) instead.

from __future__ import annotations

import re
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID

import pytest

FAKE_USER_ID = UUID("550e8400-e29b-41d4-a716-446655440000")


# ---------------------------------------------------------------------------
# Helpers — capture the SQL text passed to session.execute
# ---------------------------------------------------------------------------


def _make_session(rows: list | None = None) -> MagicMock:
    """Return a mock AsyncSession whose execute() yields the given rows."""
    session = MagicMock()
    result = MagicMock()
    result.__iter__ = MagicMock(return_value=iter(rows or []))
    execute_coro = AsyncMock(return_value=result)
    session.execute = execute_coro
    return session


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestFtsSearchSqlConstruction:
    """Verify fts_search uses the expression index, not sc.fts_vector."""

    @pytest.mark.asyncio
    async def test_fts_search_does_not_reference_fts_vector_column(self) -> None:
        """The SQL must not contain 'sc.fts_vector' (column does not exist)."""
        from src.infrastructure.retrieval.pgvector_retrieval import PgvectorRetrievalPort

        session = _make_session()
        port = PgvectorRetrievalPort(session=session)

        await port.fts_search("machine learning", FAKE_USER_ID, k=5)

        assert session.execute.called
        call_args = session.execute.call_args
        sql_obj = call_args[0][0]  # first positional arg to execute()
        sql_text = str(sql_obj)

        assert "fts_vector" not in sql_text, (
            "fts_search SQL must not reference sc.fts_vector — "
            f"that column does not exist. Got: {sql_text}"
        )

    @pytest.mark.asyncio
    async def test_fts_search_uses_to_tsvector_expression(self) -> None:
        """The SQL must use to_tsvector('english', sc.content) for index alignment."""
        from src.infrastructure.retrieval.pgvector_retrieval import PgvectorRetrievalPort

        session = _make_session()
        port = PgvectorRetrievalPort(session=session)

        await port.fts_search("machine learning", FAKE_USER_ID, k=5)

        sql_text = str(session.execute.call_args[0][0])
        assert "to_tsvector" in sql_text, (
            "fts_search SQL must use to_tsvector() to match the GIN expression index. "
            f"Got: {sql_text}"
        )

    @pytest.mark.asyncio
    async def test_fts_search_uses_websearch_to_tsquery(self) -> None:
        """The SQL must use websearch_to_tsquery, not a raw '&'-joined string."""
        from src.infrastructure.retrieval.pgvector_retrieval import PgvectorRetrievalPort

        session = _make_session()
        port = PgvectorRetrievalPort(session=session)

        await port.fts_search("some query", FAKE_USER_ID, k=5)

        sql_text = str(session.execute.call_args[0][0])
        assert "websearch_to_tsquery" in sql_text or "plainto_tsquery" in sql_text, (
            "fts_search SQL must use websearch_to_tsquery or plainto_tsquery, "
            f"not a raw ampersand-joined string. Got: {sql_text}"
        )

    @pytest.mark.asyncio
    async def test_fts_search_passes_query_as_bind_param(self) -> None:
        """The query string must be passed as a bound parameter, not interpolated."""
        from src.infrastructure.retrieval.pgvector_retrieval import PgvectorRetrievalPort

        session = _make_session()
        port = PgvectorRetrievalPort(session=session)

        query = "neural networks"
        await port.fts_search(query, FAKE_USER_ID, k=5)

        call_args = session.execute.call_args
        # Second positional argument is the params dict
        params = call_args[0][1] if len(call_args[0]) > 1 else call_args[1].get("params", {})
        assert params is not None, "No params dict passed to session.execute()"
        assert "fts_query" in params, (
            f"Expected 'fts_query' bind parameter, got keys: {list(params.keys())}"
        )
        assert params["fts_query"] == query, (
            f"fts_query param should be the raw query string '{query}', got '{params['fts_query']}'"
        )

    @pytest.mark.asyncio
    async def test_fts_search_returns_empty_list_when_no_rows(self) -> None:
        """fts_search returns [] when the query matches nothing."""
        from src.infrastructure.retrieval.pgvector_retrieval import PgvectorRetrievalPort

        session = _make_session(rows=[])
        port = PgvectorRetrievalPort(session=session)

        results = await port.fts_search("nothing", FAKE_USER_ID, k=5)

        assert results == []
