"""LEARNFLOW-20 — authenticated reads, fixture boundaries and review flow."""

from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock

import pytest
from streamlit.testing.v1 import AppTest

from streamlit_app import api
from streamlit_app.components.revision_session import mastery_label
from streamlit_app.revision import (
    RATINGS,
    RevisionAPI,
    RevisionError,
    RevisionSession,
    revision_api,
)
from streamlit_app.revision_fixtures import FixtureAPI

pytestmark = pytest.mark.unit
FLAG = "LEARNFLOW_REVISION_DEV_FIXTURES"
APP = Path(__file__).resolve().parents[3] / "streamlit_app" / "main.py"
BASE = "https://memory.invalid/api/v1"
CARD = {
    "id": "ffffffff-ffff-4fff-bfff-ffffffffffff",
    "front_md": "Test prompt",
    "back_md": "Test answer",
    "fsrs_due": "2026-10-01T09:30:00Z",
    "mastery_score": None,
}


@pytest.fixture(autouse=True)
def isolate(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)
    monkeypatch.setenv("API_BASE_URL", BASE)
    # Keep the entrypoint's initial dashboard entirely offline.
    monkeypatch.setattr(api, "_fetch", Mock(return_value={"ok": False, "error": "offline"}))


def screen():
    app = AppTest.from_file(str(APP), default_timeout=10).run()
    assert not app.exception
    app.switch_page("app_pages/smart_revision.py").run()
    assert not app.exception
    return app


def click(app, label):
    next(button for button in app.main.button if button.label == label).click().run()
    assert not app.exception


@pytest.mark.parametrize("status", [404, 501, 503, None])
@pytest.mark.parametrize("mode", [None, "true", "SAMPLE"])
def test_api_failure_never_selects_fixtures(monkeypatch, mode, status):
    if mode:
        monkeypatch.setenv(FLAG, mode)
    monkeypatch.setenv("LEARNFLOW_DEV_FIXTURES", "true")
    monkeypatch.setattr(
        api, "get_learner_endpoint", Mock(return_value={"ok": False, "status_code": status})
    )
    client = revision_api()
    assert not client.development
    with pytest.raises(RevisionError):
        client.cards()
    with pytest.raises(RevisionError):
        client.total_due()


@pytest.mark.parametrize("mode", ["sample", "empty"])
def test_explicit_fixtures_are_isolated(monkeypatch, mode):
    monkeypatch.setenv(FLAG, mode)
    monkeypatch.setattr(api, "get_learner_endpoint", Mock(side_effect=AssertionError))
    monkeypatch.setattr(api, "post_endpoint", Mock(side_effect=AssertionError))
    client = revision_api()
    assert client.development
    batch = RevisionSession(client)
    assert bool(batch.queue) == (mode == "sample")
    if batch.queue:
        batch.flip()
        batch.submit(1)
        assert client.total_due() == len(batch.queue)


def test_flip_and_confirmed_advance():
    batch = RevisionSession(FixtureAPI("sample"))
    dates = [card.fsrs_due for card in batch.queue]
    assert dates == sorted(dates)
    with pytest.raises(RevisionError):
        batch.submit(1)
    batch.flip()
    assert batch.revealed
    batch.flip()
    assert not batch.revealed
    batch.flip()
    with pytest.raises(RevisionError):
        batch.submit(5)
    batch.submit(3)
    assert not batch.revealed
    assert batch.queue[0].fsrs_due == dates[1]
    assert len(batch.reviewed) == 1
    with pytest.raises(RevisionError):
        batch.submit(3)


@pytest.mark.parametrize("rating", [1, 2, 3, 4])
def test_request_paths_and_next_due(monkeypatch, rating):
    get = Mock(
        side_effect=[
            {"ok": True, "data": {"items": [CARD], "total_due": 71}},
            {"ok": True, "data": {"items": [CARD], "total_due": 71}},
        ]
    )
    post = Mock(
        return_value={"ok": True, "data": {"card": CARD, "next_due": "2026-11-02T09:30:00Z"}}
    )
    monkeypatch.setattr(api, "get_learner_endpoint", get)
    monkeypatch.setattr(api, "post_endpoint", post)
    client = RevisionAPI()
    card = client.cards()[0]
    assert client.total_due() == 71
    assert [call.args for call in get.call_args_list] == [
        (BASE, "/memory/cards/due"),
        (BASE, "/memory/cards/due?limit=1"),
    ]
    assert client.review(card, rating, 8500) == datetime(2026, 11, 2, 9, 30, tzinfo=UTC)
    post.assert_called_once_with(
        BASE, f"/memory/cards/{card.id}/review", {"rating": rating, "elapsed_ms": 8500}
    )


@pytest.mark.parametrize(
    "failure",
    [
        {"ok": False, "status_code": 503},
        {"ok": False, "status_code": None},
        {"ok": True, "data": {}},
        {"ok": True, "data": {"card": CARD, "next_due": "2026-11-02T09:30:00Z"}},
    ],
)
def test_unconfirmed_review_keeps_answer(monkeypatch, failure):
    batch = RevisionSession(FixtureAPI("sample"))
    batch.client = RevisionAPI()
    card = batch.queue[0]
    batch.flip()
    monkeypatch.setattr(api, "post_endpoint", Mock(return_value=failure))
    with pytest.raises(RevisionError):
        batch.submit(2)
    assert batch.queue[0] == card
    assert batch.revealed
    assert not batch.reviewed


def test_mastery_distinguishes_unassessed_from_zero():
    assert mastery_label(None) == "Not yet assessed"
    assert mastery_label(0.0) == "0%"
    assert mastery_label(0.85) == "85%"


def test_empty_and_source_change(monkeypatch):
    monkeypatch.setenv(FLAG, "empty")
    app = screen()
    assert "No cards due" in app.main.info[0].value
    assert not app.main.metric
    monkeypatch.setenv(FLAG, "sample")
    app.run()
    assert any("Not yet assessed" in el.value for el in app.main.html)
    monkeypatch.delenv(FLAG)
    app.run()
    assert app.main.error
    assert not any("Development fixture" in el.value for el in app.main.html)
    assert "revision_batch" not in app.session_state


def test_summary_only_after_last_rating(monkeypatch):
    monkeypatch.setenv(FLAG, "sample")
    app = screen()
    for rating in RATINGS:
        assert not app.main.metric
        assert not any(button.label in RATINGS for button in app.main.button)
        click(app, "Reveal answer")
        assert [b.label for b in app.main.button if b.label in RATINGS] == list(RATINGS)
        click(app, rating)
    assert any(h.value == "Session summary" for h in app.main.subheader)
    assert [m.value for m in app.main.metric] == ["4", "2.50 / 4"]
    assert sum(p.value for p in app.main.progress) == 100
    assert any("Next review" in el.value for el in app.main.caption)
    assert not app.session_state["revision_batch"].queue


def test_learner_reads_send_auth_and_bypass_shared_cache(monkeypatch):
    headers = {"Authorization": "Bearer test-token"}
    monkeypatch.setattr(api, "api_auth_headers", lambda: headers)
    fetch = Mock(return_value={"ok": True, "data": {"total_due": 7}})
    monkeypatch.setattr(api, "_fetch", fetch)
    client = revision_api()
    assert client.total_due() == 7
    assert client.total_due() == 7
    assert fetch.call_count == 2
    fetch.assert_called_with(BASE + "/memory/cards/due?limit=1", headers=headers)


def test_count_retry_after_confirmation_never_resubmits(monkeypatch):
    get = Mock(
        side_effect=[
            {"ok": True, "data": {"items": [CARD], "total_due": 1}},
            {"ok": True, "data": {"total_due": 1}},
            {"ok": False, "status_code": 503},
            {"ok": True, "data": {"total_due": 0}},
        ]
    )
    post = Mock(
        return_value={"ok": True, "data": {"card": CARD, "next_due": "2026-11-02T09:30:00Z"}}
    )
    monkeypatch.setattr(api, "get_learner_endpoint", get)
    monkeypatch.setattr(api, "post_endpoint", post)
    app = screen()
    click(app, "Reveal answer")
    click(app, "Good")
    assert "503" in app.main.error[0].value
    assert app.main.metric[0].value == "1"
    assert "02 Nov 2026" in app.main.progress[0].text
    click(app, "Retry count")
    assert not app.main.error
    assert any("0 due across all topics" in el.value for el in app.main.html)
    post.assert_called_once()


@pytest.mark.parametrize(
    "data", [{}, {"items": [], "total_due": 2}, {"items": [CARD, CARD], "total_due": 2}]
)
def test_malformed_queue_is_an_error(monkeypatch, data):
    monkeypatch.setattr(api, "get_learner_endpoint", Mock(return_value={"ok": True, "data": data}))
    with pytest.raises(RevisionError):
        revision_api().cards()


def test_failed_rating_shows_error_and_retains_the_answer(monkeypatch):
    card = {key: value for key, value in CARD.items() if key != "mastery_score"}
    get = Mock(return_value={"ok": True, "data": {"items": [card], "total_due": 1}})
    post = Mock(return_value={"ok": False, "status_code": 503})
    monkeypatch.setattr(api, "get_learner_endpoint", get)
    monkeypatch.setattr(api, "post_endpoint", post)
    app = screen()
    assert not any("Mastery" in el.value for el in app.main.html)
    click(app, "Reveal answer")
    click(app, "Again")
    assert "503" in app.main.error[0].value
    assert any(el.value == "Test answer" for el in app.main.markdown)
    assert not app.session_state["revision_batch"].reviewed
    assert not any("Development fixture" in el.value for el in app.main.html)
    post.assert_called_once()
