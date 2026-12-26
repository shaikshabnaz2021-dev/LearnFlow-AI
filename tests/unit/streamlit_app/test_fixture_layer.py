"""Unit tests for streamlit_app.api_fixture_layer.

Covers the four gate scenarios required by FEAT-002:

(a) Flag OFF  — GET results with status 404/501/503 and None-status transport
    failures are returned byte-for-byte unchanged with no '_fixture' key.
(b) Flag OFF  — post_or_fixture with fixture_override still calls
    post_endpoint_fn and returns its failure envelope without loading any
    fixture file.
(c) Flag ON   — status 503 for path '/notes' returns the fixture envelope
    with _fixture=True.
(d) get_fixture_direct returns the disabled sentinel when the flag is off
    and returns real fixture data when on.

Patches ``streamlit_app.api_fixture_layer.st`` with a MagicMock so that
session_state writes and ``st.info``/``st.warning`` calls inside the module
are inert.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_error_envelope(status_code: int | None, error: str = "backend error") -> dict:
    return {"ok": False, "status_code": status_code, "data": None, "error": error}


# ---------------------------------------------------------------------------
# (a) Flag OFF — GET results returned unchanged
# ---------------------------------------------------------------------------


class TestFlagOffGetOrFixture:
    """With LEARNFLOW_DEV_FIXTURES unset, get_or_fixture returns the upstream
    result unchanged regardless of status code.
    """

    @pytest.mark.parametrize("status_code", [404, 501, 503])
    def test_http_fixture_trigger_codes_returned_unchanged(self, status_code: int, monkeypatch):
        monkeypatch.delenv("LEARNFLOW_DEV_FIXTURES", raising=False)
        monkeypatch.delenv("DEV_FIXTURES_ENABLED", raising=False)

        with patch("streamlit_app.api_fixture_layer.st", MagicMock()):
            from streamlit_app import api_fixture_layer

            upstream = _make_error_envelope(status_code)
            mock_get = MagicMock(return_value=upstream)

            result = api_fixture_layer.get_or_fixture(
                "http://localhost:8000/api/v1",
                "/notes",
                get_endpoint_fn=mock_get,
            )

        assert result is upstream
        assert "_fixture" not in result

    def test_none_status_transport_failure_returned_unchanged(self, monkeypatch):
        monkeypatch.delenv("LEARNFLOW_DEV_FIXTURES", raising=False)
        monkeypatch.delenv("DEV_FIXTURES_ENABLED", raising=False)

        with patch("streamlit_app.api_fixture_layer.st", MagicMock()):
            from streamlit_app import api_fixture_layer

            upstream = _make_error_envelope(None, error="ConnectError: connection refused")
            mock_get = MagicMock(return_value=upstream)

            result = api_fixture_layer.get_or_fixture(
                "http://localhost:8000/api/v1",
                "/notes",
                get_endpoint_fn=mock_get,
            )

        assert result is upstream
        assert "_fixture" not in result


# ---------------------------------------------------------------------------
# (b) Flag OFF — post_or_fixture calls post_endpoint_fn even with fixture_override
# ---------------------------------------------------------------------------


class TestFlagOffPostOrFixture:
    """With LEARNFLOW_DEV_FIXTURES unset, post_or_fixture must always call
    post_endpoint_fn and must return its failure envelope unchanged, even when
    fixture_override is supplied.
    """

    def test_fixture_override_still_calls_post_fn_and_returns_failure(self, monkeypatch):
        monkeypatch.delenv("LEARNFLOW_DEV_FIXTURES", raising=False)
        monkeypatch.delenv("DEV_FIXTURES_ENABLED", raising=False)

        with patch("streamlit_app.api_fixture_layer.st", MagicMock()):
            from streamlit_app import api_fixture_layer

            upstream = _make_error_envelope(503)
            mock_post = MagicMock(return_value=upstream)

            result = api_fixture_layer.post_or_fixture(
                "http://localhost:8000/api/v1",
                "/ask",
                {"query": "What is ML?"},
                post_endpoint_fn=mock_post,
                fixture_override="POST-ask-success.json",
            )

        mock_post.assert_called_once()
        assert result is upstream
        assert "_fixture" not in result

    def test_post_fn_called_regardless_of_fixture_override_presence(self, monkeypatch):
        monkeypatch.delenv("LEARNFLOW_DEV_FIXTURES", raising=False)
        monkeypatch.delenv("DEV_FIXTURES_ENABLED", raising=False)

        with patch("streamlit_app.api_fixture_layer.st", MagicMock()):
            from streamlit_app import api_fixture_layer

            upstream = _make_error_envelope(404)
            mock_post = MagicMock(return_value=upstream)

            result = api_fixture_layer.post_or_fixture(
                "http://localhost:8000/api/v1",
                "/ask",
                {},
                post_endpoint_fn=mock_post,
                fixture_override=None,
            )

        mock_post.assert_called_once()
        assert result is upstream
        assert "_fixture" not in result


# ---------------------------------------------------------------------------
# (c) Flag ON — status 503 for /notes returns the fixture envelope
# ---------------------------------------------------------------------------


class TestFlagOnGetOrFixture:
    """With LEARNFLOW_DEV_FIXTURES=1, a 503 response for /notes should return
    the fixture envelope with _fixture=True.
    """

    def test_503_for_notes_returns_fixture_envelope(self, monkeypatch):
        monkeypatch.setenv("LEARNFLOW_DEV_FIXTURES", "1")

        mock_st = MagicMock()
        mock_st.session_state = {}

        with patch("streamlit_app.api_fixture_layer.st", mock_st):
            from streamlit_app import api_fixture_layer

            upstream = _make_error_envelope(503)
            mock_get = MagicMock(return_value=upstream)

            result = api_fixture_layer.get_or_fixture(
                "http://localhost:8000/api/v1",
                "/notes",
                get_endpoint_fn=mock_get,
            )

        assert result["ok"] is True
        assert result["status_code"] == 200
        assert result["_fixture"] is True
        assert result["data"] is not None

    @pytest.mark.parametrize("flag_value", ["true", "yes", "on", "TRUE", "YES", "ON"])
    def test_various_truthy_flag_values_enable_fixtures(self, flag_value: str, monkeypatch):
        monkeypatch.setenv("LEARNFLOW_DEV_FIXTURES", flag_value)

        mock_st = MagicMock()
        mock_st.session_state = {}

        with patch("streamlit_app.api_fixture_layer.st", mock_st):
            from streamlit_app import api_fixture_layer

            assert api_fixture_layer._fixtures_enabled() is True

    @pytest.mark.parametrize("flag_value", ["0", "false", "no", "off", "", "FALSE"])
    def test_falsy_flag_values_disable_fixtures(self, flag_value: str, monkeypatch):
        monkeypatch.setenv("LEARNFLOW_DEV_FIXTURES", flag_value)

        with patch("streamlit_app.api_fixture_layer.st", MagicMock()):
            from streamlit_app import api_fixture_layer

            assert api_fixture_layer._fixtures_enabled() is False

    def test_alias_dev_fixtures_enabled_accepted(self, monkeypatch):
        monkeypatch.delenv("LEARNFLOW_DEV_FIXTURES", raising=False)
        monkeypatch.setenv("DEV_FIXTURES_ENABLED", "1")

        with patch("streamlit_app.api_fixture_layer.st", MagicMock()):
            from streamlit_app import api_fixture_layer

            assert api_fixture_layer._fixtures_enabled() is True


# ---------------------------------------------------------------------------
# (d) get_fixture_direct — disabled sentinel vs real fixture data
# ---------------------------------------------------------------------------


class TestGetFixtureDirect:
    """get_fixture_direct returns the disabled sentinel when the flag is off
    and real fixture data when on.
    """

    def test_returns_disabled_sentinel_when_flag_off(self, monkeypatch):
        monkeypatch.delenv("LEARNFLOW_DEV_FIXTURES", raising=False)
        monkeypatch.delenv("DEV_FIXTURES_ENABLED", raising=False)

        with patch("streamlit_app.api_fixture_layer.st", MagicMock()):
            from streamlit_app import api_fixture_layer

            result = api_fixture_layer.get_fixture_direct("/notes")

        assert result["ok"] is False
        assert result["status_code"] is None
        assert result["data"] is None
        assert "Fixtures disabled" in result["error"]
        assert "LEARNFLOW_DEV_FIXTURES=1" in result["error"]

    def test_returns_fixture_data_when_flag_on(self, monkeypatch):
        monkeypatch.setenv("LEARNFLOW_DEV_FIXTURES", "1")

        mock_st = MagicMock()
        mock_st.session_state = {}

        with patch("streamlit_app.api_fixture_layer.st", mock_st):
            from streamlit_app import api_fixture_layer

            result = api_fixture_layer.get_fixture_direct("/notes")

        assert result["ok"] is True
        assert result["status_code"] == 200
        assert result["_fixture"] is True
        assert result["data"] is not None

    def test_unknown_pattern_returns_error_when_flag_on(self, monkeypatch):
        monkeypatch.setenv("LEARNFLOW_DEV_FIXTURES", "1")

        mock_st = MagicMock()
        mock_st.session_state = {}

        with patch("streamlit_app.api_fixture_layer.st", mock_st):
            from streamlit_app import api_fixture_layer

            result = api_fixture_layer.get_fixture_direct("/nonexistent-endpoint")

        assert result["ok"] is False
        assert "No fixture" in result["error"]
