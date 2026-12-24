"""Q&A page: ask questions grounded in your imported sources."""

from __future__ import annotations

import streamlit as st

from streamlit_app.components.qa_interface import render_qa_interface

st.caption(
    "Ask questions about your learning material. Answers are grounded in your imported sources "
    "with inline citations. 'Not found in your sources' is a valid outcome, not an error."
)

render_qa_interface(key_prefix="qa_page_")
