from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest


@pytest.mark.asyncio
async def test_memory_card_stats_count_statuses(monkeypatch):
    from src.api.routes import analytics

    session = AsyncMock()
    # The actual query returns a single row with total, new, learning, review, suspended
    row = MagicMock()
    row.total = 6
    row.new = 2
    row.learning = 0
    row.review = 3
    row.suspended = 0
    result_mock = MagicMock()
    result_mock.one.return_value = row
    session.execute = AsyncMock(return_value=result_mock)

    @asynccontextmanager
    async def database_session(user_id: str):
        yield session

    monkeypatch.setattr(analytics, "get_db_session_for_user", database_session)
    user_id = str(uuid4())
    result = await analytics.get_memory_card_stats(MagicMock(), user_id)

    assert result.model_dump() == {
        "total": 6,
        "new": 2,
        "learning": 0,
        "review": 3,
        "suspended": 0,
    }
    assert session.execute.await_count == 1
