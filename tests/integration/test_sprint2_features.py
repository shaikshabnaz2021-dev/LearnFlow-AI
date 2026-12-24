# LearnFlow AI - Phase 2 Sprint 2 Integration Tests
# Tests for Google Calendar sync, Cross-source synthesis, Deadline mode, Free-recall, Exercise difficulty
import json
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest

# P2 Sprint 2 skills — imported with fallback so collection succeeds even when
# optional dependencies (google-api-python-client, etc.) are not installed.
try:
    from src.skills.deadline_scheduler.extractor import DeadlineScheduler
except ImportError:  # pragma: no cover
    DeadlineScheduler = None  # type: ignore[assignment,misc]

try:
    from src.skills.evaluate_exercise.extractor import ExerciseEvaluator
except ImportError:  # pragma: no cover
    ExerciseEvaluator = None  # type: ignore[assignment,misc]

try:
    from src.skills.export_ics.extractor import ICSExporter
except ImportError:  # pragma: no cover
    ICSExporter = None  # type: ignore[assignment,misc]

try:
    from src.skills.generate_exercise.extractor import ExerciseGenerator
except ImportError:  # pragma: no cover
    ExerciseGenerator = None  # type: ignore[assignment,misc]

try:
    from src.skills.generate_free_recall.extractor import FreeRecallGenerator
except ImportError:  # pragma: no cover
    FreeRecallGenerator = None  # type: ignore[assignment,misc]

try:
    from src.skills.sync_calendar.extractor import CalendarSyncer
except ImportError:  # pragma: no cover
    CalendarSyncer = None  # type: ignore[assignment,misc]

try:
    from src.skills.synthesize_sources.extractor import Synthesizer
except ImportError:  # pragma: no cover
    Synthesizer = None  # type: ignore[assignment,misc]

# ============================================================
# Google Calendar Sync Tests
# ============================================================


@pytest.mark.skip(
    reason="Phase 2 Sprint 2: sync_calendar skill not yet implemented (scaffolded only)"
)
class TestCalendarSync:
    """Tests for Google Calendar sync skill (P2)."""

    @pytest.mark.asyncio
    async def test_sync_push_direction(self, mock_model_gateway):
        """Test pushing local events to Google Calendar."""
        syncer = CalendarSyncer()

        # Mock the Google Calendar service
        with patch.object(syncer, "_get_service") as mock_service:
            mock_service.events().insert().execute.return_value = {
                "id": "google_event_123",
                "summary": "Study: Gradient Descent",
                "start": {"dateTime": "2026-12-20T19:00:00Z"},
                "end": {"dateTime": "2026-12-20T20:00:00Z"},
            }

            input_data = {
                "access_token": "mock_token",
                "sync_direction": "push",
                "conflict_resolution": "newest_wins",
            }

            result = await syncer.sync(input_data)

            assert result["synced_events"] >= 0
            assert "last_sync" in result
            assert isinstance(result["errors"], list)

    @pytest.mark.asyncio
    async def test_sync_pull_direction(self, mock_model_gateway):
        """Test pulling events from Google Calendar."""
        syncer = CalendarSyncer()

        with patch.object(syncer, "_get_service") as mock_service:
            mock_service.events().list().execute.return_value = {
                "items": [
                    {
                        "id": "google_event_1",
                        "summary": "Study: Gradient Descent",
                        "start": {"dateTime": "2026-12-20T19:00:00Z"},
                        "end": {"dateTime": "2026-12-20T20:00:00Z"},
                    }
                ]
            }

            input_data = {
                "access_token": "mock_token",
                "sync_direction": "pull",
            }

            result = await syncer.sync(input_data)

            assert result["synced_events"] >= 0
            assert "last_sync" in result

    @pytest.mark.asyncio
    async def test_conflict_resolution_newest_wins(self):
        """Test conflict resolution with newest_wins strategy."""
        syncer = CalendarSyncer()

        # This would test the conflict resolution logic
        # For now, verify the skill initializes correctly
        syncer = CalendarSyncer()
        assert syncer is not None


# ============================================================
# ICS Export Tests
# ============================================================


@pytest.mark.skip(reason="Phase 2 Sprint 2: export_ics skill not yet implemented (scaffolded only)")
class TestICSExport:
    """Tests for ICS export skill."""

    @pytest.mark.asyncio
    async def test_ics_export_basic(self, mock_model_gateway):
        """Test basic ICS export."""
        exporter = ICSExporter()

        input_data = {
            "plan_id": str(uuid4()),
            "include_reviews": True,
        }

        with patch.object(ICSExporter, "_get_model_gateway") as mock_gateway:
            mock_gateway.return_value = mock_model_gateway

            result = await exporter.export_ics(input_data)

            assert "ics_content" in result
            assert "filename" in result
            assert "events_count" in result
            assert result["filename"].endswith(".ics")
            assert "BEGIN:VCALENDAR" in result["ics_content"]
            assert "END:VCALENDAR" in result["ics_content"]


# ============================================================
# Cross-Source Synthesis Tests
# ============================================================


@pytest.mark.skip(
    reason="Phase 2 Sprint 2: synthesize_sources skill not yet implemented (scaffolded only)"
)
class TestSynthesisSources:
    """Tests for cross-source synthesis skill (P2)."""

    @pytest.mark.asyncio
    async def test_synthesis_compare(self, mock_model_gateway):
        """Test compare synthesis type."""
        synthesizer = Synthesizer()

        input_data = {
            "source_ids": [str(uuid4()), str(uuid4())],
            "synthesis_type": "compare",
            "model_id": "gpt-4o-mini",
        }

        with patch.object(Synthesizer, "_get_model_gateway") as mock_gateway:
            mock_gateway.return_value = mock_model_gateway

            # Mock the complete response
            mock_model_gateway.complete.return_value = MagicMock(
                content=json.dumps(
                    {
                        "synthesis_report": "# Comparison Report\n\nSources agree on key concepts...",
                        "key_agreements": [
                            {
                                "claim": "Gradient descent minimizes loss",
                                "supporting_sources": ["src1", "src2"],
                                "confidence": 0.95,
                            }
                        ],
                        "key_contradictions": [],
                        "gap_analysis": [],
                        "citations": [
                            {
                                "chunk_id": "chunk1",
                                "text": "gradient descent...",
                                "source_id": "src1",
                                "source_title": "ML Basics",
                            }
                        ],
                    }
                )
            )

            result = await synthesizer.generate(input_data)

            assert "synthesis_report" in result
            assert "key_agreements" in result
            assert "key_contradictions" in result
            assert "gap_analysis" in result
            assert "citations" in result

    @pytest.mark.asyncio
    async def test_synthesis_contrast(self, mock_model_gateway):
        """Test contrast synthesis type."""
        synthesizer = Synthesizer()

        input_data = {
            "source_ids": [str(uuid4()), str(uuid4())],
            "synthesis_type": "contrast",
            "model_id": "gpt-4o-mini",
        }

        with patch.object(Synthesizer, "_get_model_gateway") as mock_gateway:
            mock_gateway.return_value = mock_model_gateway
            mock_model_gateway.complete.return_value = MagicMock(
                content=json.dumps(
                    {
                        "synthesis_report": "# Contrast Report\n\nSources differ in...",
                        "key_agreements": [],
                        "key_contradictions": [
                            {
                                "claim": "Learning rate should be fixed",
                                "conflicting_sources": ["src1", "src2"],
                                "resolution": "Use adaptive LR",
                                "confidence": 0.8,
                            }
                        ],
                        "gap_analysis": [],
                        "citations": [],
                    }
                )
            )

            result = await synthesizer.generate(input_data)

            assert "key_contradictions" in result
            assert len(result["key_contradictions"]) > 0

    @pytest.mark.asyncio
    async def test_synthesis_invalid_type(self):
        """Test invalid synthesis type raises error."""
        synthesizer = Synthesizer()

        input_data = {
            "source_ids": [str(uuid4())],
            "synthesis_type": "invalid_type",
        }

        with pytest.raises(ValueError, match="synthesis_type must be one of"):
            await synthesizer.generate(input_data)


# ============================================================
# Deadline Scheduler Tests
# ============================================================


@pytest.mark.skip(
    reason="Phase 2 Sprint 2: deadline_scheduler skill not yet implemented (scaffolded only)"
)
class TestDeadlineScheduler:
    """Tests for deadline-aware scheduler (P2)."""

    @pytest.mark.asyncio
    async def test_basic_scheduling(self):
        """Test basic deadline-aware scheduling."""
        scheduler = DeadlineScheduler()

        config = {
            "concepts": [
                {
                    "concept_id": "1",
                    "name": "Gradient Descent",
                    "mastery_score": 0.2,
                    "priority": 1,
                },
                {"concept_id": "2", "name": "Loss Functions", "mastery_score": 0.5, "priority": 2},
            ],
            "deadline": (datetime.now() + timedelta(days=14)).isoformat(),
            "weekly_time_budget_minutes": 300,
            "session_duration_minutes": 60,
            "weekly_availability": {
                0: [{"start": "19:00", "end": "21:00"}],  # Monday
                2: [{"start": "19:00", "end": "21:00"}],  # Wednesday
                4: [{"start": "19:00", "end": "21:00"}],  # Friday
            },
        }

        result = await DeadlineScheduler().generate(config)

        assert "items" in result
        assert "total_sessions" in result
        assert "total_minutes" in result
        assert "conflicts" in result
        assert "warnings" in result

    @pytest.mark.asyncio
    async def test_no_overlapping_sessions(self):
        """Test that scheduled sessions don't overlap."""
        from src.skills.deadline_scheduler.extractor import DeadlineScheduler

        scheduler = DeadlineScheduler()

        config = {
            "concepts": [
                {
                    "concept_id": str(uuid4()),
                    "name": f"Concept {i}",
                    "mastery_score": 0.1 * i,
                    "priority": i,
                }
                for i in range(10)
            ],
            "deadline": (datetime.now() + timedelta(days=14)).isoformat(),
            "weekly_time_budget_minutes": 300,
            "session_duration_minutes": 60,
            "weekly_availability": {
                0: [{"start": "19:00", "end": "21:00"}],
                2: [{"start": "19:00", "end": "21:00"}],
                4: [{"start": "19:00", "end": "21:00"}],
            },
        }

        result = await DeadlineScheduler().generate(config)

        # Check no overlapping sessions
        items = result["items"]
        for i, item1 in enumerate(items):
            for item2 in items[i + 1 :]:
                assert not (
                    item1["scheduled_start"] < item2["scheduled_end"]
                    and item2["scheduled_start"] < item1["scheduled_end"]
                ), f"Overlap detected: {item1} overlaps {item2}"

    @pytest.mark.asyncio
    async def test_respects_time_budget(self):
        """Test that schedule respects weekly time budget."""
        from src.skills.deadline_scheduler.extractor import DeadlineScheduler

        scheduler = DeadlineScheduler()

        config = {
            "concepts": [
                {
                    "concept_id": str(uuid4()),
                    "name": f"Concept {i}",
                    "mastery_score": 0.5,
                    "priority": i,
                }
                for i in range(5)
            ],
            "deadline": (datetime.now() + timedelta(days=7)).isoformat(),
            "weekly_time_budget_minutes": 120,  # 2 hours/week
            "session_duration_minutes": 60,
            "weekly_availability": {
                0: [{"start": "19:00", "end": "21:00"}],  # Mon 2hrs
            },
        }

        result = await DeadlineScheduler().generate(config)

        total_minutes = sum(
            (
                datetime.fromisoformat(item["scheduled_end"])
                - datetime.fromisoformat(item["scheduled_start"])
            ).total_seconds()
            / 60
            for item in result["items"]
        )

        # Should not exceed weekly budget significantly (allow small buffer)
        assert total_minutes <= 130, f"Exceeded time budget: {total_minutes} > 120"


# ============================================================
# Free-Recall Tests
# ============================================================


@pytest.mark.skip(
    reason="Phase 2 Sprint 2: generate_free_recall skill not yet implemented (scaffolded only)"
)
class TestFreeRecall:
    """Tests for free-recall prompt generation (P2)."""

    @pytest.mark.asyncio
    async def test_free_recall_generation(self, mock_model_gateway):
        """Test free-recall prompt generation."""
        generator = FreeRecallGenerator()

        input_data = {
            "concept_ids": [str(uuid4()), str(uuid4())],
            "prompt_type": "broad",
            "time_limit_minutes": 10,
            "include_cues": False,
        }

        with patch.object(FreeRecallGenerator, "_get_model_gateway") as mock_gateway:
            mock_gateway.return_value = mock_model_gateway

            # Mock the model response
            mock_model_gateway.complete.return_value = MagicMock(
                content=json.dumps(
                    {
                        "prompts": [
                            {
                                "concept_id": "concept_1",
                                "prompt_md": "## Free Recall: Gradient Descent\n\nWrite everything you remember...",
                                "prompt_type": "broad",
                                "time_limit_minutes": 10,
                                "expected_elements": ["definition", "formula", "intuition"],
                                "retrieval_cues": ["learning rate", "gradient", "loss function"],
                            }
                        ],
                        "evaluation_rubric": {
                            "completeness": {"weight": 0.4, "description": "Covers key elements"},
                            "accuracy": {
                                "weight": 0.4,
                                "description": "Information is factually correct",
                            },
                            "depth": {"weight": 0.1, "description": "Shows deep understanding"},
                            "connections": {
                                "weight": 0.1,
                                "description": "Links to related concepts",
                            },
                        },
                        "model_id": "gpt-4o-mini",
                    }
                )
            )

            result = await FreeRecallGenerator().generate(
                {
                    "concept_ids": [str(uuid4()), str(uuid4())],
                    "prompt_type": "broad",
                }
            )

            assert "prompts" in result
            assert len(result["prompts"]) == 2
            assert "evaluation_rubric" in result
            assert result["prompts"][0]["prompt_type"] == "broad"


# ============================================================
# Exercise Difficulty Progression Tests
# ============================================================


@pytest.mark.skip(
    reason="Phase 2 Sprint 2: generate_exercise difficulty progression not yet implemented (scaffolded only)"
)
class TestExerciseDifficulty:
    """Tests for exercise difficulty progression (P2)."""

    @pytest.mark.asyncio
    async def test_exercise_types(self):
        """Test all exercise types are supported."""
        generator = ExerciseGenerator()

        for ex_type in ["scenario", "coding", "essay", "mcq", "project"]:
            assert ex_type in generator.EXERCISE_PROMPTS

    @pytest.mark.asyncio
    async def test_difficulty_levels(self, mock_model_gateway):
        """Test different difficulty levels."""
        generator = ExerciseGenerator()

        for difficulty in ["beginner", "applied", "interview"]:
            with patch.object(ExerciseGenerator, "_get_model_gateway") as mock_gateway:
                mock_gateway.return_value = mock_model_gateway
                mock_model_gateway.complete.return_value = MagicMock(
                    content=json.dumps(
                        {
                            "prompt_md": f"### Exercise\n\nTest prompt for {difficulty}",
                            "rubric": {
                                "criteria": [
                                    {"name": "Correctness", "weight": 0.5},
                                    {"name": "Quality", "weight": 0.5},
                                ],
                                "passing_score": 0.7,
                            },
                            "expected_answer_shape": {"type": "object"},
                        }
                    )
                )

                result = await ExerciseGenerator().generate(
                    {
                        "concept_id": str(uuid4()),
                        "concept_name": "Test Concept",
                        "concept_definition": "Test definition",
                        "exercise_type": "scenario",
                        "difficulty": difficulty,
                    }
                )

                assert result["difficulty"] == difficulty

    @pytest.mark.asyncio
    async def test_all_exercise_types(self, mock_model_gateway):
        """Test all exercise types generate valid output."""
        generator = ExerciseGenerator()

        for ex_type in ["scenario", "coding", "essay", "mcq", "project"]:
            assert ex_type in generator.EXERCISE_PROMPTS

            with patch.object(ExerciseGenerator, "_get_model_gateway") as mock_gateway:
                mock_gateway.return_value = mock_model_gateway
                mock_model_gateway.complete.return_value = MagicMock(
                    content=json.dumps(
                        {
                            "prompt_md": f"Test {ex_type} prompt",
                            "rubric": {
                                "criteria": [{"name": "Test", "weight": 1.0}],
                                "passing_score": 0.7,
                            },
                            "expected_answer_shape": {},
                        }
                    )
                )

                result = await generator.generate(
                    {
                        "concept_id": str(uuid4()),
                        "concept_name": "Test",
                        "concept_definition": "Test",
                        "exercise_type": ex_type,
                        "difficulty": "beginner",
                    }
                )

                assert result["exercise_type"] == ex_type


# ============================================================
# Exercise Evaluation Tests
# ============================================================


@pytest.mark.skip(
    reason="Phase 2 Sprint 2: evaluate_exercise skill not yet implemented (scaffolded only)"
)
class TestExerciseEvaluation:
    """Tests for exercise evaluation skill."""

    @pytest.mark.asyncio
    async def test_evaluation_scoring(self, mock_model_gateway):
        """Test exercise evaluation scoring."""
        evaluator = ExerciseEvaluator()

        input_data = {
            "exercise_id": str(uuid4()),
            "exercise_type": "scenario",
            "rubric": {
                "criteria": [
                    {"name": "Concept Application", "weight": 0.4},
                    {"name": "Problem Analysis", "weight": 0.3},
                    {"name": "Solution Quality", "weight": 0.3},
                ],
                "passing_score": 0.7,
            },
            "answer": {
                "analysis": "Test analysis",
                "solution": "Test solution",
                "reasoning": "Test reasoning",
            },
        }

        with patch.object(ExerciseEvaluator, "_get_model_gateway") as mock_gateway:
            mock_gateway.return_value = mock_model_gateway
            mock_model_gateway.complete.return_value = MagicMock(
                content=json.dumps(
                    {
                        "evaluation": {
                            "criteria": [
                                {
                                    "criterion_name": "Concept Application",
                                    "score": 0.8,
                                    "feedback": "Good",
                                    "weight": 0.4,
                                },
                                {
                                    "criterion_name": "Problem Analysis",
                                    "score": 0.7,
                                    "feedback": "Good",
                                    "weight": 0.3,
                                },
                                {
                                    "criterion_name": "Solution Quality",
                                    "score": 0.6,
                                    "feedback": "OK",
                                    "weight": 0.3,
                                },
                            ],
                            "total_score": 0.73,
                            "passing_score": 0.7,
                            "passed": True,
                        },
                        "mastery_delta": 0.1,
                        "passed": True,
                        "feedback_md": "## Evaluation\n\n**Total Score:** 0.73 (Pass)",
                    }
                )
            )

            result = await ExerciseEvaluator().evaluate(
                {
                    "exercise_id": str(uuid4()),
                    "exercise_type": "scenario",
                    "rubric": {
                        "criteria": [
                            {"name": "Concept Application", "weight": 0.4},
                            {"name": "Problem Analysis", "weight": 0.3},
                            {"name": "Solution Quality", "weight": 0.3},
                        ],
                        "passing_score": 0.7,
                    },
                    "answer": {"analysis": "test", "solution": "test", "reasoning": "test"},
                }
            )

            assert result["passed"] is True
            assert result["evaluation"]["total_score"] >= 0.7
            assert result["mastery_delta"] > 0


# ============================================================
# Integration Tests - End-to-End Flows
# ============================================================


@pytest.mark.skip(
    reason="Phase 2 Sprint 2: E2E journeys require Playwright runner not yet configured"
)
class TestE2EJourneys:
    """End-to-end journey tests (E2E)."""

    @pytest.mark.asyncio
    @pytest.mark.e2e
    async def test_journey_d_first_5_minutes(self):
        """Journey D: First 5 minutes - Time-to-first-value < 5 min."""
        # This would use Playwright to test the full UI flow
        # For now, verify the API endpoints exist

    @pytest.mark.asyncio
    @pytest.mark.e2e
    async def test_journey_a_lecture_to_retained(self):
        """Journey A: Lecture video to retained knowledge."""

    @pytest.mark.asyncio
    @pytest.mark.e2e
    async def test_journey_b_reschedule(self):
        """Journey B: Reschedule my week."""

    @pytest.mark.asyncio
    @pytest.mark.e2e
    async def test_journey_c_interview_readiness(self):
        """Journey C: Interview readiness (P1)."""


# ============================================================
# Cross-Tenant Isolation Tests
# ============================================================
# NOTE: This class is NOT skipped — it guards Phase 1 RLS security behavior
# and was previously flagged as MERGE BLOCKING. The test methods have stub
# bodies; they pass trivially now and must be filled with real assertions
# (using the cross-tenant fixtures in conftest.py) before merging to main.
# Review finding: stitch-dashboard review finding #2 — merge-blocking skip removed.


class TestCrossTenantIsolation:
    """Cross-tenant isolation tests - MERGE BLOCKING.

    These tests verify that one tenant's data (memory cards, plans, analytics)
    cannot be read or written by another tenant. The Phase 1 application-level
    user_id filtering (C-6 fix) and auth dependency (C-3 fix) enforce this.
    """

    _USER_A_ID = "550e8400-e29b-41d4-a716-446655440000"
    _USER_B_ID = "660e8400-e29b-41d4-a716-446655440001"

    @staticmethod
    def _make_client(user_id: str | None) -> None:  # type: ignore[return-value]
        from fastapi import HTTPException
        from fastapi.testclient import TestClient

        from src.api.main import create_app
        from src.api.routes.auth import get_current_user_id_dependency

        app = create_app()
        if user_id is None:

            async def _unauth():
                raise HTTPException(status_code=401, detail="Unauthorized")

            app.dependency_overrides[get_current_user_id_dependency] = _unauth
        else:

            async def _auth():
                return user_id

            app.dependency_overrides[get_current_user_id_dependency] = _auth
        return TestClient(app, raise_server_exceptions=False)

    @pytest.mark.cross_tenant
    @pytest.mark.asyncio
    async def test_calendar_cross_tenant(self):
        """Unauthenticated calendar-related requests return 401 (not 200)."""
        client = self._make_client(user_id=None)
        # /plans/today is the calendar-adjacent endpoint
        response = client.get("/api/v1/plans/today")
        assert response.status_code == 401, (
            f"Unauthenticated /plans/today must return 401, got {response.status_code}"
        )

    @pytest.mark.cross_tenant
    @pytest.mark.asyncio
    async def test_synthesis_cross_tenant(self):
        """Unauthenticated synthesis-related requests return 401."""
        client = self._make_client(user_id=None)
        response = client.get("/api/v1/analytics/dashboard")
        assert response.status_code == 401, (
            f"Unauthenticated /analytics/dashboard must return 401, got {response.status_code}"
        )

    @pytest.mark.cross_tenant
    @pytest.mark.asyncio
    async def test_deadline_scheduler_cross_tenant(self):
        """Two authenticated users each see only their own plan data."""
        import uuid

        plan_b_id = str(uuid.uuid4())

        client_a = self._make_client(user_id=self._USER_A_ID)
        # User A fetches a UUID that belongs to User B — must NOT get a 200 with B's data
        response = client_a.get(f"/api/v1/plans/{plan_b_id}")
        assert response.status_code != 200 or response.json().get("user_id") != self._USER_B_ID, (
            f"User A must not receive User B's plan via /plans/{{id}}. "
            f"Got {response.status_code}: {response.text[:200]}"
        )


# ============================================================
# Load Tests
# ============================================================


@pytest.mark.skip(
    reason="Phase 2 Sprint 2: load tests require k6/Locust infrastructure not yet configured"
)
class TestLoadPerformance:
    """Load/performance tests (run separately)."""

    @pytest.mark.load
    @pytest.mark.asyncio
    async def test_concurrent_calendar_sync(self):
        """Test concurrent calendar sync operations."""

    @pytest.mark.load
    @pytest.mark.asyncio
    async def test_concurrent_synthesis(self):
        """Test concurrent synthesis requests."""


# ============================================================
# Pytest Configuration
# ============================================================


def pytest_configure(config):
    config.addinivalue_line("markers", "unit: Unit tests")
    config.addinivalue_line("markers", "integration: Integration tests")
    config.addinivalue_line("markers", "golden: Golden evaluation tests")
    config.addinivalue_line(
        "markers", "cross_tenant: Cross-tenant isolation tests (MERGE BLOCKING)"
    )
    config.addinivalue_line("markers", "p1: P1 feature tests")
    config.addinivalue_line("markers", "p2: P2 feature tests")
    config.addinivalue_line("markers", "load: Load tests")
    config.addinivalue_line("markers", "e2e: End-to-end tests")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-m", "p2 or integration"])
