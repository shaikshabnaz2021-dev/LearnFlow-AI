"""Explore card states, topic mastery and the weakest concepts."""

import pandas as pd
import streamlit as st

from streamlit_app.analytics import analytics_api
from streamlit_app.components.api_state import render_empty, render_error
from streamlit_app.learning import LearningError
from streamlit_app.theme import tokens

st.set_page_config(page_title="Memory Analytics · LearnFlow AI")
client = analytics_api()
if client.development:
    st.info("Development data · Sample topics and cards are fictional.", icon=":material/code:")
st.caption("See where your cards stand and choose a concept to practise.")
if not client.development:
    with st.container(border=True):
        st.subheader("Recall over the last 30 days", anchor=False)
        try:
            with st.spinner("Loading recall trends…"):
                trends = client.trends()
        except LearningError as error:
            render_error(str(error), "Couldn't load recall trends")
            if error.status in (None, 401, 403):
                st.button("Try again", icon=":material/refresh:")
                st.stop()
        else:
            if trends:
                st.line_chart(
                    [
                        {"Date": point.date, "Recall (%)": point.recall_rate * 100}
                        for point in trends
                    ],
                    x="Date",
                    y="Recall (%)",
                    color=tokens.TEAL,
                    height=230,
                    alt="Daily percentage of successful recalls over the last 30 days.",
                )
            else:
                render_empty("No reviews in the last 30 days.")

with st.skeleton(height=340):
    try:
        data = client.load()
    except LearningError as error:
        render_error(str(error), "Couldn't load memory analytics")
        st.button("Try again", icon=":material/refresh:")
        st.stop()

if not data.stats.total:
    render_empty("No cards yet. Add cards to your Memory Vault to see your progress.")
    st.page_link("app_pages/memory_vault.py", label="Open Memory Vault", icon=":material/style:")
    st.stop()

with st.grid(4, min_column_width=160):
    for label, value in data.metrics().items():
        st.metric(label, value, border=True)

layout = st.grid(2, min_column_width=325)
with layout.cell(), st.container(border=True):
    st.subheader("Card states", icon=":material/donut_large:", anchor=False)
    counts = data.stats.distribution()
    st.echarts_chart(
        {
            "animation": False,
            "dataset": {"source": pd.DataFrame(counts.items(), columns=["State", "Cards"])},
            "color": [tokens.SECONDARY, tokens.TERTIARY, tokens.TEAL, tokens.ON_SURFACE_VARIANT],
            "legend": {"bottom": 0, "itemWidth": 12},
            "tooltip": {"trigger": "item"},
            "title": {
                "text": str(data.stats.total),
                "subtext": "cards",
                "left": "center",
                "top": "32%",
                "textStyle": {"fontSize": 26},
            },
            "series": [
                {
                    "type": "pie",
                    "radius": ["47%", "68%"],
                    "center": ["50%", "42%"],
                    "encode": {"itemName": "State", "value": "Cards"},
                    "label": {"show": False},
                    "padAngle": 2,
                }
            ],
        },
        height=276,
        alt=", ".join(f"{n} {s.lower()}" for s, n in counts.items()),
    )

with layout.cell(), st.container(border=True):
    st.subheader("Weak concepts", icon=":material/trending_down:", anchor=False)
    weak = data.weakest()
    if weak:
        st.caption("Mastery by concept · Lowest first")
        for concept in weak:
            percent = round(concept.mastery_score * 100)
            with st.container(gap=None):
                st.text(concept.concept_name)
                with st.container(horizontal=True, vertical_alignment="center"):
                    st.progress(percent, text=f"{percent}%")
                    st.page_link(
                        "app_pages/memory_vault.py",
                        label="Study this",
                        icon=":material/arrow_forward:",
                        icon_position="right",
                        query_params={"concept": str(concept.concept_id)},
                    )
    else:
        render_empty("No assessed concepts below 50% mastery.")

with st.container(border=True):
    st.subheader("Mastery by topic", icon=":material/school:", anchor=False)
    if data.topics:
        st.dataframe(
            [t.row() for t in data.topics],
            hide_index=True,
            height="content",
            placeholder="Not yet assessed",
            column_config={
                "Mastery": st.column_config.ProgressColumn(
                    min_value=0, max_value=100, format="%.0f%%"
                ),
                "Focus": st.column_config.MultiselectColumn(options=["Below 50%"], color="orange"),
            },
            alt="Topic mastery and counts of new, young and mature cards. Topics below 50% are flagged.",
        )
    else:
        render_empty("No topic mastery data yet.")
