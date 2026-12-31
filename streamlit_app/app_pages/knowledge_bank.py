"""Knowledge bank page: imported sources with processing status, notes, and concepts."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

import streamlit as st

from streamlit_app.api import api_base_url, get_endpoint, import_source
from streamlit_app.api_fixture_layer import (
    get_or_fixture,
    is_fixture_response,
    render_fixture_banner,
)
from streamlit_app.components.api_state import render_empty, render_request_error
from streamlit_app.components.concept_viewer import render_concepts_list
from streamlit_app.components.source_retry import render_retry_button

# ---------------------------------------------------------------------------
# Status helpers
# ---------------------------------------------------------------------------

_STATUS_CHIP: dict[str, str] = {
    "ready": "lf-chip-success",
    "queued": "lf-chip-primary",
    "extracting": "lf-chip-primary",
    "chunking": "lf-chip-primary",
    "embedding": "lf-chip-primary",
    "failed": "lf-chip-warning",
    "error": "lf-chip-warning",
}


def _status_chip(status: str) -> str:
    css = _STATUS_CHIP.get(status.lower(), "lf-chip-surface")
    return f'<span class="lf-chip {css}">{status}</span>'


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

if st.session_state.pop("source_imported", False):
    st.success("Source queued for processing.")

if st.button("Refresh sources", icon=":material/refresh:"):
    get_endpoint.clear()

st.caption(
    "Sources move through queued, extracting, chunking, embedding, and ready states "
    "as the ingest pipeline processes them. Ready sources have notes and concepts available."
)

# Fetch sources
with st.skeleton(height=320):
    result = get_endpoint(api_base_url(), "/sources")

if is_fixture_response(result):
    render_fixture_banner()

if not result["ok"]:
    render_request_error(result, "Sources unavailable")
    st.stop()

payload = result["data"] or {}
items: list[dict[str, Any]] = payload.get("items") if isinstance(payload, dict) else payload
if not isinstance(items, list):
    items = []

if not items:
    render_empty("No sources have been imported yet.")
    with st.form("first_source"):
        title = st.text_input("Source title", max_chars=500)
        url = st.text_input("Web page URL", placeholder="https://example.com/article")
        if st.form_submit_button("Import your first source", type="primary"):
            try:
                link = urlsplit(url.strip())
                valid_url = link.scheme in ("http", "https") and link.hostname
            except ValueError:
                valid_url = False
            if not title.strip() or not valid_url:
                st.warning("Enter a title and a valid web page URL.")
            else:
                imported = import_source(api_base_url(), title.strip(), url.strip())
                if imported["ok"]:
                    get_endpoint.clear()
                    st.session_state["source_imported"] = True
                    st.rerun()
                else:
                    render_request_error(imported, "Could not import this source")
    st.stop()

# ---------------------------------------------------------------------------
# Source cards
# ---------------------------------------------------------------------------

for source in items:
    if not isinstance(source, dict) or not source.get("id"):
        continue
    source_id: str = source.get("id") or ""
    source_title: str = source.get("title") or "Untitled source"
    source_type: str = source.get("type") or "unknown"
    source_status: str = source.get("status") or "unknown"
    chunk_count: int = int(source.get("chunk_count") or 0)
    created_at: str = source.get("created_at") or ""
    is_ready = source_status.lower() == "ready"
    is_failed = source_status.lower() in ("failed", "error")

    row = st.expander(
        source_title,
        key=f"kb_source_{source_id}",
        on_change="rerun",
        expanded=False,
        icon=":material/article:" if source_type == "document" else ":material/link:",
    )
    if not row.open:
        continue
    with row:
        # Header row: type, status, chunks, date
        col_meta, col_actions = st.columns([3, 1])
        with col_meta:
            st.markdown(
                f"{_status_chip(source_status)} "
                f'<span class="lf-chip lf-chip-surface">{source_type}</span>',
                unsafe_allow_html=True,
            )
            st.caption(
                f"ID: `{source_id[:8]}…`"
                + (f" · {chunk_count} chunks" if chunk_count else "")
                + (f" · imported {created_at[:10]}" if created_at else "")
            )

        with col_actions:
            if is_failed:
                render_retry_button(source_id, source_status, key_prefix=f"kb_{source_id}_")

        if not is_ready:
            st.info(
                f"This source is **{source_status}** and not yet ready. "
                "Notes and concepts will be available once processing completes."
            )
            continue

        # Notes and concepts for ready sources
        tab_notes, tab_concepts = st.tabs(["📝 Notes", "🧠 Concepts"])

        with tab_notes:
            # Notes count badge — load lazily via the notes endpoint
            notes_result = get_or_fixture(
                api_base_url(), f"/sources/{source_id}/notes", get_endpoint_fn=get_endpoint
            )
            if is_fixture_response(notes_result):
                render_fixture_banner()
            if (
                notes_result["ok"]
                and isinstance(notes_result.get("data"), dict)
                and notes_result["data"]
            ):
                st.markdown(
                    '<span class="lf-badge-numeric">1</span> note available',
                    unsafe_allow_html=True,
                )
                note = notes_result["data"]
                # Render a compact preview (title + truncated body)
                note_title = note.get("title") or "Notes"
                note_content = note.get("content_md") or ""
                version = note.get("version", 1)
                st.markdown(
                    f'**{note_title}** <span class="lf-chip lf-chip-surface">v{version}</span>',
                    unsafe_allow_html=True,
                )
                st.markdown(note_content[:400] + ("…" if len(note_content) > 400 else ""))
                if st.button(
                    "View full notes",
                    key=f"kb_view_notes_{source_id}",
                    icon=":material/open_in_new:",
                ):
                    st.session_state["notes_source_filter"] = source_id
                    st.switch_page("app_pages/notes.py")
            elif notes_result["ok"] or notes_result.get("status_code") == 404:
                render_empty("No notes generated yet for this source.")
            else:
                render_request_error(notes_result, "Notes unavailable")

        with tab_concepts:
            concepts_result = get_or_fixture(
                api_base_url(), f"/sources/{source_id}/concepts", get_endpoint_fn=get_endpoint
            )
            if is_fixture_response(concepts_result):
                render_fixture_banner()
            if concepts_result["ok"]:
                payload_c = concepts_result["data"] or {}
                items_c = payload_c.get("items") if isinstance(payload_c, dict) else payload_c
                count_c = len(items_c) if isinstance(items_c, list) else 0
                st.markdown(
                    f'<span class="lf-badge-numeric">{count_c}</span> concept{"s" if count_c != 1 else ""} extracted',
                    unsafe_allow_html=True,
                )
                render_concepts_list(source_id=source_id, key_prefix=f"kb_{source_id}_")
            elif concepts_result.get("status_code") == 404:
                render_empty("No concepts extracted yet for this source.")
            else:
                render_request_error(concepts_result, "Concepts unavailable")
