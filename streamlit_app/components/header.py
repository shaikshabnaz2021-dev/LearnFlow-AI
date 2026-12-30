"""Header and User Profile component.

Renders the welcome greeting, tagline pill, and user avatar/name.
Calls GET /auth/me — partial (returns mock data).
"""

from __future__ import annotations

import streamlit as st

from streamlit_app import api


def _initial(name: str) -> str:
    """Return the first character of the first word, uppercased."""
    return (name.strip() or "U")[0].upper()


def render_header(*, queue_synced: bool = False) -> None:
    """Render the dashboard header with user greeting and profile pill."""
    with st.skeleton(height=56):
        result = api.get_endpoint(api.api_base_url(), "/auth/me")

    left_col, right_col = st.columns([3, 1])
    tagline = "Study any topic at your own pace"
    if queue_synced and result["ok"]:
        tagline = f"Adaptive FSRS queue synced · {tagline}"

    with left_col:
        if result["ok"] and result["data"]:
            data = result["data"]
            name = data.get("full_name") or data.get("email") or "Learner"
            st.markdown(
                f"""
                <div class="lf-header">
                    <p class="lf-welcome-text">Welcome back, <strong>{name}</strong> 👋</p>
                    <p class="lf-tagline">
                        <span class="lf-chip lf-chip-teal">
                            Learn Anything · Remember Longer · Apply Knowledge
                        </span>
                    </p>
                    <p class="lf-label-sm" style="margin-top:6px;">
                        {tagline}
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"""
                <div class="lf-header">
                    <p class="lf-welcome-text">Welcome back 👋</p>
                    <p class="lf-label-sm" style="margin-top:6px;">
                        {tagline}
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if not result["ok"]:
                st.caption("Profile unavailable.")

    with right_col:
        if result["ok"] and result["data"]:
            data = result["data"]
            name = data.get("full_name") or data.get("email") or "Learner"
            email = data.get("email") or ""
            initial = _initial(name)
            st.markdown(
                f"""
                <div style="display:flex; align-items:center; gap:10px;
                            justify-content:flex-end; padding-top:8px;">
                    <div class="lf-avatar">{initial}</div>
                    <div>
                        <div class="lf-title">{name}</div>
                        <div class="lf-label-sm">{email}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                """
                <div style="display:flex; align-items:center; gap:10px;
                            justify-content:flex-end; padding-top:8px;">
                    <div class="lf-avatar">?</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
