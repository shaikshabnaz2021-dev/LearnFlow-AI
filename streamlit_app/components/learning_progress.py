"""Learning Progress component.

Renders four headline metrics: total reviews, avg FSRS rating, streak,
weak concepts.  Calls GET /analytics/dashboard — partial (streak=0,
weak_concepts_count=0 always).

Display rules:
  - Total Reviews: show 0 as 0 (genuine zero is meaningful).
  - Avg FSRS Rating: show "—" when avg_rating == 0.0 (no reviews → no rating).
  - Study Streak: show "—" when streak == 0 (not yet implemented in backend).
  - Weak Concepts: show "—" when weak_count == 0 (backend always returns 0 — known gap).

The "Recall accuracy" progress bar is intentionally absent: avg_rating / 4.0
is NOT recall accuracy and must not be presented as such.
"""

from __future__ import annotations

import streamlit as st

from streamlit_app import api
from streamlit_app.components.api_state import render_error


def render_learning_progress() -> None:
    """Render the Learning Progress stats card."""
    with st.skeleton(height=120):
        result = api.get_endpoint(api.api_base_url(), "/analytics/dashboard")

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

    data = result.get("data")
    if not isinstance(data, dict):
        render_error("Unexpected response", "Learning Progress")
        return

    total_reviews = data.get("total_reviews")
    avg_rating = data.get("avg_rating")
    streak = data.get("current_streak", data.get("streak", 0))
    weak_count = data.get("weak_concepts_count", 0)
    if (
        any(type(value) is not int or value < 0 for value in (total_reviews, streak, weak_count))
        or type(avg_rating) not in (int, float)
        or not 0 <= avg_rating <= 4
    ):
        render_error("Unexpected response", "Learning Progress")
        return

    st.caption("All reviews")

    # Four colored headline metric blocks (HTML cards, not st.metric).
    # Total Reviews: 0 is a real value.
    total_reviews_val = str(total_reviews)
    # Avg Rating: "—" when no reviews (0.0 means no data).
    avg_rating_val = f"{avg_rating:.1f} / 4" if avg_rating > 0.0 else "—"
    # Streak: "—" when not yet implemented.
    streak_val = f"{streak}d" if streak > 0 else "—"
    # Weak Concepts: "—" because dashboard endpoint always returns 0 — known gap.
    weak_val = str(weak_count) if weak_count > 0 else "—"

    _metric_html = """
<div style="background:var(--lf-surface-container); border-radius:10px;
            padding:12px; display:flex; flex-direction:column; gap:4px;">
    <span style="font-size:14px; color:var(--lf-on-surface-variant); font-weight:500;">
        {label}
    </span>
    <span style="font-size:24px; font-weight:400; font-family:'Alata',sans-serif;
                font-variant-numeric:tabular-nums; color:{color};"
          title="{tooltip}">
        {value}
    </span>
</div>
"""

    metrics = [
        (
            "Total Reviews",
            total_reviews_val,
            "var(--lf-primary)",
            "Cumulative review count across all topics.",
        ),
        (
            "Avg FSRS Rating",
            avg_rating_val,
            "var(--lf-secondary)",
            "FSRS rating 1-4 scale. This is not the same as recall accuracy percentage.",
        ),
        (
            "Study Streak",
            streak_val,
            "var(--lf-teal)",
            (
                "Consecutive days with at least one review. "
                "Streak calculation is not yet implemented in the backend."
            ),
        ),
        (
            "Weak Concepts",
            weak_val,
            "var(--lf-success)",
            (
                "Fetched from /analytics/dashboard -- always 0 (known gap). "
                "Real weak-concept data is in Memory Vault."
            ),
        ),
    ]

    grid = st.grid(2, min_column_width=135)
    for label, value, color, tooltip in metrics:
        grid.markdown(
            _metric_html.format(label=label, value=value, color=color, tooltip=tooltip),
            unsafe_allow_html=True,
        )

    # Explain the weak-concept gap so it is not silently misleading.
    st.caption(
        "Weak concept count from /analytics/dashboard (always 0 — known gap; real data in Memory Vault)."
    )
