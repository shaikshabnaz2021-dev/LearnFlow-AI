"""Notes page: list all notes with expand, inline edit, and version history."""

from __future__ import annotations

import streamlit as st

from streamlit_app.api import get_endpoint
from streamlit_app.components.notes_viewer import render_notes_list

# Optional source filter passed from the Knowledge Bank page
source_filter = st.session_state.get("notes_source_filter")

col_title, col_clear = st.columns([8, 1])
with col_title:
    if source_filter:
        st.caption(f"Filtered to source: `{source_filter[:8]}…`")
with col_clear:
    if source_filter and st.button("Clear filter"):
        st.session_state.pop("notes_source_filter", None)
        st.rerun()

if message := st.session_state.pop("note_confirmation", None):
    st.success(message)

if st.button("Refresh notes", icon=":material/refresh:"):
    get_endpoint.clear()

st.caption("AI-generated notes from your imported sources. Click a note to expand and edit it.")

render_notes_list(source_id=source_filter, key_prefix="notes_page_")
