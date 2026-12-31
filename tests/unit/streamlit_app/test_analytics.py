"""Tests for memory analytics."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from streamlit_app import api
from streamlit_app.analytics import analytics_api
from streamlit_app.analytics_fixtures import FixtureAPI

FLAG = "LEARNFLOW_ANALYTICS_DEV_FIXTURES"


@pytest.fixture(autouse=True)
def live_by_default(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)


def screen():
    app = AppTest.from_file(
        Path(__file__).resolve().parents[3] / "streamlit_app/main.py", default_timeout=30
    )
    app.switch_page("app_pages/memory_analytics.py").run()
    assert not app.exception
    return app


@pytest.mark.parametrize("mode", [None, "true", "Sample", "sample ", "error"])
def test_exact_gate(monkeypatch, mode):
    if mode:
        monkeypatch.setenv(FLAG, mode)
    monkeypatch.setenv("LEARNFLOW_RECALL_DEV_FIXTURES", "sample")
    assert not analytics_api().development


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
    assert "No cards yet" in app.info[-1].value
    assert not app.metric


def test_sample_metrics_and_concept_links(monkeypatch):
    monkeypatch.setenv(FLAG, "sample")
    app = screen()
    assert [m.value for m in app.metric] == ["120", "50%", "32%", "18%"]
    assert [bar.value for bar in app.progress] == [0, 28, 44]
    assert len(app.dataframe[0].value) == 4
    assert len(app.get("page_link")) == 3


def test_distribution_highlight_and_weakest():
    data = FixtureAPI("sample").load()
    assert data.stats.distribution() == {"New": 22, "Learning": 30, "Review": 64, "Suspended": 4}
    topic = data.topics[0]
    assert topic.row()["Focus"] == ["Below 50%"]
    topic.mastery_pct = 50
    assert topic.row()["Focus"] == []
    data.weak.reverse()
    assert [m.concept_name for m in data.weakest()] == [
        "Overfitting",
        "Gradient descent",
        "Regularization",
    ]


def test_live_routes(monkeypatch):
    data = FixtureAPI("sample").load()
    bodies = {
        "/analytics/memory/cards/stats": data.stats.model_dump(),
        "/analytics/mastery-summary": {
            "topics": [
                dict(t.model_dump(exclude={"topic"}), topic_name=t.topic) for t in data.topics
            ]
        },
        "/memory/mastery/weak?limit=10": {"items": [m.model_dump() for m in data.weak]},
    }
    monkeypatch.setattr(
        api, "get_learner_endpoint", lambda _, path: {"ok": True, "data": bodies[path]}
    )
    assert analytics_api().load() == data


@pytest.mark.parametrize(("score", "focus"), [(None, []), (0, ["Below 50%"])])
def test_mastery_summary_distinguishes_zero_from_missing(score, focus):
    from src.api.schemas.analytics import MasterySummaryTopic
    from streamlit_app.analytics import Topic

    topic = MasterySummaryTopic(
        topic_name="Algebra",
        mastery_pct=score,
        total_cards=1,
        new_cards=1,
        young_cards=0,
        mature_cards=0,
    )
    row = Topic.model_validate_json(topic.model_dump_json()).row()
    assert row["Mastery"] == score
    assert row["Focus"] == focus


def test_trend_error_does_not_hide_card_counts(monkeypatch):
    def get(_base, path):
        if path == "/analytics/recall-trends?days=30":
            return {"ok": False, "status_code": 500}
        assert path == "/analytics/memory/cards/stats"
        return {
            "ok": True,
            "data": {"total": 0, "new": 0, "review": 0, "learning": 0, "suspended": 0},
        }

    monkeypatch.setattr(api, "get_learner_endpoint", get)
    app = screen()
    assert "HTTP 500" in app.error[0].value
    assert any("No cards yet" in notice.value for notice in app.info)
