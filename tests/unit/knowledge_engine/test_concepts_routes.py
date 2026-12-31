# Unit tests for concepts routes
# Uses FastAPI TestClient with mocked ConceptRepository.

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient

USER_ID = str(uuid4())
CONCEPT_ID = str(uuid4())


def _make_concept():
    c = MagicMock()
    c.id = uuid4()
    c.user_id = uuid4()
    c.source_id = uuid4()
    c.name = "Test Concept"
    c.definition = "A definition."
    c.description = None
    c.aliases = []
    c.relationships = {}
    c.mastery_score = 0.5
    c.created_at = datetime(2026, 1, 1, tzinfo=UTC)
    c.updated_at = datetime(2026, 1, 2, tzinfo=UTC)
    return c


def _build_app(mock_repo=None):
    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse

    from src.api.routes import concepts as concepts_module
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

    app.dependency_overrides[concepts_module.get_current_user_id_dependency] = _fake_auth
    app.include_router(concepts_module.router)
    return app


class TestListConcepts:
    def test_returns_200_with_items(self):
        concept = _make_concept()
        mock_repo_instance = AsyncMock()
        mock_repo_instance.list_paginated = AsyncMock(
            return_value=(
                [concept],
                {"next_cursor": None, "prev_cursor": None, "limit": 20, "has_more": False},
            )
        )

        with (
            patch(
                "src.api.routes.concepts.ConceptRepository",
                return_value=mock_repo_instance,
            ),
            patch("src.api.routes.concepts.get_db_session_for_user") as mock_db,
        ):
            mock_db.return_value.__aenter__ = AsyncMock(return_value=AsyncMock())
            mock_db.return_value.__aexit__ = AsyncMock(return_value=False)

            app = _build_app()
            client = TestClient(app)
            resp = client.get("/concepts")

        assert resp.status_code == 200
        data = resp.json()
        assert "items" in data
        assert "pagination" in data

    def test_422_on_invalid_sort(self):
        app = _build_app()
        client = TestClient(app)
        resp = client.get("/concepts?sort=bogus_sort")
        assert resp.status_code == 422


class TestGetConcept:
    def test_404_when_concept_not_found(self):
        mock_repo_instance = AsyncMock()
        mock_repo_instance.get_by_id = AsyncMock(return_value=None)

        with (
            patch(
                "src.api.routes.concepts.ConceptRepository",
                return_value=mock_repo_instance,
            ),
            patch("src.api.routes.concepts.get_db_session_for_user") as mock_db,
        ):
            mock_db.return_value.__aenter__ = AsyncMock(return_value=AsyncMock())
            mock_db.return_value.__aexit__ = AsyncMock(return_value=False)

            app = _build_app()
            client = TestClient(app, raise_server_exceptions=False)
            resp = client.get(f"/concepts/{uuid4()}")

        assert resp.status_code == 404


class TestGetConceptMastery:
    def test_404_when_no_snapshot_exists(self):
        concept = _make_concept()
        mock_repo_instance = AsyncMock()
        mock_repo_instance.get_by_id = AsyncMock(return_value=concept)
        mock_repo_instance.get_mastery = AsyncMock(return_value=None)

        with (
            patch(
                "src.api.routes.concepts.ConceptRepository",
                return_value=mock_repo_instance,
            ),
            patch("src.api.routes.concepts.get_db_session_for_user") as mock_db,
        ):
            mock_db.return_value.__aenter__ = AsyncMock(return_value=AsyncMock())
            mock_db.return_value.__aexit__ = AsyncMock(return_value=False)

            app = _build_app()
            client = TestClient(app, raise_server_exceptions=False)
            resp = client.get(f"/concepts/{concept.id}/mastery")

        assert resp.status_code == 404

    def test_200_with_null_trend_when_snapshot_exists(self):
        concept = _make_concept()
        snapshot = MagicMock()
        snapshot.mastery_score = 0.75
        snapshot.total_reviews = 10
        snapshot.successful_reviews = 8
        snapshot.snapshot_at = datetime(2026, 1, 3, tzinfo=UTC)

        mock_repo_instance = AsyncMock()
        mock_repo_instance.get_by_id = AsyncMock(return_value=concept)
        mock_repo_instance.get_mastery = AsyncMock(return_value=snapshot)

        with (
            patch(
                "src.api.routes.concepts.ConceptRepository",
                return_value=mock_repo_instance,
            ),
            patch("src.api.routes.concepts.get_db_session_for_user") as mock_db,
        ):
            mock_db.return_value.__aenter__ = AsyncMock(return_value=AsyncMock())
            mock_db.return_value.__aexit__ = AsyncMock(return_value=False)

            app = _build_app()
            client = TestClient(app)
            resp = client.get(f"/concepts/{concept.id}/mastery")

        assert resp.status_code == 200
        data = resp.json()
        assert data["trend"] is None  # OD-4: trend not yet computed
        assert data["mastery_score"] == 0.75
        assert data["total_reviews"] == 10


# ---------------------------------------------------------------------------
# Live DB tests (require learnflow_test DB with non-BYPASSRLS role)
# ---------------------------------------------------------------------------
# TODO: The following tests require a live learnflow_test DB with non-BYPASSRLS role
# — out of scope; run after stabilization branch merges.
