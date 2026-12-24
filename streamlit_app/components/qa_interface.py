"""Reusable Q&A interface component.

Renders the POST /ask form with question input, optional source filter,
and answer output including citation chips.  Handles insufficient_evidence
(friendly notice), 429 (quota), and 503 (provider down) distinctly.

Used by ``app_pages/qa.py``.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from streamlit_app.api import api_base_url
from streamlit_app.components.api_state import render_error, render_empty
from streamlit_app.api_fixture_layer import (
    post_or_fixture,
    is_fixture_response,
    render_fixture_banner,
)


def _post_endpoint(base_url: str, path: str, payload: dict[str, Any]) -> dict[str, Any]:
    from streamlit_app.api import post_endpoint  # noqa: PLC0415
    return post_endpoint(base_url, path, payload)


def _get_endpoint(base_url: str, path: str) -> dict[str, Any]:
    from streamlit_app.api import get_endpoint  # noqa: PLC0415
    return get_endpoint(base_url, path)


def render_qa_interface(*, key_prefix: str = "") -> None:
    """Render the full Q&A interface: source picker, question form, answer output."""
    base = api_base_url()

    # --- Source filter (optional multi-select) ---
    with st.spinner("Loading sources for filter…"):
        sources_result = _get_endpoint(base, "/sources")
    source_options: dict[str, str] = {}  # title → id
    if sources_result["ok"]:
        payload = sources_result["data"] or {}
        items = payload.get("items") if isinstance(payload, dict) else payload
        if isinstance(items, list):
            for s in items:
                sid = s.get("id", "")
                stitle = s.get("title") or sid
                if sid:
                    source_options[stitle] = sid

    if source_options:
        selected_titles = st.multiselect(
            "Filter to specific sources (optional)",
            options=list(source_options.keys()),
            default=[],
            key=f"{key_prefix}source_filter",
            help="Leave empty to search all your sources.",
        )
        selected_ids = [source_options[t] for t in selected_titles]
    else:
        st.caption("No sources available for filtering. Import and process sources first.")
        selected_ids = []

    # --- Question form ---
    with st.form(key=f"{key_prefix}qa_form"):
        question = st.text_area(
            "Your question",
            placeholder="What is supervised learning?",
            height=100,
            key=f"{key_prefix}question",
        )
        submitted = st.form_submit_button("Ask", type="primary")

    if not submitted:
        return

    if not question.strip():
        st.warning("Please enter a question.")
        return

    payload: dict[str, Any] = {"question": question.strip(), "k": 10}
    if selected_ids:
        payload["source_ids"] = selected_ids

    # --- POST /ask ---
    with st.spinner("Thinking…"):
        result = post_or_fixture(
            base,
            "/ask",
            payload,
            post_endpoint_fn=_post_endpoint,
            fixture_override="POST-ask-success.json",
        )

    if is_fixture_response(result):
        render_fixture_banner()

    if not result["ok"]:
        _handle_ask_error(result)
        return

    _render_answer(result["data"] or {})


def _handle_ask_error(result: dict[str, Any]) -> None:
    """Render user-friendly error messages for /ask-specific error codes."""
    status = result.get("status_code")
    data = result.get("data") or {}
    error_code = data.get("error_code") if isinstance(data, dict) else None
    retry_after = data.get("retry_after") if isinstance(data, dict) else None

    if status == 429 or error_code == "QUOTA_EXHAUSTED":
        detail = data.get("detail", "Daily AI generation quota exhausted.") if isinstance(data, dict) else "Quota exhausted."
        msg = f"**Quota reached.** {detail}"
        if retry_after:
            msg += f"\n\nYou can try again in **{retry_after // 3600:.0f}h {(retry_after % 3600) // 60:.0f}m**."
        st.warning(msg, icon="⏳")
        return

    if status == 503 or error_code == "PROVIDER_UNAVAILABLE":
        detail = data.get("detail", "AI provider temporarily unavailable.") if isinstance(data, dict) else "Provider down."
        msg = f"**AI provider unavailable.** {detail}"
        if retry_after:
            msg += f"\n\nPlease try again in **{retry_after}s**."
        st.error(msg, icon="🔌")
        return

    render_error(result.get("error", "Unknown error"), label="Could not get an answer")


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
        for citation in citations:
            source_title = citation.get("source_title") or "Unknown source"
            confidence = float(citation.get("confidence") or 0.0)
            passage = citation.get("passage") or ""
            chunk_id = citation.get("chunk_id") or ""

            chip_html = (
                f'<span class="lf-chip lf-chip-primary" title="{source_title}">'
                f"{source_title[:40]}{'…' if len(source_title) > 40 else ''}"
                f'</span> '
                f'<span class="lf-chip lf-chip-surface">{int(confidence * 100)}%</span>'
            )
            st.markdown(chip_html, unsafe_allow_html=True)

            if passage:
                preview_title = source_title[:30] + ("..." if len(source_title) > 30 else "")
                with st.expander(f"\U0001f4c4 Passage from \"{preview_title}\"", expanded=False):
                    st.markdown(f"> {passage}")
                    if chunk_id:
                        st.caption(f"Chunk: `{chunk_id[:8]}…`")

    # Metadata footer
    st.caption(
        f"Retrieved {retrieved_count} chunk{'s' if retrieved_count != 1 else ''} · Model: {model_profile}"
    )
