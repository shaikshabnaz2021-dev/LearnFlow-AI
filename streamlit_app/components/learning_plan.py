"""Personalized Learning Plan component.

Renders today's plan items as a five-stage visual learning workflow.
Calls GET /plans/today — partial (returns FSRS due cards, not an AI plan).
GET /plans (list plans) is 501 — the multi-day timeline is a labelled placeholder.

The dashboard page fetches /plans/today once and passes the result via
``plans_today_result`` to avoid a duplicate HTTP round-trip.

Stage-to-item mapping:
  - item_type == "review"    → stage 4 (Revise)
  - item_type == "exercise"  -> stage 5 (Apply)
  - status == "completed"    -> marks the nearest mapped stage as done
  - Stages 1-3 (Learn, Understand, Remember) have no backend items; shown as structure.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from streamlit_app.api import api_base_url, get_endpoint
from streamlit_app.components.api_state import render_empty, render_error, render_placeholder

# Five fixed pedagogical stages.
# (name, icon, badge_bg_var, badge_fg_var, method_caption)
LEARNING_STAGES: list[tuple[str, str, str, str, str]] = [
    (
        "Learn",
        "🎬",
        "var(--lf-secondary-container)",
        "var(--lf-secondary)",
        "Video, PDF or reading",
    ),
    ("Understand", "💡", "var(--lf-teal-container)", "var(--lf-teal)", "Feynman, SQ3R"),
    ("Remember", "🧠", "var(--lf-tertiary-container)", "var(--lf-tertiary)", "Active Recall"),
    ("Revise", "🔄", "var(--lf-warning-container)", "var(--lf-warning)", "FSRS scheduled"),
    ("Apply", "💻", "var(--lf-success-container)", "var(--lf-success)", "Practical exercise"),
]

# Maps item_type values to stage indices (0-based).
_ITEM_TYPE_TO_STAGE: dict[str, int] = {
    "review": 3,  # Revise (index 3)
    "exercise": 4,  # Apply  (index 4)
}


def _map_items_to_stages(
    items: list[dict[str, Any]],
) -> tuple[dict[int, int], dict[int, bool], int]:
    """Return (stage_minutes, stage_done, total_minutes) from plan items.

    stage_minutes[i] = sum of estimated_minutes for items mapped to stage i.
    stage_done[i]    = True when all items mapped to stage i are "completed".
    Total_minutes    = sum across all items.
    """
    stage_minutes: dict[int, int] = {}
    stage_items: dict[int, list[dict[str, Any]]] = {}
    total_minutes = 0

    for item in items:
        if not isinstance(item, dict):
            continue
        item_type = str(item.get("item_type") or "study")
        stage_idx = _ITEM_TYPE_TO_STAGE.get(item_type)
        if stage_idx is None:
            continue
        duration = int(item.get("estimated_minutes") or 0)
        stage_minutes[stage_idx] = stage_minutes.get(stage_idx, 0) + duration
        stage_items.setdefault(stage_idx, []).append(item)
        total_minutes += duration

    stage_done: dict[int, bool] = {}
    for idx, stage_item_list in stage_items.items():
        stage_done[idx] = all(str(it.get("status") or "") == "completed" for it in stage_item_list)

    return stage_minutes, stage_done, total_minutes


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

    stage_minutes, stage_done, total_minutes = _map_items_to_stages(items)

    # Five-stage grid: one column per stage.
    stage_cols = st.columns(5)
    for i, (name, icon, bg_var, fg_var, caption) in enumerate(LEARNING_STAGES):
        is_done = stage_done.get(i, False)
        dur_minutes = stage_minutes.get(i, None)
        dur_str = f"{dur_minutes} min" if dur_minutes is not None else "—"
        # Stages 1-3 have no backend items; label them accordingly.
        if i not in _ITEM_TYPE_TO_STAGE.values() and dur_minutes is None:
            dur_str = "—"

        done_tick = " ✅" if is_done else ""
        stage_name_display = f"{name}{done_tick}"

        with stage_cols[i], st.container(border=True):
            st.markdown(
                f"""
                <div style="display:flex; flex-direction:column; align-items:flex-start;
                            gap:6px; min-height:90px;">
                    <span style="background:{bg_var}; color:{fg_var};
                                 border-radius:50%; width:32px; height:32px;
                                 display:inline-flex; align-items:center;
                                 justify-content:center; font-size:16px;
                                 flex-shrink:0;">
                        {icon}
                    </span>
                    <div style="font-weight:600; font-size:14px;
                                color:var(--lf-on-surface);">
                        {stage_name_display}
                    </div>
                    <div style="font-size:11px; color:var(--lf-on-surface-variant);
                                line-height:1.3;">
                        {caption}
                    </div>
                    <div style="font-family:'Source Code Pro',monospace;
                                font-size:12px; color:var(--lf-on-surface-variant);
                                font-variant-numeric:tabular-nums; margin-top:auto;">
                        {dur_str}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # Total duration footer.
    if total_minutes > 0:
        st.markdown(
            f"""
            <div style="text-align:right; margin-top:4px;
                        font-family:'Source Code Pro',monospace;
                        font-size:12px; color:var(--lf-on-surface-variant);
                        font-variant-numeric:tabular-nums;">
                Total: {total_minutes} min
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Stage preview bar — static (no AI plan detail endpoint exists).
    with st.expander("Stage detail"):
        render_placeholder(
            "AI stage detail",
            "No AI plan detail endpoint exists. Stage detail cannot be personalised. "
            "Showing static description only.",
        )
        st.markdown(
            "**Learn:** Watch or read the material for today's topic.",
            unsafe_allow_html=False,
        )

    # Placeholder notice: multi-day timeline and stage-completion source.
    with st.expander("About this component"):
        render_placeholder(
            "Multi-day learning timeline",
            "GET /plans (list plans) returns HTTP 501 — not yet implemented. "
            "Today's items below are FSRS due cards from /plans/today, "
            "not an AI-generated multi-day study plan.",
        )
        render_placeholder(
            "Stage completion status",
            "Stage completion status is derived by mapping /plans/today item types "
            "(review -> Revise, exercise -> Apply) -- not from an AI-generated plan. "
            "Stages 1-3 (Learn, Understand, Remember) have no backend items and "
            "show '--' for duration.",
        )

    # Empty state: show the stage grid structure even when no items are returned.
    if not items:
        render_empty(
            "No plan items scheduled for today. The stage grid shows the learning workflow structure."
        )
