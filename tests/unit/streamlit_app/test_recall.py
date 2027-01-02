"""LEARNFLOW-24 client boundary and interactive screen tests."""

import json
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID

import httpx
import pytest
from streamlit.testing.v1 import AppTest

from streamlit_app import api
from streamlit_app.learning import LearningError
from streamlit_app.recall import Evaluation, RecallSession, mastery_label, recall_api
from streamlit_app.recall_fixtures import FixtureAPI
from tests.unit.streamlit_app.app_test_helpers import signed_in_app

FLAG = "LEARNFLOW_RECALL_DEV_FIXTURES"


@pytest.fixture(autouse=True)
def live_by_default(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)
    monkeypatch.setattr("streamlit_app.components.sidebar._due_count", lambda: 0)


@pytest.mark.parametrize("value", [None, "true", "Sample", "sample ", "error", "1"])
def test_flag_is_exact(monkeypatch, value):
    if value is not None:
        monkeypatch.setenv(FLAG, value)
    monkeypatch.setenv("LEARNFLOW_TODAY_DEV_FIXTURES", "sample")
    assert not recall_api().development


@pytest.mark.parametrize("status", [404, 501, 503, None])
def test_no_fallback_for_read_or_submit(monkeypatch, status):
    def respond(request):
        if status is None:
            raise httpx.ConnectError("Offline")
        return httpx.Response(status, json={"detail": "Unavailable"})

    client = recall_api()
    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        monkeypatch.setattr(api, "_http_client", lambda: transport)
        session = RecallSession(FixtureAPI("sample").queue())
        for operation in (client.queue, lambda: session.submit(client, "answer")):
            with pytest.raises(LearningError, match=f"HTTP {status}" if status else "reached"):
                operation()
        assert session.results == []
        assert session.answer is None
        assert not client.development


def card(i, status="review"):
    return {
        "id": str(UUID(int=100 + i)),
        "concept_id": str(UUID(int=i)) if i else None,
        "front_md": f"Question {i}",
        "back_md": f"Reference {i}",
        "status": status,
    }


def test_private_paged_queue_and_evaluation(monkeypatch):
    monkeypatch.setattr(api.st, "session_state", {"access_token": "test-token"})
    submitted = []

    def respond(request):
        assert request.headers["authorization"] == "Bearer test-token"
        route = request.url.path.removeprefix("/api/v1")
        if route == "/memory/cards":
            cursor = request.url.params.get("cursor")
            assert cursor in (None, "a+/=")
            data = {
                "items": [card(3), card(4), card(2)]
                if cursor
                else [card(0), card(1), card(2), card(6, "suspended"), card(7, "buried")],
                "pagination": {
                    "has_more": not cursor,
                    "next_cursor": "a+/=" if not cursor else None,
                },
            }
        elif route.startswith("/concepts/"):
            assert route.endswith("/mastery")
            cid = route.split("/")[2]
            i = UUID(cid).int
            if i == 2:
                return httpx.Response(
                    404,
                    json={
                        "error_code": "RESOURCE_NOT_FOUND",
                        "detail": f"Mastery data '{cid}' not found",
                    },
                )
            data = {
                "concept_id": cid,
                "concept_name": str(i),
                "mastery_score": {1: 0.9, 3: 0, 4: 0.15}[i],
            }
        else:
            assert (request.method, route) == ("POST", "/exercises/free-recall/evaluate")
            submitted.append(json.loads(request.content))
            data = {"score": 0.5, "correct": False, "feedback": "Keep going", "mastery_score": 0.0}
        return httpx.Response(200, json=data)

    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        monkeypatch.setattr(api, "_http_client", lambda: transport)
        client = recall_api()
        session = RecallSession(client.queue())
        assert [p.mastery.mastery_score for p in session.prompts] == [0, 0.15, 0.9, None]
        session.submit(client, "  ")
        session.submit(client, "  Two\nlines ")
        session.submit(client, "duplicate")
        assert submitted == [{"card_id": card(3)["id"], "user_answer": "Two\nlines"}]
        assert session.results == [Evaluation(verdict="partial", mastery_score=0)]
        assert session.score == "0.5 / 1"
        assert session.remaining == 3


def test_missing_concept_is_an_error(monkeypatch):
    monkeypatch.setattr(
        api,
        "get_learner_endpoint",
        lambda base, path: (
            {"ok": True, "data": {"items": [card(1)], "pagination": {"has_more": False}}}
            if path.startswith("/memory/cards")
            else {"ok": False, "status_code": 404, "problem": {"detail": "Concept not found"}}
        ),
    )
    with pytest.raises(LearningError, match="HTTP 404"):
        recall_api().queue()


@pytest.mark.parametrize(
    "data",
    [
        {"verdict": "correct"},
        {"verdict": "unknown", "mastery_score": None},
        {"verdict": "incorrect", "mastery_score": False},
        {"verdict": "correct", "mastery_score": 2},
    ],
)
def test_invalid_evaluation_never_advances(monkeypatch, data):
    monkeypatch.setattr(api, "post_endpoint", lambda *_: {"ok": True, "data": data})
    session = RecallSession(FixtureAPI("sample").queue())
    with pytest.raises(LearningError, match="Unexpected response"):
        session.submit(recall_api(), "answer")
    assert session.remaining == 4


def test_mastery_semantics():
    assert mastery_label(None) == "Not yet assessed"
    assert mastery_label(0.0) == "0%"


def screen():
    # LEARNFLOW-24 is no longer registered in the main navigation.
    path = Path(__file__).resolve().parents[3] / "streamlit_app/app_pages/active_recall.py"
    app = AppTest.from_file(path, default_timeout=15).run()
    assert not app.exception
    return app


def test_form_feedback_and_summary(monkeypatch):
    monkeypatch.setenv(FLAG, "sample")
    app = screen()
    assert "Development data" in app.info[0].value
    assert "Mastery · 0%" in app.container(key="recall_progress").html[0].value
    assert "Mastery · Not yet assessed" in app.container(key="recall_progress").html[0].value
    assert "Retrieve an answer" not in str(app.main.text)
    app.text_area[0].set_value("  ")
    app.form_submit_button[0].click().run()
    assert app.warning
    assert app.progress[0].value == 0

    for i, (answer, alert, verdict, after) in enumerate(
        [
            ("memory and notes", "success", "Correct", "15%"),
            ("connect ideas", "warning", "Partial", "25%"),
            ("Not sure", "error", "Incorrect", "40%"),
            ("mix problems", "success", "Correct", "Not yet assessed"),
        ],
        1,
    ):
        app.text_area[0].set_value(answer)
        app.form_submit_button[0].click().run()
        assert not app.exception
        assert getattr(app, alert)[0].value == verdict
        assert app.text[0].value == answer
        assert app.text[1].value == app.session_state.recall_session.current.card.back_md
        assert any(f"Mastery after practice · {after}" in item.value for item in app.html)
        assert app.progress[0].value == 25 * i
        assert f"{i} answered · {4 - i} remaining" in app.progress[0].text
        assert not app.text_area
        app.button(key=f"next_{i}").click().run()
        assert not app.exception

    assert app.subheader[0].value == "Session complete"
    assert any("2.5 / 4" in line.value for line in app.markdown)
    assert not app.text_area
    app.main.button[0].click().run()
    assert app.progress[0].value == 0
    assert app.text_area[0].value == ""


def test_empty_and_source_switch_cannot_leak_demo(monkeypatch):
    monkeypatch.setenv(FLAG, "sample")
    app = screen()
    monkeypatch.setenv(FLAG, "empty")
    # A standalone AppTest has no multipage registry for the Concepts link.
    link = Mock()
    monkeypatch.setattr("streamlit.page_link", link)
    app.run()
    assert link.call_args.args[0] == "app_pages/concepts.py"
    assert not app.exception
    assert "No concepts with cards yet" in app.info[-1].value
    assert not app.text_area
    assert not app.progress
    monkeypatch.setenv(FLAG, "sample")
    app.run()
    monkeypatch.delenv(FLAG)
    monkeypatch.setattr(api, "get_learner_endpoint", lambda *_: {"ok": False, "status_code": 503})
    app.run()
    assert not app.exception
    assert "HTTP 503" in app.error[0].value
    assert not app.info
    assert not app.text_area
    assert not app.progress
    assert "recall_session" not in app.session_state


def test_one_typed_recall_handler():
    from src.api.routes.exercises import router
    from src.api.schemas.exercises import FreeRecallEvaluateRequest

    handlers = [route for route in router.routes if route.path == "/exercises/free-recall/evaluate"]
    assert len(handlers) == 1
    assert handlers[0].endpoint.__annotations__["request_data"] is FreeRecallEvaluateRequest


def test_due_question_can_retry_unscored_answer(monkeypatch):
    from src.api.schemas.exercises import FreeRecallEvaluateRequest, FreeRecallEvaluateResponse

    def get(_base, path):
        if path == "/active-recall/question":
            return {"ok": False, "status_code": 404, "problem": {"detail": "Not Found"}}
        assert path == "/memory/cards/due"
        return {"ok": True, "data": {"items": [card(1)], "total_due": 1}}

    answers = []

    def post(_base, path, body):
        assert path == "/exercises/free-recall/evaluate"
        attempt = FreeRecallEvaluateRequest.model_validate(body)
        assert str(attempt.card_id) == card(1)["id"]
        answers.append(attempt.user_answer)
        if len(answers) == 1:
            return {"ok": True, "data": {"evaluation_status": "unevaluable", "score": None}}
        result = FreeRecallEvaluateResponse(
            score=0, correct=False, feedback="Review this", mastery_score=0
        )
        return {"ok": True, "data": result.model_dump(mode="json")}

    monkeypatch.setattr(api, "get_learner_endpoint", get)
    monkeypatch.setattr(api, "post_endpoint", post)
    app = signed_in_app()
    app.switch_page("app_pages/active_recall_coach.py").run()
    app.text_area[0].set_value(" x ")
    app.form_submit_button[0].click().run()
    assert not app.exception
    assert not app.progress
    assert any("couldn't score" in i.value for i in app.info)
    assert any("Not yet assessed" in c.value for c in app.caption)
    app.main.button[0].click().run()
    app.text_area[0].set_value("another answer")
    app.form_submit_button[0].click().run()
    assert not app.exception
    assert answers == ["x", "another answer"]
    assert app.progress[0].value == 0
    assert any("Mastery · 0%" in c.value for c in app.caption)


def test_direct_question_uses_single_attempt(monkeypatch):
    from streamlit_app.recall import Unevaluable, coach_api

    question = {
        "question_id": card(2)["id"],
        "card_id": card(1)["id"],
        "question": "Recall this",
        "mastery_score": None,
    }
    monkeypatch.setattr(api, "get_learner_endpoint", lambda *_: {"ok": True, "data": question})
    submit = Mock(return_value={"ok": True, "data": {"evaluation_status": "unevaluable"}})
    monkeypatch.setattr(api, "post_endpoint", submit)
    client = coach_api()
    session = client.session()
    session.submit(client, " abc ")
    session.submit(client, "duplicate")
    submit.assert_called_once_with(
        client.base,
        "/active-recall/attempt",
        {"question_id": question["question_id"], "user_answer": "abc"},
    )
    assert isinstance(session.result, Unevaluable)


@pytest.mark.parametrize("response", [None, [], {"ok": True}, {"ok": True, "data": {}}])
def test_malformed_question_and_feedback_are_recoverable(monkeypatch, response):
    from streamlit_app.recall import coach_api, parse_feedback

    monkeypatch.setattr(api, "get_learner_endpoint", lambda *_: response)
    with pytest.raises(LearningError):
        coach_api().session()
    with pytest.raises(LearningError):
        parse_feedback(response)


@pytest.mark.parametrize("answer", ["?", "Photosynthesis converts sunlight into energy"])
async def test_evaluator_review_effects(monkeypatch, answer):
    from contextlib import asynccontextmanager
    from datetime import UTC, datetime
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from src.api.routes import exercises
    from src.api.schemas.exercises import FreeRecallEvaluateRequest
    from streamlit_app.recall import Feedback, Unevaluable, parse_feedback

    db = AsyncMock()
    db.add = Mock()

    @asynccontextmanager
    async def connect(user_id):
        yield db

    due = datetime.now(UTC)
    item = SimpleNamespace(
        front_md="What is photosynthesis?",
        back_md="Photosynthesis converts sunlight into energy",
        concept_id=UUID(int=1),
        fsrs_last_review=None,
        fsrs_due=due,
        fsrs_stability=0,
        fsrs_difficulty=0,
        fsrs_reps=0,
        fsrs_lapses=0,
        fsrs_scheduled_days=0,
        status="new",
    )
    snapshot = AsyncMock()
    monkeypatch.setattr(exercises, "get_db_session_for_user", connect)
    monkeypatch.setattr(exercises.MemoryCardRepository, "get_by_id", AsyncMock(return_value=item))
    monkeypatch.setattr(
        exercises.ReviewLogRepository, "count_reviews_for_concept", AsyncMock(return_value=(1, 1))
    )
    monkeypatch.setattr(exercises.ConceptMasteryRepository, "create_snapshot", snapshot)
    attempt = FreeRecallEvaluateRequest(card_id=UUID(int=2), user_answer=answer)
    response = await exercises.evaluate_free_recall(attempt, str(UUID(int=3)))
    feedback = parse_feedback({"ok": True, "data": response.model_dump(mode="json")})
    if answer == "?":
        assert isinstance(feedback, Unevaluable)
        db.execute.assert_not_awaited()
        db.add.assert_not_called()
        snapshot.assert_not_awaited()
    else:
        assert isinstance(feedback, Feedback)
        assert feedback.correct
        assert feedback.mastery_score == 1
        db.execute.assert_awaited_once()
        db.add.assert_called_once()
        assert db.add.call_args.args[0].fsrs_due_before == due
        snapshot.assert_awaited_once()
