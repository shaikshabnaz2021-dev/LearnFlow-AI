# Unit tests for NoteRepository
# DB-backed tests are marked as TODO (require live learnflow_test DB).

import base64
import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest

from src.infrastructure.repositories.note_repository import NoteRepository

USER_ID = uuid4()
SOURCE_ID = uuid4()
NOTE_ID = uuid4()


def _make_note(
    id: UUID | None = None,
    user_id: UUID | None = None,
    source_id: UUID | None = None,
    title: str = "Test Note",
    content_md: str = "# Test",
    version: int = 1,
    parent_note_id: UUID | None = None,
    citations: dict | None = None,
) -> MagicMock:
    note = MagicMock()
    note.id = id or uuid4()
    note.user_id = user_id or USER_ID
    note.source_id = source_id or SOURCE_ID
    note.title = title
    note.content_md = content_md
    note.version = version
    note.parent_note_id = parent_note_id
    note.citations = citations or {}
    note.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    note.updated_at = datetime(2026, 1, 2, tzinfo=timezone.utc)
    return note


def _scalar_result(value):
    """Build a MagicMock execute result whose scalar_one_or_none() returns value."""
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


def _scalars_result(items):
    """Build a MagicMock execute result whose scalars().all() returns items."""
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
    async def test_returns_note_when_found(self):
        note = _make_note(id=NOTE_ID)
        session = _make_session_scalar(note)
        repo = NoteRepository(session)
        result = await repo.get_by_id(NOTE_ID, USER_ID)
        assert result is note
        session.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_returns_none_when_not_found(self):
        session = _make_session_scalar(None)
        repo = NoteRepository(session)
        result = await repo.get_by_id(NOTE_ID, USER_ID)
        assert result is None


class TestGetCurrentForSource:
    @pytest.mark.asyncio
    async def test_returns_highest_version_note(self):
        note = _make_note(source_id=SOURCE_ID, version=3)
        session = _make_session_scalar(note)
        repo = NoteRepository(session)
        result = await repo.get_current_for_source(SOURCE_ID, USER_ID)
        assert result is note

    @pytest.mark.asyncio
    async def test_returns_none_when_no_notes(self):
        session = _make_session_scalar(None)
        repo = NoteRepository(session)
        result = await repo.get_current_for_source(SOURCE_ID, USER_ID)
        assert result is None


class TestListPaginated:
    @pytest.mark.asyncio
    async def test_basic_list(self):
        notes = [_make_note(id=uuid4(), version=i) for i in range(3)]
        session = _make_session_scalars(notes)
        repo = NoteRepository(session)
        items, pagination = await repo.list_paginated(USER_ID)
        assert len(items) == 3
        assert pagination["has_more"] is False

    @pytest.mark.asyncio
    async def test_has_more_flag_set(self):
        # 21 items for limit=20 → has_more=True
        notes = [_make_note(id=uuid4()) for _ in range(21)]
        session = _make_session_scalars(notes)
        repo = NoteRepository(session)
        items, pagination = await repo.list_paginated(USER_ID, limit=20)
        assert len(items) == 20
        assert pagination["has_more"] is True
        assert pagination["next_cursor"] is not None

    @pytest.mark.asyncio
    async def test_cursor_decoded(self):
        notes = [_make_note(id=uuid4()) for _ in range(2)]
        session = _make_session_scalars(notes)
        cursor_data = {"after_id": str(uuid4())}
        cursor = base64.urlsafe_b64encode(json.dumps(cursor_data).encode()).decode()
        repo = NoteRepository(session)
        items, pagination = await repo.list_paginated(USER_ID, cursor=cursor)
        assert len(items) == 2

    @pytest.mark.asyncio
    async def test_source_id_filter_applied(self):
        notes = [_make_note(source_id=SOURCE_ID)]
        session = _make_session_scalars(notes)
        repo = NoteRepository(session)
        items, pagination = await repo.list_paginated(USER_ID, source_id=SOURCE_ID)
        assert len(items) == 1


class TestGetVersionChain:
    @pytest.mark.asyncio
    async def test_single_version(self):
        note = _make_note(id=NOTE_ID, version=1, parent_note_id=None)
        session = _make_session_scalar(note)
        repo = NoteRepository(session)
        versions, pagination = await repo.get_version_chain(NOTE_ID, USER_ID, None, 20)
        assert len(versions) == 1
        assert versions[0].version == 1
        assert pagination["has_more"] is False

    @pytest.mark.asyncio
    async def test_version_chain_traversal(self):
        parent_id = uuid4()
        parent = _make_note(id=parent_id, version=1, parent_note_id=None)
        child = _make_note(id=NOTE_ID, version=2, parent_note_id=parent_id)

        call_count = 0

        async def execute_side(stmt, *args, **kwargs):
            nonlocal call_count
            call_count += 1
            result = MagicMock()
            if call_count == 1:
                result.scalar_one_or_none = MagicMock(return_value=child)
            else:
                result.scalar_one_or_none = MagicMock(return_value=parent)
            return result

        session = AsyncMock()
        session.execute.side_effect = execute_side
        repo = NoteRepository(session)
        versions, pagination = await repo.get_version_chain(NOTE_ID, USER_ID, None, 20)
        assert len(versions) == 2
        # Sorted descending by version
        assert versions[0].version == 2
        assert versions[1].version == 1

    @pytest.mark.asyncio
    async def test_returns_empty_when_note_not_found(self):
        session = _make_session_scalar(None)
        repo = NoteRepository(session)
        versions, pagination = await repo.get_version_chain(NOTE_ID, USER_ID, None, 20)
        assert versions == []
        assert pagination["has_more"] is False


# ---------------------------------------------------------------------------
# Live DB tests (require learnflow_test DB with non-BYPASSRLS role)
# ---------------------------------------------------------------------------
# TODO: The following tests require a live learnflow_test DB with non-BYPASSRLS role
# — out of scope; run after stabilization branch merges.
#
# async def test_list_paginated_live_db(): ...
# async def test_create_note_live_db(): ...
# async def test_version_chain_live_db(): ...
