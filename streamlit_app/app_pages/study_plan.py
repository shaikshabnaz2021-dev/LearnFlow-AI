"""Study coach page: today's plan items."""

import streamlit as st

from streamlit_app.api import api_base_url, get_endpoint, unreachable_alert

with st.skeleton(height=280):
    today = get_endpoint(api_base_url(), "/plans/today")

if not today["ok"]:
    unreachable_alert(today["error"])
    st.stop()

payload = today["data"] or {}
items = payload.get("items") if isinstance(payload, dict) else payload
if not isinstance(items, list):
    items = []

if not items:
    st.info("No study plan items are scheduled for today.")
    st.stop()

for item in items:
    if not isinstance(item, dict):
        continue
    with st.container(border=True):
        st.markdown(f"**{item.get('title', 'Untitled item')}**")
        st.caption(
            f"{item.get('item_type', 'study')} · {item.get('status', 'planned')} · "
            f"priority {item.get('priority', '—')}"
        )
        start = item.get("scheduled_start")
        end = item.get("scheduled_end")
        if start and end:
            st.caption(f"Scheduled {start} → {end}")
