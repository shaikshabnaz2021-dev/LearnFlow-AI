"""Regression coverage for the Streamlit validation report, with no live API writes."""

from unittest.mock import Mock
from urllib.parse import parse_qs

import httpx
import pytest

from streamlit_app import api
from tests.unit.streamlit_app.app_test_helpers import signed_in_app

pytestmark = pytest.mark.unit
ACTIVITY = {
    "title": "Practice equations",
    "item_type": "study",
    "status": "planned",
    "scheduled_start": "2026-12-31T12:00:00Z",
    "scheduled_end": "2026-12-31T12:30:00Z",
}
OFFLINE = {"ok": False, "error": "[WinError 10061] connection refused", "status_code": None}


def ok(data):
    return {"ok": True, "status_code": 200, "data": data}


@pytest.fixture
def routes(monkeypatch):
    base = "https://ui.invalid/api/v1"
    monkeypatch.setenv("API_BASE_URL", base)
    for key in (
        "LEARNFLOW_REVISION_DEV_FIXTURES",
        "LEARNFLOW_TODAY_DEV_FIXTURES",
        "LEARNFLOW_DEV_FIXTURES",
    ):
        monkeypatch.delenv(key, raising=False)
    responses = {}

    def fetch(url, **kwargs):
        return responses.get(url.removeprefix(base), OFFLINE)

    monkeypatch.setattr(api, "_fetch", Mock(side_effect=fetch))
    api.get_endpoint.clear()
    yield responses
    api.get_endpoint.clear()


def screen(page=None):
    app = signed_in_app()
    if page:
        app.switch_page(f"app_pages/{page}.py")
    app.run()
    assert not app.exception
    return app


def click(app, label):
    next(button for button in app.main.button if label in button.label).click().run()
    assert not app.exception


@pytest.mark.parametrize(
    "payload",
    [
        {"plan_items": [ACTIVITY]},
        {"items": [ACTIVITY]},
        {"plan_items": []},
        {"plan_items": [False, None, {}]},
        {"plan_items": "bad"},
        None,
    ],
)
def test_dashboard_and_study_coach_schedule(routes, payload):
    routes["/plans/today"] = ok(payload)
    populated = payload in ({"plan_items": [ACTIVITY]}, {"items": [ACTIVITY]})
    app = screen()
    assert not app.main.title
    for page in ("dashboard", "study_coach"):
        if page == "study_coach":
            app.switch_page("app_pages/study_coach.py").run()
        assert not app.exception
        body = "\n".join(m.value for m in app.main.markdown)
        if populated:
            assert ACTIVITY["title"] in body
            if page == "dashboard":
                assert body.count(ACTIVITY["title"]) == 2
                assert "Total: 30 min" in body
        else:
            assert any("No study plan items scheduled" in msg.value for msg in app.main.info)


def test_queue_and_first_visit(routes):
    routes["/auth/me"] = ok({"full_name": "Alex"})
    routes["/sources?limit=5"] = ok([{"title": "Algebra"}])
    app = screen()
    assert not any("queue synced" in m.value for m in app.main.markdown)
    routes["/memory/cards/due"] = ok({"items": [{}] * 50, "total_due": 132})
    routes["/memory/cards/due?limit=1"] = ok({"total_due": 132})
    routes["/sessions/active-topic"] = {
        "ok": False,
        "status_code": 404,
        "problem": {"detail": "No active topic — import a source first"},
    }
    routes["/sources?limit=100"] = ok({"items": [], "pagination": {}})
    app.run()
    assert any("queue synced" in m.value for m in app.main.markdown)
    assert any("132</span>" in m.value for m in app.sidebar.markdown)
    assert app.main.metric[0].value == "132"
    click(app, "Start Learning")
    assert not app.main.error
    links = {link.label: link.proto.page for link in app.main.page_link}
    assert links["Open review queue"] == "smart_revision"
    assert links["Import your first source"] == "knowledge_bank"


@pytest.mark.parametrize(
    ("page", "path", "refresh"),
    [
        ("knowledge_bank", "/sources", "Refresh sources"),
        ("notes", "/notes", "Refresh notes"),
    ],
)
def test_refresh_and_error_states(routes, page, path, refresh):
    app = screen(page)
    assert app.main.error[0].value == "Could not connect to the learning service. Please try again."
    assert not any("WinError" in c.value for c in app.main.caption)
    routes[path] = {"ok": False, "status_code": 403, "error": "HTTP 403"}
    app.run()
    assert "Access denied" in app.main.error[0].value
    routes[path] = ok([])
    app.run()
    assert app.main.info
    assert not app.main.error
    routes[path] = OFFLINE
    click(app, refresh)
    assert app.main.error
    assert not app.main.info


def test_import_and_lazy_details(routes, monkeypatch):
    routes["/sources"] = ok([])

    def import_page(request):
        assert request.method == "POST"
        assert request.url.path == "/api/v1/sources"
        assert parse_qs(request.content.decode()) == {
            "title": ["Algebra"],
            "source_type": ["web"],
            "original_url": ["https://example.org/lesson"],
        }
        routes["/sources"] = ok([{"id": "abc", "title": "Algebra", "status": "ready"}])
        return httpx.Response(201, json={"status": "queued"})

    with httpx.Client(transport=httpx.MockTransport(import_page)) as client:
        monkeypatch.setattr(api, "_http_client", lambda: client)
        app = screen("knowledge_bank")
        app.text_input[0].set_value("Algebra")
        app.text_input[1].set_value("https://example.org/lesson")
        click(app, "Import your first source")
    assert app.main.success
    assert not any("/sources/abc/" in c.args[0] for c in api._fetch.call_args_list)
    app.session_state["kb_source_abc"] = True
    app.run()
    assert not app.exception
    assert all(
        any(c.args[0].endswith(f"/sources/abc/{path}") for c in api._fetch.call_args_list)
        for path in ("notes", "concepts")
    )


def test_save_and_restore_reload_notes(routes, monkeypatch):
    def note(title):
        return ok([{"id": "abc", "title": title, "content_md": "Text"}])

    routes["/notes"] = note("Before")
    routes["/notes/abc/versions"] = ok([{"version": 1, "title": "Before"}])

    def change(_, path, data):
        routes["/notes"] = note(data.get("title", "Before"))
        return ok({})

    patch = Mock(side_effect=change)
    post = Mock(side_effect=change)
    monkeypatch.setattr(api, "patch_endpoint", patch)
    monkeypatch.setattr(api, "post_endpoint", post)
    app = screen("notes")
    click(app, "Edit note")
    app.text_input[0].set_value("After")
    click(app, "Save changes")
    assert app.main.success
    assert any("After" in m.value for m in app.main.markdown)
    app.session_state["notes_page_note_abc_versions_abc"] = True
    app.run()
    click(app, "Restore")
    assert app.main.success
    assert any("Before" in m.value for m in app.main.markdown)
    assert patch.call_args.args[1:] == ("/notes/abc", {"title": "After"})
    assert post.call_args.args[1:] == ("/notes/abc/restore", {"version": 1})
    assert post.call_count == patch.call_count == 1


def test_qa_duplicate_sources_and_answer_lifetime(routes, monkeypatch):
    routes["/sources"] = ok([{"id": sid, "title": "Algebra"} for sid in ("alpha", "beta")])
    ask = Mock(return_value=ok({"answer": "Solved", "citations": [{"source_title": "Textbook"}]}))
    monkeypatch.setattr(api, "post_endpoint", ask)
    app = screen("qa")
    assert app.multiselect[0].options == ["Algebra (alpha)", "Algebra (beta)"]
    app.multiselect[0].select("beta").run()
    app.text_area[0].set_value("Question?")
    click(app, "Ask")
    assert ask.call_args.args[-1]["source_ids"] == ["beta"]
    app.multiselect[0].select("alpha").run()
    assert ask.call_count == 1
    for text in ("Solved", "Textbook"):
        assert any(text in m.value for m in app.main.markdown)
    click(app, "Clear answer")
    assert not any("Solved" in m.value for m in app.main.markdown)


def test_failed_count_has_one_retry_and_no_empty_message(routes):
    routes["/memory/cards/due"] = ok({"items": [], "total_due": 0})
    app = screen("smart_revision")
    assert app.main.error
    assert not app.main.info
    assert [b.label for b in app.main.button] == ["Retry count"]
    routes["/memory/cards/due?limit=1"] = ok({"total_due": 0})
    click(app, "Retry count")
    assert "No cards due" in app.main.info[0].value


def test_ai_coach_schedule_is_independent_of_advice(routes, monkeypatch):
    monkeypatch.delenv("LEARNFLOW_COACH_DEV_FIXTURES", raising=False)
    routes["/plans/today"] = ok({"plan_items": [ACTIVITY]})
    routes["/sessions/today"] = {"ok": False, "status_code": 503}
    app = screen("study_coach")
    assert "503" in app.main.error[0].value
    assert any(ACTIVITY["title"] in el.value for el in app.main.markdown)


@pytest.mark.parametrize(
    ("page", "path"),
    [("knowledge_bank", "/sources"), ("notes", "/notes"), ("concepts", "/concepts")],
)
def test_invalid_collections_are_not_empty(routes, page, path):
    routes[path] = ok({"items": [None]})
    app = screen(page)
    assert app.main.error
    assert not app.main.info
    routes[path] = ok({"items": []})
    app.run()
    assert not app.exception
    assert app.main.info
    assert not app.main.error


def test_missing_topic_route_is_not_first_visit(routes):
    routes["/sessions/active-topic"] = {
        "ok": False,
        "status_code": 404,
        "problem": {"detail": "Not Found"},
    }
    routes["/memory/cards/due?limit=1"] = ok({"total_due": 0})
    app = screen("todays_learning")
    assert "HTTP 404" in app.main.error[0].value
    assert not app.main.page_link


def test_ready_source_distinguishes_generation_from_route_failure(routes):
    routes["/sources"] = ok({"items": [{"id": "abc", "title": "Lesson", "status": "ready"}]})
    routes["/sources/abc/notes"] = {
        "ok": False,
        "status_code": 404,
        "problem": {"error_code": "RESOURCE_NOT_FOUND", "detail": "Note 'abc' not found"},
    }
    routes["/sources/abc/concepts"] = ok({"items": [{"id": "c", "name": "A concept"}]})
    app = screen("knowledge_bank")
    app.session_state["kb_source_abc"] = True
    app.run()
    assert not app.exception
    assert not app.main.error
    assert any("No notes generated" in m.value for m in app.main.info)
    assert (
        sum(call.args[0].endswith("/sources/abc/concepts") for call in api._fetch.call_args_list)
        == 1
    )
    routes["/sources/abc/notes"]["problem"] = {"detail": "Not Found"}
    routes["/concepts/c/mastery"] = {
        "ok": False,
        "status_code": 404,
        "problem": {"error_code": "RESOURCE_NOT_FOUND", "detail": "Mastery data 'c' not found"},
    }
    routes["/concepts/c/sources"] = ok({"source_citations": []})
    click(app, "View detail")
    assert len(app.main.error) == 1
    assert "HTTP 404" in app.main.error[0].value
    assert any("No mastery data" in m.value for m in app.main.info)
    routes["/concepts/c/mastery"]["problem"] = {"detail": "Not Found"}
    app.run()
    assert not app.exception
    assert len(app.main.error) == 2


def test_dashboard_recall_action_opens_registered_coach(routes):
    routes["/active-recall/question"] = {
        "ok": False,
        "status_code": 404,
        "problem": {"detail": "Not Found"},
    }
    routes["/memory/cards/due"] = ok({"items": [], "total_due": 0})
    app = screen()
    click(app, "Start Recall")
    assert app.main.title[0].value == "Active Recall Coach"
    assert any("No cards are due" in m.value for m in app.main.info)
