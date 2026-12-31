"""LEARNFLOW-36 billing adapter, rendering and fixture isolation."""

from pathlib import Path

import httpx
import pytest
from streamlit.testing.v1 import AppTest

from streamlit_app import api
from streamlit_app.billing import Meter, billing_api

FLAG = "LEARNFLOW_BILLING_DEV_FIXTURES"
APP = Path(__file__).resolve().parents[3] / "streamlit_app/main.py"


@pytest.fixture(autouse=True)
def live_by_default(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)


@pytest.fixture
def payloads():
    return {
        "/subscriptions/current": {
            "plan": "pro",
            "current_period_end": "2027-02-15T00:00:00Z",
            "features": ["Learn <faster>"],
            "limits": {"memory_cards_created": 100, "sources": 20, "active_recall_sessions": -1},
            "current_usage": {"memory_cards_created": 75, "sources_imported": 22},
        }
    }


@pytest.fixture
def responses(monkeypatch, payloads):
    data = payloads

    def get(_base, path):
        return {"ok": True, "data": data[path]}

    monkeypatch.setattr(api, "get_learner_endpoint", get)
    return data


def screen():
    app = AppTest.from_file(APP, default_timeout=30)
    app.switch_page("app_pages/subscription_billing.py").run()
    assert not app.exception
    return app


@pytest.mark.parametrize("mode", [None, "true", "Sample", "sample ", "error", "pro", "free"])
def test_gate_is_exact(monkeypatch, mode):
    if mode:
        monkeypatch.setenv(FLAG, mode)
    monkeypatch.setenv("LEARNFLOW_PROFILE_DEV_FIXTURES", "sample")
    assert not billing_api().development


@pytest.mark.parametrize(
    ("used", "color"),
    [(0, "green"), (699, "green"), (700, "amber"), (900, "amber"), (901, "red"), (1100, "red")],
)
def test_meter_thresholds(used, color):
    assert Meter("Cards", used, 1000).color == color


@pytest.mark.parametrize(
    ("path", "status"),
    [
        ("/subscriptions/current", 401),
        ("/subscriptions/current", 404),
        ("/subscriptions/current", 501),
        ("/subscriptions/current", 503),
        ("/subscriptions/current", None),
    ],
)
def test_failure_never_shows_fixtures_or_partial_data(monkeypatch, payloads, path, status):
    def respond(request):
        route = request.url.path.removeprefix("/api/v1")
        if route == path:
            if status is None:
                raise httpx.ConnectError("offline")
            return httpx.Response(status)
        return httpx.Response(200, json=payloads[route])

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        monkeypatch.setattr(api, "_http_client", lambda: client)
        app = screen()
    assert (f"HTTP {status}" if status else "could not be reached") in app.error[0].value
    assert not app.info
    assert not app.table
    assert not app.main.html
    assert [b.label for b in app.main.button] == ["Try again"]


def test_pro_plan_usage_and_history(responses):
    app = screen()
    assert app.info[0].value == "Billing history is unavailable in development mode."
    assert not app.error
    html = "".join(el.value for el in app.main.html)
    assert ">Pro<" in html
    assert "15 Feb 2027" in html
    assert "Learn &lt;faster&gt;" in html
    assert "75 of 100 used (75%)" in html
    assert "lf-progress-amber" in html
    assert "22 of 20 used (110%)" in html
    assert "lf-progress-red" in html
    assert "width:100%" in html
    button = app.main.button[0]
    assert button.label == "Downgrade to Free"
    button.click().run()
    assert app.info[0].value == "Development mode - billing disabled"
    assert not app.table


def test_free_upgrade_is_informational(responses):
    responses["/subscriptions/current"].update(plan="free", current_period_end=None)
    app = screen()
    assert ">Free<" in app.main.html[0].value
    assert not app.table
    assert app.info[0].value == "Billing history is unavailable in development mode."
    button = app.main.button[0]
    assert button.label == "Upgrade to Pro"
    assert not button.disabled
    button.click().run()
    assert not app.exception
    assert app.info[0].value == "Development mode - billing disabled"


@pytest.mark.parametrize("mode", ["sample", "empty"])
def test_fixture_isolation_and_switch_to_failed_api(monkeypatch, mode):
    monkeypatch.setenv(FLAG, mode)
    monkeypatch.setattr(api, "get_learner_endpoint", lambda *_: pytest.fail("Unexpected HTTP read"))
    app = screen()
    assert "Development data" in app.info[0].value
    assert bool(app.table) == (mode == "sample")
    if mode == "empty":
        assert app.info[-1].value == "No billing history"
    monkeypatch.delenv(FLAG)
    monkeypatch.setattr(api, "get_learner_endpoint", lambda *_: {"ok": False, "status_code": 501})
    app.run()
    assert not app.exception
    assert not app.info
    assert not app.table
    assert "HTTP 501" in app.error[0].value


def test_bad_quota_retry_and_plan_limits(responses):
    responses["/subscriptions/current"]["current_usage"]["sources_imported"] = -1
    app = screen()
    assert app.error
    assert not app.table
    responses["/subscriptions/current"]["current_usage"]["sources_imported"] = 3
    app.main.button[0].click().run()
    assert not app.exception
    assert not app.error
    assert any("3 of 20 used (15%)" in el.value for el in app.main.html)


def test_profile_links_to_billing_in_same_session(monkeypatch):
    monkeypatch.setenv("LEARNFLOW_PROFILE_DEV_FIXTURES", "sample")
    monkeypatch.setenv(FLAG, "empty")
    app = AppTest.from_file(APP, default_timeout=30)
    app.switch_page("app_pages/profile_settings.py").run()
    assert not app.exception
    link = next(link for link in app.main.page_link if link.label == "View subscription")
    assert link.proto.page == "subscription_billing"
    app.switch_page("app_pages/subscription_billing.py").run()
    assert not app.exception
    assert app.main.button[0].label == "Upgrade to Pro"


def test_registered_plan_fallback(monkeypatch):
    def get(_base, path):
        if path == "/subscriptions/current":
            return {"ok": False, "status_code": 404, "problem": {"detail": "Not Found"}}
        assert path == "/auth/me/limits"
        return {
            "ok": True,
            "data": {
                "plan": "free",
                "limits": {"sources": 10},
                "current_usage": {"sources_imported": 2},
                "usage_percentage": {"sources": 20},
            },
        }

    monkeypatch.setattr(api, "get_learner_endpoint", get)
    assert billing_api().load().meters() == (Meter("Sources imported", 2, 10),)
