"""Tests for learning history."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from streamlit_app import api
from streamlit_app.history import history_api
from streamlit_app.history_fixtures import FixtureAPI

FLAG = "LEARNFLOW_HISTORY_DEV_FIXTURES"


@pytest.fixture(autouse=True)
def live_by_default(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)


def screen():
    app = AppTest.from_file(
        Path(__file__).resolve().parents[3] / "streamlit_app/main.py", default_timeout=30
    )
    app.switch_page("app_pages/learning_history.py").run()
    assert not app.exception
    return app


@pytest.mark.parametrize("mode", [None, "true", "Sample", "sample ", "error"])
def test_exact_gate(monkeypatch, mode):
    if mode:
        monkeypatch.setenv(FLAG, mode)
    monkeypatch.setenv("LEARNFLOW_RECALL_DEV_FIXTURES", "sample")
    assert not history_api().development


@pytest.mark.parametrize("status", [404, 501, 503, None])
def test_failure_never_selects_fixtures(monkeypatch, status):
    monkeypatch.setattr(
        api, "get_learner_endpoint", lambda *_: {"ok": False, "status_code": status}
    )
    app = screen()
    assert (f"HTTP {status}" if status else "could not be reached") in app.error[0].value
    assert not app.info


def test_empty(monkeypatch):
    monkeypatch.setenv(FLAG, "empty")
    app = screen()
    assert "Development data" in app.info[0].value
    assert "No sessions yet" in app.info[-1].value
    assert [m.value for m in app.metric] == ["0 days", "0 days", "Never"]
    assert app.info[1].value == "No data yet"


def test_history_pages_and_filter(monkeypatch):
    monkeypatch.setenv(FLAG, "sample")
    app = screen()
    assert [m.value for m in app.metric] == ["7 days", "12 days", "29 Dec 2026"]
    assert len(app.dataframe[0].value) == 20
    app.pagination[0].set_value(2).run()
    assert len(app.dataframe[0].value) == 6
    app.selectbox[0].select("Probability").run()
    assert not app.exception
    assert set(app.dataframe[0].value["Topic"]) == {"Probability"}
    assert len(app.dataframe[0].value) == 6
    assert not app.pagination


def test_wire_pagination_and_chart(monkeypatch):
    sample = FixtureAPI("sample").load()
    paths = []

    def get(_base, path):
        paths.append(path)
        body = {
            "/analytics/streaks": {
                "current_streak": 7,
                "longest_streak": 12,
                "last_review_date": "2026-12-29",
            },
            "/analytics/recall-trends?days=30": {"data": [t.model_dump() for t in sample.trends]},
        }
        if path.startswith("/learning/history?"):
            return {"ok": False, "status_code": 404, "problem": {"detail": "Not Found"}}
        if path.startswith("/analytics/sessions/history?limit=20&offset="):
            offset = int(path.split("=")[-1])
            items = [
                {
                    "topic_name": s.topic,
                    "date": s.date,
                    "accuracy_pct": round(s.accuracy * 100),
                    "cards_reviewed": s.cards_reviewed,
                }
                for s in sample.sessions[offset : offset + 20]
            ]
            return {"ok": True, "data": {"items": items, "offset": offset, "total": 26}}
        return {"ok": True, "data": body[path]}

    monkeypatch.setattr(api, "get_learner_endpoint", get)
    history = history_api().load()
    assert history == sample
    assert len(paths) == 5
    data = history.trend_data()
    assert data[0]["Date"] < data[-1]["Date"]
    assert data[-1]["Recall rate (%)"] == 88


def test_direct_history_remains_visible_if_streaks_fail(monkeypatch):
    def get(_base, path):
        if path == "/learning/history?limit=20&offset=0":
            return {
                "ok": True,
                "data": {
                    "sessions": [
                        {
                            "date": "2026-12-30",
                            "topic": "Algebra",
                            "duration_minutes": 15,
                            "score": 0,
                        },
                        {
                            "date": "2026-12-29",
                            "topic": "Geometry",
                            "duration_minutes": None,
                            "score": None,
                        },
                    ]
                },
            }
        if path == "/analytics/streaks":
            return {"ok": False, "status_code": 503}
        assert path == "/analytics/recall-trends?days=30"
        return {"ok": True, "data": {"data": []}}

    monkeypatch.setattr(api, "get_learner_endpoint", get)
    app = screen()
    assert "HTTP 503" in app.error[0].value
    assert list(app.dataframe[0].value["Duration"]) == ["15 min", "Not recorded"]
    assert list(app.dataframe[0].value["Score"]) == ["0.0%", "Not yet assessed"]


def test_history_accepts_similar_sessions_with_distinct_offsets(monkeypatch):
    def get(_base, path):
        if path.startswith("/learning/history?"):
            offset = int(path.split("=")[-1])
            row = {"topic": "History", "score": 0.5, "date": "2026-12-01"}
            return {"ok": True, "data": {"total": 2, "offset": offset, "items": [row]}}
        return {"ok": False, "status_code": 503}

    monkeypatch.setattr(api, "get_learner_endpoint", get)
    assert len(history_api().load().sessions) == 2
