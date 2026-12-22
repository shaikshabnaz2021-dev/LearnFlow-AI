"""Shared state renderers used by every dashboard card component.

Each function renders a consistent UI state so callers don't duplicate
error / empty / placeholder patterns.

Loading state: each component wraps its own API call with
``with st.skeleton(height=N):`` directly, which is Streamlit's canonical
pattern for showing a skeleton while a block executes.
"""

from __future__ import annotations

import streamlit as st

from streamlit_app.api import unreachable_alert

# Error messages that indicate a network-layer failure rather than an
# HTTP status-code response from the API itself.
_NETWORK_ERROR_SIGNALS = (
    "ConnectError",
    "ConnectTimeout",
    "ReadTimeout",
    "RemoteProtocolError",
    "httpx",
    "Connection refused",
    "Name or service not known",
)


def _is_network_error(error: str) -> bool:
    """Return True when *error* looks like a network/transport failure.

    Only returns True when an explicit network-signal string is matched.
    The fallback is False so that any string not in _NETWORK_ERROR_SIGNALS
    (including un-normalised error messages) is treated as a compact inline
    error rather than the misleading "API unreachable — start the stack" banner.
    Previously this used ``or not error.startswith("HTTP ")`` which inverted
    the logic: any string that wasn't prefixed "HTTP " was incorrectly
    classified as a network error.
    """
    return any(sig in error for sig in _NETWORK_ERROR_SIGNALS)


def render_error(error: str, label: str = "") -> None:
    """Render an appropriate error message based on the error type.

    - Network/transport errors (connection refused, timeout, etc.) show the
      generic ``unreachable_alert`` with start-the-stack instructions.
    - HTTP status-code errors (4xx/5xx responses the API actually returned)
      show a compact inline error so the message is accurate — e.g., a 403
      response from ``/auth/me`` is "HTTP 403", not "API unreachable".
    """
    if label:
        st.caption(f"⚠️ {label}")

    if _is_network_error(error):
        unreachable_alert(error)
    else:
        # The API responded but with a non-success status code.
        st.error(
            f"The API returned an error: **{error}**. Check the system status page for details.",
            icon="⚠️",
        )


def render_empty(message: str) -> None:
    """Render a neutral empty-state notice."""
    st.info(message, icon=":information_source:")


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
