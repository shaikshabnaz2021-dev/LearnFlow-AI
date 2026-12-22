"""Sidebar navigation component.

Renders the brand header, FSRS due-card badge, and "Any Topic, Any Day" block
inside st.sidebar.  Called once from main.py before page.run().

Navigation links are auto-rendered by st.navigation(position="sidebar") in
main.py — this component adds the brand identity and CTA content only.
"""

from __future__ import annotations

import streamlit as st

from streamlit_app.api import api_base_url, get_endpoint
from streamlit_app.components.api_state import render_placeholder


def _due_count() -> int:
    """Return the FSRS due-card count, non-blocking (returns 0 on error)."""
    result = get_endpoint(api_base_url(), "/memory/cards/due")
    if not result["ok"]:
        return 0
    payload = result["data"] or {}
    items = payload.get("items") if isinstance(payload, dict) else payload
    if isinstance(items, list):
        return len(items)
    if isinstance(payload, dict):
        return int(payload.get("total", 0))
    return 0


def render_sidebar() -> None:
    """Render sidebar brand header, due-card badge, and Any Topic Any Day block.

    Navigation links are auto-rendered by st.navigation(position="sidebar").
    This function adds content above and below those auto-generated links.
    """
    with st.sidebar:
        # Brand header — rendered above the auto-generated nav links
        st.markdown(
            """
            <div style="padding: 8px 0 16px 0;">
                <span style="font-size:22px; font-weight:400; color:white;
                             font-family:'Alata',sans-serif; display:flex;
                             align-items:center; gap:8px;">
                    🧠 LearnFlow AI
                </span>
                <div style="font-size:11px; color:rgba(255,255,255,0.6);
                            margin-top:4px; letter-spacing:0.03em;">
                    Learn anything. Remember longer.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # FSRS due-card count — shown as a contextual nudge below the brand
        due = _due_count()
        if due > 0:
            st.markdown(
                f'<div style="font-size:12px; color:rgba(255,255,255,0.8); '
                f'margin-bottom:12px;">'
                f'<span style="background:#0051D5; color:white; '
                f'border-radius:9999px; padding:2px 8px; font-weight:600;">'
                f"{due}</span> cards due for revision today</div>",
                unsafe_allow_html=True,
            )

        st.divider()

        # Any Topic, Any Day CTA block — rendered below the auto-generated nav links
        with st.container(border=True):
            st.markdown(
                """
                <div style="font-size:13px; font-weight:600; color:white;
                            margin-bottom:4px;">
                    ✨ Any Topic, Any Day
                </div>
                <div style="font-size:11px; color:rgba(255,255,255,0.7);
                            margin-bottom:10px; line-height:1.4;">
                    No fixed schedule. Study Machine Learning today,
                    Deep Learning tomorrow, RAG next week.
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("Study New Topic", use_container_width=True, type="primary"):
                st.session_state["show_topic_modal"] = True

            # The active-topic-selection endpoint does not exist yet.
            if st.session_state.get("show_topic_modal"):
                render_placeholder(
                    "Active topic selection",
                    "POST /sessions/start-topic is missing. "
                    "Topic switching will be available once the backend endpoint is implemented.",
                )
