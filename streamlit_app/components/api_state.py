"""Shared state renderers used by every dashboard card component.

Each function renders a consistent UI state so callers don't duplicate
loading / error / empty / placeholder patterns.
"""

from __future__ import annotations

import streamlit as st

from streamlit_app.api import unreachable_alert


def render_loading(height: int = 80) -> None:
    """Render a skeleton placeholder while an API call is in-flight."""
    with st.skeleton(height=height):
        st.empty()


def render_error(error: str, label: str = "") -> None:
    """Render the standard offline / error message.

    Shows the full unreachable_alert if the message looks like a network
    error; otherwise shows a compact inline error.
    """
    if label:
        st.caption(f"⚠️ {label}")
    unreachable_alert(error)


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
