"""AI Study Coach — refresh the topic and its advice together on every rerun."""

from html import escape

import streamlit as st

from streamlit_app import api
from streamlit_app.coach import Advice, Today, coach_api
from streamlit_app.components.api_state import render_empty
from streamlit_app.components.learning_plan import plan_items, render_schedule
from streamlit_app.components.revision_session import mastery_label
from streamlit_app.learning import LearningError

st.set_page_config(page_title="AI Study Coach · LearnFlow AI")
st.html("""
<style>
.st-key-coach_context, .st-key-coach_advice {
    background: var(--lf-surface);
    border-radius: var(--lf-radius);
    box-shadow: var(--lf-shadow);
    overflow-wrap: anywhere;
    container-type: inline-size;
}
.st-key-coach_context { border-left: 4px solid var(--lf-secondary); }
.st-key-coach_advice { border-left: 4px solid var(--lf-tertiary); }
.coach-stats, .coach-stages {
    display: grid;
    gap: var(--lf-space-sm);
    margin: 0;
    padding: 0;
    list-style: none;
}
.coach-stats { grid-template-columns: 1.5fr repeat(3, 1fr); }
.st-key-coach_context ol.coach-stages { grid-template-columns: repeat(5, 1fr); padding: 0; }
.coach-stages li {
    display: grid;
    gap: 2px;
    padding: var(--lf-space-sm);
    border-radius: var(--lf-radius);
    background: var(--lf-surface-container);
    font-size: 14px;
}
.coach-stages [aria-current] {
    background: var(--lf-primary-soft);
    box-shadow: inset 0 0 0 2px var(--lf-secondary);
}
@container (max-width: 660px) {
    .coach-stats { grid-template-columns: repeat(3, 1fr); }
    .coach-stats > :first-child { grid-column: 1 / -1; }
    .st-key-coach_context ol.coach-stages { grid-template-columns: 1fr; gap: 4px; }
    .coach-stages li { grid-template-columns: 1fr 1fr 1.1fr; align-items: center; padding-block: 5px; }
    .coach-stages .lf-label-sm { text-align: right; }
}
</style>
""")


def render_context(today: Today) -> None:
    sessions = today.session_progress
    stats = (
        ("Today", sessions.sessions_today, sessions.minutes_today),
        ("This week", sessions.sessions_this_week, sessions.minutes_this_week),
    )
    totals = "".join(
        f'<div><span class="lf-label-sm">{label}</span>'
        f'<div class="lf-title">{count} {"session" if count == 1 else "sessions"}</div>'
        f'<span class="lf-mono">{minutes} min</span></div>'
        for label, count, minutes in stats
    )
    stages = []
    colors = {"completed": "teal", "in_progress": "primary"}
    for stage in today.stage_progression.stages:
        color = colors.get(stage.status, "surface")
        current = stage.name == today.stage_progression.current_stage
        marker = ' aria-current="step"' if current else ""
        status = stage.status.replace("_", " ").capitalize()
        score = mastery_label(stage.score) if "score" in stage.model_fields_set else ""
        stages.append(
            f"<li{marker}><strong>{stage.name}</strong>"
            f'<span class="lf-chip lf-chip-{color}" style="width:fit-content">{status}</span>'
            f'<span class="lf-label-sm">{score}</span></li>'
        )

    with st.container(border=True, key="coach_context"):
        st.html(
            '<div class="coach-stats"><div><span class="lf-chip lf-chip-primary">Active topic</span>'
            f'<div class="lf-display">{escape(today.active_topic.topic_name or "Untitled topic")}</div></div>'
            f'<div><span class="lf-label-sm">Due reviews</span><div class="lf-title">{today.due_reviews.total_due}</div>'
            f'<span class="lf-label-sm">All topics</span></div>{totals}</div>'
            '<div class="lf-divider"></div>'
            '<div class="lf-title">Stage progress <span class="lf-label-sm">· Across all topics</span></div>'
            f'<ol class="coach-stages">{"".join(stages)}</ol>'
        )


def render_advice(today: Today, advice: Advice) -> None:
    method = escape(advice.recommended_method.replace("_", " ").title())
    minutes = today.total_estimated_minutes
    with st.container(border=True, key="coach_advice"):
        with st.container(
            horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"
        ):
            st.html(
                '<div class="lf-row"><span class="lf-headline" style="margin:0">Your next step</span>'
                f'<span class="lf-chip lf-chip-purple">{method}</span></div>',
                width="content",
            )
            if st.button("Refresh advice", icon=":material/refresh:", key="coach_refresh"):
                st.toast("Advice refreshed", icon=":material/check:")
        st.text(advice.advice)
        with st.grid(3, min_column_width=245) as grid:
            with grid.cell():
                st.markdown(":material/auto_stories: **What to learn**")
                topic = today.active_topic.topic_name or "your topic"
                st.text(
                    f"Pick one key idea from {topic} and explain it without your notes."
                    if advice.recommended_method == "active_recall"
                    else f"Read the notes for {topic} and write down one question to explore."
                )
            with grid.cell():
                st.markdown(":material/style: **What to revise**")
                st.text(
                    "Try each due card from memory before checking the answer."
                    if advice.due_count
                    else "No cards are due. Revisit any points you found difficult."
                )
            with grid.cell():
                st.markdown(":material/timer: **Pace for today**")
                st.text(
                    f"Allow about {minutes} min for today's plan. Take a short break between activities."
                    if minutes
                    else "There's no time estimate yet. Start with one concept, then pause to recap."
                )
        with st.container(horizontal=True):
            if advice.due_count:
                st.page_link(
                    "app_pages/smart_revision.py",
                    label="Open Smart Revision",
                    icon=":material/replay:",
                )
            st.page_link(
                "app_pages/todays_learning.py",
                label="Today's Learning",
                icon=":material/auto_stories:",
            )


client = coach_api()
if client.development:
    st.html(
        '<div class="lf-placeholder" style="color:var(--lf-on-surface)"><strong>Development fixture</strong>'
        " · Synthetic topic, progress and advice.</div>"
    )

# A single slot keeps the previous advice from appearing below a new topic or error.
with st.skeleton(height=440), st.spinner("Loading your study advice…"):
    try:
        context = client.today()
        if context is None:
            render_empty(
                "No active topic yet. Choose a topic in Today's Learning to get study advice."
            )
            st.page_link(
                "app_pages/todays_learning.py",
                label="Choose a topic",
                icon=":material/auto_stories:",
            )
        else:
            recommendation = client.advice(context.active_topic)
            render_context(context)
            render_advice(context, recommendation)
    except LearningError as error:
        st.error(
            f"{error}. Check your connection or try again.", title="Could not load study advice"
        )
        st.button("Try again", icon=":material/refresh:")

# The schedule is independent of advice and can still be available without a topic.
if not client.development:
    st.subheader("Today's study plan")
    with st.skeleton(height=100):
        schedule = api.get_endpoint(api.api_base_url(), "/plans/today")
    if schedule["ok"]:
        render_schedule(plan_items(schedule.get("data")))
    elif schedule.get("status_code") == 403:
        st.warning("Access denied. You do not have permission to view this study plan.")
    else:
        st.caption("Today's study plan is unavailable.")
