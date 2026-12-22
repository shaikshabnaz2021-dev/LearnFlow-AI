"""Today's Learning component.

Renders the hero card showing the current learning topic, description,
learning objective, and action buttons.

There is no "active topic" endpoint yet.  GET /sources?limit=5 (sorted by
created_at desc) is used as a proxy.  The limitation is clearly labelled.
"""

from __future__ import annotations

import streamlit as st

from streamlit_app.api import api_base_url, get_endpoint
from streamlit_app.components.api_state import render_empty, render_error, render_placeholder


def render_today_learning() -> None:
    """Render the Today's Learning hero card."""
    with st.skeleton(height=200):
        # Use most-recently-imported source as a proxy for the active topic.
        result = get_endpoint(api_base_url(), "/sources?limit=5&sort=created_at:desc")

    # Header
    st.markdown(
        """
        <div class="lf-section-header">
            <span class="lf-section-icon">📖</span>
            <span class="lf-section-title">Today's Learning</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not result["ok"]:
        render_error(result["error"], "Today's Learning")
        return

    payload = result["data"] or {}
    items = payload.get("items") if isinstance(payload, dict) else payload
    if not isinstance(items, list):
        items = []

    if not items:
        render_empty(
            "No learning topic selected yet. Import a source from the Knowledge Bank to begin."
        )
        return

    source = items[0] if isinstance(items[0], dict) else {}
    title = source.get("title") or "Untitled Source"
    description = source.get("description") or source.get("title") or ""
    if len(description) > 200:
        description = description[:197] + "…"

    # Visible inline notice: the proxy must be apparent without opening any expander.
    st.caption(
        "⚠️ Showing most recent import — topic selection coming soon "
        "(no active-topic endpoint yet)."
    )
    with st.expander("About this component"):
        render_placeholder(
            "Active topic selection",
            "GET /sources is used as a proxy for the active topic. "
            "A dedicated active-topic endpoint (POST /sessions/start-topic) is missing. "
            "The most-recently-imported source is shown until that endpoint is implemented.",
        )

    with st.container(border=True):
        # Chips row
        st.markdown(
            """
            <div class="lf-row" style="margin-bottom:12px;">
                <span class="lf-chip lf-chip-primary">📅 Today's Learning</span>
                <span class="lf-chip lf-chip-surface">⏱ — min</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Topic title
        st.markdown(f'<p class="lf-display">{title}</p>', unsafe_allow_html=True)

        if description and description != title:
            st.markdown(
                f'<p style="color: var(--lf-on-surface-variant); font-size:14px; '
                f'margin-bottom:12px;">{description}</p>',
                unsafe_allow_html=True,
            )

        # Learning objective — field not in backend yet, shown as placeholder
        st.info(
            "🎯 **Learning objective** — Design and implement key concepts from this topic.\n\n"
            "_[DEV PLACEHOLDER: Structured learning objectives are not stored in the backend yet.]_",
            icon=None,
        )

        # Action buttons
        btn_col1, btn_col2 = st.columns([1, 1])
        with btn_col1:
            if st.button("▶ Start Learning", type="primary", use_container_width=True):
                st.switch_page("app_pages/study_coach.py")
        with btn_col2:
            if st.button("⇄ Switch Topic", use_container_width=True):
                st.session_state["show_topic_modal"] = True
                st.rerun()

    # Show all sources as "previous topics" if more than one was returned
    if len(items) > 1:
        st.caption(f"You have {len(items)} imported sources available.")
