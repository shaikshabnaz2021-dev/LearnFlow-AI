"""Tests for profile settings."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from streamlit_app import api
from streamlit_app.profile import profile_api
from streamlit_app.profile_fixtures import FixtureAPI

FLAG = "LEARNFLOW_PROFILE_DEV_FIXTURES"


@pytest.fixture(autouse=True)
def live_by_default(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)


def screen():
    app = AppTest.from_file(
        Path(__file__).resolve().parents[3] / "streamlit_app/main.py", default_timeout=30
    )
    app.switch_page("app_pages/profile_settings.py").run()
    assert not app.exception
    return app


@pytest.mark.parametrize("mode", [None, "true", "Sample", "sample ", "error"])
def test_exact_gate(monkeypatch, mode):
    if mode:
        monkeypatch.setenv(FLAG, mode)
    monkeypatch.setenv("LEARNFLOW_RECALL_DEV_FIXTURES", "sample")
    assert not profile_api().development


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
    assert "No profile available" in app.info[-1].value
    assert not app.text_input


def test_profile_edit_payload_and_success(monkeypatch):
    profile = FixtureAPI("sample").load().model_dump(mode="json")
    sent = []
    reads = []

    def get(_base, path):
        assert path == "/auth/me"
        reads.append(path)
        return {"ok": True, "data": profile}

    def patch(_base, path, payload):
        sent.append((path, payload))
        profile.update(
            full_name=payload["full_name"], timezone=payload["timezone"], **payload["preferences"]
        )
        return {"ok": True, "data": profile.copy()}

    monkeypatch.setattr(api, "get_learner_endpoint", get)
    monkeypatch.setattr(api, "patch_endpoint", patch)
    app = screen()
    assert any("Free" in h.value and "MR" in h.value for h in app.html)
    app.text_input[0].set_value("  Anika Shah ")
    app.number_input[0].set_value(20)
    app.selectbox(key="profile_depth").select("deep")
    app.selectbox(key="profile_zone").select("UTC")
    app.form_submit_button[0].click().run()
    assert not app.exception
    assert sent == [
        (
            "/auth/me",
            {
                "full_name": "Anika Shah",
                "timezone": "UTC",
                "preferences": {"weekly_time_budget_minutes": 20, "preferred_depth": "deep"},
            },
        )
    ]
    assert reads == ["/auth/me", "/auth/me"]
    assert app.success
    assert any("AS" in h.value and "Anika Shah" in h.value for h in app.html)
    assert app.session_state.profile_account.timezone == "UTC"


def test_pro_badge_and_save_error(monkeypatch):
    user = FixtureAPI("sample").load().model_dump(mode="json")
    user["subscription_tier"] = "pro"
    monkeypatch.setattr(api, "get_learner_endpoint", lambda *_: {"ok": True, "data": user})
    monkeypatch.setattr(api, "patch_endpoint", lambda *_: {"ok": False, "status_code": 503})
    app = screen()
    assert any(">Pro<" in h.value for h in app.html)
    assert not app.get("link_button")
    app.text_input[0].set_value("New name")
    app.form_submit_button[0].click().run()
    assert "HTTP 503" in app.error[0].value
    assert not app.success
    assert app.text_input[0].value == "New name"
    assert app.session_state.profile_account.display_name == "Maya Rao"


def test_invalid_name_and_source_switch(monkeypatch):
    monkeypatch.setenv(FLAG, "sample")
    app = screen()
    app.text_input[0].set_value("   ")
    app.form_submit_button[0].click().run()
    assert "Enter your full name" in app.error[0].value
    assert not app.success
    monkeypatch.delenv(FLAG)
    monkeypatch.setattr(api, "get_learner_endpoint", lambda *_: {"ok": False, "status_code": 501})
    app.run()
    assert not app.info
    assert not app.text_input
    assert "profile_account" not in app.session_state


@pytest.mark.parametrize(
    ("status", "detail", "expected"),
    [
        (400, "Choose a valid timezone", "Choose a valid timezone"),
        (
            422,
            [
                {
                    "loc": ["body", "preferences", "preferred_depth"],
                    "msg": "Invalid depth",
                    "input": "private",
                }
            ],
            "preferences.preferred_depth — Invalid depth",
        ),
    ],
)
def test_profile_validation_details(monkeypatch, status, detail, expected):
    import httpx

    from src.api.schemas.auth import UserProfileUpdateRequest

    def respond(request):
        assert request.url.path == "/api/v1/auth/me"
        if request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "id": "00000000-0000-0000-0000-000000000001",
                    "email": "learner@example.org",
                    "full_name": None,
                    "timezone": "UTC",
                    "created_at": "2026-12-01T00:00:00Z",
                    "weekly_time_budget_minutes": 90,
                    "preferred_depth": "summary",
                },
            )
        assert request.method == "PATCH"
        update = UserProfileUpdateRequest.model_validate_json(request.content)
        assert update.preferences.weekly_time_budget_minutes == 90
        return httpx.Response(status, json={"detail": detail})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        monkeypatch.setattr(api, "_http_client", lambda: client)
        app = screen()
        assert "Pacific/Chatham" in app.selectbox(key="profile_zone").options
        app.text_input[0].set_value("Changed")
        app.form_submit_button[0].click().run()
        assert not app.exception
        assert expected in app.error[0].value
        assert "private" not in app.error[0].value
        assert app.text_input[0].value == "Changed"
        assert not app.success


@pytest.mark.parametrize(
    ("stored", "goals"),
    [
        ([{"title": "Algebra"}], [{"title": "Algebra"}]),
        ({"active_topic": {"topic_name": "Geometry"}}, []),
        ({"active_topic": {}, "goals": [{"title": "Algebra"}]}, [{"title": "Algebra"}]),
    ],
)
def test_profile_after_topic_selection(stored, goals):
    from src.api.schemas.auth import UserProfileResponse
    from streamlit_app.profile import Profile

    response = UserProfileResponse.model_validate(
        {
            "id": "00000000-0000-0000-0000-000000000001",
            "email": "learner@example.org",
            "timezone": "Asia/Kolkata",
            "locale": "en-IN",
            "created_at": "2026-12-01T00:00:00Z",
            "weekly_time_budget_minutes": 90,
            "preferred_depth": "summary",
            "learning_goals": stored,
            "is_active": True,
        }
    )
    assert response.learning_goals == goals
    profile = Profile.model_validate_json(response.model_dump_json())
    assert profile.zones()[0] == "Asia/Kolkata"
    assert profile.weekly_time_budget_minutes == 90
    profile.timezone = "Unknown/Zone"
    assert "Unknown/Zone" not in profile.zones()
