"""Memory coach page: due cards and review statistics."""

import streamlit as st

from streamlit_app.api import api_base_url, get_endpoint
from streamlit_app.components.api_state import render_request_error

with st.skeleton(height=90):
    due = get_endpoint(api_base_url(), "/memory/cards/due")
    stats = get_endpoint(api_base_url(), "/memory/reviews/stats")

if not due["ok"]:
    render_request_error(due, "Review queue unavailable")
    st.stop()

due_payload = due["data"] or {}
due_items = due_payload.get("items") if isinstance(due_payload, dict) else due_payload
due_count = due_payload.get("total_due") if isinstance(due_payload, dict) else None
if not isinstance(due_count, int):
    due_count = len(due_items) if isinstance(due_items, list) else 0

st.metric("Cards due now", due_count, border=True)

if not stats["ok"]:
    render_request_error(stats, "Review statistics unavailable")
elif isinstance(stats.get("data"), dict):
    with st.grid(3, min_column_width=180):
        for label, value in stats["data"].items():
            st.metric(str(label).replace("_", " ").title(), value, border=True)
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
