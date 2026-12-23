"""Recommended Learning Methods component.

Renders four static learning-method tiles.  No backend endpoint exists for
context-aware recommendations yet — the component is a labelled placeholder
for that feature while the static tiles are immediately usable.
"""

from __future__ import annotations

import streamlit as st

from streamlit_app.components.api_state import render_placeholder

_METHODS = [
    {
        "icon": "🧪",
        "title": "Active Recall",
        "description": "Test yourself on key concepts using FSRS-scheduled flashcards.",
        "accent": "lf-chip-purple",
        "action": "Start Recall",
        "page": "app_pages/memory_coach.py",
        "enabled": True,
    },
    {
        "icon": "📝",
        "title": "Smart Notes",
        "description": "AI-structured notes extracted from your imported sources.",
        "accent": "lf-chip-primary",
        "action": "View Notes",
        "page": "app_pages/knowledge_bank.py",
        "enabled": True,
    },
    {
        "icon": "🗺️",
        "title": "Mind Map",
        "description": "Visual concept mapping across your learning topics.",
        "accent": "lf-chip-teal",
        "action": "Coming soon",
        "page": None,
        "enabled": False,
    },
    {
        "icon": "💡",
        "title": "Application Practice",
        "description": "Apply concepts with AI-generated exercises and problems.",
        "accent": "lf-chip-success",
        "action": "Coming soon",
        "page": None,
        "enabled": False,
    },
]


def render_recommended_methods() -> None:
    """Render the Recommended Learning Methods card."""
    st.markdown(
        """
        <div class="lf-section-header">
            <span class="lf-section-icon">💡</span>
            <span class="lf-section-title">Recommended Learning Methods</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("About this component"):
        render_placeholder(
            "Context-aware method recommendations",
            "No backend endpoint exists for personalised recommendations. "
            "Methods shown are static; context-aware ranking requires a future "
            "/recommendations endpoint.",
        )

    col_a, col_b = st.columns(2)
    columns = [col_a, col_b, col_a, col_b]

    for col, method in zip(columns, _METHODS, strict=False):
        with col, st.container(border=True):
            st.markdown(
                f"""
                    <div style="margin-bottom:6px; font-size:24px;">{method["icon"]}</div>
                    <div class="lf-title">{method["title"]}</div>
                    <div style="font-size:13px; color:var(--lf-on-surface-variant);
                                margin:4px 0 10px 0; line-height:1.4;">
                        {method["description"]}
                    </div>
                    """,
                unsafe_allow_html=True,
            )
            if method["enabled"] and method["page"]:
                if st.button(
                    method["action"],
                    key=f"method_{method['title']}",
                    use_container_width=True,
                ):
                    st.switch_page(method["page"])
            else:
                st.button(
                    method["action"],
                    key=f"method_{method['title']}",
                    disabled=True,
                    use_container_width=True,
                )
