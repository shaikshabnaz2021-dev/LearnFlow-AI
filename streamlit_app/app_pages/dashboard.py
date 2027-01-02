"""Main Dashboard page — composes all LearnFlow AI dashboard components.

Layout (matches Stitch design intent within Streamlit constraints):

  Header                          [full width]
  ─────────────────────────────────────────────
  Primary column (2/3) │ Rail column (1/3)
  ─────────────────────────────────────────────
  Today's Learning      │ Learning Progress
  Learning Plan         │ Smart Revision
  Methods               │ Memory Vault
                        │ Session Preview

Columns are defined as st.columns([2, 1]) — a 2:1 ratio equivalent to the
Stitch 8+4 grid.  On narrow viewports Streamlit's st.columns stacks
automatically — no extra logic is needed.

/plans/today is fetched once here and passed to both render_learning_plan()
and render_session_preview() to avoid a duplicate HTTP round-trip.
"""

from __future__ import annotations

import streamlit as st

from streamlit_app.api import api_base_url, get_endpoint
from streamlit_app.components.header import render_header
from streamlit_app.components.learning_plan import render_learning_plan
from streamlit_app.components.learning_progress import render_learning_progress
from streamlit_app.components.memory_vault import render_memory_vault
from streamlit_app.components.recommended_methods import render_recommended_methods
from streamlit_app.components.session_preview import render_session_preview
from streamlit_app.components.smart_revision import due_count, render_smart_revision
from streamlit_app.components.today_learning import render_today_learning

# Header — full width
with st.spinner("Loading review queue…"):
    due_result = get_endpoint(api_base_url(), "/memory/cards/due")
render_header(queue_synced=due_count(due_result) is not None)

st.divider()

# Fetch /plans/today once; both Learning Plan and Session Preview share this result.
with st.spinner():
    plans_today = get_endpoint(api_base_url(), "/plans/today")

# 2:1 column layout (proportionally equivalent to the Stitch 8+4 grid)
col_primary, col_rail = st.columns([2, 1])

with col_primary:
    render_today_learning()
    st.markdown('<div class="lf-spacer"></div>', unsafe_allow_html=True)
    render_learning_plan(plans_today_result=plans_today)
    st.markdown('<div class="lf-spacer"></div>', unsafe_allow_html=True)
    render_recommended_methods()

with col_rail:
    render_learning_progress()
    st.markdown('<div class="lf-spacer"></div>', unsafe_allow_html=True)
    render_smart_revision(due_result)
    st.markdown('<div class="lf-spacer"></div>', unsafe_allow_html=True)
    render_memory_vault()
    st.markdown('<div class="lf-spacer"></div>', unsafe_allow_html=True)
    render_session_preview(plans_today_result=plans_today)
