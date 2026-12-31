"""Tests for the existing routes used by Today's Learning, with isolated stores."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from src.api.routes import plans, sessions
from src.api.schemas.plans import FocusSessionCreate, PlanItemUpdate


@pytest.fixture
def database(monkeypatch):
    db = AsyncMock()

    @asynccontextmanager
    async def connect(*a, **k):
        yield db

    monkeypatch.setattr(sessions, "get_db_session_for_user", connect)
    monkeypatch.setattr(plans, "get_db_session_for_user", connect)
    return db


async def test_saved_topic_is_per_user_and_rechecked(database):
    """Active topic set for one user is not visible to another user."""
    owner, other = str(uuid4()), str(uuid4())
    source_id = uuid4()
    source = SimpleNamespace(id=source_id, title="Regression", created_at=datetime.now(UTC))

    # Clear the in-process cache so previous test state doesn't leak.
    sessions._active_topics.clear()

    # start_topic: execute SELECT Source → returns source; execute UPDATE → None
    source_result = MagicMock()
    source_result.scalar_one_or_none.return_value = source
    update_result = MagicMock()
    update_result.scalar_one_or_none.return_value = None
    database.execute = AsyncMock(side_effect=[source_result, update_result])
    database.commit = AsyncMock()

    selection = await sessions.start_topic(
        None, sessions.StartTopicRequest(source_id=str(source_id)), owner
    )
    assert selection.source_id == str(source_id)
    assert selection.user_id == owner
    statement, values = database.execute.await_args.args
    assert set(statement.compile().params) == set(values) == {"user_id", "topic_json"}

    # In-process cache: owner has entry, other does not
    assert owner in sessions._active_topics
    assert other not in sessions._active_topics


async def test_topic_no_active_raises_404(database):
    """get_active_topic raises 404 when no active topic exists."""
    sessions._active_topics.clear()

    # _resolve_active_topic: execute SELECT User.learning_goals → None; execute SELECT Source → None
    goals_result = MagicMock()
    goals_result.scalar_one_or_none.return_value = None
    source_result = MagicMock()
    source_result.scalar_one_or_none.return_value = None
    database.execute = AsyncMock(side_effect=[goals_result, source_result])

    with pytest.raises(HTTPException) as exc_info:
        await sessions.get_active_topic(None, str(uuid4()))
    assert exc_info.value.status_code == 404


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
