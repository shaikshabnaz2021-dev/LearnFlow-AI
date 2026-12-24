# Unit tests for ConceptRepository
# DB-backed tests are marked as TODO (require live learnflow_test DB).

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest

from src.infrastructure.repositories.concept_repository import ConceptRepository

USER_ID = uuid4()
SOURCE_ID = uuid4()
CONCEPT_ID = uuid4()


def _make_concept(
    id: UUID | None = None,
    user_id: UUID | None = None,
    source_id: UUID | None = None,
    name: str = "Test Concept",
    mastery_score: float = 0.0,
) -> MagicMock:
    c = MagicMock()
    c.id = id or uuid4()
    c.user_id = user_id or USER_ID
    c.source_id = source_id or SOURCE_ID
    c.name = name
    c.definition = "A definition."
    c.description = None
    c.aliases = []
    c.relationships = {}
    c.mastery_score = mastery_score
    c.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    c.updated_at = datetime(2026, 1, 2, tzinfo=timezone.utc)
    return c


def _make_snapshot(concept_id: UUID | None = None) -> MagicMock:
    s = MagicMock()
    s.id = uuid4()
    s.concept_id = concept_id or CONCEPT_ID
    s.user_id = USER_ID
    s.mastery_score = 0.75
    s.total_reviews = 10
    s.successful_reviews = 8
    s.snapshot_at = datetime(2026, 1, 3, tzinfo=timezone.utc)
    return s


def _scalar_result(value):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


def _scalars_result(items):
    result = MagicMock()
    result.scalars.return_value.all = MagicMock(return_value=items)
    return result


def _make_session_scalar(value):
    session = AsyncMock()
    session.execute = AsyncMock(return_value=_scalar_result(value))
    session.add = MagicMock()
    session.flush = AsyncMock()
    session.refresh = AsyncMock()
    return session


def _make_session_scalars(items):
    session = AsyncMock()
    session.execute = AsyncMock(return_value=_scalars_result(items))
    session.add = MagicMock()
    session.flush = AsyncMock()
    session.refresh = AsyncMock()
    return session


class TestGetById:
    @pytest.mark.asyncio
    async def test_returns_concept_when_found(self):
        concept = _make_concept(id=CONCEPT_ID)
        session = _make_session_scalar(concept)
        repo = ConceptRepository(session)
        found = await repo.get_by_id(CONCEPT_ID, USER_ID)
        assert found is concept

    @pytest.mark.asyncio
    async def test_returns_none_when_not_found(self):
        session = _make_session_scalar(None)
        repo = ConceptRepository(session)
        found = await repo.get_by_id(CONCEPT_ID, USER_ID)
        assert found is None


class TestListPaginated:
    @pytest.mark.asyncio
    async def test_basic_list_returns_items_and_pagination(self):
        concepts = [_make_concept(id=uuid4()) for _ in range(5)]
        session = _make_session_scalars(concepts)
        repo = ConceptRepository(session)
        items, pagination = await repo.list_paginated(USER_ID)
        assert len(items) == 5
        assert pagination["has_more"] is False
        assert pagination["next_cursor"] is None

    @pytest.mark.asyncio
    async def test_has_more_when_extra_item_returned(self):
        concepts = [_make_concept(id=uuid4()) for _ in range(21)]
        session = _make_session_scalars(concepts)
        repo = ConceptRepository(session)
        items, pagination = await repo.list_paginated(USER_ID, limit=20)
        assert len(items) == 20
        assert pagination["has_more"] is True

    @pytest.mark.asyncio
    async def test_source_id_filter(self):
        concepts = [_make_concept(source_id=SOURCE_ID)]
        session = _make_session_scalars(concepts)
        repo = ConceptRepository(session)
        items, pagination = await repo.list_paginated(USER_ID, source_id=SOURCE_ID)
        assert len(items) == 1


class TestGetMastery:
    @pytest.mark.asyncio
    async def test_returns_snapshot_when_exists(self):
        snapshot = _make_snapshot(concept_id=CONCEPT_ID)
        session = _make_session_scalar(snapshot)
        repo = ConceptRepository(session)
        found = await repo.get_mastery(CONCEPT_ID, USER_ID)
        assert found is snapshot

    @pytest.mark.asyncio
    async def test_returns_none_when_no_snapshot(self):
        session = _make_session_scalar(None)
        repo = ConceptRepository(session)
        found = await repo.get_mastery(CONCEPT_ID, USER_ID)
        assert found is None


class TestUpsertConcept:
    @pytest.mark.asyncio
    async def test_inserts_new_concept_when_name_not_found(self):
        # First execute: SELECT for existing concept → None (new insert path)
        session = _make_session_scalar(None)
        session.add = MagicMock()
        session.flush = AsyncMock()
        session.refresh = AsyncMock()
        repo = ConceptRepository(session)
        concept_data = {
            "name": "New Concept",
            "source_id": SOURCE_ID,
            "definition": "def",
            "description": None,
            "aliases": [],
            "relationships": {},
        }
        await repo.upsert_concept(concept_data, USER_ID)
        session.add.assert_called_once()
        session.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_returns_existing_without_insert_when_name_exists(self):
        existing = _make_concept(name="Existing Concept")
        session = _make_session_scalar(existing)
        repo = ConceptRepository(session)
        concept_data = {"name": "Existing Concept"}
        concept = await repo.upsert_concept(concept_data, USER_ID)
        session.add.assert_not_called()
        assert concept is existing

    @pytest.mark.asyncio
    async def test_updates_fields_on_force_regenerate(self):
        existing = _make_concept(name="Existing Concept")
        existing.definition = "old def"
        session = _make_session_scalar(existing)
        repo = ConceptRepository(session)
        concept_data = {
            "name": "Existing Concept",
            "definition": "new def",
            "force_regenerate": True,
        }
        concept = await repo.upsert_concept(concept_data, USER_ID)
        assert concept.definition == "new def"


# ---------------------------------------------------------------------------
# Live DB tests (require learnflow_test DB with non-BYPASSRLS role)
# ---------------------------------------------------------------------------
# TODO: The following tests require a live learnflow_test DB with non-BYPASSRLS role
# — out of scope; run after stabilization branch merges.
#
# async def test_upsert_dedup_live_db(): ...
# async def test_get_source_citations_join_live_db(): ...
