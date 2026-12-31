"""Header and User Profile component.

Renders the welcome greeting, tagline pill, and user avatar/name.
Reads the signed-in learner from GET /auth/me.
"""

from __future__ import annotations

from html import escape

import streamlit as st

from streamlit_app import api


def _initial(name: str) -> str:
    """Return the first character of the first word, uppercased."""
    return (name.strip() or "U")[0].upper()


def render_header(*, queue_synced: bool = False) -> None:
    """Render the dashboard header with user greeting and profile pill."""
    with st.skeleton(height=56):
        result = api.get_endpoint(api.api_base_url(), "/auth/me")

    data = result.get("data") if result.get("ok") else None
    left_col, right_col = st.columns([2, 1])
    tagline = "Study any topic at your own pace"
    if queue_synced and result.get("ok"):
        tagline = f"Adaptive FSRS queue synced · {tagline}"

    with left_col:
        if isinstance(data, dict) and data:
            name = escape(str(data.get("full_name") or data.get("email") or "Learner"))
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
            if not result.get("ok"):
                st.caption("Profile unavailable.")

    with right_col:
        if isinstance(data, dict) and data:
            name = escape(str(data.get("full_name") or data.get("email") or "Learner"))
            email = escape(str(data.get("email") or ""))
            initial = escape(_initial(str(data.get("full_name") or data.get("email") or "")))
            st.markdown(
                f"""
                <div style="display:flex; align-items:center; gap:10px;
                            justify-content:flex-end; padding-top:8px;">
                    <div class="lf-avatar">{initial}</div>
                    <div style="min-width:0">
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
