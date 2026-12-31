"""Study coach page: today's plan items."""

import streamlit as st

from streamlit_app.api import api_base_url, get_endpoint
from streamlit_app.components.api_state import render_error
from streamlit_app.components.learning_plan import plan_items, render_schedule

with st.skeleton(height=280):
    today = get_endpoint(api_base_url(), "/plans/today")

if not today["ok"]:
    render_error(today["error"], "Study plan")
else:
    render_schedule(plan_items(today.get("data")))
