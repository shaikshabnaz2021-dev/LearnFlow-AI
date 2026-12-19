"""System status page: health probes and API base URL override."""

import os

import pandas as pd
import streamlit as st

from streamlit_app.api import (
    DEFAULT_API_ROOT,
    api_base_url,
    api_root_url,
    get_endpoint,
)

st.caption(
    "Point the UI at a different API deployment by changing the base URL "
    "below; every page picks up the change on the next rerun."
)

base_value = st.text_input(
    "API base URL",
    value=st.session_state.api_base_override
    or os.environ.get("API_BASE_URL")
    or DEFAULT_API_ROOT,
    key="api_base_input",
)
st.session_state.api_base_override = base_value

PROBES = [
    ("Health", api_root_url(), "/health"),
    ("Readiness", api_root_url(), "/ready"),
    ("Sources list", api_base_url(), "/sources"),
    ("Due cards", api_base_url(), "/memory/cards/due"),
    ("Today plan", api_base_url(), "/plans/today"),
    ("Streak", api_base_url(), "/analytics/streak"),
]

if st.button("Re-run probes", icon=":material/refresh:"):
    get_endpoint.clear()

st.header("Endpoint probes")

rows = []
for label, base, path in PROBES:
    with st.skeleton(height=56):
        result = get_endpoint(base, path)
    rows.append(
        {
            "endpoint": path,
            "service": label,
            "result": "OK" if result["ok"] else (result["error"] or "failed"),
        }
    )

st.dataframe(
    pd.DataFrame(rows),
    column_config={
        "service": st.column_config.TextColumn("Service"),
        "endpoint": st.column_config.TextColumn("Endpoint"),
        "result": st.column_config.TextColumn("Result"),
    },
    hide_index=True,
    alt="Probe results for each LearnFlow API endpoint",
)
