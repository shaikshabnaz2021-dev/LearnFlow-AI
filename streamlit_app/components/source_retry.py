"""Source retry component.

Retries a failed source and reads its import status on subsequent reruns.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from streamlit_app.api import api_base_url
from streamlit_app.api_fixture_layer import is_fixture_response, render_fixture_banner
from streamlit_app.components.api_state import render_error


def _post_endpoint(base_url: str, path: str, payload: dict[str, Any]) -> dict[str, Any]:
    from streamlit_app.api import post_endpoint

    return post_endpoint(base_url, path, payload)


def _get_endpoint(base_url: str, path: str) -> dict[str, Any]:
    from streamlit_app.api import get_endpoint

    return get_endpoint(base_url, path)


def render_retry_button(source_id: str, source_status: str, *, key_prefix: str = "") -> None:
    """Render a retry button for the given source.

    The button is only active when ``source_status`` is ``"failed"``.
    For other statuses a disabled button with an explanatory tooltip is shown.

    Parameters
    ----------
    source_id:
        UUID of the source to retry.
    source_status:
        Current status string from the sources list (e.g. ``"failed"``,
        ``"processing"``, ``"ready"``).
    key_prefix:
        Optional prefix to avoid Streamlit key collisions when the component
        is rendered multiple times on the same page.

    """
    is_retryable = source_status == "failed"
    btn_key = f"{key_prefix}retry_{source_id}"
    state_key = f"{key_prefix}retry_state_{source_id}"

    if not is_retryable:
        st.button(
            "🔄 Retry",
            key=btn_key,
            disabled=True,
            help=f"Retry is only available for failed sources. Current status: {source_status}.",
        )
        return

    if st.button("🔄 Retry import", key=btn_key, type="primary"):
        st.session_state[state_key] = "pending"

    state = st.session_state.get(state_key)

    if state == "pending":
        with st.spinner("Submitting retry…"):
            result = _post_endpoint(
                api_base_url(),
                f"/sources/{source_id}/retry",
                {"force": False},
            )

        if is_fixture_response(result):
            render_fixture_banner()

        if not result["ok"]:
            status_code = result.get("status_code")
            if status_code == 409:
                # Not in a retryable state — show friendly message
                data = result.get("problem") or result.get("data") or {}
                detail = data.get("detail") if isinstance(data, dict) else result.get("error", "")
                st.warning(
                    f"⚠️ Cannot retry: {detail or 'source is not in a retryable state.'}",
                    icon=":material/info:",
                )
            else:
                render_error(result["error"], label="Retry failed")
            st.session_state[state_key] = None
            return

        st.success("Retry enqueued. The source will be reprocessed.")
        st.session_state[state_key] = "queued"

    elif state == "queued":
        result = _get_endpoint(api_base_url(), f"/sources/{source_id}/status")
        data = result.get("data")
        if result.get("ok") and isinstance(data, dict):
            st.text(f"Import status · {data.get('status') or 'Pending'}")
        else:
            render_error(result.get("error") or "", "Could not check import status")
        if st.button("Dismiss", key=f"{key_prefix}dismiss_{source_id}"):
            st.session_state[state_key] = None
