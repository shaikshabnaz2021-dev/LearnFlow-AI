"""Memory Vault component.

Renders the top weak concepts from ALL topics with memory-strength progress
bars.  This component is intentionally independent of Today's Learning topic:
it shows the overall health of the learner's memory across every topic they
have ever studied.

API: GET /memory/mastery/weak?limit=5 — functional ✅
"""

from __future__ import annotations

from html import escape

import streamlit as st

from streamlit_app.api import api_base_url, get_endpoint
from streamlit_app.components.api_state import render_empty, render_error


def _strength_color(score: float) -> str:
    """Return CSS colour class based on mastery score."""
    if score >= 0.7:
        return "lf-progress-green"
    if score >= 0.4:
        return "lf-progress-amber"
    return "lf-progress-red"


def _strength_label(score: float) -> str:
    if score >= 0.7:
        return "Strong"
    if score >= 0.4:
        return "Building"
    return "Weak"


def render_memory_vault() -> None:
    """Render the Memory Vault card.

    NOTE (core product principle): Memory Vault is independent of the topic
    being studied today.  It shows ALL topics' memory health so the learner
    never loses sight of previously-studied material.
    """
    with st.skeleton(height=160):
        result = get_endpoint(api_base_url(), "/memory/mastery/weak?limit=5")

    st.markdown(
        """
        <div class="lf-section-header" style="border-bottom-color: var(--lf-tertiary);">
            <span class="lf-section-icon" style="color:var(--lf-tertiary);">🧠</span>
            <span class="lf-section-title" style="color:var(--lf-tertiary);">Memory Vault</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not result["ok"]:
        render_error(result["error"], "Memory Vault")
        return

    payload = result["data"] or {}
    items = payload.get("items") if isinstance(payload, dict) else payload
    if not isinstance(items, list):
        items = []

    if not items:
        render_empty(
            "Your Memory Vault is empty — no weak concepts found across any topic. "
            "(The API responded successfully with zero items.)"
        )
        return

    with st.container(border=True):
        st.caption("Concepts needing attention — across all topics")

        for concept in items[:5]:
            if not isinstance(concept, dict):
                continue
            name = str(concept.get("concept_name") or concept.get("name") or "Concept")
            score = concept.get("mastery_score")
            if type(score) not in (float, int) or not 0 <= score <= 1:
                st.text(f"{name} · Not yet assessed")
                continue
            name = escape(name)
            pct = int(score * 100)
            color = _strength_color(score)
            label = _strength_label(score)

            # Trend indicator
            trend = str(concept.get("trend") or "stable")
            trend_icon = "↓" if trend == "declining" else "→" if trend == "stable" else "↑"

            st.markdown(
                f"""
                <div style="margin-bottom:10px;">
                    <div style="display:flex; justify-content:space-between;
                                font-size:13px; margin-bottom:3px;">
                        <span style="font-weight:500;">{name}</span>
                        <span class="lf-label-sm">{trend_icon} {label} &nbsp;
                            <span class="lf-mono">{pct}%</span>
                        </span>
                    </div>
                    <div class="lf-progress-container">
                        <div class="lf-progress-fill {color}"
                             style="width:{pct}%"></div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.divider()
        st.page_link("app_pages/memory_coach.py", label="View All in Memory Coach →")
