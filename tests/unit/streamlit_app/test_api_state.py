"""Unit tests for api_state._is_network_error.

These tests verify that only genuine network/transport errors are classified as
network errors.  HTTP 4xx/5xx status codes must NOT trigger the "API unreachable"
banner — they must be shown as compact inline errors.

Does not start Streamlit or import any Streamlit widgets.
"""

import pytest

from streamlit_app.components.api_state import _is_network_error

pytestmark = pytest.mark.unit


class TestIsNetworkError:
    """Unit tests for _is_network_error."""

    def test_connect_error_is_network_error(self):
        assert _is_network_error("ConnectError") is True

    def test_connect_timeout_is_network_error(self):
        assert _is_network_error("ConnectTimeout: timed out") is True

    def test_httpx_prefix_is_network_error(self):
        assert _is_network_error("httpx.ConnectError: ...") is True

    def test_http_403_is_not_network_error(self):
        assert _is_network_error("HTTP 403") is False

    def test_http_500_is_not_network_error(self):
        assert _is_network_error("HTTP 500 Internal Server Error") is False

    def test_empty_string_is_not_network_error(self):
        assert _is_network_error("") is False

    def test_unknown_error_is_not_network_error(self):
        assert _is_network_error("Some unknown error") is False
