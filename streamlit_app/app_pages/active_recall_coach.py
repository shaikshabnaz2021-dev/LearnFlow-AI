"""Practise due cards and receive scored feedback."""

from hashlib import sha256
from html import escape

import streamlit as st

from streamlit_app.components.api_state import render_empty, render_error
from streamlit_app.learning import LearningError
from streamlit_app.recall import CoachSession, coach_api
from streamlit_app.theme import tokens


def chips(label: str, values: list[str], *, hit: bool) -> None:
    if not values:
        return
    color, background = (
        (tokens.SUCCESS, tokens.SUCCESS_CONTAINER)
        if hit
        else (tokens.ERROR_COLOR, tokens.ERROR_CONTAINER)
    )
    items = " ".join(
        f'<span class="lf-chip" style="background:{background};color:{color};'
        f'white-space:normal;overflow-wrap:anywhere">{escape(point)}</span>'
        for point in values
    )
    st.html(f'<div class="lf-title">{label}</div>{items}')


def submit() -> None:
    st.session_state.coach_pending = True


st.set_page_config(page_title="Active Recall Coach · LearnFlow AI")
client = coach_api()
state = st.session_state
source = (
    client.base,
    client.development,
    sha256((state.get("access_token") or "").encode()).digest(),
)
if state.get("coach_source") != source:
    for key in ("coach_session", "coach_pending", "coach_error", "coach_answer"):
        state.pop(key, None)
    state.coach_source = source

if client.development:
    st.info("Development data · Sample cards use keyword scoring.", icon=":material/code:")
st.caption("Recall the answer in your own words before checking the key points.")
with st.skeleton(height=320):
    try:
        if "coach_session" not in state:
            state.coach_session = CoachSession(client.count())
        session: CoachSession = state.coach_session
        if not session.card:
            session.advance(client)
    except LearningError as error:
        render_error(str(error), "Couldn't load the next card")
        st.button("Try again", icon=":material/refresh:")
        st.stop()

if not session.card:
    if session.number:
        st.subheader("Session complete", anchor=False)
        st.success(f"You practised {session.number} of {session.total} cards.")
    else:
        render_empty("No cards are due right now.")
    if st.button("Refresh queue", icon=":material/refresh:"):
        del state.coach_session
        st.rerun()
    st.stop()

st.html(
    '<div class="lf-card lf-purple-card" style="overflow-wrap:anywhere">'
    f'<span class="lf-chip lf-chip-purple">Card {session.number} of {session.total}</span>'
    f'<div class="lf-headline" style="margin:12px 0 0">{escape(session.card.front)}</div></div>'
)
if session.result:
    result = session.result
    with st.container(border=True):
        st.badge(
            "Correct" if result.correct else "Incorrect", color="green" if result.correct else "red"
        )
        score = round(result.score * 100)
        st.progress(score, text=f"Score · {score}%")
        st.text(result.feedback)
        chips("Key points hit", result.key_points_hit, hit=True)
        chips("Key points missed", result.key_points_missed, hit=False)
    if st.button(
        "Next card" if session.number < session.total else "Finish session",
        icon=":material/arrow_forward:",
        type="primary",
    ):
        session.card = None
        session.result = None
        st.rerun()
else:
    pending = state.pop("coach_pending", False)
    with st.form("coach_response", border=False):
        answer = st.text_area(
            "Your answer",
            height=144,
            max_chars=500,
            required=True,
            key="coach_answer",
            placeholder="Type what you remember…",
        )
        st.form_submit_button(
            "Checking answer…" if pending else "Submit answer",
            type="primary",
            disabled=pending,
            key="coach_submit",
            on_click=submit,
            icon=":material/send:",
        )
        st.caption("Ctrl + Enter to submit")
    if not pending:
        # Native required forms reject blank answers but leave the button enabled.
        # Mirror that constraint immediately, without sending keystrokes to Python.
        st.html(
            """
            <script>
            (() => {
                const input = document.querySelector(".st-key-coach_answer textarea");
                const button = document.querySelector(".st-key-coach_submit button");
                if (!input || !button) return;
                const sync = () => { button.disabled = !input.value.trim(); };
                input.oninput = sync;
                sync();
            })();
            </script>
            """,
            unsafe_allow_javascript=True,
        )
    if pending:
        try:
            session.result = client.evaluate(session.card.id, answer)
        except (LearningError, ValueError) as error:
            state.coach_error = str(error)
        st.rerun()
    if message := state.pop("coach_error", None):
        st.error(f"Couldn't check this answer. {message} Please try again.")
