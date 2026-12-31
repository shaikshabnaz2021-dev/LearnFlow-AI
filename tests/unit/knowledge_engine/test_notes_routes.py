# Unit tests for notes routes
# Uses FastAPI TestClient with mocked NoteRepository.

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient

USER_ID = str(uuid4())
SOURCE_ID = str(uuid4())
NOTE_ID = str(uuid4())


def _make_note(id_str=None, version=1, parent_note_id=None):
    n = MagicMock()
    n.id = uuid4()
    n.source_id = uuid4()
    n.title = "Test Note"
    n.content_md = "# Test"
    n.version = version
    n.parent_note_id = parent_note_id
    n.citations = {}
    n.created_at = datetime(2026, 1, 1, tzinfo=UTC)
    n.updated_at = datetime(2026, 1, 2, tzinfo=UTC)
    return n


def _build_app(mock_repo):
    """Build a minimal FastAPI app with the notes router; auth is bypassed."""
    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse

    app = FastAPI()

    from src.api.routes import notes as notes_module
    from src.shared import get_trace_id
    from src.shared.exceptions import LearnFlowError

    # Patch the auth dependency to return a fixed user_id
    async def _fake_auth(credentials=None):
        return USER_ID

    @app.exception_handler(LearnFlowError)
    async def learnflow_error_handler(request: Request, exc: LearnFlowError) -> JSONResponse:
        trace_id = get_trace_id()
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.to_problem_detail(str(request.url), trace_id),
        )

    app.dependency_overrides[notes_module.get_current_user_id_dependency] = _fake_auth

    app.include_router(notes_module.router)
    return app


class TestListNotes:
    def test_returns_200_with_items(self):
        note = _make_note()
        mock_repo_instance = AsyncMock()
        mock_repo_instance.list_paginated = AsyncMock(
            return_value=(
                [note],
                {"next_cursor": None, "prev_cursor": None, "limit": 20, "has_more": False},
            )
        )

        with (
            patch(
                "src.api.routes.notes.NoteRepository",
                return_value=mock_repo_instance,
            ),
            patch("src.api.routes.notes.get_db_session_for_user") as mock_db,
        ):
            mock_db.return_value.__aenter__ = AsyncMock(return_value=AsyncMock())
            mock_db.return_value.__aexit__ = AsyncMock(return_value=False)

            app = _build_app(mock_repo_instance)
            client = TestClient(app)
            resp = client.get("/notes")

        assert resp.status_code == 200
        data = resp.json()
        assert "items" in data
        assert "pagination" in data

    def test_422_on_invalid_sort(self):
        from fastapi import FastAPI, Request
        from fastapi.responses import JSONResponse

        from src.api.routes import notes as notes_module
        from src.shared import get_trace_id
        from src.shared.exceptions import LearnFlowError

        async def _fake_auth(credentials=None):
            return USER_ID

        app = FastAPI()

        @app.exception_handler(LearnFlowError)
        async def learnflow_error_handler(request: Request, exc: LearnFlowError) -> JSONResponse:
            trace_id = get_trace_id()
            return JSONResponse(
                status_code=exc.status_code,
                content=exc.to_problem_detail(str(request.url), trace_id),
            )

        app.dependency_overrides[notes_module.get_current_user_id_dependency] = _fake_auth
        app.include_router(notes_module.router)

        client = TestClient(app)
        resp = client.get("/notes?sort=invalid_sort_value")
        assert resp.status_code == 422


class TestGetNote:
    def test_404_when_note_not_found(self):
        mock_repo_instance = AsyncMock()
        mock_repo_instance.get_by_id = AsyncMock(return_value=None)

        with (
            patch(
                "src.api.routes.notes.NoteRepository",
                return_value=mock_repo_instance,
            ),
            patch("src.api.routes.notes.get_db_session_for_user") as mock_db,
        ):
            mock_db.return_value.__aenter__ = AsyncMock(return_value=AsyncMock())
            mock_db.return_value.__aexit__ = AsyncMock(return_value=False)

            app = _build_app(mock_repo_instance)
            client = TestClient(app, raise_server_exceptions=False)
            resp = client.get(f"/notes/{uuid4()}")

        assert resp.status_code == 404


class TestPatchNote:
    def test_422_when_no_fields_provided(self):
        from fastapi import FastAPI, Request
        from fastapi.responses import JSONResponse

        from src.api.routes import notes as notes_module
        from src.shared import get_trace_id
        from src.shared.exceptions import LearnFlowError

        async def _fake_auth(credentials=None):
            return USER_ID

        app = FastAPI()

        @app.exception_handler(LearnFlowError)
        async def learnflow_error_handler(request: Request, exc: LearnFlowError) -> JSONResponse:
            trace_id = get_trace_id()
            return JSONResponse(
                status_code=exc.status_code,
                content=exc.to_problem_detail(str(request.url), trace_id),
            )

        app.dependency_overrides[notes_module.get_current_user_id_dependency] = _fake_auth
        app.include_router(notes_module.router)
        client = TestClient(app, raise_server_exceptions=False)

        resp = client.patch(f"/notes/{uuid4()}", json={})
        assert resp.status_code == 422

    def test_creates_new_version_on_patch(self):
        parent_note = _make_note(version=1)
        new_note = _make_note(version=2)
        new_note.parent_note_id = parent_note.id

        mock_repo_instance = AsyncMock()
        mock_repo_instance.get_by_id = AsyncMock(return_value=parent_note)
        mock_repo_instance.create = AsyncMock(return_value=new_note)

        with (
            patch(
                "src.api.routes.notes.NoteRepository",
                return_value=mock_repo_instance,
            ),
            patch("src.api.routes.notes.get_db_session_for_user") as mock_db,
        ):
            session_mock = AsyncMock()
            session_mock.commit = AsyncMock()
            session_mock.refresh = AsyncMock()
            mock_db.return_value.__aenter__ = AsyncMock(return_value=session_mock)
            mock_db.return_value.__aexit__ = AsyncMock(return_value=False)

            app = _build_app(mock_repo_instance)
            client = TestClient(app)
            client.patch(f"/notes/{parent_note.id}", json={"title": "New Title"})

        # The endpoint calls NoteRepository.create to build a new version
        mock_repo_instance.create.assert_called_once()


# ---------------------------------------------------------------------------
# Live DB tests (require learnflow_test DB with non-BYPASSRLS role)
# ---------------------------------------------------------------------------
# TODO: The following tests require a live learnflow_test DB with non-BYPASSRLS role
# — out of scope; run after stabilization branch merges.
