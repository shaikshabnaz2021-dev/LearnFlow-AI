# LearnFlow AI - Cross-Tenant Test Fixtures
# Provides fixtures for all cross-tenant isolation tests.
# These tests are MERGE-BLOCKING: they must pass before any merge to main.
#
# Re-enablement plan:
#   1. Implement RLS policies in Alembic migrations.
#   2. Implement the repository classes under src/infrastructure/repositories/.
#   3. Remove the pytest.mark.skip decorators class-by-class as each is ready.

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

# ---------------------------------------------------------------------------
# Shared user IDs (also defined in root conftest, re-exposed here for clarity)
# ---------------------------------------------------------------------------


@pytest.fixture
def test_user_id() -> uuid.UUID:
    return uuid.UUID("550e8400-e29b-41d4-a716-446655440000")


@pytest.fixture
def another_user_id() -> uuid.UUID:
    return uuid.UUID("660e8400-e29b-41d4-a716-446655440001")


# ---------------------------------------------------------------------------
# Lightweight fake record factory
# ---------------------------------------------------------------------------


def _record(**kwargs):
    """Return a SimpleNamespace whose attributes match kwargs."""
    return SimpleNamespace(**kwargs)


# ---------------------------------------------------------------------------
# Source fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def cross_tenant_sources(test_user_id, another_user_id):
    """Three sources per user for cross-tenant isolation tests."""
    return {
        "user_a": [
            _record(id=uuid.uuid4(), user_id=str(test_user_id), title=f"Source A-{i}")
            for i in range(3)
        ],
        "user_b": [
            _record(id=uuid.uuid4(), user_id=str(another_user_id), title=f"Source B-{i}")
            for i in range(3)
        ],
    }


@pytest.fixture
def source_repo(cross_tenant_sources, test_user_id):
    """Mock SourceRepository that enforces tenant isolation."""
    repo = MagicMock()

    def _get_by_id(source_id, user_id):
        all_sources = cross_tenant_sources["user_a"] + cross_tenant_sources["user_b"]
        match = next((s for s in all_sources if s.id == source_id), None)
        if match and str(match.user_id) == str(user_id):
            return match
        return None

    def _list_paginated(user_id, **_kw):
        owned = [s for s in cross_tenant_sources["user_a"] if str(s.user_id) == str(user_id)]
        return (owned, len(owned))

    def _update(source_id, user_id, _data):
        return _get_by_id(source_id, user_id)

    def _delete(source_id, user_id):
        return _get_by_id(source_id, user_id) is not None

    def _create(source_obj):
        return source_obj

    repo.get_by_id = AsyncMock(side_effect=_get_by_id)
    repo.list_paginated = AsyncMock(side_effect=_list_paginated)
    repo.update = AsyncMock(side_effect=_update)
    repo.delete = AsyncMock(side_effect=_delete)
    repo.create = AsyncMock(side_effect=_create)
    return repo


# ---------------------------------------------------------------------------
# Memory card fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def cross_tenant_cards(test_user_id, another_user_id):
    return {
        "user_a": [
            _record(id=uuid.uuid4(), user_id=str(test_user_id), front=f"Card A-{i}")
            for i in range(3)
        ],
        "user_b": [
            _record(id=uuid.uuid4(), user_id=str(another_user_id), front=f"Card B-{i}")
            for i in range(3)
        ],
    }


@pytest.fixture
def memory_card_repo(cross_tenant_cards, test_user_id):
    repo = MagicMock()

    def _get_by_id(card_id, user_id):
        all_cards = cross_tenant_cards["user_a"] + cross_tenant_cards["user_b"]
        match = next((c for c in all_cards if c.id == card_id), None)
        if match and str(match.user_id) == str(user_id):
            return match
        return None

    def _list(user_id):
        return [c for c in cross_tenant_cards["user_a"] if str(c.user_id) == str(user_id)]

    def _update(card_id, user_id, data):
        return _get_by_id(card_id, user_id)

    def _delete(card_id, user_id):
        return _get_by_id(card_id, user_id) is not None

    repo.get_by_id = AsyncMock(side_effect=_get_by_id)
    repo.list = AsyncMock(side_effect=_list)
    repo.update = AsyncMock(side_effect=_update)
    repo.delete = AsyncMock(side_effect=_delete)
    return repo


# ---------------------------------------------------------------------------
# Review log fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def cross_tenant_reviews(cross_tenant_cards, test_user_id, another_user_id):
    return {
        "user_a": [
            _record(
                id=uuid.uuid4(),
                user_id=str(test_user_id),
                card_id=cross_tenant_cards["user_a"][i].id,
            )
            for i in range(3)
        ],
        "user_b": [
            _record(
                id=uuid.uuid4(),
                user_id=str(another_user_id),
                card_id=cross_tenant_cards["user_b"][i].id,
            )
            for i in range(3)
        ],
    }


@pytest.fixture
def review_log_repo(cross_tenant_reviews, cross_tenant_cards, test_user_id, another_user_id):
    repo = MagicMock()

    def _list_by_user(user_id):
        return [r for r in cross_tenant_reviews["user_a"] if str(r.user_id) == str(user_id)]

    def _get_by_id(review_id, user_id):
        all_reviews = cross_tenant_reviews["user_a"] + cross_tenant_reviews["user_b"]
        match = next((r for r in all_reviews if r.id == review_id), None)
        if match and str(match.user_id) == str(user_id):
            return match
        return None

    async def _create_review(card_id, user_id, rating):
        # Simulate RLS: reject if card belongs to a different user
        all_cards = cross_tenant_cards["user_a"] + cross_tenant_cards["user_b"]
        card = next((c for c in all_cards if c.id == card_id), None)
        if card and str(card.user_id) != str(user_id):
            raise PermissionError("RLS policy violation: cross-tenant review submission blocked")
        return _record(id=uuid.uuid4(), card_id=card_id, user_id=str(user_id), rating=rating)

    repo.list_by_user = AsyncMock(side_effect=_list_by_user)
    repo.get_by_id = AsyncMock(side_effect=_get_by_id)
    repo.create_review = _create_review
    return repo


# ---------------------------------------------------------------------------
# Study plan fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def cross_tenant_plans(test_user_id, another_user_id):
    return {
        "user_a": [
            _record(id=uuid.uuid4(), user_id=str(test_user_id), name=f"Plan A-{i}")
            for i in range(2)
        ],
        "user_b": [
            _record(id=uuid.uuid4(), user_id=str(another_user_id), name=f"Plan B-{i}")
            for i in range(2)
        ],
    }


@pytest.fixture
def study_plan_repo(cross_tenant_plans, test_user_id):
    repo = MagicMock()

    def _get_by_id(plan_id, user_id):
        all_plans = cross_tenant_plans["user_a"] + cross_tenant_plans["user_b"]
        match = next((p for p in all_plans if p.id == plan_id), None)
        if match and str(match.user_id) == str(user_id):
            return match
        return None

    def _list(user_id):
        return [p for p in cross_tenant_plans["user_a"] if str(p.user_id) == str(user_id)]

    def _update(plan_id, user_id, data):
        return _get_by_id(plan_id, user_id)

    def _delete(plan_id, user_id):
        return _get_by_id(plan_id, user_id) is not None

    repo.get_by_id = AsyncMock(side_effect=_get_by_id)
    repo.list = AsyncMock(side_effect=_list)
    repo.update = AsyncMock(side_effect=_update)
    repo.delete = AsyncMock(side_effect=_delete)
    return repo


# ---------------------------------------------------------------------------
# Plan item fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def cross_tenant_plan_items(cross_tenant_plans, test_user_id, another_user_id):
    return {
        "user_a": [
            _record(
                id=uuid.uuid4(),
                user_id=str(test_user_id),
                plan_id=cross_tenant_plans["user_a"][0].id,
            )
            for i in range(2)
        ],
        "user_b": [
            _record(
                id=uuid.uuid4(),
                user_id=str(another_user_id),
                plan_id=cross_tenant_plans["user_b"][0].id,
            )
            for i in range(2)
        ],
    }


@pytest.fixture
def plan_item_repo(cross_tenant_plan_items, test_user_id):
    repo = MagicMock()

    def _get_by_id(item_id, user_id):
        all_items = cross_tenant_plan_items["user_a"] + cross_tenant_plan_items["user_b"]
        match = next((i for i in all_items if i.id == item_id), None)
        if match and str(match.user_id) == str(user_id):
            return match
        return None

    def _list(user_id):
        return [i for i in cross_tenant_plan_items["user_a"] if str(i.user_id) == str(user_id)]

    def _update(item_id, user_id, data):
        return _get_by_id(item_id, user_id)

    repo.get_by_id = AsyncMock(side_effect=_get_by_id)
    repo.list = AsyncMock(side_effect=_list)
    repo.update = AsyncMock(side_effect=_update)
    return repo


# ---------------------------------------------------------------------------
# API client fixture (stub — real client needs a running FastAPI app)
# ---------------------------------------------------------------------------


@pytest.fixture
def api_client():
    """Stub HTTP client. Replace with httpx.AsyncClient(app=app) once
    the FastAPI app is importable in CI without real external services.
    """
    client = MagicMock()
    client.headers = {}
    return client
