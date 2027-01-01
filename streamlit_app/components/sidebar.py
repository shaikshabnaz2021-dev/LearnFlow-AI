"""Sidebar navigation component.

Renders the brand header, FSRS due-card badge, active-page indicator CSS,
and "Any Topic, Any Day" block inside st.sidebar.  Called once from main.py
before page.run().

Navigation links are auto-rendered by st.navigation(position="sidebar") in
main.py — this component adds the brand identity, CSS injection, and CTA
content only.

# Mobile: Streamlit collapses the sidebar automatically on narrow viewports
# via initial_sidebar_state.  No additional CSS is needed for basic collapse.
"""

from __future__ import annotations

import streamlit as st

from streamlit_app import api
from streamlit_app.components.smart_revision import due_count


def _due_count() -> int:
    """Hide the badge when the queue is unavailable."""
    return due_count(api.get_endpoint(api.api_base_url(), "/memory/cards/due")) or 0


_SIDEBAR_CSS = """
<style>
/* Keep the light sidebar label readable on the idle button. */
.st-key-sidebar_sign_out button:not(:hover, :active) {
    background-color: var(--lf-primary-container) !important;
}
/* Active page indicator: highlight the current nav link */
[data-testid="stSidebarNav"] a[aria-current="page"] {
    background-color: var(--lf-primary-container) !important;
    color: white !important;
    border-radius: 8px;
}
/* Hover styling for sidebar nav links */
[data-testid="stSidebarNav"] a:is(:hover, :focus-visible) {
    background-color: var(--lf-primary-soft) !important;
    color: var(--lf-primary) !important;
    border-radius: 8px;
}
[data-testid="stSidebarNav"] a:is([aria-current="page"], :hover, :focus-visible) * {
    color: inherit !important;
}
</style>
"""


def render_sidebar(*, show_due: bool = True) -> None:
    """Render sidebar brand header, due-card badge, active-indicator CSS,
    and Any Topic Any Day block.

    Navigation links are auto-rendered by st.navigation(position="sidebar").
    This function adds content above and below those auto-generated links.
    """
    with st.sidebar:
        # Inject active-page indicator and hover styling.
        st.markdown(_SIDEBAR_CSS, unsafe_allow_html=True)

        # Brand header — rendered above the auto-generated nav links.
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

        st.caption(st.session_state.get("auth_email", "Signed in"))
        if st.button("Sign out", key="sidebar_sign_out", width="stretch"):
            st.session_state.pop("access_token", None)
            st.session_state.pop("refresh_token", None)
            st.session_state.pop("auth_email", None)
            st.rerun()

        # FSRS due-card count — shown as a contextual nudge below the brand.
        # Badge uses design token vars instead of hardcoded hex.
        due = _due_count() if show_due else 0
        if due > 0:
            st.markdown(
                f'<div style="font-size:12px; color:rgba(255,255,255,0.8); '
                f'margin-bottom:12px;">'
                f'<span style="background:var(--lf-secondary); color:white; '
                f"border-radius:var(--lf-radius-full, 9999px); "
                f'padding:2px 8px; font-weight:600;">'
                f"{due}</span> cards due for revision today</div>",
                unsafe_allow_html=True,
            )

        st.divider()

        # "Any Topic, Any Day" CTA block.
        # Note: st.container does not support background styling for contained widgets;
        # the markdown block is wrapped with inline styles and the button is placed
        # directly below — this is a Streamlit layout constraint.
        st.markdown(
            """
            <div style="background:var(--lf-primary-container); border-radius:10px;
                        padding:12px; margin-top:8px;">
                <div style="font-size:13px; font-weight:600; color:white;
                            margin-bottom:4px;">
                    ✨ Any Topic, Any Day
                </div>
                <div style="font-size:11px; color:rgba(255,255,255,0.7);
                            margin-bottom:10px; line-height:1.4;">
                    No fixed schedule. Study Machine Learning today,
                    Deep Learning tomorrow, RAG next week.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Study New Topic", width="stretch", type="primary"):
            st.switch_page("app_pages/todays_learning.py")
