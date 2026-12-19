"""Knowledge bank page: imported sources and their status."""

import pandas as pd
import streamlit as st

from streamlit_app.api import api_base_url, get_endpoint, unreachable_alert

if st.button("Refresh sources", icon=":material/refresh:"):
    get_endpoint.clear()

st.caption(
    "Sources move through queued, extracting, embedding, and ready states as "
    "the ingest pipeline processes them."
)

with st.skeleton(height=320):
    result = get_endpoint(api_base_url(), "/sources")

if not result["ok"]:
    unreachable_alert(result["error"])
    st.stop()

payload = result["data"] or {}
items = payload.get("items") if isinstance(payload, dict) else payload
if not isinstance(items, list):
    items = []

if not items:
    st.info("No sources have been imported yet.")
    st.stop()

sources = pd.DataFrame(items)
sources = sources.reindex(
    columns=["id", "type", "title", "status", "language", "chunk_count", "created_at"]
)
sources = sources.fillna("—")

st.dataframe(
    sources,
    column_config={
        "id": st.column_config.TextColumn("ID", width="small"),
        "type": st.column_config.TextColumn("Type"),
        "title": st.column_config.TextColumn("Title"),
        "status": st.column_config.TextColumn("Status"),
        "language": st.column_config.TextColumn("Language"),
        "chunk_count": st.column_config.NumberColumn("Chunks", format="%d"),
        "created_at": st.column_config.TextColumn("Imported"),
    },
    hide_index=True,
    alt="Imported sources with their type, processing status, and chunk counts",
)
