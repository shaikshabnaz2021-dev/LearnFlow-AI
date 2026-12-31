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
    data = {
        "/users/me": {"subscription_tier": "pro", "daily_new_cards": 10, "daily_review_target": 30},
        "/billing/subscription": {
            "tier": "pro",
            "renews_at": "2027-02-15",
            "features": ["Learn <faster>"],
            "limits": {"daily_new_cards": 50, "daily_review_target": 200, "sources_per_month": 20},
        },
        "/billing/usage": {
            "period_start": "2027-01-15",
            "cards_reviewed": 75,
            "sources_ingested": 22,
            "api_calls": 830,
            "limits": {"cards_reviewed": 100},
        },
        "/billing/history": {
            "items": [
                {
                    "date": "2027-01-15",
                    "description": "Monthly plan",
                    "amount": "9.99",
                    "currency": "USD",
                    "status": status,
                }
                for status in ("paid", "pending", "failed")
            ],
        },
    }

    return data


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
        ("/users/me", 401),
        ("/billing/subscription", 404),
        ("/billing/usage", 501),
        ("/billing/history", 503),
        ("/billing/history", None),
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
    assert not app.info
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
    assert [(b.label, b.disabled) for b in app.main.button] == [("Already Pro", True)]
    rows = app.table[0].value
    assert list(rows.columns) == ["Date", "Description", "Amount", "Status"]
    assert rows.iloc[0].tolist() == ["2027-01-15", "Monthly plan", "9.99 USD", "Paid"]
    assert rows["Status"].tolist() == ["Paid", "Pending", "Failed"]


def test_free_upgrade_is_informational(responses):
    responses["/users/me"]["subscription_tier"] = "free"
    responses["/billing/subscription"].update(tier="free", renews_at=None)
    responses["/billing/history"]["items"] = []
    app = screen()
    assert ">Free<" in app.main.html[0].value
    assert not app.table
    assert app.info[0].value == "No billing history"
    button = app.main.button[0]
    assert button.label == "Upgrade to Pro"
    assert not button.disabled
    button.click().run()
    assert not app.exception
    assert app.info[0].value == "Payment integration coming soon"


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


def test_bad_quota_retry_and_plan_defaults(responses):
    responses["/billing/usage"]["limits"] = {"cards_reviewed": 0}
    app = screen()
    assert app.error
    assert not app.table
    responses["/billing/usage"]["limits"] = {}
    app.main.button[0].click().run()
    assert not app.exception
    assert not app.error
    assert any("75 of 200 used (37.5%)" in el.value for el in app.main.html)


def test_profile_links_to_billing_in_same_session(monkeypatch):
    monkeypatch.setenv("LEARNFLOW_PROFILE_DEV_FIXTURES", "sample")
    monkeypatch.setenv(FLAG, "empty")
    app = AppTest.from_file(APP, default_timeout=30)
    app.switch_page("app_pages/profile_settings.py").run()
    assert not app.exception
    link = next(link for link in app.main.page_link if link.label == "Upgrade to Pro")
    assert link.proto.page == "subscription_billing"
    app.switch_page("app_pages/subscription_billing.py").run()
    assert not app.exception
    assert app.main.button[0].label == "Upgrade to Pro"


def test_inconsistent_account_does_not_show_upgrade(responses):
    responses["/users/me"]["subscription_tier"] = "free"
    app = screen()
    assert app.error
    assert [b.label for b in app.main.button] == ["Try again"]
