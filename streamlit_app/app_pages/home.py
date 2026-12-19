"""Home page: product overview and live API health."""

import streamlit as st

from streamlit_app.api import api_root_url, get_endpoint

with st.container(horizontal=True):
    st.caption("Your personal AI learning and memory companion")

with st.skeleton(height=110):
    health = get_endpoint(api_root_url(), "/health")
    ready = get_endpoint(api_root_url(), "/ready")

status_column, version_column, environment_column = st.columns(3)
status_column.metric(
    "API status",
    "Online" if health["ok"] else "Offline",
    border=True,
    height="stretch",
)
version_column.metric(
    "API version",
    (health["data"] or {}).get("version", "—") if health["ok"] else "—",
    border=True,
    height="stretch",
)
environment_column.metric(
    "Environment",
    (health["data"] or {}).get("environment", "—") if health["ok"] else "—",
    border=True,
    height="stretch",
)

if not health["ok"]:
    st.error(
        "The LearnFlow API is not reachable. The remaining pages will show "
        "placeholder content until it is running.",
        title="API offline",
    )
else:
    st.success("The API is healthy and the UI is connected.")

st.header("What you can do")

with st.container(border=True, height="stretch"):
    st.subheader("Knowledge bank", icon=":material/library_books:")
    st.caption(
        "Import YouTube videos, PDFs, and plain text; the pipeline extracts, "
        "chunks, and embeds each source for search."
    )

with st.container(border=True, height="stretch"):
    st.subheader("Memory coach", icon=":material/psychology:")
    st.caption(
        "FSRS-scheduled flashcard reviews with due counts and retention "
        "statistics."
    )

with st.container(border=True, height="stretch"):
    st.subheader("Study coach", icon=":material/event_note:")
    st.caption(
        "Weekly study plans generated from your concepts, availability, and "
        "upcoming reviews."
    )
