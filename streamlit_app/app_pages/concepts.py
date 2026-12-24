"""Concepts page: list all concepts with detail, mastery, and source provenance."""

from __future__ import annotations

import streamlit as st

from streamlit_app.api import api_base_url, get_endpoint
from streamlit_app.components.concept_viewer import render_concepts_list

# Optional source filter passed from the Knowledge Bank page
source_filter = st.session_state.get("concepts_source_filter")

col_title, col_clear = st.columns([8, 1])
with col_title:
    if source_filter:
        st.caption(f"Filtered to source: `{source_filter[:8]}…`")
with col_clear:
    if source_filter and st.button("Clear filter"):
        st.session_state.pop("concepts_source_filter", None)
        st.rerun()

if st.button("Refresh concepts", icon=":material/refresh:"):
    get_endpoint.clear()

st.caption(
    "Concepts extracted from your imported sources. Click a concept for its definition, "
    "mastery score, and the source passages it came from."
)

render_concepts_list(source_id=source_filter, key_prefix="concepts_page_")
