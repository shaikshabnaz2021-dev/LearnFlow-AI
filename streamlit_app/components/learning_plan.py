"""Personalized Learning Plan component.

Renders today's plan items as an ordered list.
Calls GET /plans/today — partial (returns FSRS due cards, not an AI plan).
GET /plans (list plans) is 501 — the multi-day timeline is a labelled placeholder.

The dashboard page fetches /plans/today once and passes the result via
``plans_today_result`` to avoid a duplicate HTTP round-trip.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from streamlit_app.api import api_base_url, get_endpoint
from streamlit_app.components.api_state import render_empty, render_error, render_placeholder

_STATUS_ICONS: dict[str, str] = {
    "completed": "✅",
    "in_progress": "🔄",
    "planned": "📋",
    "skipped": "⏭",
}

_PRIORITY_ICONS: dict[str, str] = {
    "high": "🔴",
    "medium": "🟡",
    "low": "🟢",
}


def render_learning_plan(plans_today_result: dict[str, Any] | None = None) -> None:
    """Render the Personalized Learning Plan card.

    Parameters
    ----------
    plans_today_result:
        Pre-fetched result envelope from ``get_endpoint(api_base_url(), "/plans/today")``.
        When *None* the component fetches the endpoint itself (standalone use).

    """
    if plans_today_result is None:
        with st.skeleton(height=180):
            result = get_endpoint(api_base_url(), "/plans/today")
    else:
        result = plans_today_result

    st.markdown(
        """
        <div class="lf-section-header">
            <span class="lf-section-icon">🗓️</span>
            <span class="lf-section-title">Personalized Learning Plan</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not result["ok"]:
        render_error(result["error"], "Learning Plan")
        return

    payload = result["data"] or {}
    items = payload.get("items") if isinstance(payload, dict) else payload
    if not isinstance(items, list):
        items = []

    # Multi-day timeline is a placeholder (GET /plans returns 501)
    with st.expander("About this component"):
        render_placeholder(
            "Multi-day learning timeline",
            "GET /plans (list plans) returns HTTP 501 — not yet implemented. "
            "Today's items below are FSRS due cards from /plans/today, "
            "not an AI-generated multi-day study plan.",
        )

    if not items:
        render_empty("No study plan items scheduled for today.")
        return

    total_minutes = 0
    with st.container(border=True):
        for idx, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                continue

            title = str(item.get("title") or "Untitled item")
            item_type = str(item.get("item_type") or "study")
            status = str(item.get("status") or "planned")
            priority = str(item.get("priority") or "medium")
            start = item.get("scheduled_start")
            end = item.get("scheduled_end")
            duration = int(item.get("estimated_minutes") or 0)
            total_minutes += duration

            status_icon = _STATUS_ICONS.get(status, "📋")
            priority_icon = _PRIORITY_ICONS.get(priority, "🟡")
            is_done = status == "completed"

            title_md = f"~~{title}~~" if is_done else f"**{title}**"
            chips = (
                f'<span class="lf-chip lf-chip-surface">{item_type}</span> '
                f'<span class="lf-chip lf-chip-surface">{status_icon} {status}</span> '
                f'<span class="lf-chip lf-chip-surface">{priority_icon}</span>'
            )
            time_str = f"{start} → {end}" if start and end else ""

            st.markdown(
                f"""
                <div style="display:flex; align-items:flex-start; gap:8px;
                            margin-bottom:10px; padding-bottom:10px;
                            border-bottom:1px solid var(--lf-outline);">
                    <div style="font-size:14px; font-weight:600;
                                min-width:22px; color:var(--lf-secondary);">
                        {idx}.
                    </div>
                    <div style="flex:1;">
                        <div style="font-size:14px; {
                    "text-decoration:line-through;" if is_done else ""
                }
                                    color:{
                    "var(--lf-on-surface-variant)" if is_done else "var(--lf-on-surface)"
                };">
                            {title}
                        </div>
                        <div class="lf-row" style="margin-top:4px;">{chips}</div>
                        {
                    f'<div class="lf-label-sm" style="margin-top:4px;">{time_str}</div>'
                    if time_str
                    else ""
                }
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        if total_minutes > 0:
            st.caption(f"Estimated total: {total_minutes} min")
