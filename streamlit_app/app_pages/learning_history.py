"""A learner's review timeline."""

from math import ceil

import streamlit as st

from streamlit_app.components.api_state import render_empty, render_error
from streamlit_app.history import PAGE_SIZE, Session, history_api
from streamlit_app.learning import LearningError
from streamlit_app.theme import tokens


@st.fragment
def timeline(sessions: list[Session]) -> None:
    with st.container(border=True):
        st.subheader("Session history", icon=":material/history:", anchor=False)
        topics = sorted({s.topic for s in sessions}, key=str.casefold)
        topic = st.selectbox(
            "Topic", [None, *topics], format_func=lambda t: t or "All topics", key="history_topic"
        )
        rows = [s for s in sessions if not topic or s.topic == topic]
        pages = ceil(len(rows) / PAGE_SIZE)
        start = 0
        with st.container(horizontal=True, vertical_alignment="center"):
            if pages > 1:
                page = st.pagination(pages, max_visible_pages=3, key=f"history_page_{topic}")
                start = (page - 1) * PAGE_SIZE
            st.caption(f"{start + 1}-{min(start + PAGE_SIZE, len(rows))} of {len(rows)} sessions")
        st.dataframe(
            [
                {
                    "Date": s.date,
                    "Topic": s.topic,
                    "Duration": f"{s.duration_minutes} min"
                    if s.duration_minutes
                    else "Not recorded",
                    "Score": f"{s.accuracy:.1%}" if s.accuracy is not None else "Not yet assessed",
                    "Cards reviewed": s.cards_reviewed,
                }
                for s in rows[start : start + PAGE_SIZE]
            ],
            hide_index=True,
            height="content",
            alt="Review dates, topics, duration, score and cards reviewed for the selected sessions.",
        )


st.set_page_config(page_title="Learning History · LearnFlow AI")
client = history_api()
if client.development:
    st.info("Development data · These review sessions are fictional.", icon=":material/code:")
st.caption("Track your study streak and see how much you recalled in each session.")
with st.skeleton(height=320):
    try:
        history = client.load()
    except LearningError as error:
        render_error(str(error), "Couldn't load learning history")
        st.button("Try again", icon=":material/refresh:")
        st.stop()

for message in history.errors:
    render_error(message, "Some activity metrics are unavailable")
streak = history.streaks
if streak:
    with st.container(border=True), st.grid(3, min_column_width=195):
        st.metric("Current streak", f"{streak.current_streak} days")
        st.metric("Longest streak", f"{streak.longest_streak} days")
        st.metric(
            "Last active",
            streak.last_active_date.strftime("%d %b %Y") if streak.last_active_date else "Never",
        )
with st.container(border=True):
    st.subheader("Recall over the last 30 days", icon=":material/show_chart:", anchor=False)
    if history.trends:
        st.line_chart(
            history.trend_data(),
            x="Date",
            y="Recall rate (%)",
            x_label="Date",
            y_label="Recall rate (%)",
            color=tokens.TEAL,
            height=230,
            alt="Daily percentage of successful recalls over the last 30 days.",
        )
    else:
        render_empty("No data yet")
if history.sessions:
    timeline(history.sessions)
else:
    render_empty("No sessions yet. Your reviews will appear here after your first session.")
