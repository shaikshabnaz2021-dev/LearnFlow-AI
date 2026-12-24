"""Tests for the existing routes used by Today's Learning, with isolated stores."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from redis.exceptions import ConnectionError as RedisConnectionError

from src.api.routes import plans, sessions
from src.api.schemas.plans import FocusSessionCreate, PlanItemUpdate


@pytest.fixture
def database(monkeypatch):
    db = AsyncMock()

    @asynccontextmanager
    async def connect():
        yield db

    monkeypatch.setattr(sessions, "get_db_session", connect)
    monkeypatch.setattr(plans, "get_db_session", connect)
    return db


@pytest.fixture
def store(monkeypatch):
    saved = {}

    @asynccontextmanager
    async def connect(_url):
        # Each call makes a new connection to the same external key space.
        yield SimpleNamespace(
            get=AsyncMock(side_effect=saved.get), set=AsyncMock(side_effect=saved.__setitem__)
        )

    monkeypatch.setattr(sessions.Redis, "from_url", connect)
    return saved


async def test_saved_topic_is_per_user_and_rechecked(database, store):
    owner, other = str(uuid4()), str(uuid4())
    source = SimpleNamespace(id=uuid4(), title="Regression")
    database.scalar.return_value = source
    selection = await sessions.start_topic(
        None, sessions.StartTopicRequest(source_id=source.id), owner
    )
    assert (await sessions.get_active_topic(None, owner)) == selection
    database.scalar.return_value = None
    assert await sessions.resolve_topic(database, other) is None
    assert await sessions.resolve_topic(database, owner) is None  # deleted source
    with pytest.raises(HTTPException) as denied:
        await sessions.start_topic(None, sessions.StartTopicRequest(source_id=source.id), other)
    assert denied.value.status_code == 404
    assert list(store.values()) == [selection.model_dump_json()]


async def test_topic_store_failure_is_visible(database, monkeypatch):
    def offline(_url):
        raise RedisConnectionError

    monkeypatch.setattr(sessions.Redis, "from_url", offline)
    with pytest.raises(HTTPException) as unavailable:
        await sessions.get_active_topic(None, str(uuid4()))
    assert unavailable.value.status_code == 503
    database.scalar.assert_not_awaited()


async def test_start_resume_and_complete_one_activity(database, monkeypatch):
    owner, item_id, session_id = uuid4(), uuid4(), uuid4()
    now = datetime.now(UTC)
    item = SimpleNamespace(
        id=item_id,
        plan_id=uuid4(),
        title="Practice",
        item_type="study",
        scheduled_start=now,
        scheduled_end=now + timedelta(minutes=20),
        priority=2,
        status="planned",
        actual_session_id=None,
        created_at=now,
        updated_at=now,
    )
    database.scalar.return_value = item
    focus = SimpleNamespace(
        id=session_id,
        plan_item_id=item_id,
        session_type="free",
        started_at=now,
        ended_at=None,
        created_at=now,
        metrics={},
    )
    repo = MagicMock(
        create_session=AsyncMock(return_value=focus), get_by_id=AsyncMock(return_value=focus)
    )
    monkeypatch.setattr(plans, "FocusSessionRepository", lambda _: repo)
    monkeypatch.setattr(plans.PlanItemRepository, "get_by_id", AsyncMock(return_value=item))
    monkeypatch.setattr(plans.PlanItemRepository, "list_due_today", AsyncMock(return_value=[item]))
    card_id = uuid4()
    monkeypatch.setattr(
        plans.MemoryCardRepository,
        "list_due_cards",
        AsyncMock(return_value=[SimpleNamespace(id=card_id)]),
    )

    today = await plans.get_today_plan(None, str(owner))
    assert today.plan_items[0].id == item_id
    assert today.due_reviews[0]["card_id"] == str(card_id)
    assert today.total_estimated_minutes == 20
    body = FocusSessionCreate(plan_item_id=item_id)
    for _ in range(2):
        assert (await plans.start_focus_session(None, body, str(owner))).id == session_id
    repo.create_session.assert_awaited_once()
    assert repo.create_session.await_args.kwargs["plan_item_id"] == item_id
    assert item.actual_session_id == session_id
    assert item.status == "in_progress"
    await plans.update_plan_item(None, str(item_id), PlanItemUpdate(status="completed"), str(owner))
    assert item.status == "completed"
    assert focus.ended_at is not None
    with pytest.raises(HTTPException) as conflict:
        await plans.start_focus_session(None, body, str(owner))
    assert conflict.value.status_code == 409


async def test_cannot_start_missing_or_unowned_item(database):
    database.scalar.return_value = None
    with pytest.raises(HTTPException) as missing:
        await plans.start_focus_session(
            None, FocusSessionCreate(plan_item_id=uuid4()), str(uuid4())
        )
    assert missing.value.status_code == 404
    database.commit.assert_not_awaited()
