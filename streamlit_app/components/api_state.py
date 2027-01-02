"""Shared state renderers used by every dashboard card component.

Each function renders a consistent UI state so callers don't duplicate
error / empty / placeholder patterns.

Loading state: each component wraps its own API call with
``with st.skeleton(height=N):`` directly, which is Streamlit's canonical
pattern for showing a skeleton while a block executes.
"""

from __future__ import annotations

import streamlit as st

from streamlit_app.api import status_message, unreachable_alert

# Error messages that indicate a network-layer failure rather than an
# HTTP status-code response from the API itself.
_NETWORK_ERROR_SIGNALS = (
    "WinError",
    "Errno",
    "timed out",
    "offline",
    "ConnectError",
    "ConnectTimeout",
    "ReadTimeout",
    "RemoteProtocolError",
    "httpx",
    "Connection refused",
    "Name or service not known",
)


def _is_network_error(error: str) -> bool:
    """Only explicit transport signals indicate an offline service."""
    return any(sig in error for sig in _NETWORK_ERROR_SIGNALS)


def render_error(error: str, label: str = "") -> None:
    """Show safe recovery text, keeping transport details out of the UI."""
    if label:
        st.caption(f"⚠️ {label}")
    if error in (
        "The learning service could not be reached",
        "The memory service could not be reached",
    ):
        st.error(f"{error}. Please try again.")
    elif error in (
        "Provider unavailable (HTTP 429)",
        "Provider unavailable (HTTP 502)",
        "Provider unavailable (HTTP 503)",
    ):
        st.error(f"{error}. Please try again later.")
    elif _is_network_error(error):
        unreachable_alert(error)
    elif error.startswith("HTTP 403"):
        st.error("Access denied. You do not have permission to view this resource (HTTP 403).")
    elif error.startswith("HTTP 401"):
        st.error("Please sign in to access this resource (HTTP 401).")
    else:
        status = error.removeprefix("HTTP ").partition(" ")[0] if error.startswith("HTTP ") else ""
        detail = f" (HTTP {status})" if status.isdigit() and status != "200" else ""
        st.error(f"The learning service could not complete this request{detail}. Please try again.")


def render_request_error(result: dict, label: str) -> None:
    """Use the response status even when a transport exception has no message."""
    status = result.get("status_code")
    if status is None:
        st.caption(f"⚠️ {label}")
        unreachable_alert(result.get("error") or "")
    else:
        render_error(status_message(result), label)


def render_empty(message: str) -> None:
    """Render a neutral empty-state notice."""
    st.info(message)


def render_placeholder(label: str, reason: str) -> None:
    """Render a clearly-labelled development placeholder.

    Used wherever a backend endpoint is 501 or missing. The component
    remains present in the layout and is ready for real integration once
    the API exists.
    """
    st.warning(
        f"**[DEV PLACEHOLDER — {label}]**\n\n{reason}",
        icon="🔧",
    )
