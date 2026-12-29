"""Vault API, OD-2 semantics and browser filtering without running a backend."""

from uuid import UUID

import httpx
import pytest

from streamlit_app import api
from streamlit_app.vault import Mastery, VaultError, matching, ranked, vault_api
from streamlit_app.vault_fixtures import FixtureAPI

FLAG = "LEARNFLOW_VAULT_DEV_FIXTURES"
ID = UUID(int=1)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)
    monkeypatch.setattr(api.st, "session_state", {"access_token": "vault-test"})
    return vault_api()


@pytest.mark.parametrize("status", [401, 403, 404, 501, 503, None])
def test_no_failure_enables_fixtures(client, monkeypatch, status):
    def respond(request):
        assert request.headers["authorization"] == "Bearer vault-test"
        if status is None:
            raise httpx.ConnectError("offline", request=request)
        return httpx.Response(status, json={"detail": "Not Found"})

    assert not client.development
    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        monkeypatch.setattr(api, "_http_client", lambda: transport)
        for operation in (
            client.cards,
            client.concepts,
            client.weak,
            client.reviews,
            lambda: client.mastery(ID),
        ):
            with pytest.raises(VaultError, match=f"HTTP {status}" if status else "reached"):
                operation()


def test_explicit_fixtures_only(monkeypatch, client):
    monkeypatch.setenv(FLAG, "true")
    assert not vault_api().development
    monkeypatch.setenv(FLAG, "sample")
    demo = vault_api()
    assert isinstance(demo, FixtureAPI)
    assert demo.development
    concepts = {c.id: c for c in demo.concepts()}
    assert len(matching(demo.cards(), concepts, "  GRADIENT DESCENT ", "")) == 2
    assert len(matching(demo.cards(), concepts, "step size", "review")) == 1
    assert not matching(demo.cards(), concepts, "step size", "new")
    assert demo.mastery(UUID(int=2)).mastery_score == 0
    assert demo.mastery(UUID(int=3)) is None
    monkeypatch.setenv(FLAG, "empty")
    empty = vault_api()
    assert empty.development
    assert empty.cards() == empty.concepts() == empty.weak() == empty.reviews() == []
    assert empty.mastery(ID) is None


def test_weak_ranking_uses_latest_snapshot_and_keeps_zero():
    def snapshot(index, score, day=1):
        return Mastery.model_validate(
            {
                "concept_id": UUID(int=index),
                "concept_name": str(index),
                "mastery_score": score,
                "last_reviewed": f"2026-11-0{day}T12:00:00Z",
            }
        )

    items = [
        snapshot(1, 0.4, 2),
        snapshot(2, None),
        snapshot(3, 0),
        snapshot(1, 0.1),
        snapshot(4, 0.5),
        snapshot(5, 0.26),
    ]
    assert [item.mastery_score for item in ranked(items)] == [0, 0.26, 0.4]


def test_private_pagination_uses_opaque_cursors_and_fresh_tokens(monkeypatch, client):
    calls = []

    def respond(request):
        calls.append(request.headers["authorization"])
        assert request.url.path == "/api/v1/concepts"
        cursor = request.url.params.get("cursor")
        assert cursor in (None, "a+/=")
        return httpx.Response(
            200,
            json={
                "items": [
                    {
                        "id": str(UUID(int=2)) if cursor else str(ID),
                        "name": "Same",
                        "mastery_score": 0,
                    }
                ],
                "pagination": {"has_more": not cursor, "next_cursor": None if cursor else "a+/="},
            },
        )

    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        monkeypatch.setattr(api, "_http_client", lambda: transport)
        first, second = client.concepts()
        assert (first.id, second.id) == (ID, UUID(int=2))
        assert "mastery_score" not in first.model_dump()
        api.st.session_state["access_token"] = "another"
        client.concepts()
    assert calls == ["Bearer vault-test"] * 2 + ["Bearer another"] * 2


@pytest.mark.parametrize("cursor", [None, "repeat"])
def test_broken_pagination_is_an_error(client, monkeypatch, cursor):
    data = {"items": [], "pagination": {"has_more": True, "next_cursor": cursor}}
    monkeypatch.setattr(api, "get_learner_endpoint", lambda *_: {"ok": True, "data": data})
    with pytest.raises(VaultError, match="cursor"):
        client.cards()


def test_mastery_requires_a_matching_snapshot(monkeypatch, client):
    payload = {"concept_id": str(ID), "concept_name": "Attention"}
    monkeypatch.setattr(api, "get_learner_endpoint", lambda *_: {"ok": True, "data": payload})
    assert client.mastery(ID).mastery_score is None
    payload["mastery_score"] = None
    assert client.mastery(ID).mastery_score is None
    payload["mastery_score"] = 0
    assert client.mastery(ID).mastery_score == 0
    with pytest.raises(VaultError, match="different concept"):
        client.mastery(UUID(int=2))
    for invalid in (-1, 1.1, False, "unknown"):
        payload["mastery_score"] = invalid
        with pytest.raises(VaultError, match="format"):
            client.mastery(ID)


def test_only_matching_od2_problem_is_unassessed(client, monkeypatch):
    def missing(request):
        return httpx.Response(
            404,
            json={
                "detail": f"Mastery data '{ID}' not found",
                "error_code": "RESOURCE_NOT_FOUND",
            },
        )

    with httpx.Client(transport=httpx.MockTransport(missing)) as transport:
        monkeypatch.setattr(api, "_http_client", lambda: transport)
        assert client.mastery(ID) is None
        with pytest.raises(VaultError, match="404"):
            client.mastery(UUID(int=2))
        with pytest.raises(VaultError, match="404"):
            client.weak()


def test_malformed_success_is_not_an_empty_vault(client, monkeypatch):
    monkeypatch.setattr(api, "get_learner_endpoint", lambda *_: {"ok": True, "data": {}})
    for operation in (client.cards, client.concepts, client.reviews, client.weak):
        with pytest.raises(VaultError, match="format"):
            operation()
