"""Smart Revision — one cross-topic batch per learner session."""

from __future__ import annotations

import os
from hashlib import sha256

import streamlit as st

from streamlit_app import api
from streamlit_app.components.revision_session import render_session
from streamlit_app.revision import RevisionError, RevisionSession, revision_api

# Invalidate the entire batch on a data source or identity change, including
# when a developer disables fixtures while the browser session is still open.
scope = (
    api.api_base_url(),
    sha256((st.session_state.get("access_token") or "").encode()).digest(),
    os.getenv("LEARNFLOW_REVISION_DEV_FIXTURES"),
)
if st.session_state.get("revision_scope") != scope:
    st.session_state.pop("revision_batch", None)
    st.session_state.revision_scope = scope

with st.skeleton(height=360):
    try:
        if "revision_batch" not in st.session_state:
            st.session_state.revision_batch = RevisionSession(revision_api())
        batch: RevisionSession = st.session_state.revision_batch
    except RevisionError as error:
        st.error(
            f"{error}. Check your connection or try again.", title="Could not load the review queue"
        )
        # A native button already reruns the script, including the failed GET.
        st.button("Try again", icon=":material/refresh:")
    else:
        if batch.client.development:
            st.html(
                '<div class="lf-placeholder"><strong>Development fixture</strong>'
                " · Synthetic cards and schedules. Reviews stay in this tab.</div>"
            )
        if batch.total is None:
            try:
                batch.total = batch.client.total_due()
            except RevisionError as error:
                st.error(f"{error}.", title="Could not refresh the cross-topic due count")
                st.button("Retry count", icon=":material/refresh:")
        render_session(batch)
