"""Reusable notes viewer component.

Renders a single note (title, body, citations, version badge) with an inline
PATCH editor and a version-history expander.  Used by both
``app_pages/knowledge_bank.py`` and ``app_pages/notes.py``.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from streamlit_app import api
from streamlit_app.api_fixture_layer import (
    get_or_fixture,
    is_fixture_response,
    render_fixture_banner,
)
from streamlit_app.components.api_state import render_empty, render_request_error


def _get_endpoint(base_url: str, path: str) -> dict[str, Any]:
    return get_or_fixture(base_url, path, get_endpoint_fn=api.get_endpoint)


def _refresh_notes(message: str) -> None:
    api.get_endpoint.clear()
    st.session_state["note_confirmation"] = message
    st.rerun()


def render_note_card(note: dict[str, Any], *, show_edit: bool = True, key_prefix: str = "") -> None:
    """Render a single note card with optional inline edit and version history."""
    note_id = note.get("id", "")
    title = note.get("title") or "Untitled note"
    content_md = note.get("content_md") or ""
    version = note.get("version", 1)
    citations: dict[str, str] = note.get("citations") or {}

    # Header row: title + version badge
    col_title, col_badge = st.columns([8, 1])
    with col_title:
        st.markdown(f"#### {title}")
    with col_badge:
        st.markdown(
            f'<span class="lf-chip lf-chip-primary" title="Version">v{version}</span>',
            unsafe_allow_html=True,
        )

    # Note body
    st.markdown(content_md)

    # Citations
    if isinstance(citations, dict) and citations:
        with st.expander(f"📎 Citations ({len(citations)})", expanded=False):
            for claim_id, chunk_id in citations.items():
                if not isinstance(chunk_id, str):
                    continue
                st.markdown(
                    f'<span class="lf-chip lf-chip-surface">{claim_id}</span> → '
                    f"<code>{chunk_id[:8]}…</code>",
                    unsafe_allow_html=True,
                )

    # Inline edit
    if show_edit and note_id:
        _render_inline_edit(note_id, title, content_md, key_prefix=key_prefix)

    # Version history
    if note_id:
        _render_version_history(note_id, key_prefix=key_prefix)


def _render_inline_edit(
    note_id: str,
    current_title: str,
    current_content: str,
    *,
    key_prefix: str,
) -> None:
    """Render an inline PATCH editor for a note."""
    edit_key = f"{key_prefix}edit_{note_id}"
    if st.button("✏️ Edit note", key=f"{key_prefix}btn_edit_{note_id}"):
        st.session_state[edit_key] = not st.session_state.get(edit_key, False)

    if st.session_state.get(edit_key):
        with st.form(key=f"{key_prefix}form_edit_{note_id}"):
            new_title = st.text_input("Title", value=current_title)
            new_content = st.text_area("Content (Markdown)", value=current_content, height=200)
            submitted = st.form_submit_button("Save changes")

        if submitted:
            patch_payload: dict[str, Any] = {}
            if new_title.strip() != current_title.strip():
                patch_payload["title"] = new_title.strip()
            if new_content.strip() != current_content.strip():
                patch_payload["content_md"] = new_content.strip()

            if not patch_payload:
                st.info("No changes to save.")
            else:
                with st.spinner("Saving note…"):
                    result = api.patch_endpoint(
                        api.api_base_url(), f"/notes/{note_id}", patch_payload
                    )
                if result["ok"]:
                    st.session_state[edit_key] = False
                    _refresh_notes("Note updated.")
                else:
                    render_request_error(result, "Could not save changes")


def _render_version_history(note_id: str, *, key_prefix: str) -> None:
    """Render a version-history expander for a note."""
    history = st.expander(
        "🕐 Version history", key=f"{key_prefix}versions_{note_id}", on_change="rerun"
    )
    if not history.open:
        return
    with history:
        with st.spinner("Loading versions…"):
            result = _get_endpoint(api.api_base_url(), f"/notes/{note_id}/versions")

        if is_fixture_response(result):
            render_fixture_banner()

        if not result["ok"]:
            render_request_error(result, "Could not load version history")
            return

        payload = result["data"]
        items = payload.get("items") if isinstance(payload, dict) else payload
        if not isinstance(items, list):
            render_request_error(result, "Invalid version history")
            return
        if not items:
            render_empty("No previous versions recorded.")
            return

        for version_item in items:
            if not isinstance(version_item, dict) or type(version_item.get("version")) is not int:
                continue
            ver_num = version_item["version"]
            ver_title = version_item.get("title") or "Untitled"
            ver_created = version_item.get("created_at", "")

            col_v, col_t, col_d, col_btn = st.columns([1, 5, 3, 2])
            col_v.markdown(f"**v{ver_num}**")
            col_t.markdown(ver_title)
            col_d.caption(ver_created[:10] if ver_created else "")
            restore_key = f"{key_prefix}restore_{note_id}_{ver_num}"
            if col_btn.button("Restore", key=restore_key):
                with st.spinner("Restoring note…"):
                    restore_result = api.post_endpoint(
                        api.api_base_url(), f"/notes/{note_id}/restore", {"version": ver_num}
                    )
                if restore_result["ok"]:
                    _refresh_notes(f"Restored to version {ver_num}.")
                else:
                    render_request_error(restore_result, f"Could not restore v{ver_num}")


def render_notes_list(source_id: str | None = None, *, key_prefix: str = "") -> None:
    """Render a paginated list of notes, optionally filtered by source.

    When ``source_id`` is provided, the endpoint used is
    ``GET /sources/{source_id}/notes`` (single-note response).
    Otherwise ``GET /notes`` (paginated list) is used.
    """
    base = api.api_base_url()

    if source_id:
        with st.spinner("Loading notes…"):
            result = _get_endpoint(base, f"/sources/{source_id}/notes")
        if is_fixture_response(result):
            render_fixture_banner()
        if not result["ok"]:
            if api.missing_resource(result, "Note", source_id):
                render_empty("No notes generated for this source yet.")
            else:
                render_request_error(result, "Could not load notes")
            return
        note = result["data"]
        if not isinstance(note, dict) or not note.get("id"):
            render_request_error(result, "Invalid note")
            return
        render_note_card(note, show_edit=True, key_prefix=f"{key_prefix}src_{source_id}_")
        return

    # Paginated list from GET /notes
    with st.spinner("Loading notes…"):
        result = _get_endpoint(base, "/notes")
    if is_fixture_response(result):
        render_fixture_banner()
    if not result["ok"]:
        render_request_error(result, "Could not load notes")
        return

    payload = result["data"]
    items = payload.get("items") if isinstance(payload, dict) else payload
    if not isinstance(items, list) or any(
        not isinstance(item, dict) or not item.get("id") for item in items
    ):
        render_request_error(result, "Invalid note list")
        return
    if not items:
        render_empty("No notes yet. Generate notes from a source in the Knowledge Bank.")
        return

    for note in items:
        if not isinstance(note, dict) or not note.get("id"):
            continue
        with st.container(border=True):
            render_note_card(
                note, show_edit=True, key_prefix=f"{key_prefix}note_{note.get('id', '')}_"
            )
        st.divider()
