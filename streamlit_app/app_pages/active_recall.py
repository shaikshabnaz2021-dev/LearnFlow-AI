"""Active Recall Coach — one prompt at a time, with immediate feedback."""

from __future__ import annotations

from collections import Counter
from hashlib import sha256
from html import escape

import streamlit as st

from streamlit_app.components.api_state import render_empty, render_error
from streamlit_app.learning import LearningError
from streamlit_app.recall import Prompt, RecallAPI, RecallSession, mastery_label, recall_api


def progress(session: RecallSession) -> None:
    total = len(session.prompts)
    answered = len(session.results)
    st.progress(
        answered / total,
        text=f"Session progress · {answered} answered · {session.remaining} remaining",
    )
    st.markdown(f"**Score** · {session.score}")
    st.caption("Correct earns 1 point. Partial earns ½ point.")


def queue(session: RecallSession) -> None:
    st.subheader("Practice queue", anchor=False)
    st.caption("Weakest first · Unassessed concepts come last.")
    rows = []
    for i, prompt in enumerate(session.prompts):
        title = prompt.mastery.concept_name or prompt.card.front_md
        if i < len(session.results):
            result = session.results[i]
            label = result.verdict.capitalize()
            color = "success" if result.verdict == "correct" else "surface"
            score = result.mastery_score
        else:
            active = prompt is session.current
            label, color = ("Current", "purple") if active else ("Queued", "surface")
            score = prompt.mastery.mastery_score
        rows.append(
            '<li class="lf-row" style="flex-wrap:nowrap;padding:12px 0;'
            'border-top:1px solid var(--lf-outline)">'
            f'<span class="lf-mono">{i + 1:02}</span>'
            f'<span style="flex:1;min-width:0">{escape(title)}<br>'
            f'<span class="lf-label-sm">Mastery · {mastery_label(score)}</span></span>'
            f'<span class="lf-chip lf-chip-{color}">{label}</span></li>'
        )
    st.html('<ol style="padding:0;margin:0">' + "".join(rows) + "</ol>")


def practice(client: RecallAPI, session: RecallSession, prompt: Prompt) -> None:
    index = len(session.results) + (session.answer is None)
    st.html(f'<div class="lf-chip lf-chip-purple">Prompt {index} of {len(session.prompts)}</div>')
    st.html(f'<div class="lf-display">{escape(prompt.card.front_md)}</div>')
    if session.answer is None:
        with st.form(f"recall_form_{prompt.card.id}", border=False):
            answer = st.text_area(
                "Your answer",
                placeholder="Explain it from memory in your own words…",
                height=170,
                max_chars=10000,
                key=f"recall_answer_{prompt.card.id}",
            )
            submitted = st.form_submit_button(
                "Submit answer", icon=":material/send:", type="primary"
            )
        if submitted:
            if not answer.strip():
                st.warning("Write an answer before submitting.")
                return
            try:
                with st.spinner("Checking your answer…"):
                    session.submit(client, answer)
            except LearningError as error:
                render_error(str(error), "Couldn't evaluate your answer. You can submit it again.")
            else:
                st.rerun()
        return

    result = session.results[-1]
    if result.verdict == "unevaluable":
        st.info("We couldn't score this answer. It won't count toward your session score.")
    elif result.verdict == "correct":
        st.success("Correct", icon=":material/check_circle:")
    elif result.verdict == "partial":
        st.warning("Partial", icon=":material/contrast:")
    else:
        st.error("Incorrect", icon=":material/cancel:")
    st.markdown("**Your answer**")
    st.text(session.answer)
    st.markdown("**Reference answer**")
    st.text(prompt.card.back_md)
    before = mastery_label(prompt.mastery.mastery_score)
    after = mastery_label(result.mastery_score)
    st.html(
        '<div class="lf-card lf-teal-card" style="margin:0">'
        f'<div class="lf-title">Mastery after practice · {after}</div>'
        f'<span class="lf-label-sm">Before this prompt · {before}</span></div>'
    )
    label = "Next prompt" if session.remaining else "View summary"
    if st.button(label, icon=":material/arrow_forward:", type="primary", key=f"next_{index}"):
        session.answer = None
        st.rerun()


def summary(session: RecallSession) -> None:
    st.subheader("Session complete", anchor=False)
    counts = Counter(r.verdict for r in session.results)
    st.write(
        f"{counts['correct']} correct · {counts['partial']} partial · "
        f"{counts['incorrect']} incorrect · {counts['unevaluable']} unscored"
    )
    progress(session)
    if st.button("Practise again", type="primary", icon=":material/replay:"):
        del st.session_state.recall_session
        st.rerun()


st.set_page_config(page_title="Active Recall Coach · LearnFlow AI")
st.html("""
<style>
.st-key-recall_practice, .st-key-recall_progress {
    background: var(--lf-surface);
    border-radius: var(--lf-radius);
    box-shadow: var(--lf-shadow);
    overflow-wrap: anywhere;
}
.st-key-recall_practice { border-left: 4px solid var(--lf-tertiary); }
.st-key-recall_progress { border-left: 4px solid var(--lf-teal); }
</style>
""")
client = recall_api()
if client.development:
    st.info(
        "Development data · Demo scoring uses keywords. Progress stays in this session.",
        icon=":material/code:",
    )

# Drop prior prompts and answers on a source, API base or learner change.
token = st.session_state.get("access_token") or ""
source = (client.development, client.base, sha256(token.encode()).digest())
if st.session_state.get("recall_source") != source:
    st.session_state.pop("recall_session", None)
    st.session_state.recall_source = source

with st.skeleton(height=340):
    if "recall_session" not in st.session_state:
        try:
            st.session_state.recall_session = RecallSession(client.queue())
        except LearningError as error:
            render_error(str(error), "Couldn't load your practice queue")
            st.button("Try again", icon=":material/refresh:")
            st.stop()

    session: RecallSession = st.session_state.recall_session
    if not session.prompts:
        render_empty(
            "No concepts with cards yet. Add a memory card to a concept to start practising."
        )
        st.page_link("app_pages/concepts.py", label="Open concepts", icon=":material/lightbulb:")
        if st.button("Refresh queue", icon=":material/refresh:"):
            del st.session_state.recall_session
            st.rerun()
    else:
        layout = st.grid(2, min_column_width=340)
        with layout.cell(), st.container(border=True, key="recall_practice"):
            if session.current:
                practice(client, session, session.current)
                st.divider()
                progress(session)
            else:
                summary(session)
        with layout.cell(), st.container(border=True, key="recall_progress"):
            queue(session)
