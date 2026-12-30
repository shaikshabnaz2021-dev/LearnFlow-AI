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
    app = AppTest.from_file(Path(__file__).resolve().parents[3] / "streamlit_app/main.py", default_timeout=30)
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
    monkeypatch.setattr(api, "get_learner_endpoint", lambda *_: {"ok":False, "status_code":status})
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
            "/sessions/history?limit=20&offset=0": [s.model_dump() for s in sample.sessions[:20]],
            "/sessions/history?limit=20&offset=20": [s.model_dump() for s in sample.sessions[20:]],
            "/analytics/streaks": sample.streaks.model_dump(),
            "/analytics/recall-trends?days=30": [t.model_dump() for t in sample.trends],
        }
        return {"ok":True,"data":body[path]}
    monkeypatch.setattr(api,"get_learner_endpoint",get)
    history = history_api().load()
    assert history == sample
    assert len(paths) == 4
    data = history.trend_data()
    assert data[0]["Date"] < data[-1]["Date"]
    assert data[-1]["Recall rate (%)"] == 88
