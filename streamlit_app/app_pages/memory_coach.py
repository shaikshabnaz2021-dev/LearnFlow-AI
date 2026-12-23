"""Memory coach page: due cards and review statistics."""

import streamlit as st

from streamlit_app.api import api_base_url, get_endpoint, unreachable_alert

with st.skeleton(height=90):
    due = get_endpoint(api_base_url(), "/memory/cards/due")
    stats = get_endpoint(api_base_url(), "/memory/reviews/stats")

if not due["ok"]:
    unreachable_alert(due["error"])
    st.stop()

due_payload = due["data"] or {}
due_items = due_payload.get("items") if isinstance(due_payload, dict) else due_payload
due_count = (
    len(due_items)
    if isinstance(due_items, list)
    else int(due_payload.get("total", 0) if isinstance(due_payload, dict) else 0)
)

st.metric("Cards due now", due_count, border=True)

if stats["ok"]:
    stats_data = stats["data"] or {}
    stat_columns = st.columns(len(stats_data) or 1)
    for column, (label, value) in zip(stat_columns, stats_data.items(), strict=False):
        column.metric(str(label).replace("_", " ").title(), value, border=True)
else:
    st.info("Review statistics are not available from the API yet.")

if isinstance(due_items, list) and due_items:
    cards = [
        {
            "front": card.get("front_md", card.get("front", "—")),
            "status": card.get("status", "—"),
            "due": card.get("fsrs_due", card.get("due", "—")),
        }
        for card in due_items
        if isinstance(card, dict)
    ]
    if cards:
        st.dataframe(cards, hide_index=True, alt="Flashcards due for review today")
