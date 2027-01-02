"""Provider and transport failures through the real Streamlit entrypoint."""

from unittest.mock import Mock

import httpx
import pytest
from streamlit.testing.v1 import AppTest

from streamlit_app import api
from tests.unit.streamlit_app.app_test_helpers import APP, signed_in_app

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def live_mode(monkeypatch):
    monkeypatch.setenv("API_BASE_URL", "https://ui.invalid/api/v1")
    for key in ("LEARNFLOW_DEV_FIXTURES", "DEV_FIXTURES_ENABLED"):
        monkeypatch.delenv(key, raising=False)
    for name in ("TODAY", "VAULT", "REVISION", "RECALL", "ANALYTICS", "HISTORY", "PROFILE"):
        monkeypatch.delenv(f"LEARNFLOW_{name}_DEV_FIXTURES", raising=False)


@pytest.mark.parametrize("failure", ["timeout", "offline", "503", "provider"])
def test_signed_in_screens_show_request_failures(monkeypatch, failure):
    def respond(request):
        if failure == "timeout":
            raise httpx.ReadTimeout("")
        if failure == "offline":
            raise httpx.ConnectError("internal diagnostics")
        problem = {"detail": "internal diagnostics"}
        if failure == "provider":
            problem["error_code"] = "PROVIDER_UNAVAILABLE"
        return httpx.Response(503, json=problem)

    app = signed_in_app()
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        monkeypatch.setattr(api, "_http_client", lambda: client)
        for page in (
            "dashboard",
            "todays_learning",
            "knowledge_bank",
            "notes",
            "concepts",
            "memory_vault",
            "smart_revision",
            "active_recall_coach",
            "learning_history",
            "memory_analytics",
            "profile_settings",
        ):
            app.switch_page(f"app_pages/{page}.py").run()
            assert not app.exception, page
            errors = " ".join(alert.value for alert in app.main.error)
            assert "internal diagnostics" not in errors
            if failure == "provider":
                assert "Provider unavailable (HTTP 503)" in errors, page
            elif failure == "offline":
                assert "could not be reached" in errors or "Could not connect" in errors, page
            else:
                assert ("timed out" if failure == "timeout" else "HTTP 503") in errors, page


@pytest.mark.parametrize(
    ("status", "code"),
    [(429, "QUOTA_EXHAUSTED"), (502, "PROVIDER_AUTH_FAILED"), (503, "PROVIDER_UNAVAILABLE")],
)
def test_ask_keeps_diagnostics_private(monkeypatch, status, code):
    def respond(request):
        if request.method == "GET":
            return httpx.Response(200, json=[])
        assert request.url.path == "/api/v1/ask"
        return httpx.Response(
            status, json={"error_code": code, "detail": "internal diagnostics", "retry_after": 12}
        )

    app = signed_in_app()
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        monkeypatch.setattr(api, "_http_client", lambda: client)
        app.switch_page("app_pages/qa.py").run()
        app.text_area[0].set_value("Explain a concept")
        app.form_submit_button[0].click().run()
        assert not app.exception
        message = (app.warning if status == 429 else app.error)[0].value
        assert ("Quota reached" if status == 429 else "AI provider unavailable") in message
        assert "12s" in message
        assert "internal diagnostics" not in message
        assert not app.success


def test_verification_timeout_keeps_session_for_retry(monkeypatch):
    client = Mock()
    client.get.side_effect = httpx.ReadTimeout("")
    monkeypatch.setattr(api, "_http_client", lambda: client)
    app = AppTest.from_file(APP, default_timeout=15)
    app.session_state["access_token"] = "ui-test"
    app.run()
    assert not app.exception
    assert "timed out" in app.error[0].value
    assert app.session_state["access_token"] == "ui-test"
    assert "_session_check" not in app.session_state
    assert not app.sidebar.button


def test_invalid_base_does_not_expose_transport_errors(monkeypatch):
    client = Mock()
    client.get.side_effect = client.request.side_effect = httpx.InvalidURL("internal diagnostics")
    monkeypatch.setattr(api, "_http_client", lambda: client)
    for response in (api.get_learner_endpoint("bad", "/x"), api.post_endpoint("bad", "/x", {})):
        assert not response["ok"]
        assert response["status_code"] is None
        assert "internal diagnostics" not in response["error"]
