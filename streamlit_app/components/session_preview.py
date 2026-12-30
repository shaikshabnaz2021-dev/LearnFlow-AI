"""Session Preview component.

Renders the first upcoming plan item and links to the active learning session.

The caller (dashboard.py) fetches /plans/today once and passes the result
to both render_learning_plan() and render_session_preview(), eliminating the
duplicate HTTP request that existed when each component fetched independently.
"""

from __future__ import annotations

from html import escape
from typing import Any

import streamlit as st

from streamlit_app import api
from streamlit_app.components.api_state import render_empty, render_error
from streamlit_app.components.learning_plan import EMPTY_PLAN, item_minutes, plan_items


def render_session_preview(plans_today_result: dict[str, Any] | None = None) -> None:
    """Render the upcoming Session Preview card.

    Parameters
    ----------
    plans_today_result:
        Pre-fetched result envelope from ``api.get_endpoint(api.api_base_url(), "/plans/today")``.
        When *None* the component fetches the endpoint itself (standalone use).

    """
    if plans_today_result is None:
        with st.skeleton(height=80):
            result = api.get_endpoint(api.api_base_url(), "/plans/today")
    else:
        result = plans_today_result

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

    items = plan_items(result.get("data"))

    # Pick the first non-completed plan item as the upcoming session
    upcoming = None
    for item in items:
        if item.get("status") not in ("completed", "skipped", "rescheduled"):
            upcoming = item
            break

    if upcoming is None:
        render_empty("No upcoming sessions scheduled." if items else EMPTY_PLAN)
        return

    title = escape(str(upcoming.get("title") or "Study Session"))
    start = escape(str(upcoming.get("scheduled_start") or "—"))
    end = escape(str(upcoming.get("scheduled_end") or "—"))
    duration = item_minutes(upcoming)
    item_type = escape(str(upcoming.get("item_type") or "study"))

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

        st.page_link(
            "app_pages/todays_learning.py",
            label="Open today's session",
            icon=":material/auto_stories:",
        )
