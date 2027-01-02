"""Reusable concept viewer component.

Renders a concept card (name, confidence bar, definition, examples, related
concepts), a mastery card, and source-provenance list.  Used by both
``app_pages/knowledge_bank.py`` and ``app_pages/concepts.py``.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from streamlit_app.api import api_base_url, missing_resource
from streamlit_app.api_fixture_layer import (
    get_or_fixture,
    is_fixture_response,
    render_fixture_banner,
)
from streamlit_app.components.api_state import render_empty, render_error, render_request_error


def _get_endpoint(base_url: str, path: str) -> dict[str, Any]:
    from streamlit_app.api import get_endpoint

    return get_or_fixture(base_url, path, get_endpoint_fn=get_endpoint)


def _mastery_color(score: float) -> str:
    if score >= 0.75:
        return "lf-progress-green"
    if score >= 0.4:
        return "lf-progress-amber"
    return "lf-progress-red"


def render_concept_card(
    concept: dict[str, Any], *, expanded: bool = False, key_prefix: str = ""
) -> None:
    """Render a single concept card with optional detail expansion."""
    concept_id = concept.get("id", "")
    name = concept.get("name") or "Unknown concept"
    definition = concept.get("definition") or ""
    description = concept.get("description") or ""
    aliases: list[str] = concept.get("aliases") or []
    relationships: dict[str, str] = concept.get("relationships") or {}
    mastery_score = concept.get("mastery_score")

    col_name, col_score = st.columns([7, 2])
    with col_name:
        st.markdown(f"**{name}**")
        if aliases:
            alias_chips = " ".join(
                f'<span class="lf-chip lf-chip-surface">{a}</span>' for a in aliases
            )
            st.markdown(alias_chips, unsafe_allow_html=True)
    with col_score:
        if type(mastery_score) not in (int, float) or not 0 <= mastery_score <= 1:
            st.caption("Not yet assessed")
        else:
            score_pct = round(mastery_score * 100)
            bar_class = _mastery_color(mastery_score)
            st.markdown(
                f"""
                <div class="lf-progress-container" title="Mastery: {score_pct}%">
                    <div class="lf-progress-fill {bar_class}" style="width:{score_pct}%"></div>
                </div>
                <div class="lf-label-sm" style="text-align:right;">{score_pct}% mastery</div>
                """,
                unsafe_allow_html=True,
            )

    if definition:
        st.caption(definition)

    # Detail expander
    detail_key = f"{key_prefix}detail_{concept_id}"
    if st.button("View detail", key=f"{key_prefix}btn_{concept_id}"):
        st.session_state[detail_key] = not st.session_state.get(detail_key, False)

    if st.session_state.get(detail_key) and concept_id:
        _render_concept_detail(concept_id, concept, key_prefix=f"{key_prefix}detail_{concept_id}_")


def _render_concept_detail(
    concept_id: str, base_concept: dict[str, Any], *, key_prefix: str
) -> None:
    """Render detailed view: description, relationships, mastery card, sources."""
    base = api_base_url()

    description = base_concept.get("description") or ""
    relationships: dict[str, str] = base_concept.get("relationships") or {}

    with st.container(border=True):
        if description:
            st.markdown(description)

        # Relationships
        if isinstance(relationships, dict) and relationships:
            st.markdown("**Related concepts**")
            for related_id, rel_type in relationships.items():
                st.markdown(
                    f'<span class="lf-chip lf-chip-teal">{rel_type}</span> '
                    f"<code>{related_id[:8]}…</code>",
                    unsafe_allow_html=True,
                )

        # Mastery card
        st.markdown("---")
        st.markdown("**Mastery**")
        with st.spinner("Loading mastery…"):
            mastery_result = _get_endpoint(base, f"/concepts/{concept_id}/mastery")
        if is_fixture_response(mastery_result):
            render_fixture_banner()
        _render_mastery_card(mastery_result, concept_id)

        # Sources provenance
        st.markdown("---")
        st.markdown("**Source provenance**")
        with st.spinner("Loading sources…"):
            sources_result = _get_endpoint(base, f"/concepts/{concept_id}/sources")
        if is_fixture_response(sources_result) and not is_fixture_response(mastery_result):
            render_fixture_banner()
        _render_concept_sources(sources_result)


def _render_mastery_card(result: dict[str, Any], concept_id: str) -> None:
    if not result["ok"]:
        if missing_resource(result, "Mastery data", concept_id):
            st.info("No mastery data yet — start reviewing this concept to build your score.")
        else:
            render_request_error(result, "Could not load mastery")
        return

    data = result.get("data")
    if not isinstance(data, dict):
        render_error("Invalid response", "Could not load mastery")
        return
    score = data.get("mastery_score")
    total = data.get("total_reviews", 0)
    successful = data.get("successful_reviews", 0)
    last_reviewed = data.get("last_reviewed") or ""
    trend = data.get("trend")

    col1, col2, col3 = st.columns(3)
    if type(score) in (int, float) and 0 <= score <= 1:
        col1.metric("Mastery score", f"{score:.0%}")
    else:
        col1.write("Not yet assessed")
    col2.metric("Reviews", f"{successful}/{total}")
    if last_reviewed:
        col3.metric("Last reviewed", last_reviewed[:10])
    if trend:
        st.caption(f"Trend: {trend}")


def _render_concept_sources(result: dict[str, Any]) -> None:
    if not result["ok"]:
        render_request_error(result, "Could not load source citations")
        return

    data = result["data"] or {}
    citations = data.get("source_citations") if isinstance(data, dict) else None
    if not isinstance(citations, list):
        render_request_error(result, "Invalid source citations")
        return
    if not citations:
        render_empty("No source citations for this concept yet.")
        return

    for citation in citations:
        if not isinstance(citation, dict):
            continue
        source_title = citation.get("source_title") or "Unknown source"
        relevance = float(citation.get("relevance") or 0.0)
        preview = citation.get("content_preview") or ""

        col_title, col_rel = st.columns([7, 2])
        col_title.markdown(f"**{source_title}**")
        col_rel.markdown(
            f'<span class="lf-chip lf-chip-primary">{int(relevance * 100)}% relevance</span>',
            unsafe_allow_html=True,
        )
        if preview:
            st.caption(preview[:200] + ("…" if len(preview) > 200 else ""))
        st.divider()


def render_concepts_list(
    source_id: str | None = None, *, key_prefix: str = "", show_count: bool = False
) -> None:
    """Render a paginated list of concepts, optionally filtered by source."""
    base = api_base_url()

    path = f"/sources/{source_id}/concepts" if source_id else "/concepts"

    with st.spinner("Loading concepts…"):
        result = _get_endpoint(base, path)

    if is_fixture_response(result):
        render_fixture_banner()

    if not result["ok"]:
        render_request_error(result, "Could not load concepts")
        return

    payload = result["data"]
    items = payload.get("items") if isinstance(payload, dict) else payload
    if not isinstance(items, list) or any(
        not isinstance(item, dict) or not item.get("id") for item in items
    ):
        render_request_error(result, "Invalid concept list")
        return
    if show_count:
        more = isinstance(payload, dict) and (payload.get("pagination") or {}).get("has_more")
        st.markdown(
            f'<span class="lf-badge-numeric">{len(items)}</span> concept{"s" if len(items) != 1 else ""} {"shown" if more else "extracted"}',
            unsafe_allow_html=True,
        )
    if not items:
        render_empty("No concepts yet. Generate concepts from a source in the Knowledge Bank.")
        return

    for concept in items:
        if not isinstance(concept, dict) or not concept.get("id"):
            continue
        with st.container(border=True):
            render_concept_card(
                concept,
                key_prefix=f"{key_prefix}concept_{concept.get('id', '')}_",
            )
        st.divider()
