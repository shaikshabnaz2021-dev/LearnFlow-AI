"""LEARNFLOW-25 — Study Coach requests, fixture boundaries and page reruns."""

import json
from pathlib import Path
from unittest.mock import Mock, call
from uuid import UUID

import httpx
import pytest
from streamlit.testing.v1 import AppTest

from streamlit_app import api
from streamlit_app.coach import coach_api
from streamlit_app.learning import LearningError

pytestmark = pytest.mark.unit
APP = Path(__file__).resolve().parents[3] / "streamlit_app" / "main.py"
FLAG = "LEARNFLOW_COACH_DEV_FIXTURES"
BASE = "https://coach.invalid/api/v1"
TODAY = "/sessions/today"
ADVICE = "/sessions/coach-advice"
FIRST = str(UUID(int=42, version=4))
SECOND = str(UUID(int=43, version=4))


def today(source=FIRST, title="Algebra"):
    return {
        "active_topic": {"source_id": source, "topic_name": title},
        "session_progress": {
            "sessions_today": 0,
            "minutes_today": 0,
            "sessions_this_week": 2,
            "minutes_this_week": 55,
        },
        "due_reviews": {"total_due": 7},
        "stage_progression": {
            "current_stage": "Remember",
            "stages": [
                {"name": "Learn", "status": "completed", "score": 0.0},
                {"name": "Understand", "status": "completed", "score": 0.85},
                {"name": "Remember", "status": "in_progress", "score": None},
                {"name": "Revise", "status": "locked"},
                {"name": "Apply", "status": "locked"},
            ],
        },
        "total_estimated_minutes": 35,
    }


def advice(message="Practice recall."):
    return {
        "advice": message,
        "stage": "Remember",
        "due_count": 7,
        "recommended_method": "active_recall",
    }


def ok(data):
    return {"ok": True, "data": data, "status_code": 200}


@pytest.fixture(autouse=True)
def isolate(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)
    monkeypatch.setenv("API_BASE_URL", BASE)
    # AppTest starts on Dashboard before navigating to the Coach.
    monkeypatch.setattr(api, "get_endpoint", Mock(return_value={"ok": False, "error": "offline"}))


def screen():
    app = AppTest.from_file(str(APP), default_timeout=10).run()
    assert not app.exception
    app.switch_page("app_pages/study_coach.py").run()
    assert not app.exception
    return app


def html(app):
    return "\n".join(element.value for element in app.main.html)


@pytest.mark.parametrize("status", [404, 501, 503, None])
@pytest.mark.parametrize("endpoint", [TODAY, ADVICE])
@pytest.mark.parametrize("mode", [None, "true", "SAMPLE"])
def test_failures_never_select_fixtures(monkeypatch, mode, endpoint, status):
    if mode:
        monkeypatch.setenv(FLAG, mode)
    monkeypatch.setenv("LEARNFLOW_DEV_FIXTURES", "sample")
    failure = {"ok": False, "status_code": status, "problem": {"detail": "Not Found"}}
    get = Mock(return_value=failure if endpoint == TODAY else ok(today()))
    post = Mock(return_value=failure)
    monkeypatch.setattr(api, "get_learner_endpoint", get)
    monkeypatch.setattr(api, "post_endpoint", post)
    client = coach_api()
    assert not client.development
    request = (
        client.today if endpoint == TODAY else lambda: client.advice(client.today().active_topic)
    )
    with pytest.raises(LearningError, match=f"HTTP {status}" if status else "reached"):
        request()
    assert post.call_count == int(endpoint == ADVICE)


def test_authenticated_requests_and_exact_payload(monkeypatch):
    requests = []

    def respond(request):
        assert request.headers["Authorization"] == "Bearer learner"
        requests.append((request.method, str(request.url)))
        if request.method == "GET":
            return httpx.Response(200, json=today())
        assert json.loads(request.content) == {"source_id": FIRST}
        return httpx.Response(200, json=advice())

    monkeypatch.setattr(api.st, "session_state", {"access_token": "learner"})
    with httpx.Client(transport=httpx.MockTransport(respond)) as http:
        monkeypatch.setattr(api, "_http_client", lambda: http)
        client = coach_api()
        assert client.advice(client.today().active_topic).advice == "Practice recall."
    assert requests == [("GET", BASE + TODAY), ("POST", BASE + ADVICE)]


def test_context_and_refresh_follow_topic_switch(monkeypatch):
    get = Mock(side_effect=[ok(today()), ok(today()), ok(today(SECOND, "Geometry & <angles>"))])
    post = Mock(
        side_effect=[ok(advice()), ok(advice("Retry equations.")), ok(advice("Draw a triangle."))]
    )
    monkeypatch.setattr(api, "get_learner_endpoint", get)
    monkeypatch.setattr(api, "post_endpoint", post)
    app = screen()
    strip = html(app)
    for value in (
        "Algebra",
        "Due reviews",
        ">7<",
        "Today",
        "0 sessions",
        "0 min",
        "This week",
        "2 sessions",
        "55 min",
        "Learn",
        "Understand",
        "Remember",
        "Revise",
        "Apply",
        "Completed",
        "In progress",
        "Locked",
        "Active Recall",
        ">0%<",
        ">85%<",
        'aria-current="step"><strong>Remember',
    ):
        assert value in strip
    assert strip.count("Not yet assessed") == 1  # absent scores do not invent an assessment
    assert app.main.text[0].value == "Practice recall."
    assert "35 min" in app.main.text[-1].value
    for message in ("Retry equations.", "Draw a triangle."):
        app.main.button(key="coach_refresh").click().run()
        assert not app.exception
        assert app.main.text[0].value == message
    assert "Algebra" not in html(app)
    assert "Geometry &amp; &lt;angles&gt;" in html(app)
    assert get.call_args_list == [call(BASE, TODAY)] * 3
    assert post.call_args_list == [
        call(BASE, ADVICE, {"source_id": s}) for s in (FIRST, FIRST, SECOND)
    ]


def test_explicit_no_topic_is_empty_but_generic_404_is_error(monkeypatch):
    missing = {"ok": False, "status_code": 404}
    problem = {"detail": "No active topic — set one with POST /sessions/start-topic"}
    get = Mock(side_effect=[dict(missing, problem=problem), missing])
    post = Mock()
    monkeypatch.setattr(api, "get_learner_endpoint", get)
    monkeypatch.setattr(api, "post_endpoint", post)
    app = screen()
    assert "No active topic" in app.main.info[0].value
    assert app.main.page_link[0].label == "Choose a topic"
    app.run()
    assert not app.exception
    assert "404" in app.main.error[0].value
    assert not app.main.info
    post.assert_not_called()


def test_fixtures_are_labeled_and_cleared_on_failure(monkeypatch):
    get = Mock(return_value={"ok": False, "status_code": None})
    post = Mock()
    monkeypatch.setattr(api, "get_learner_endpoint", get)
    monkeypatch.setattr(api, "post_endpoint", post)
    monkeypatch.setenv(FLAG, "empty")
    app = screen()
    assert app.main.info
    assert "Development fixture" in html(app)
    monkeypatch.setenv(FLAG, "sample")
    app.run()
    assert "Development fixture" in html(app)
    assert "Neural networks" in html(app)
    assert app.main.text
    get.assert_not_called()
    monkeypatch.delenv(FLAG)
    app.run()
    assert not app.exception
    assert app.main.error
    assert "Development fixture" not in html(app)
    assert "Neural networks" not in html(app)
    assert not app.main.text
    post.assert_not_called()


@pytest.mark.parametrize("failure", [{"ok": False, "status_code": 503}, ok({}), ok(advice(" "))])
def test_refresh_failure_clears_advice_and_retry_refetches(monkeypatch, failure):
    get = Mock(return_value=ok(today()))
    post = Mock(side_effect=[ok(advice()), failure, ok(advice("Recovered."))])
    monkeypatch.setattr(api, "get_learner_endpoint", get)
    monkeypatch.setattr(api, "post_endpoint", post)
    app = screen()
    app.main.button(key="coach_refresh").click().run()
    assert not app.exception
    assert app.main.error
    assert not app.main.text
    assert "Development fixture" not in html(app)
    assert app.main.button[0].label == "Try again"
    app.main.button[0].click().run()
    assert not app.exception
    assert not app.main.error
    assert app.main.text[0].value == "Recovered."
    assert get.call_count == post.call_count == 3


def test_first_session_has_no_stage_or_scores(monkeypatch):
    data = today()
    data["stage_progression"]["current_stage"] = None
    for stage in data["stage_progression"]["stages"]:
        stage.update(status="not_started", score=None)
    data["total_estimated_minutes"] = 0
    data["due_reviews"]["total_due"] = 0
    first = dict(
        advice("Read your notes."), stage=None, recommended_method="smart_notes", due_count=0
    )
    monkeypatch.setattr(api, "get_learner_endpoint", Mock(return_value=ok(data)))
    monkeypatch.setattr(api, "post_endpoint", Mock(return_value=ok(first)))
    app = screen()
    assert html(app).count("Not yet assessed") == 5
    assert "0%" not in html(app)
    assert "Smart Notes" in html(app)
    assert "Not started" in html(app)
    assert "No cards are due" in app.main.text[-2].value
    assert "no time estimate" in app.main.text[-1].value
    assert [link.label for link in app.main.page_link] == ["Today's Learning"]


def test_invalid_context_never_requests_advice(monkeypatch):
    data = today()
    data["stage_progression"]["stages"].pop()
    monkeypatch.setattr(api, "get_learner_endpoint", Mock(return_value=ok(data)))
    post = Mock()
    monkeypatch.setattr(api, "post_endpoint", post)
    app = screen()
    assert "Unexpected response" in app.main.error[0].value
    assert "Development fixture" not in html(app)
    post.assert_not_called()
