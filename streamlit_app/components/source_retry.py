"""Source retry component.

Renders a retry button for a failed/error source, posts
``POST /sources/{id}/retry``, and shows a job-status spinner while the
job is queued.  Handles 409 (not in retryable state) gracefully.
"""

from __future__ import annotations

import time
from typing import Any

import streamlit as st

from streamlit_app.api import api_base_url
from streamlit_app.components.api_state import render_error
from streamlit_app.api_fixture_layer import is_fixture_response, render_fixture_banner


def _post_endpoint(base_url: str, path: str, payload: dict[str, Any]) -> dict[str, Any]:
    from streamlit_app.api import post_endpoint  # noqa: PLC0415
    return post_endpoint(base_url, path, payload)


def _get_endpoint(base_url: str, path: str) -> dict[str, Any]:
    from streamlit_app.api import get_endpoint  # noqa: PLC0415
    # Jobs endpoint is not in the fixture map so we call directly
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
                data = result.get("data") or {}
                detail = data.get("detail") if isinstance(data, dict) else result.get("error", "")
                st.warning(
                    f"⚠️ Cannot retry: {detail or 'source is not in a retryable state.'}",
                    icon="ℹ️",
                )
            else:
                render_error(result["error"], label="Retry failed")
            st.session_state[state_key] = None
            return

        # Retry accepted
        job_data = result.get("data") or {}
        job_id = job_data.get("job_id") if isinstance(job_data, dict) else None
        st.success("Retry enqueued. The source will be reprocessed.")
        st.session_state[state_key] = "queued"

        if job_id:
            _poll_job_status(job_id, key_prefix=f"{key_prefix}poll_{source_id}_")

    elif state == "queued":
        st.info("⏳ Retry queued — the source is being reprocessed. Refresh the page to see updated status.")
        if st.button("Dismiss", key=f"{key_prefix}dismiss_{source_id}"):
            st.session_state[state_key] = None


def _poll_job_status(job_id: str, *, key_prefix: str) -> None:
    """Attempt to poll GET /jobs/{job_id}; show a spinner if the endpoint is unavailable."""
    base = api_base_url()
    result = _get_endpoint(base, f"/jobs/{job_id}")

    if not result["ok"]:
        # Jobs endpoint likely not implemented — show a spinner note instead
        st.info(
            "Job status polling is not yet available. "
            "Refresh the page in a moment to see the updated source status."
        )
        return

    data = result.get("data") or {}
    job_status = data.get("status") if isinstance(data, dict) else "unknown"
    st.caption(f"Job status: **{job_status}**")
