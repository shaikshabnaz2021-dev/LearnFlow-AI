"""Today's Learning component.

Renders the hero card showing the current learning topic, description,
learning objective, and action buttons.

GET /sources?limit=5 (the default
server sort is -created_at, i.e. newest-first) is used as a proxy.  Items
are also sorted client-side by created_at desc so the most-recently-imported
source is reliably shown even if the server's default sort changes.  The
limitation is clearly labelled.
"""

from __future__ import annotations

from html import escape

import streamlit as st

from streamlit_app import api
from streamlit_app.components.api_state import render_empty, render_error


def render_today_learning() -> None:
    """Render the Today's Learning hero card."""
    with st.skeleton(height=200):
        # The /sources route default sort is -created_at (newest first).
        # We do NOT pass a custom sort parameter because the route's FastAPI
        # Query parameter uses a dash-prefix convention ("-created_at"), not
        # "field:direction" colon syntax.  Rely on the server default and
        # sort client-side as a belt-and-suspenders guarantee.
        result = api.get_endpoint(api.api_base_url(), "/sources?limit=5")

    # Header
    st.markdown(
        """
        <div class="lf-section-header">
            <span class="lf-section-icon">📖</span>
            <span class="lf-section-title">Today's Learning</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not result["ok"]:
        render_error(result["error"], "Today's Learning")
        return

    payload = result["data"]
    items = payload.get("items") if isinstance(payload, dict) else payload
    if not isinstance(items, list) or any(
        not isinstance(item, dict) or not item.get("title") for item in items
    ):
        render_error("Unexpected response", "Today's Learning")
        return

    if not items:
        render_empty(
            "No learning topic selected yet. Import a source from the Knowledge Bank to begin."
        )
        st.page_link("app_pages/knowledge_bank.py", label="Import your first source")
        return

    # Sort client-side by created_at descending so the most-recently-imported
    # source is always shown, regardless of the server's default ordering.
    items_dicts = [i for i in items if isinstance(i, dict)]
    items_dicts.sort(key=lambda x: x.get("created_at") or "", reverse=True)
    source = items_dicts[0] if items_dicts else {}
    title = source.get("title") or "Untitled Source"
    description = source.get("description") or source.get("title") or ""
    if len(description) > 200:
        description = description[:197] + "…"

    # Visible inline notice: the proxy must be apparent without opening any expander.
    st.caption("Showing your most recent import. Open Today's Learning to see your active topic.")
    with st.expander("About this component"):
        st.caption("This dashboard preview is based on your latest import.")

    with st.container(border=True):
        # Chips row
        st.markdown(
            """
            <div class="lf-row" style="margin-bottom:12px;">
                <span class="lf-chip lf-chip-primary">📅 Today's Learning</span>
                <span class="lf-chip lf-chip-surface">⏱ — min</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Topic title
        st.markdown(f'<p class="lf-display">{escape(title)}</p>', unsafe_allow_html=True)

        if description and description != title:
            st.markdown(
                f'<p style="color: var(--lf-on-surface-variant); font-size:14px; '
                f'margin-bottom:12px;">{escape(description)}</p>',
                unsafe_allow_html=True,
            )

        # Learning objective — field not in backend yet, shown as placeholder
        st.info(
            "🎯 **Learning objective** — Design and implement key concepts from this topic.\n\n"
            "_[DEV PLACEHOLDER: Structured learning objectives are not stored in the backend yet.]_",
            icon=None,
        )

        # Action buttons
        btn_col1, btn_col2 = st.columns([1, 1])
        with btn_col1:
            if st.button("▶ Start Learning", type="primary", width="stretch"):
                st.switch_page("app_pages/todays_learning.py")
        with btn_col2:
            if st.button("⇄ Switch Topic", width="stretch"):
                st.switch_page("app_pages/todays_learning.py")

    # Show all sources as "previous topics" if more than one was returned
    if len(items) > 1:
        st.caption(f"Showing the latest {len(items)} imports.")
