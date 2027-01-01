from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest


@pytest.mark.asyncio
async def test_memory_card_stats_count_statuses(monkeypatch):
    from src.api.routes import memory

    session = AsyncMock()
    grouped_counts = MagicMock()
    grouped_counts.all.return_value = [("new", 2), ("review", 3), ("buried", 1)]
    session.execute = AsyncMock(side_effect=[MagicMock(), grouped_counts])

    @asynccontextmanager
    async def database_session():
        yield session

    monkeypatch.setattr(memory, "get_db_session_for_user", database_session)
    user_id = str(uuid4())
    result = await memory.get_memory_card_stats(MagicMock(), user_id)

    assert result.model_dump() == {
        "total": 6,
        "new": 2,
        "learning": 0,
        "review": 3,
        "suspended": 0,
    }
    assert session.execute.await_count == 2
