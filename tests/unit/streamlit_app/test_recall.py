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

FLAG = "LEARNFLOW_RECALL_DEV_FIXTURES"


@pytest.fixture(autouse=True)
def live_by_default(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)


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
            data = {"verdict": "partial", "mastery_score": 0.0}
        return httpx.Response(200, json=data)

    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        monkeypatch.setattr(api, "_http_client", lambda: transport)
        client = recall_api()
        session = RecallSession(client.queue())
        assert [p.mastery.mastery_score for p in session.prompts] == [0, 0.15, 0.9, None]
        session.submit(client, "  ")
        session.submit(client, "  Two\nlines ")
        session.submit(client, "duplicate")
        assert submitted == [
            {"concept_id": card(3)["concept_id"], "card_id": card(3)["id"], "answer": "Two\nlines"}
        ]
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
    assert mastery_label(None) == "not yet assessed"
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
    assert "Mastery · not yet assessed" in app.container(key="recall_progress").html[0].value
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
            ("mix problems", "success", "Correct", "not yet assessed"),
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
