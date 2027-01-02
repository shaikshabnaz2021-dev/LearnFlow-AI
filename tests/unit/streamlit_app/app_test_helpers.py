"""Test setup for pages behind the entrypoint's sign-in check."""

from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from streamlit_app import api

APP = Path(__file__).resolve().parents[3] / "streamlit_app/main.py"


def signed_in_app() -> AppTest:
    """Register navigation with a verified test session before exercising the page mocks."""
    app = AppTest.from_file(APP, default_timeout=30)
    app.session_state["access_token"] = "ui-test"
    offline = {"ok": False, "status_code": None, "error": "offline"}
    with (
        patch.object(api, "get_learner_endpoint", return_value={"ok": True}) as verify,
        patch.object(api, "get_endpoint", return_value=offline),
    ):
        app.run()
        assert not app.exception
        verify.assert_called_once_with(api.api_base_url(), "/auth/me")
    return app
