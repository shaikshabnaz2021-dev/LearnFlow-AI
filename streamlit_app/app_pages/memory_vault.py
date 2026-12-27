"""Browse memory cards across topics and inspect the evidence for one concept."""

from __future__ import annotations

import re
from collections import Counter
from datetime import UTC, datetime
from html import escape
from math import ceil
from typing import TYPE_CHECKING
from uuid import UUID

import streamlit as st

from streamlit_app.components.api_state import render_empty, render_error
from streamlit_app.components.memory_vault import _strength_color
from streamlit_app.vault import VaultError, matching, ranked, timestamp, vault_api

if TYPE_CHECKING:
    from streamlit_app.vault import Card, Concept, VaultAPI

PAGE = "app_pages/memory_vault.py"
GRADES = {1: "Again", 2: "Hard", 3: "Good", 4: "Easy"}


def label(text: str) -> str:
    """Keep card text literal inside Markdown-capable widget labels."""
    return re.sub(r"([\\*_<>\[\]~$:])", r"\\\1", " ".join(text.split()))


def date(value: datetime) -> str:
    return (
        value.replace(tzinfo=value.tzinfo or UTC).astimezone(UTC).strftime("%d %b %Y · %H:%M UTC")
    )


def concept_link(concept_id: UUID, title: str) -> None:
    st.page_link(
        PAGE,
        label=label(title),
        icon=":material/arrow_forward:",
        icon_position="right",
        query_params={"concept": str(concept_id)},
        help="View concept, cards and review history",
    )


def bar(score: float) -> None:
    pct = score * 100
    st.html(
        f'<div class="lf-row"><div class="lf-progress-container" style="flex:1" aria-hidden="true">'
        f'<div class="lf-progress-fill {_strength_color(score)}" style="width:{pct}%"></div></div>'
        f'<span class="lf-mono">{pct:.0f}% mastery</span></div>'
    )


def page_items[T](items: list[T], key: str, size: int = 10) -> list[T]:
    if len(items) <= size:
        return items
    page = st.pagination(ceil(len(items) / size), max_visible_pages=3, key=key)
    return items[(page - 1) * size : page * size]


def card_list(cards: list[Card], concepts: dict[UUID, Concept], *, drill: bool = False) -> None:
    if not cards:
        render_empty("This concept has no cards yet." if drill else "No cards match these filters.")
        return
    for card in page_items(cards, "vault_related_page" if drill else "vault_cards_page"):
        status = label(card.status.capitalize())
        question = label(card.front_md[:110]) + ("…" if len(card.front_md) > 110 else "")
        with st.expander(
            f"**{question}** · {status}", key=f"vault_card_{card.id}", on_change="rerun"
        ) as detail:
            if not detail.open:
                continue
            st.html('<span class="lf-chip lf-chip-purple">Front</span>')
            st.markdown(card.front_md)
            st.html('<span class="lf-chip lf-chip-teal">Back</span>')
            st.markdown(card.back_md)
            st.caption(
                f"Review state · {status} · {card.fsrs_reps} review{'s' if card.fsrs_reps != 1 else ''}"
                f" · {card.fsrs_lapses} lapse{'s' if card.fsrs_lapses != 1 else ''}"
            )
            if card.status not in ("suspended", "buried"):
                st.caption(f"Due · {date(card.fsrs_due)}")
            if not drill:
                if card.concept_id is None:
                    st.caption("No source concept linked")
                else:
                    concept = concepts.get(card.concept_id)
                    name = concept.name if concept else str(card.concept_id)
                    concept_link(card.concept_id, f"Source concept · {name}")


def clear_filters() -> None:
    st.session_state.vault_search = ""
    st.session_state.vault_state = ""


@st.fragment
def browser(cards: list[Card], concepts: dict[UUID, Concept]) -> None:
    st.subheader("Memory cards", anchor=False, icon=":material/style:")
    if not cards:
        render_empty("Your vault has no cards yet. Cards from all topics will appear here.")
        return
    with st.grid(2, min_column_width=175):
        query = st.text_input(
            "Search cards",
            type="search",
            placeholder="Front, back or concept",
            key="vault_search",
            live="300ms",
            persist_state="page",
        )
        state = st.selectbox(
            "Review state",
            ["", *sorted({c.status for c in cards})],
            format_func=lambda s: s.capitalize() if s else "All states",
            key="vault_state",
            persist_state="page",
        )
    results = matching(cards, concepts, query, state)
    with st.container(horizontal=True, vertical_alignment="center"):
        st.caption(f"{len(results)} of {len(cards)} {'cards' if len(cards) != 1 else 'card'}")
        if query or state:
            st.button("Clear filters", on_click=clear_filters, type="tertiary")
    card_list(results, concepts)


@st.fragment
def weaknesses(client: VaultAPI, concepts: dict[UUID, Concept]) -> None:
    st.subheader("Weak concepts", icon=":material/trending_down:", anchor=False)
    st.caption("Below 50% mastery, weakest first. Select a concept to see its reviews.")
    with st.skeleton(height=190):
        try:
            weak = ranked(client.weak())
        except VaultError as error:
            render_error(str(error), "Weak concepts")
        else:
            if not weak:
                render_empty("No assessed concepts below 50% mastery.")
            for item in page_items(weak, "vault_weak_page"):
                with st.container(gap=None):
                    concept_link(item.concept_id, item.concept_name)
                    if item.mastery_score is not None:
                        bar(item.mastery_score)
    if concepts:
        st.divider()
        counts = Counter(c.name for c in concepts.values())

        def choice(key: UUID) -> str:
            name = concepts[key].name
            return f"{name} ({str(key)[-8:]})" if counts[name] > 1 else name

        selected = st.selectbox(
            "Explore any concept",
            sorted(concepts, key=lambda k: concepts[k].name.casefold()),
            format_func=choice,
            index=None,
            placeholder="Search concepts",
            key="vault_explore",
        )
        if selected:
            concept_link(selected, f"View mastery · {choice(selected)}")


@st.fragment
def history(client: VaultAPI, cards: list[Card]) -> None:
    st.subheader("Review history", icon=":material/history:", anchor=False)
    if not cards:
        render_empty("No reviews for this concept yet.")
        return
    by_id = {card.id: card for card in cards}
    with st.skeleton(height=180):
        try:
            logs = [r for r in client.reviews() if r.card_id in by_id]
        except VaultError as error:
            render_error(str(error), "Review history")
            return
        if not logs:
            render_empty("No reviews for this concept yet.")
            return
        logs.sort(key=lambda r: timestamp(r.reviewed_at), reverse=True)
        for review in page_items(logs, "vault_history_page"):
            st.html(
                '<div class="lf-row">'
                f'<span class="lf-chip lf-chip-purple">{GRADES[review.rating]}</span>'
                f'<span class="lf-label-sm">{date(review.reviewed_at)}</span></div>'
                f'<div class="lf-title">{escape(by_id[review.card_id].front_md)}</div>'
            )


def drill_down(
    client: VaultAPI, concept_id: UUID, concepts: dict[UUID, Concept], cards: list[Card]
) -> None:
    st.page_link(PAGE, label="Back to all cards", icon=":material/arrow_back:", query_params={})
    concept = concepts.get(concept_id)
    related = [card for card in cards if card.concept_id == concept_id]
    with st.container(border=True, key="vault_mastery"):
        st.html('<span class="lf-chip lf-chip-purple">Concept mastery</span>')
        if concept:
            st.subheader(label(concept.name), anchor=False)
            if concept.definition:
                st.text(concept.definition)
        with st.skeleton(height=56):
            try:
                snapshot = client.mastery(concept_id)
            except VaultError as error:
                render_error(str(error), "Concept mastery")
            else:
                if not concept and snapshot:
                    st.subheader(label(snapshot.concept_name), anchor=False)
                if snapshot is None or snapshot.mastery_score is None:
                    st.write("Not yet assessed")
                else:
                    bar(snapshot.mastery_score)
    layout = st.grid(2, min_column_width=320)
    with layout.cell(), st.container(border=True, key="vault_related"):
        st.subheader(f"Concept cards ({len(related)})", anchor=False)
        card_list(related, concepts, drill=True)
    with layout.cell(), st.container(border=True, key="vault_history"):
        history(client, related)


st.set_page_config(page_title="Memory Vault · LearnFlow AI", initial_sidebar_state="auto")
st.html("""
<style>
.st-key-vault_browser, .st-key-vault_weak, .st-key-vault_mastery,
.st-key-vault_related, .st-key-vault_history {
    background: var(--lf-surface);
    border-radius: var(--lf-radius);
    box-shadow: var(--lf-shadow);
    overflow-wrap: anywhere;
}
.st-key-vault_weak, .st-key-vault_mastery { border-left: 4px solid var(--lf-tertiary); }
</style>
""")
client = vault_api()
if client.development:
    st.info(
        "Development data · These sample cards and reviews are fictional.", icon=":material/code:"
    )

with st.container(horizontal=True, vertical_alignment="center"):
    st.caption("Browse cards and check your recall across all topics.")
    st.button("Refresh", icon=":material/refresh:", key="vault_refresh")

with st.skeleton(height=310):
    try:
        cards = client.cards()
    except VaultError as error:
        render_error(str(error), "Memory cards")
        st.stop()
    try:
        concepts = {c.id: c for c in client.concepts()}
    except VaultError as error:
        render_error(str(error), "Concept names")
        concepts = {}

if "concept" in st.query_params:
    try:
        target = UUID(st.query_params["concept"])
    except ValueError:
        st.error("Invalid concept link.")
        st.page_link(PAGE, label="Back to all cards", query_params={})
    else:
        drill_down(client, target, concepts, cards)
else:
    layout = st.grid(2, min_column_width=320)
    with layout.cell(), st.container(border=True, key="vault_browser"):
        browser(cards, concepts)
    with layout.cell(), st.container(border=True, key="vault_weak"):
        weaknesses(client, concepts)
