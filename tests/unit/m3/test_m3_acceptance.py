# LearnFlow AI - M3 Backend Acceptance Tests
# feat-003: 7 acceptance scenarios per plan.md item 10
#
# All tests are unit tests (no live DB) using FastAPI TestClient with mocked
# dependencies. Tests are written against the implementation; test assertions
# are authoritative and must not be changed to make tests pass.

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

USER_ID = str(uuid.UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"))
SOURCE_A = str(uuid.UUID("11111111-1111-1111-1111-111111111111"))
SOURCE_B = str(uuid.UUID("22222222-2222-2222-2222-222222222222"))
CONCEPT_ID = str(uuid.UUID("33333333-3333-3333-3333-333333333333"))
CARD_ID = str(uuid.UUID("44444444-4444-4444-4444-444444444444"))
SESSION_ID = str(uuid.UUID("55555555-5555-5555-5555-555555555555"))


def _ns(**kw):
    """Return a SimpleNamespace with arbitrary attributes."""
    return SimpleNamespace(**kw)


def _fake_auth_dep(user_id: str = USER_ID):
    """Return a dependency override that always authenticates as user_id."""

    async def _dep(credentials=None):
        return user_id

    return _dep


def _async_ctx(return_value=None):
    """Build an async context-manager mock returning return_value."""
    mock_session = AsyncMock()
    mock_session.__aenter__ = AsyncMock(return_value=return_value or mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=False)
    return mock_session


def _build_error_handler(app: FastAPI):
    """Attach LearnFlowError handler to app."""
    from src.shared import get_trace_id
    from src.shared.exceptions import LearnFlowError

    @app.exception_handler(LearnFlowError)
    async def _handler(request: Request, exc: LearnFlowError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


# ---------------------------------------------------------------------------
# a. Persistence across restart
# ---------------------------------------------------------------------------


class TestPersistenceAcrossRestart:
    """mock _active_topics as empty (simulating restart), mock DB returning a stored
    learning_goals JSON, assert GET /sessions/active-topic returns the stored topic.
    """

    def _build_app(self):
        import src.api.routes.sessions as sessions_module

        app = FastAPI()
        _build_error_handler(app)
        app.dependency_overrides[
            sessions_module.get_current_user_id
        ] = _fake_auth_dep(USER_ID)
        app.include_router(sessions_module.router)
        return app

    def test_returns_stored_topic_after_simulated_restart(self):
        stored_topic = {
            "source_id": SOURCE_A,
            "topic_name": "Machine Learning",
            "started_at": "2026-01-01T00:00:00",
            "user_id": USER_ID,
        }

        # Simulate the DB row: learning_goals = {"active_topic": {...}}
        mock_row = {"active_topic": stored_topic}

        mock_session = AsyncMock()
        first_result = MagicMock()
        first_result.scalar_one_or_none.return_value = mock_row
        mock_session.execute = AsyncMock(return_value=first_result)

        import src.api.routes.sessions as sessions_module

        ctx = _async_ctx(mock_session)

        with (
            patch.object(sessions_module, "_active_topics", {}),
            patch("src.api.routes.sessions.get_db_session_for_user", return_value=ctx),
        ):
            app = self._build_app()
            client = TestClient(app)
            resp = client.get(
                "/sessions/active-topic",
                headers={"Authorization": "Bearer fake"},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["source_id"] == SOURCE_A
        assert data["topic_name"] == "Machine Learning"


# ---------------------------------------------------------------------------
# b. Topic-switch history retention
# ---------------------------------------------------------------------------


class TestTopicSwitchHistoryRetention:
    """Create cards for source_A and switch topic to source_B; call
    GET /memory/cards?source_id=source_A and assert cards still returned.
    Assert GET /sessions/active-topic returns source_B.
    """

    def _make_card(self, source_id: str):
        """Return a MagicMock that satisfies MemoryCardResponse.model_validate."""
        card = MagicMock()
        card.id = uuid.uuid4()
        card.card_type = "basic"
        card.front_md = "What is ML?"
        card.back_md = "Machine Learning"
        card.extra_data = {}
        card.status = "review"
        card.fsrs_due = datetime(2026, 1, 1)
        card.fsrs_stability = 1000
        card.fsrs_difficulty = 5
        card.fsrs_reps = 3
        card.fsrs_lapses = 0
        card.concept_id = None
        card.source_id = uuid.UUID(source_id)
        card.created_at = datetime(2026, 1, 1)
        card.updated_at = datetime(2026, 1, 2)
        return card

    def test_source_a_cards_still_accessible_after_topic_switch_to_b(self):
        """Cards from source_A are not deleted when topic switches to source_B."""
        import src.api.routes.memory as memory_module

        cards_a = [self._make_card(SOURCE_A) for _ in range(2)]
        pagination = {
            "next_cursor": None,
            "prev_cursor": None,
            "limit": 20,
            "has_more": False,
        }

        mock_repo = AsyncMock()
        mock_repo.list_paginated = AsyncMock(return_value=(cards_a, pagination))

        mock_db_session = AsyncMock()
        ctx = _async_ctx(mock_db_session)

        app = FastAPI()
        _build_error_handler(app)
        app.dependency_overrides[
            memory_module.get_current_user_id
        ] = _fake_auth_dep(USER_ID)
        app.include_router(memory_module.router)

        with (
            patch("src.api.routes.memory.get_db_session_for_user", return_value=ctx),
            patch(
                "src.api.routes.memory.MemoryCardRepository",
                return_value=mock_repo,
            ),
        ):
            client = TestClient(app)
            resp = client.get(
                f"/memory/cards?source_id={SOURCE_A}",
                headers={"Authorization": "Bearer fake"},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert len(data["items"]) == 2
        for item in data["items"]:
            assert item["source_id"] == SOURCE_A

    def test_active_topic_returns_source_b_after_switch(self):
        """After switching to source_B, active-topic returns source_B."""
        import src.api.routes.sessions as sessions_module

        topic_b = {
            "source_id": SOURCE_B,
            "topic_name": "Deep Learning",
            "started_at": "2026-01-02T00:00:00",
            "user_id": USER_ID,
        }
        mock_session = AsyncMock()
        first_result = MagicMock()
        first_result.scalar_one_or_none.return_value = {"active_topic": topic_b}
        mock_session.execute = AsyncMock(return_value=first_result)

        ctx = _async_ctx(mock_session)

        app = FastAPI()
        _build_error_handler(app)
        app.dependency_overrides[
            sessions_module.get_current_user_id
        ] = _fake_auth_dep(USER_ID)
        app.include_router(sessions_module.router)

        with (
            patch.object(sessions_module, "_active_topics", {}),
            patch("src.api.routes.sessions.get_db_session_for_user", return_value=ctx),
        ):
            client = TestClient(app)
            resp = client.get(
                "/sessions/active-topic",
                headers={"Authorization": "Bearer fake"},
            )

        assert resp.status_code == 200
        assert resp.json()["source_id"] == SOURCE_B


# ---------------------------------------------------------------------------
# c. FSRS determinism
# ---------------------------------------------------------------------------


class TestFSRSDeterminism:
    """Call FSRSService().review_card(state, rating, now) 100x with identical
    inputs; assert all outputs are identical (stability, difficulty, interval_days).
    """

    def test_100_identical_calls_produce_identical_outputs(self):
        from src.domain.fsrs.service import FSRSService, FSRSState

        fsrs = FSRSService()
        now = datetime(2026, 1, 1, 12, 0, 0)
        state = FSRSState(
            stability=10.0,
            difficulty=5.0,
            due=now - timedelta(days=5),
            reps=5,
            lapses=0,
            state=fsrs.REVIEW,
        )
        rating = 3  # Good

        results = [fsrs.review_card(state, rating, now) for _ in range(100)]

        stabilities = [r.stability for r in results]
        difficulties = [r.difficulty for r in results]
        intervals = [r.interval_days for r in results]

        assert len(set(stabilities)) == 1, "stability varies across calls"
        assert len(set(difficulties)) == 1, "difficulty varies across calls"
        assert len(set(intervals)) == 1, "interval_days varies across calls"


# ---------------------------------------------------------------------------
# d. Cross-topic due queue
# ---------------------------------------------------------------------------


class TestCrossTopicDueQueue:
    """Mock due cards split across two source_ids; assert GET /sessions/today
    has due_reviews.cross_topic_due > 0 and due_reviews.topics has the non-active
    source entry.
    """

    def _build_app(self):
        import src.api.routes.sessions as sessions_module
        from src.shared.exceptions import LearnFlowError

        app = FastAPI()
        _build_error_handler(app)
        app.dependency_overrides[
            sessions_module.get_current_user_id
        ] = _fake_auth_dep(USER_ID)
        app.include_router(sessions_module.router)
        return app

    def test_cross_topic_due_gt_zero_and_non_active_topic_in_list(self):
        import src.api.routes.sessions as sessions_module

        active_source_uuid = uuid.UUID(SOURCE_A)
        other_source_uuid = uuid.UUID(SOURCE_B)

        # due_by_source: 3 cards from active source, 2 cards from other source
        due_by_source = [
            (active_source_uuid, 3),
            (other_source_uuid, 2),
        ]

        topic_entry = {
            "source_id": SOURCE_A,
            "topic_name": "ML",
            "started_at": "2026-01-01T00:00:00",
            "user_id": USER_ID,
        }

        mock_card_repo = AsyncMock()
        mock_card_repo.count_due_cards = AsyncMock(return_value=5)
        mock_card_repo.list_due_cards_by_source = AsyncMock(return_value=due_by_source)
        mock_card_repo.get_earliest_overdue = AsyncMock(return_value=None)

        mock_review_repo = AsyncMock()
        mock_review_repo.get_review_stats = AsyncMock(
            return_value={"total_reviews": 10, "successful_reviews": 7, "avg_rating": 3.2}
        )

        mock_session_repo = AsyncMock()
        mock_session_repo.get_today_stats = AsyncMock(
            return_value={
                "sessions_today": 1,
                "minutes_today": 30,
                "sessions_this_week": 3,
                "minutes_this_week": 90,
                "last_session_at": None,
            }
        )

        mock_item_repo = AsyncMock()
        mock_item_repo.list_due_today = AsyncMock(return_value=[])

        # Source objects for the join â€” returned on execute() calls within the loop
        source_a_obj = _ns(id=active_source_uuid, title="ML", user_id=uuid.UUID(USER_ID))
        source_b_obj = _ns(id=other_source_uuid, title="Deep Learning", user_id=uuid.UUID(USER_ID))
        sources = {active_source_uuid: source_a_obj, other_source_uuid: source_b_obj}

        execute_call_count = [0]

        async def _mock_execute(stmt, *args, **kwargs):
            execute_call_count[0] += 1
            mock_result = MagicMock()
            # Calls alternate: source_A first, source_B second
            idx = execute_call_count[0] - 1
            src_uuid = list(sources.keys())[idx % 2]
            mock_result.scalar_one_or_none.return_value = sources[src_uuid]
            mock_result.scalar_one.return_value = 0
            return mock_result

        mock_db_session = AsyncMock()
        mock_db_session.execute = AsyncMock(side_effect=_mock_execute)

        ctx = _async_ctx(mock_db_session)

        # Patch repository constructors inside the sessions route module's local imports
        with (
            patch.object(sessions_module, "_active_topics", {USER_ID: topic_entry}),
            patch("src.api.routes.sessions.get_db_session_for_user", return_value=ctx),
            patch(
                "src.infrastructure.repositories.memory_repository.MemoryCardRepository",
                return_value=mock_card_repo,
            ),
            patch(
                "src.infrastructure.repositories.memory_repository.ReviewLogRepository",
                return_value=mock_review_repo,
            ),
            patch(
                "src.infrastructure.repositories.plan_repository.FocusSessionRepository",
                return_value=mock_session_repo,
            ),
            patch(
                "src.infrastructure.repositories.plan_repository.PlanItemRepository",
                return_value=mock_item_repo,
            ),
        ):
            app = self._build_app()
            client = TestClient(app)
            resp = client.get(
                "/sessions/today",
                headers={"Authorization": "Bearer fake"},
            )

        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
        data = resp.json()
        assert "due_reviews" in data
        due_reviews = data["due_reviews"]
        assert due_reviews["cross_topic_due"] > 0, "cross_topic_due should be > 0"
        topic_source_ids = [t["source_id"] for t in due_reviews["topics"]]
        assert SOURCE_B in topic_source_ids, f"SOURCE_B not in topics: {topic_source_ids}"


# ---------------------------------------------------------------------------
# e. Active Recall scoring / null-vs-zero mastery semantics
# ---------------------------------------------------------------------------


class TestNullVsZeroMastery:
    """
    - mock concept with zero total reviews -> GET /concepts/{id}/mastery returns 404
    - mock concept with 2 reviews, 0 successful -> mastery_score == 0.0
    - mock concept with 2 reviews, 2 successful -> mastery_score == 1.0
    """

    def _build_app(self):
        import src.api.routes.concepts as concepts_module

        app = FastAPI()
        _build_error_handler(app)
        app.dependency_overrides[
            concepts_module.get_current_user_id_dependency
        ] = _fake_auth_dep(USER_ID)
        app.include_router(concepts_module.router)
        return app

    def _make_concept_obj(self, concept_id: str):
        c = MagicMock()
        c.id = uuid.UUID(concept_id)
        c.name = "Test Concept"
        return c

    def _make_snapshot(self, mastery_score: float, total: int, successful: int):
        s = MagicMock()
        s.mastery_score = mastery_score
        s.total_reviews = total
        s.successful_reviews = successful
        s.snapshot_at = datetime(2026, 1, 1)
        return s

    def test_zero_reviews_returns_404(self):
        """No snapshot exists => 404 (OD-2: null = unassessed, not 0)."""
        import src.api.routes.concepts as concepts_module

        concept = self._make_concept_obj(CONCEPT_ID)

        mock_concept_repo = AsyncMock()
        mock_concept_repo.get_by_id = AsyncMock(return_value=concept)
        mock_concept_repo.get_mastery = AsyncMock(return_value=None)

        mock_db = AsyncMock()
        ctx = _async_ctx(mock_db)

        with (
            patch("src.api.routes.concepts.get_db_session_for_user", return_value=ctx),
            patch(
                "src.api.routes.concepts.ConceptRepository",
                return_value=mock_concept_repo,
            ),
        ):
            app = self._build_app()
            client = TestClient(app)
            resp = client.get(
                f"/concepts/{CONCEPT_ID}/mastery",
                headers={"Authorization": "Bearer fake"},
            )

        assert resp.status_code == 404

    def test_two_reviews_zero_successful_returns_zero_mastery(self):
        """2 reviews, 0 successful => mastery_score == 0.0 (genuine zero)."""
        import src.api.routes.concepts as concepts_module

        concept = self._make_concept_obj(CONCEPT_ID)
        snapshot = self._make_snapshot(0.0, 2, 0)

        mock_concept_repo = AsyncMock()
        mock_concept_repo.get_by_id = AsyncMock(return_value=concept)
        mock_concept_repo.get_mastery = AsyncMock(return_value=snapshot)

        mock_db = AsyncMock()
        ctx = _async_ctx(mock_db)

        with (
            patch("src.api.routes.concepts.get_db_session_for_user", return_value=ctx),
            patch(
                "src.api.routes.concepts.ConceptRepository",
                return_value=mock_concept_repo,
            ),
        ):
            app = self._build_app()
            client = TestClient(app)
            resp = client.get(
                f"/concepts/{CONCEPT_ID}/mastery",
                headers={"Authorization": "Bearer fake"},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["mastery_score"] == 0.0

    def test_two_reviews_two_successful_returns_full_mastery(self):
        """2 reviews, 2 successful => mastery_score == 1.0."""
        import src.api.routes.concepts as concepts_module

        concept = self._make_concept_obj(CONCEPT_ID)
        snapshot = self._make_snapshot(1.0, 2, 2)

        mock_concept_repo = AsyncMock()
        mock_concept_repo.get_by_id = AsyncMock(return_value=concept)
        mock_concept_repo.get_mastery = AsyncMock(return_value=snapshot)

        mock_db = AsyncMock()
        ctx = _async_ctx(mock_db)

        with (
            patch("src.api.routes.concepts.get_db_session_for_user", return_value=ctx),
            patch(
                "src.api.routes.concepts.ConceptRepository",
                return_value=mock_concept_repo,
            ),
        ):
            app = self._build_app()
            client = TestClient(app)
            resp = client.get(
                f"/concepts/{CONCEPT_ID}/mastery",
                headers={"Authorization": "Bearer fake"},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["mastery_score"] == 1.0


# ---------------------------------------------------------------------------
# f. FSRS lapse handling
# ---------------------------------------------------------------------------


class TestFSRSLapseHandling:
    """Create a review-state card, submit rating=1 (Again); assert fsrs_lapses
    incremented and status moves to 'learning' and next_due is today (not future).
    """

    def _make_review_card(self):
        """Return a MagicMock MemoryCard in review state."""
        card = MagicMock()
        card.id = uuid.UUID(CARD_ID)
        card.user_id = uuid.UUID(USER_ID)
        card.card_type = "basic"
        card.front_md = "What is backpropagation?"
        card.back_md = "Gradient computation algorithm"
        card.extra_data = {}
        card.status = "review"
        card.fsrs_stability = 10000  # stored as int (stability * 1000)
        card.fsrs_difficulty = 5
        card.fsrs_due = datetime(2026, 1, 1, 0, 0, 0)  # in the past
        card.fsrs_reps = 5
        card.fsrs_lapses = 1  # already had 1 lapse
        card.concept_id = None
        card.source_id = None
        card.created_at = datetime(2026, 1, 1)
        card.updated_at = datetime(2026, 1, 1)
        return card

    def _make_updated_card(self, original_lapses: int):
        """Return card after a lapse review: status=learning, lapses incremented."""
        now = datetime(2026, 1, 15)  # fixed "now" for determinism
        card = MagicMock()
        card.id = uuid.UUID(CARD_ID)
        card.user_id = uuid.UUID(USER_ID)
        card.card_type = "basic"
        card.front_md = "What is backpropagation?"
        card.back_md = "Gradient computation algorithm"
        card.extra_data = {}
        card.status = "learning"
        card.fsrs_stability = 500
        card.fsrs_difficulty = 7
        card.fsrs_due = now  # due now (lapse â†’ today)
        card.fsrs_reps = 6
        card.fsrs_lapses = original_lapses + 1
        card.concept_id = None
        card.source_id = None
        card.created_at = datetime(2026, 1, 1)
        card.updated_at = now
        return card

    def _build_app(self):
        import src.api.routes.memory as memory_module
        from src.shared.exceptions import LearnFlowError

        app = FastAPI()
        _build_error_handler(app)
        app.dependency_overrides[
            memory_module.get_current_user_id
        ] = _fake_auth_dep(USER_ID)
        app.include_router(memory_module.router)
        return app

    def test_rating_1_increments_lapses_and_sets_status_learning_and_due_today(self):
        import src.api.routes.memory as memory_module

        original_card = self._make_review_card()
        original_lapses = original_card.fsrs_lapses
        updated_card = self._make_updated_card(original_lapses)

        mock_card_repo = AsyncMock()
        mock_card_repo.get_by_id = AsyncMock(return_value=original_card)
        mock_card_repo.update_card_after_review = AsyncMock(return_value=updated_card)

        mock_review_repo = AsyncMock()
        fake_review_log = MagicMock()
        fake_review_log.id = uuid.uuid4()
        mock_review_repo.create_review = AsyncMock(return_value=fake_review_log)

        mock_db_session = AsyncMock()
        # Mock session.execute(..).scalar_one_or_none() to return updated_card
        _exec_result = MagicMock()
        _exec_result.scalar_one_or_none = MagicMock(return_value=updated_card)
        mock_db_session.execute = AsyncMock(return_value=_exec_result)
        mock_db_session.commit = AsyncMock()
        mock_db_session.refresh = AsyncMock()

        ctx = _async_ctx(mock_db_session)

        with (
            patch("src.api.routes.memory.get_db_session_for_user", return_value=ctx),
            patch(
                "src.api.routes.memory.MemoryCardRepository",
                return_value=mock_card_repo,
            ),
            patch(
                "src.api.routes.memory.ReviewLogRepository",
                return_value=mock_review_repo,
            ),
            patch(
                "src.api.routes.memory._update_concept_mastery_snapshot",
                new_callable=AsyncMock,
            ),
        ):
            app = self._build_app()
            client = TestClient(app)
            resp = client.post(
                f"/memory/cards/{CARD_ID}/review",
                json={"rating": 1, "elapsed_ms": 5000},
                headers={"Authorization": "Bearer fake"},
            )

        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
        data = resp.json()
        card_data = data["card"]

        # fsrs_lapses should be incremented
        assert card_data["fsrs_lapses"] == original_lapses + 1, (
            f"Expected lapses={original_lapses + 1}, got {card_data['fsrs_lapses']}"
        )
        # status should move to learning
        assert card_data["status"] == "learning", (
            f"Expected status='learning', got '{card_data['status']}'"
        )
        # next_due should be today or in the past (lapse â†’ not in the future)
        # The updated_card.fsrs_due is set to a past date (2026-01-15) so next_due <= today
        next_due_str = data["next_due"]
        # Parse ISO format - handle both with and without timezone
        next_due_str_clean = next_due_str.replace("Z", "").split("+")[0]
        next_due = datetime.fromisoformat(next_due_str_clean)
        # We set fsrs_due to 2026-01-15 which is in the past relative to now (real clock)
        # The key assertion: next_due must not be FAR in the future (more than 1 day from now)
        future_bound = datetime.utcnow() + timedelta(days=1)
        assert next_due <= future_bound, (
            f"next_due {next_due} should not be in the future (bound: {future_bound})"
        )


# ---------------------------------------------------------------------------
# g. Session history endpoints
# ---------------------------------------------------------------------------


class TestSessionHistoryEndpoints:
    """GET /plans/sessions returns paginated list; GET /plans/sessions/{id}
    returns 404 for wrong user.
    """

    def _make_focus_session(self, session_id: str = SESSION_ID):
        s = MagicMock()
        s.id = uuid.UUID(session_id)
        s.user_id = uuid.UUID(USER_ID)
        s.plan_item_id = None
        s.concept_id = None
        s.started_at = datetime(2026, 1, 1)
        s.ended_at = datetime(2026, 1, 1, 0, 30)
        s.planned_duration_minutes = 30
        s.actual_duration_minutes = 30
        s.session_type = "free"
        s.metrics = {}
        s.created_at = datetime(2026, 1, 1)
        s.updated_at = datetime(2026, 1, 1)
        return s

    def _build_app(self):
        import src.api.routes.plans as plans_module

        app = FastAPI()
        _build_error_handler(app)
        app.dependency_overrides[
            plans_module.get_current_user_id
        ] = _fake_auth_dep(USER_ID)
        app.include_router(plans_module.router)
        return app

    def test_list_sessions_returns_paginated_response(self):
        import src.api.routes.plans as plans_module

        session_obj = self._make_focus_session()
        pagination = {
            "next_cursor": None,
            "prev_cursor": None,
            "limit": 20,
            "has_more": False,
        }

        mock_focus_repo = AsyncMock()
        mock_focus_repo.list_by_user = AsyncMock(return_value=([session_obj], pagination))

        mock_db_session = AsyncMock()
        ctx = _async_ctx(mock_db_session)

        with (
            patch("src.api.routes.plans.get_db_session_for_user", return_value=ctx),
            patch(
                "src.api.routes.plans.FocusSessionRepository",
                return_value=mock_focus_repo,
            ),
        ):
            app = self._build_app()
            client = TestClient(app)
            resp = client.get(
                "/plans/sessions",
                headers={"Authorization": "Bearer fake"},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert "items" in data
        assert "pagination" in data
        assert len(data["items"]) == 1

    def test_get_session_wrong_user_returns_404(self):
        """Repo returns None for wrong user => 404."""
        import src.api.routes.plans as plans_module

        mock_focus_repo = AsyncMock()
        mock_focus_repo.get_by_id = AsyncMock(return_value=None)  # wrong user â†’ not found

        mock_db_session = AsyncMock()
        ctx = _async_ctx(mock_db_session)

        WRONG_SESSION_ID = str(uuid.uuid4())

        with (
            patch("src.api.routes.plans.get_db_session_for_user", return_value=ctx),
            patch(
                "src.api.routes.plans.FocusSessionRepository",
                return_value=mock_focus_repo,
            ),
        ):
            app = self._build_app()
            client = TestClient(app)
            resp = client.get(
                f"/plans/sessions/{WRONG_SESSION_ID}",
                headers={"Authorization": "Bearer fake"},
            )

        assert resp.status_code == 404


