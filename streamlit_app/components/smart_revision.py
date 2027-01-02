"""Smart Revision component.

Renders FSRS due-card count with by-status breakdown and a "Start Revision"
link to the Smart Revision page.

API calls:
  GET /memory/cards/due       — functional ✅
  GET /memory/reviews/stats   — partial ⚠️ (reviews_today and streak always 0)
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from streamlit_app import api
from streamlit_app.components.api_state import render_empty, render_error


def due_count(result: dict[str, Any]) -> int | None:
    """The queue can contain only one page of a larger due total."""
    data = result.get("data") if result.get("ok") else None
    total = data.get("total_due") if isinstance(data, dict) else None
    return total if type(total) is int and total >= 0 else None


def render_smart_revision(due_result: dict[str, Any] | None = None) -> None:
    """Render the Smart Revision card."""
    with st.skeleton(height=120):
        if due_result is None:
            due_result = api.get_endpoint(api.api_base_url(), "/memory/cards/due")
        stats_result = api.get_endpoint(api.api_base_url(), "/memory/reviews/stats")

    st.markdown(
        """
        <div class="lf-section-header" style="border-bottom-color: var(--lf-teal);">
            <span class="lf-section-icon" style="color:var(--lf-teal);">🔄</span>
            <span class="lf-section-title" style="color:var(--lf-teal);">Smart Revision</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not due_result["ok"]:
        render_error(due_result["error"], "Smart Revision")
        return

    due_payload = due_result["data"] or {}
    items = due_payload.get("items") if isinstance(due_payload, dict) else due_payload
    if not isinstance(items, list):
        items = []

    total_due = due_count(due_result)
    if total_due is None:
        st.warning("Review count unavailable.")
        return

    if total_due == 0:
        render_empty("No cards due for review today. Great work! 🎉")
        return

    with st.container(border=True):
        # Due count metric
        st.metric(
            "Cards due today",
            total_due,
            help="FSRS-scheduled cards due for review right now.",
        )

        # By-status breakdown
        status_counts: dict[str, int] = {}
        for card in items:
            if isinstance(card, dict):
                s = str(card.get("status", "unknown"))
                status_counts[s] = status_counts.get(s, 0) + 1

        if status_counts:
            if len(items) < total_due:
                st.caption(f"Status for the first {len(items)} cards")
            with st.grid(len(status_counts), min_column_width=110):
                for status, count in status_counts.items():
                    st.metric(status.title(), count)

        stats = stats_result.get("data") if stats_result.get("ok") else None
        if not stats_result.get("ok"):
            render_error(stats_result.get("error") or "", "Review statistics")
        elif not isinstance(stats, dict):
            st.warning("Review statistics are unavailable.")
        else:
            total = stats.get("total_reviews")
            average = stats.get("avg_rating")
            if (
                type(total) is int
                and total >= 0
                and type(average) in (int, float)
                and 0 <= average <= 4
            ):
                st.divider()
                with st.grid(2, min_column_width=130):
                    st.metric("Total Reviews", total)
                    st.metric("Avg Rating", f"{average:.1f}" if total else "—")
            else:
                st.warning("Review statistics are unavailable.")

        st.divider()
        if st.button("Start Revision →", type="primary", width="stretch"):
            st.switch_page("app_pages/smart_revision.py")
