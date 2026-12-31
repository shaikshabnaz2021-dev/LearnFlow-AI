"""Reusable Q&A interface component.

Renders the POST /ask form with question input, optional source filter,
and answer output including citation chips.  Handles insufficient_evidence
(friendly notice), 429 (quota), and 503 (provider down) distinctly.

Used by ``app_pages/qa.py``.
"""

from __future__ import annotations

from collections import Counter
from hashlib import sha256
from html import escape
from typing import Any

import streamlit as st

from streamlit_app import api
from streamlit_app.api_fixture_layer import (
    is_fixture_response,
    post_or_fixture,
    render_fixture_banner,
)
from streamlit_app.components.api_state import render_request_error


def render_qa_interface(*, key_prefix: str = "") -> None:
    """Render the full Q&A interface: source picker, question form, answer output."""
    base = api.api_base_url()

    # --- Source filter (optional multi-select) ---
    with st.spinner("Loading sources for filter…"):
        sources_result = api.get_endpoint(base, "/sources")
    titles: dict[str, str] = {}
    if sources_result["ok"]:
        data = sources_result["data"]
        items = data.get("items") if isinstance(data, dict) else data
        if isinstance(items, list):
            titles = {
                source["id"]: source.get("title") or source["id"]
                for source in items
                if isinstance(source, dict) and source.get("id")
            }

    selected_ids: list[str] = []
    if titles:
        counts = Counter(titles.values())
        labels = {
            sid: f"{title} ({sid[-8:]})" if counts[title] > 1 else title
            for sid, title in titles.items()
        }
        # Some imported IDs share a suffix. Keep their displayed labels distinct too.
        collisions = Counter(labels.values())
        for sid, label in labels.items():
            if collisions[label] > 1:
                labels[sid] = f"{titles[sid]} ({sid})"
        selected_ids = st.multiselect(
            "Filter to specific sources (optional)",
            options=list(labels),
            format_func=labels.__getitem__,
            key=f"{key_prefix}source_filter",
            help="Leave empty to search all your sources.",
        )
    elif sources_result["ok"]:
        st.caption("No sources available for filtering. Import and process sources first.")
    else:
        render_request_error(sources_result, "Source filters unavailable")

    # --- Question form ---
    with st.form(key=f"{key_prefix}qa_form"):
        question = st.text_area(
            "Your question",
            placeholder="What is supervised learning?",
            height=100,
            max_chars=2000,
            key=f"{key_prefix}question",
        )
        submitted = st.form_submit_button("Ask", type="primary")

    answer_key = f"{key_prefix}answer"
    scope = (base, sha256((st.session_state.get("access_token") or "").encode()).digest())
    if submitted and question.strip():
        st.session_state.pop(answer_key, None)
        payload: dict[str, Any] = {"question": question.strip(), "k": 10}
        if selected_ids:
            payload["source_ids"] = selected_ids
        with st.spinner("Thinking…"):
            result = post_or_fixture(
                base,
                "/ask",
                payload,
                post_endpoint_fn=api.post_endpoint,
                fixture_override="POST-ask-success.json",
            )
        if not result["ok"]:
            _handle_ask_error(result)
            return
        st.session_state[answer_key] = (scope, result)
    elif submitted:
        st.warning("Please enter a question.")

    saved = st.session_state.get(answer_key)
    if not saved or saved[0] != scope:
        st.session_state.pop(answer_key, None)
        return
    if st.button("Clear answer", key=f"{key_prefix}clear_answer"):
        st.session_state.pop(answer_key)
        st.rerun()
    result = saved[1]
    if is_fixture_response(result):
        render_fixture_banner()
    if isinstance(result.get("data"), dict):
        _render_answer(result["data"])
    else:
        st.error("The service returned an invalid answer. Please try again.")


def _handle_ask_error(result: dict[str, Any]) -> None:
    """Render user-friendly error messages for /ask-specific error codes."""
    status = result.get("status_code")
    data = result.get("problem") or result.get("data") or {}
    error_code = data.get("error_code") if isinstance(data, dict) else None
    retry_after = data.get("retry_after") if isinstance(data, dict) else None

    if type(retry_after) is not int or retry_after < 0:
        retry_after = None

    if status == 429 or error_code == "QUOTA_EXHAUSTED":
        detail = (
            data.get("detail", "Daily AI generation quota exhausted.")
            if isinstance(data, dict)
            else "Quota exhausted."
        )
        msg = f"**Quota reached.** {detail}"
        if retry_after:
            msg += f"\n\nYou can try again in **{retry_after // 3600:.0f}h {(retry_after % 3600) // 60:.0f}m**."
        st.warning(msg, icon="⏳")
        return

    if status == 503 or error_code == "PROVIDER_UNAVAILABLE":
        detail = (
            data.get("detail", "AI provider temporarily unavailable.")
            if isinstance(data, dict)
            else "Provider down."
        )
        msg = f"**AI provider unavailable.** {detail}"
        if retry_after:
            msg += f"\n\nPlease try again in **{retry_after}s**."
        st.error(msg, icon="🔌")
        return

    render_request_error(result, "Could not get an answer")


def _render_answer(data: dict[str, Any]) -> None:
    """Render the answer text and citation chips."""
    insufficient = data.get("insufficient_evidence", False)
    answer = data.get("answer") or ""
    citations: list[dict[str, Any]] = data.get("citations") or []
    model_profile = data.get("model_profile") or ""
    retrieved_count = data.get("retrieved_chunk_count", 0)

    if insufficient:
        st.info(
            "**Not enough information found.**\n\n"
            "Your sources don't contain enough information to answer this question. "
            "Try adding more relevant sources or rephrasing your question.",
            icon="🔍",
        )
        return

    # Answer text
    st.markdown("### Answer")
    st.markdown(answer)

    # Citation chips
    if citations:
        st.markdown("#### Sources cited")
        for citation in citations if isinstance(citations, list) else []:
            if not isinstance(citation, dict):
                continue
            source_title = str(citation.get("source_title") or "Unknown source")
            confidence = citation.get("confidence")
            if type(confidence) not in (float, int) or not 0 <= confidence <= 1:
                confidence = 0.0
            passage = citation.get("passage") or ""
            chunk_id = str(citation.get("chunk_id") or "")

            chip_html = (
                f'<span class="lf-chip lf-chip-primary" title="{escape(source_title)}">'
                f"{escape(source_title[:40])}{'…' if len(source_title) > 40 else ''}"
                f"</span> "
                f'<span class="lf-chip lf-chip-surface">{int(confidence * 100)}%</span>'
            )
            st.markdown(chip_html, unsafe_allow_html=True)

            if passage:
                preview_title = source_title[:30] + ("..." if len(source_title) > 30 else "")
                with st.expander(f'\U0001f4c4 Passage from "{preview_title}"', expanded=False):
                    st.markdown(f"> {passage}")
                    if chunk_id:
                        st.caption(f"Chunk: `{chunk_id[:8]}…`")

    # Metadata footer
    st.caption(
        f"Retrieved {retrieved_count} chunk{'s' if retrieved_count != 1 else ''} · Model: {model_profile}"
    )
