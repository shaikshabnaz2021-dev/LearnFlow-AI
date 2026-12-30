"""Today's Learning — the active topic and its session, with a global review queue."""

from __future__ import annotations

from collections import Counter
from html import escape

import streamlit as st

from streamlit_app.components.api_state import render_empty, render_error
from streamlit_app.components.learning_plan import LEARNING_STAGES
from streamlit_app.learning import Activity, LearningAPI, LearningError, Source, Topic, learning_api


def switcher(client: LearningAPI, topic: Topic | None) -> None:
    with st.skeleton(height=80):
        try:
            sources = client.sources()
        except LearningError as error:
            render_error(str(error), "Topic list")
            return
    options = [source for source in sources if not topic or source.id != topic.source_id]
    if not options:
        render_empty(
            "Import another source in the Knowledge Bank to switch topics."
            if topic
            else "No active topic yet. Import a source in the Knowledge Bank to get started."
        )
        st.page_link(
            "app_pages/knowledge_bank.py",
            label="Open Knowledge Bank" if topic else "Import your first source",
            icon=":material/library_books:",
        )
        return

    titles = Counter(source.title for source in options)

    def label(source: Source) -> str:
        if titles[source.title] > 1:
            return f"{source.title} ({str(source.id)[-8:]})"
        return source.title

    with st.form(f"today_switch_{topic.source_id if topic else 0}", border=False):
        selected = st.selectbox(
            "Choose a topic",
            options,
            format_func=label,
            key=f"today_source_{topic.source_id if topic else 0}",
        )
        st.caption("Your progress stays with each topic.")
        if st.form_submit_button("Confirm switch", type="primary") and selected:
            try:
                with st.spinner("Switching topic…"):
                    client.switch(selected)
            except LearningError as error:
                render_error(str(error), "Couldn't switch topic")
            else:
                st.rerun()


def topic_card(client: LearningAPI) -> Topic | None:
    with st.container(border=True, key="today_topic"):
        st.html('<span class="lf-chip lf-chip-primary">Active topic</span>')
        with st.skeleton(height=64):
            try:
                topic = client.topic()
            except LearningError as error:
                if error.status != 404:
                    render_error(str(error))
                    return None
                topic = None
        if topic:
            st.html(f'<div class="lf-display">{escape(topic.topic_name or "Untitled topic")}</div>')
            with st.popover(
                "Switch topic",
                icon=":material/swap_horiz:",
                on_change="rerun",
                key=f"switch_{topic.source_id}",
            ) as menu:
                if menu.open:
                    switcher(client, topic)
        else:
            switcher(client, None)
        return topic


def session_controls(
    client: LearningAPI, items: list[Activity], current: Activity | None
) -> str | None:
    finished = sum(item.status == "completed" for item in items)
    st.progress(
        finished / len(items),
        text=f"Session progress · {finished} of {len(items)} activities complete",
    )
    if not current:
        st.success("All activities for this topic are complete.")
        return None

    stage: str = current.learning_stage
    running = current.status == "in_progress" and current.actual_session_id is not None
    # The plan API has no stage field for general study sessions. Keep the
    # learner's place in this guide separate from server-confirmed completions.
    guided = running and current.stage is None and current.item_type in ("study", "focus")
    stage_key = f"today_guide_{current.actual_session_id}"
    index = st.session_state.get(stage_key, 0)
    if guided:
        stage = LEARNING_STAGES[index][0]
    st.html(
        f'<div class="lf-row"><span class="lf-chip lf-chip-primary">Current stage · {stage}</span></div>'
        f'<div class="lf-headline" style="margin-top:8px">{escape(current.title)}</div>'
    )
    if current.description:
        st.text(current.description)
    if guided:
        st.caption(f"Stage {index + 1} of {len(LEARNING_STAGES)} · {LEARNING_STAGES[index][4]}")
        st.caption("Your place in this guide is saved for this browser session.")
        if index + 1 < len(LEARNING_STAGES) and st.button(
            f"Next stage · {LEARNING_STAGES[index + 1][0]}",
            icon=":material/arrow_forward:",
            key=f"advance_{current.actual_session_id}_{index}",
        ):
            st.session_state[stage_key] = index + 1
            st.rerun()
    try:
        if running:
            if st.button(
                "Complete activity",
                type="primary",
                icon=":material/check:",
                key=f"finish_{current.id}",
            ):
                with st.spinner("Saving progress…"):
                    client.complete(current)
                st.session_state.pop(stage_key, None)
                st.rerun()
        elif st.button(
            "Start session", type="primary", icon=":material/play_arrow:", key=f"start_{current.id}"
        ):
            with st.spinner("Starting session…"):
                client.start(current)
            st.rerun()
    except LearningError as error:
        render_error(str(error), "Session update failed")
    return stage


def activities(client: LearningAPI, topic: Topic | None) -> str | None:
    with st.container(border=True, key="today_activities"):
        st.subheader("Learning activities", anchor=False)
        if not topic:
            render_empty("Activities and session progress appear when a topic is available.")
            return None
        with st.skeleton(height=230):
            try:
                items = client.activities(topic)
            except LearningError as error:
                render_error(str(error), "Activities and session progress")
                return None
        if not items:
            render_empty(
                "No activities planned for this topic today. There's no session to start yet."
            )
            return None

        current = next((item for item in items if item.status == "in_progress"), None)
        current = current or next((item for item in items if item.status == "planned"), None)
        current_stage = session_controls(client, items, current)
        rows = []
        for item in items:
            if item.status == "completed":
                status, color = "Done", "success"
            elif item.status == "in_progress":
                status, color = "In progress", "teal"
            elif item is current:
                status, color = "Current", "primary"
            else:
                status, color = "Planned", "surface"
            label = (
                item.learning_stage
                if item.stage or item.item_type in ("review", "exercise")
                else "Study"
            )
            rows.append(
                '<li style="display:flex;align-items:center;gap:12px;padding:12px 0;'
                'border-top:1px solid var(--lf-outline)">'
                f'<span style="flex:1;min-width:0;overflow-wrap:anywhere"><span class="lf-label-sm">{label}</span>'
                f'<br>{escape(item.title)}</span><span class="lf-chip lf-chip-{color}">{status}</span></li>'
            )
        st.html('<ol style="padding:0;margin:0">' + "".join(rows) + "</ol>")
        return current_stage


def revision(client: LearningAPI) -> None:
    with st.container(border=True, key="today_reviews"):
        st.subheader("Smart Revision", anchor=False)
        with st.skeleton(height=84):
            try:
                due = client.due()
            except LearningError as error:
                render_error(str(error), "Reviews across all topics")
                return
        if due:
            st.html(
                f'<div class="lf-row"><span class="lf-display" style="color:var(--lf-teal);margin:0">{due}</span>'
                f"<span>{'card' if due == 1 else 'cards'} due across all topics</span></div>"
            )
            st.page_link(
                "app_pages/smart_revision.py",
                label="Open review queue",
                icon=":material/arrow_forward:",
            )
        else:
            render_empty("You're caught up. No cards are due across your topics.")


def methods(client: LearningAPI, topic: Topic | None, current_stage: str | None) -> None:
    with st.container(border=True, key="today_methods"):
        st.subheader("Learning methods", anchor=False)
        rows = []
        for index, (name, _, bg, fg, method) in enumerate(LEARNING_STAGES, 1):
            active = current_stage == name
            marker = ' <span class="lf-chip lf-chip-primary">Current</span>' if active else ""
            rows.append(
                '<li class="lf-row" style="margin-bottom:14px;flex-wrap:nowrap">'
                f'<span style="flex:none;background:{bg};color:{fg};width:30px;line-height:30px;'
                f'text-align:center;border-radius:50%">{index}</span>'
                f'<div><strong>{name}</strong>{marker}<br><span style="font-size:14px;'
                f'color:var(--lf-on-surface-variant)">{method}</span></div></li>'
            )
        st.html('<ol style="padding:0;margin:0">' + "".join(rows) + "</ol>")
        if not topic:
            st.caption("Choose a topic for personalized recommendations.")
            return
        with st.skeleton(height=70):
            try:
                recommendations = client.methods()
            except LearningError as error:
                render_error(str(error), "Personalized recommendations")
                return
        if not recommendations:
            render_empty("No personalized recommendations yet.")
        else:
            st.html('<div class="lf-chip lf-chip-purple">Recommended for you</div>')
            for recommendation in recommendations:
                st.html(
                    f'<div class="lf-title">{escape(recommendation.title)}</div>'
                    f'<div style="font-size:14px">{escape(recommendation.reason)}</div>'
                )


st.set_page_config(page_title="Today's Learning · LearnFlow AI")
st.html("""
<style>
.st-key-today_topic, .st-key-today_reviews, .st-key-today_activities, .st-key-today_methods {
    background: var(--lf-surface);
    border-radius: var(--lf-radius);
    box-shadow: var(--lf-shadow);
    overflow-wrap: anywhere;
}
.st-key-today_topic { border-left: 4px solid var(--lf-secondary); }
.st-key-today_reviews { border-left: 4px solid var(--lf-teal); }
</style>
""")
client = learning_api()
if client.development:
    st.info(
        "Development data · Sample topics and progress are limited to this demo.",
        icon=":material/code:",
    )

layout = st.grid(2, min_column_width=320)
with layout.cell():
    active_topic = topic_card(client)
    stage_name = activities(client, active_topic)
with layout.cell():
    revision(client)
    methods(client, active_topic, stage_name)
st.button("Refresh", icon=":material/refresh:", key="today_refresh")
