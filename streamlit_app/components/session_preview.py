"""Session Preview component.

Renders the first upcoming plan item from /plans/today as a session preview.
GET /plans/sessions is 501 — focus-session detail is a labelled placeholder.
"""

from __future__ import annotations

import streamlit as st

from streamlit_app.api import api_base_url, get_endpoint
from streamlit_app.components.api_state import render_empty, render_error, render_placeholder


def render_session_preview() -> None:
    """Render the upcoming Session Preview card."""
    with st.skeleton(height=80):
        result = get_endpoint(api_base_url(), "/plans/today")

    st.markdown(
        """
        <div class="lf-section-header">
            <span class="lf-section-icon">⏰</span>
            <span class="lf-section-title">Session Preview</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not result["ok"]:
        render_error(result["error"], "Session Preview")
        return

    payload = result["data"] or {}
    items = payload.get("items") if isinstance(payload, dict) else payload
    if not isinstance(items, list):
        items = []

    # Pick the first non-completed plan item as the upcoming session
    upcoming = None
    for item in items:
        if isinstance(item, dict) and item.get("status") != "completed":
            upcoming = item
            break

    if upcoming is None:
        render_empty("No upcoming sessions scheduled.")
        return

    title = str(upcoming.get("title") or "Study Session")
    start = upcoming.get("scheduled_start") or "—"
    end = upcoming.get("scheduled_end") or "—"
    duration = int(upcoming.get("estimated_minutes") or 0)
    item_type = str(upcoming.get("item_type") or "study")

    with st.container(border=True):
        st.markdown(
            f"""
            <div class="lf-title">{title}</div>
            <div class="lf-row" style="margin:6px 0;">
                <span class="lf-chip lf-chip-surface">⏰ {start}</span>
                {'<span class="lf-chip lf-chip-surface">→ ' + end + "</span>" if end != "—" else ""}
                {
                '<span class="lf-chip lf-chip-primary">' + str(duration) + " min</span>"
                if duration > 0
                else ""
            }
                <span class="lf-chip lf-chip-surface">{item_type}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.expander("Focus session detail"):
            render_placeholder(
                "Focus session timer and tracking",
                "POST /plans/sessions returns HTTP 501 — not yet implemented. "
                "Session start/end tracking and the focus timer are unavailable.",
            )

        st.button(
            "Start Session",
            use_container_width=True,
            disabled=True,
            help="Focus session API (POST /plans/sessions) is not yet implemented.",
        )
