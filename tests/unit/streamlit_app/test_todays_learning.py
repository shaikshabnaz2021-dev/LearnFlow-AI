"""Behavior at the Today adapter boundary, including real failure paths."""

from uuid import UUID

import httpx
import pytest

from streamlit_app import api
from streamlit_app.learning import Activity, LearningError, Source, Topic, learning_api
from streamlit_app.learning_fixtures import FixtureAPI

FLAG = "LEARNFLOW_TODAY_DEV_FIXTURES"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)
    monkeypatch.setattr(api.st, "session_state", {"access_token": "test-token"})
    return learning_api()


@pytest.mark.parametrize("status", [401, 403, 404, 501, 503, None])
def test_no_fallback_on_failure(monkeypatch, client, status):
    monkeypatch.setattr(
        api, "get_learner_endpoint", lambda *_: {"ok": False, "status_code": status}
    )
    assert not client.development
    for fetch in (client.topic, client.due, client.methods, client.sources):
        with pytest.raises(LearningError, match=f"HTTP {status}" if status else "reached"):
            fetch()


def test_opt_in_only_and_history(monkeypatch, client):
    monkeypatch.setenv(FLAG, "false")
    assert not learning_api().development
    monkeypatch.setenv(FLAG, "sample")
    demo = learning_api()
    assert isinstance(demo, FixtureAPI)
    first, second, _ = demo.sources()
    original = demo.topic()
    current = demo.activities(original)[2]
    session = demo.start(current)
    demo.switch(second)
    assert demo.topic().source_id == second.id
    assert demo.activities(demo.topic())[1].status == "planned"
    demo.switch(first)
    assert demo.activities(original)[2].actual_session_id == session.id
    demo.complete(current)
    assert demo.activities(original)[2].status == "completed"
    assert demo.due() == 12
    monkeypatch.setenv(FLAG, "empty")
    assert learning_api().topic() is None
    assert learning_api().due() == 0


def test_private_reads_pagination_filter_and_mutations(monkeypatch, client):
    source_id = str(UUID(int=1))
    other = str(UUID(int=2))
    item_id = str(UUID(int=3))
    topic = {"user_id": "owner", "source_id": source_id}
    item = {
        "id": item_id,
        "title": "Explain it",
        "item_type": "study",
        "source_id": source_id,
        "status": "planned",
    }
    calls = []

    def respond(request):
        assert request.headers["authorization"] == "Bearer test-token"
        calls.append((request.method, request.url.path, request.content))
        route = request.url.path.removeprefix("/api/v1")
        if route == "/sources":
            cursor = request.url.params.get("cursor")
            assert cursor in (None, "x+/=")
            data = {
                "items": [{"id": other if cursor else source_id, "title": "Same title"}],
                "pagination": {"next_cursor": "x+/=", "has_more": not cursor},
            }
        elif route == "/plans/today":
            data = {"plan_items": [item, dict(item, source_id=other), dict(item, status="skipped")]}
        elif route == "/memory/cards/due":
            data = {"items": [{}], "total_due": 230}
        elif route == "/plans/sessions":
            return httpx.Response(201, json={"id": str(UUID(int=4)), "plan_item_id": item_id})
        elif route == f"/plans/items/{item_id}":
            data = dict(item, status="completed")
        else:
            assert route in ("/sessions/start-topic", "/sessions/active-topic")
            data = topic
        return httpx.Response(200, json=data)

    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        monkeypatch.setattr(api, "_http_client", lambda: transport)
        sources = client.sources()
        assert [str(s.id) for s in sources] == [source_id, other]
        client.switch(sources[0])
        active = client.topic()
        assert active.source_id == UUID(source_id)
        (activity,) = client.activities(active)
        assert client.due() == 230
        client.start(activity)
        client.complete(activity)
    assert [method for method, _, _ in calls] == [
        "GET",
        "GET",
        "POST",
        "GET",
        "GET",
        "GET",
        "POST",
        "PATCH",
    ]
    assert item_id.encode() in calls[-2][2]


def test_invalid_due_payload_is_not_zero(monkeypatch, client):
    monkeypatch.setattr(api, "get_learner_endpoint", lambda *_: {"ok": True, "data": {"items": []}})
    with pytest.raises(LearningError, match="format"):
        client.due()


@pytest.mark.parametrize("status", [404, 501, 503, None])
def test_plan_and_mutation_failures_do_not_enable_demo(monkeypatch, client, status):
    def fail(request):
        if status is None:
            raise httpx.ConnectError("offline", request=request)
        return httpx.Response(status, json={})

    source = Source(id=UUID(int=100), title="Test topic")
    topic = Topic(source_id=source.id, user_id="owner")
    item = Activity(id=UUID(int=101), title="Read", item_type="study", status="planned")
    with httpx.Client(transport=httpx.MockTransport(fail)) as transport:
        monkeypatch.setattr(api, "_http_client", lambda: transport)
        for operation, argument in (
            (client.activities, topic),
            (client.switch, source),
            (client.start, item),
            (client.complete, item),
        ):
            with pytest.raises(LearningError, match=f"HTTP {status}" if status else "reached"):
                operation(argument)
    assert "_today_demo" not in api.st.session_state


def test_mismatched_session_is_not_a_success(monkeypatch, client):
    item = Activity(id=UUID(int=101), title="Read", item_type="study", status="planned")
    response = {"ok": True, "data": {"id": str(UUID(int=102)), "plan_item_id": str(UUID(int=103))}}
    monkeypatch.setattr(api, "post_endpoint", lambda *_: response)
    with pytest.raises(LearningError, match="not linked"):
        client.start(item)
