"""Learning Progress component.

Renders four metrics: total reviews, avg rating, streak, weak concepts.
Calls GET /analytics/dashboard — partial (streak=0, weak_count=0 always).
"""

from __future__ import annotations

import streamlit as st

from streamlit_app.api import api_base_url, get_endpoint
from streamlit_app.components.api_state import render_error


def render_learning_progress() -> None:
    """Render the Learning Progress stats card."""
    with st.skeleton(height=120):
        result = get_endpoint(api_base_url(), "/analytics/dashboard")

    st.markdown(
        """
        <div class="lf-section-header">
            <span class="lf-section-icon">📈</span>
            <span class="lf-section-title">Learning Progress</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not result["ok"]:
        render_error(result["error"], "Learning Progress")
        return

    data = result["data"] or {}

    total_reviews: int = int(data.get("total_reviews") or 0)
    avg_rating: float = float(data.get("avg_rating") or 0.0)
    streak: int = int(data.get("current_streak") or data.get("streak") or 0)
    weak_count: int = int(data.get("weak_concepts_count") or 0)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric(
        "Total Reviews",
        total_reviews,
        border=True,
        help="Cumulative review count across all topics.",
    )
    m2.metric(
        "Avg Rating",
        f"{avg_rating:.1f} / 4",
        border=True,
        help="Average FSRS rating (1-4 scale) across all reviews.",
    )
    m3.metric(
        "Streak",
        f"{streak}d" if streak > 0 else "—",
        border=True,
        help=(
            "Consecutive days with at least one review."
            if streak > 0
            else "Streak calculation is not yet implemented in the backend."
        ),
    )
    m4.metric(
        "Weak Concepts",
        weak_count if weak_count > 0 else "—",
        border=True,
        help=(
            f"{weak_count} concepts below mastery threshold."
            if weak_count > 0
            else "Fetched from /memory/mastery/weak; dashboard endpoint always returns 0 — known gap."
        ),
    )

    # Recall accuracy progress bar
    if avg_rating > 0:
        accuracy = avg_rating / 4.0
        accuracy_pct = int(accuracy * 100)
        color_class = (
            "lf-progress-green"
            if accuracy >= 0.7
            else "lf-progress-amber"
            if accuracy >= 0.4
            else "lf-progress-red"
        )
        st.markdown(
            f"""
            <div style="margin-top:8px;">
                <div style="display:flex; justify-content:space-between;
                            font-size:12px; color:var(--lf-on-surface-variant);
                            margin-bottom:4px;">
                    <span>Recall accuracy</span>
                    <span class="lf-mono">{accuracy_pct}%</span>
                </div>
                <div class="lf-progress-container">
                    <div class="lf-progress-fill {color_class}"
                         style="width:{accuracy_pct}%"></div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
