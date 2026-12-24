"""Reusable notes viewer component.

Renders a single note (title, body, citations, version badge) with an inline
PATCH editor and a version-history expander.  Used by both
``app_pages/knowledge_bank.py`` and ``app_pages/notes.py``.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from streamlit_app.api import api_base_url, api_auth_headers
from streamlit_app.components.api_state import render_error, render_empty, render_placeholder
from streamlit_app.api_fixture_layer import (
    get_or_fixture,
    get_fixture_direct,
    is_fixture_response,
    render_fixture_banner,
)


def _get_endpoint(base_url: str, path: str) -> dict[str, Any]:
    """Thin wrapper that imports get_endpoint at call time to avoid circular imports."""
    from streamlit_app.api import get_endpoint  # noqa: PLC0415
    return get_or_fixture(base_url, path, get_endpoint_fn=get_endpoint)


def _post_endpoint(base_url: str, path: str, payload: dict[str, Any]) -> dict[str, Any]:
    from streamlit_app.api import post_endpoint  # noqa: PLC0415
    return post_endpoint(base_url, path, payload)


def _patch_note(note_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """PATCH a note; returns a result envelope."""
    import httpx  # noqa: PLC0415

    url = api_base_url().rstrip("/") + f"/notes/{note_id}"
    try:
        # Use a fresh client for PATCH since the api module only exposes GET/POST
        with httpx.Client(timeout=10.0) as client:
            resp = client.patch(url, json=payload, headers=api_auth_headers())
    except httpx.HTTPError as exc:
        return {"ok": False, "status_code": None, "data": None, "error": str(exc)}

    if resp.status_code != 200:
        try:
            detail = resp.json().get("detail", f"HTTP {resp.status_code}")
        except Exception:
            detail = f"HTTP {resp.status_code}"
        return {"ok": False, "status_code": resp.status_code, "data": None, "error": detail}
    try:
        data = resp.json()
    except Exception:
        return {"ok": False, "status_code": 200, "data": None, "error": "Non-JSON response"}
    return {"ok": True, "status_code": 200, "data": data, "error": None}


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
    if citations:
        with st.expander(f"📎 Citations ({len(citations)})", expanded=False):
            for claim_id, chunk_id in citations.items():
                st.markdown(
                    f'<span class="lf-chip lf-chip-surface">{claim_id}</span> → '
                    f'<code>{chunk_id[:8]}…</code>',
                    unsafe_allow_html=True,
                )

    # Inline edit
    if show_edit and note_id:
        _render_inline_edit(note_id, title, content_md, citations, key_prefix=key_prefix)

    # Version history
    if note_id:
        _render_version_history(note_id, key_prefix=key_prefix)


def _render_inline_edit(
    note_id: str,
    current_title: str,
    current_content: str,
    current_citations: dict[str, str],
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
                result = _patch_note(note_id, patch_payload)
                if result["ok"]:
                    st.success("Note updated.")
                    st.session_state[edit_key] = False
                    # Clear any cached data for this note
                    from streamlit_app.api import get_endpoint  # noqa: PLC0415
                    get_endpoint.clear()
                else:
                    render_error(result["error"], label="Could not save changes")


def _render_version_history(note_id: str, *, key_prefix: str) -> None:
    """Render a version-history expander for a note."""
    with st.expander("🕐 Version history", expanded=False):
        with st.spinner("Loading versions…"):
            result = _get_endpoint(api_base_url(), f"/notes/{note_id}/versions")

        if is_fixture_response(result):
            render_fixture_banner()

        if not result["ok"]:
            render_error(result["error"], label="Could not load version history")
            return

        payload = result["data"] or {}
        items = payload.get("items") if isinstance(payload, dict) else payload
        if not isinstance(items, list) or not items:
            render_empty("No previous versions recorded.")
            return

        for version_item in items:
            ver_num = version_item.get("version", "?")
            ver_title = version_item.get("title") or "Untitled"
            ver_created = version_item.get("created_at", "")
            ver_id = version_item.get("id", "")

            col_v, col_t, col_d, col_btn = st.columns([1, 5, 3, 2])
            col_v.markdown(f"**v{ver_num}**")
            col_t.markdown(ver_title)
            col_d.caption(ver_created[:10] if ver_created else "")
            restore_key = f"{key_prefix}restore_{note_id}_{ver_num}"
            if col_btn.button("Restore", key=restore_key):
                restore_result = _post_endpoint(
                    api_base_url(), f"/notes/{note_id}/restore", {"version": ver_num}
                )
                if restore_result["ok"]:
                    st.success(f"Restored to version {ver_num}.")
                    from streamlit_app.api import get_endpoint  # noqa: PLC0415
                    get_endpoint.clear()
                else:
                    render_error(restore_result["error"], label=f"Could not restore v{ver_num}")


def render_notes_list(source_id: str | None = None, *, key_prefix: str = "") -> None:
    """Render a paginated list of notes, optionally filtered by source.

    When ``source_id`` is provided, the endpoint used is
    ``GET /sources/{source_id}/notes`` (single-note response).
    Otherwise ``GET /notes`` (paginated list) is used.
    """
    base = api_base_url()

    if source_id:
        with st.spinner("Loading notes…"):
            result = _get_endpoint(base, f"/sources/{source_id}/notes")
        if is_fixture_response(result):
            render_fixture_banner()
        if not result["ok"]:
            if result.get("status_code") == 404:
                render_empty("No notes generated for this source yet.")
            else:
                render_error(result["error"], label="Could not load notes")
            return
        note = result["data"]
        if not note:
            render_empty("No notes generated for this source yet.")
            return
        render_note_card(note, show_edit=True, key_prefix=f"{key_prefix}src_{source_id}_")
        return

    # Paginated list from GET /notes
    with st.spinner("Loading notes…"):
        result = _get_endpoint(base, "/notes")
    if is_fixture_response(result):
        render_fixture_banner()
    if not result["ok"]:
        render_error(result["error"], label="Could not load notes")
        return

    payload = result["data"] or {}
    items = payload.get("items") if isinstance(payload, dict) else payload
    if not isinstance(items, list) or not items:
        render_empty("No notes yet. Generate notes from a source in the Knowledge Bank.")
        return

    for note in items:
        with st.container(border=True):
            render_note_card(note, show_edit=True, key_prefix=f"{key_prefix}note_{note.get('id', '')}_")
        st.divider()
