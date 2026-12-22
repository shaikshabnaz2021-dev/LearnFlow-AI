"""Sidebar navigation component.

Renders the brand header, navigation links, and "Any Topic, Any Day" block
inside st.sidebar.  Called once from main.py.
"""

from __future__ import annotations

import streamlit as st

from streamlit_app.api import api_base_url, get_endpoint
from streamlit_app.components.api_state import render_placeholder


def _due_badge() -> str:
    """Return due-card count as a small badge string, non-blocking."""
    result = get_endpoint(api_base_url(), "/memory/cards/due")
    if not result["ok"]:
        return ""
    payload = result["data"] or {}
    items = payload.get("items") if isinstance(payload, dict) else payload
    if isinstance(items, list):
        count = len(items)
    elif isinstance(payload, dict):
        count = int(payload.get("total", 0))
    else:
        count = 0
    return f" ({count})" if count > 0 else ""


def render_sidebar() -> None:
    """Render the full sidebar: brand, nav links, and Any Topic Any Day block."""
    with st.sidebar:
        # Brand header
        st.markdown(
            """
            <div style="padding: 8px 0 20px 0;">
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

        st.divider()

        # Navigation links — st.page_link is the Streamlit-native way
        st.page_link("app_pages/dashboard.py", label="📊 Dashboard", use_container_width=True)
        st.page_link("app_pages/home.py", label="🏠 Home", use_container_width=True)
        st.page_link(
            "app_pages/study_coach.py",
            label="📅 Study Coach",
            use_container_width=True,
        )
        st.page_link(
            "app_pages/knowledge_bank.py",
            label="📚 Knowledge Bank",
            use_container_width=True,
        )
        st.page_link(
            "app_pages/memory_coach.py",
            label=f"🧪 Memory Coach{_due_badge()}",
            use_container_width=True,
        )
        st.page_link(
            "app_pages/system_status.py",
            label="🔧 System Status",
            use_container_width=True,
        )

        st.divider()

        # Any Topic, Any Day CTA block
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
