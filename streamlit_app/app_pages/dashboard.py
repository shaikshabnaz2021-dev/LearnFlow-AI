"""Main Dashboard page — composes all LearnFlow AI dashboard components.

Layout (matches Stitch design intent within Streamlit constraints):

  Header                          [full width]
  ─────────────────────────────────────────────
  Primary column (8) │ Rail column (4)
  ─────────────────────────────────────────────
  Today's Learning   │ Learning Progress
  Learning Plan      │ Smart Revision
  Methods            │ Memory Vault
                     │ Session Preview

On narrow viewports Streamlit's st.columns stacks automatically — no extra
logic is needed.
"""

from __future__ import annotations

import streamlit as st

from streamlit_app.components.header import render_header
from streamlit_app.components.learning_plan import render_learning_plan
from streamlit_app.components.learning_progress import render_learning_progress
from streamlit_app.components.memory_vault import render_memory_vault
from streamlit_app.components.recommended_methods import render_recommended_methods
from streamlit_app.components.session_preview import render_session_preview
from streamlit_app.components.smart_revision import render_smart_revision
from streamlit_app.components.today_learning import render_today_learning

# Header — full width
render_header()

st.divider()

# 8 + 4 column layout
col_primary, col_rail = st.columns([2, 1])

with col_primary:
    render_today_learning()
    st.markdown('<div class="lf-spacer"></div>', unsafe_allow_html=True)
    render_learning_plan()
    st.markdown('<div class="lf-spacer"></div>', unsafe_allow_html=True)
    render_recommended_methods()

with col_rail:
    render_learning_progress()
    st.markdown('<div class="lf-spacer"></div>', unsafe_allow_html=True)
    render_smart_revision()
    st.markdown('<div class="lf-spacer"></div>', unsafe_allow_html=True)
    render_memory_vault()
    st.markdown('<div class="lf-spacer"></div>', unsafe_allow_html=True)
    render_session_preview()
