"""Flashcard, queue, and results for the Smart Revision page."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
from html import escape
from statistics import mean
from typing import TYPE_CHECKING

import streamlit as st

from streamlit_app.components.api_state import render_empty
from streamlit_app.revision import RATINGS, RevisionError

if TYPE_CHECKING:
    from streamlit_app.revision import RevisionSession


def mastery_label(score: float | None) -> str:
    return "Not yet assessed" if score is None else f"{score:.0%}"


def overdue(due: datetime) -> str:
    delay = datetime.now(UTC) - due
    if delay.days > 0:
        return f"{delay.days}d overdue"
    hours = delay.seconds // 3600
    return f"{hours}h overdue" if hours and delay.days == 0 else "Due now"


def _progress(batch: RevisionSession) -> None:
    done, left = len(batch.reviewed), len(batch.queue)
    percent = 100 * done / (done + left) if done + left else 0
    due = "Due count unavailable" if batch.total is None else f"{batch.total} due across all topics"
    st.html(
        f"""
        <div class="lf-row" style="justify-content:space-between">
          <span class="lf-title">{done} reviewed &nbsp; · &nbsp; {left} remaining</span>
          <span class="lf-chip lf-chip-teal">{due}</span>
        </div>
        <div class="lf-progress-container" style="background:var(--lf-outline)"
             role="progressbar" aria-label="Session progress" aria-valuenow="{percent:.0f}">
          <div class="lf-progress-fill" style="width:{percent}%;background:var(--lf-teal)"></div>
        </div>
        """
    )


def _queue(batch: RevisionSession) -> None:
    with st.card("Due queue", icon=":material/layers:", caption="Most overdue first"):
        for number, card in enumerate(batch.queue, start=1):
            mark = "teal" if number == 1 else "surface"
            label = "Current" if number == 1 else f"Card {number + len(batch.reviewed)}"
            st.html(
                f'<div class="lf-row"><span class="lf-chip lf-chip-{mark}">{label}</span>'
                f'<span class="lf-label-sm">{overdue(card.fsrs_due)}</span></div>'
                f'<div style="margin-top:var(--lf-space-sm);overflow-wrap:anywhere">'
                f"{escape(card.front_md)}</div>"
            )
            if number < len(batch.queue):
                st.divider(gap="xsmall")


def _flashcard(batch: RevisionSession) -> None:
    card = batch.queue[0]
    position = len(batch.reviewed) + 1
    side = "Answer" if batch.revealed else "Question"
    mastery = ""
    if "mastery_score" in card.model_fields_set:
        mastery = (
            f'<span class="lf-label-sm">Mastery &nbsp; {mastery_label(card.mastery_score)}</span>'
        )
    with st.container(border=True):
        st.html(
            '<div class="lf-row" style="justify-content:space-between">'
            f'<span class="lf-chip lf-chip-teal">{side} &nbsp; · &nbsp; Card {position}</span>'
            f"{mastery}</div>"
        )
        with st.container(horizontal_alignment="center", gap="small"):
            st.space("small")
            if batch.revealed:
                st.caption(card.front_md, text_alignment="center")
                st.markdown(card.back_md, text_alignment="center")
            else:
                st.subheader(card.front_md, anchor=False, text_alignment="center")
                st.caption("Recall the answer before you flip.", text_alignment="center")
            st.space("small")
            st.button(
                "Show question" if batch.revealed else "Reveal answer",
                icon=":material/flip:",
                type="tertiary" if batch.revealed else "primary",
                key=f"revision_flip_{card.id}",
                on_click=batch.flip,
                shortcut="F",
                size="large",
            )
        if batch.revealed:
            st.markdown("**How well did you remember?**")
            selected = None
            with st.grid(4, min_column_width=104, gap="xsmall"):
                for rating, label in enumerate(RATINGS, 1):
                    if st.button(
                        label,
                        key=f"revision_{card.id}_{rating}",
                        width="stretch",
                        size="large",
                    ):
                        selected = rating
            if selected is not None:
                try:
                    with st.spinner("Saving review…"):
                        batch.submit(selected)
                except RevisionError as error:
                    st.error(
                        f"{error}. Your progress is unchanged. Refresh before retrying if unsure.",
                        title="Review could not be confirmed",
                    )
                else:
                    st.rerun()


def _history(batch: RevisionSession) -> None:
    with st.expander("Review details", icon=":material/history:"):
        for item in reversed(batch.reviewed):
            st.markdown(item.prompt)
            st.caption(
                f"{RATINGS[item.rating - 1]} · Next review {item.next_due:%d %b %Y, %H:%M} UTC"
            )


def _summary(batch: RevisionSession) -> None:
    st.subheader("Session summary", icon=":material/check_circle:", anchor=False)
    with st.grid(2, min_column_width=125):
        st.metric("Cards reviewed", len(batch.reviewed), border=True)
        average = mean(item.rating for item in batch.reviewed)
        st.metric("Average rating", f"{average:.2f} / 4", border=True)
    with st.card("Estimated next reviews", icon=":material/calendar_month:", caption="By UTC date"):
        dates = Counter(item.next_due.date() for item in batch.reviewed)
        for date, count in sorted(dates.items()):
            noun = "card" if count == 1 else "cards"
            st.progress(count / len(batch.reviewed), text=f"{date:%d %b %Y} · {count} {noun}")
    _history(batch)


def render_session(batch: RevisionSession) -> None:
    if batch.total is None and not batch.queue and not batch.reviewed:
        return
    _progress(batch)
    if batch.reviewed:
        last = batch.reviewed[-1]
        st.caption(
            f":material/check_circle: Card {len(batch.reviewed)} · {RATINGS[last.rating - 1]}"
            f" · Next review {last.next_due:%d %b %Y, %H:%M} UTC"
        )
    if batch.queue:
        layout = st.grid(3, min_column_width=250, gap="medium")
        with layout.cell(column_span=2):
            _flashcard(batch)
            if batch.reviewed:
                _history(batch)
        with layout.cell():
            _queue(batch)
        return

    if batch.reviewed:
        _summary(batch)
    elif batch.total == 0:
        render_empty("No cards due right now. Your next reviews will appear here when due.")
    if batch.total is None:
        # The page offers a single count retry, preserving confirmed reviews.
        return
    label = "Review next batch" if batch.total else "Check for due cards"
    if batch.client.development and batch.reviewed:
        label = "Restart sample session"
    if st.button(label, icon=":material/refresh:"):
        del st.session_state.revision_batch
        st.rerun()
