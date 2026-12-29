"""Shared API client helpers for the LearnFlow AI Streamlit UI."""

from __future__ import annotations

import os
from contextlib import suppress
from typing import Any

import httpx
import streamlit as st

DEFAULT_API_PREFIX = "/api/v1"
DEFAULT_API_ROOT = "http://127.0.0.1:8080"
REQUEST_TIMEOUT_SECONDS = 10.0


def api_root_url() -> str:
    """Resolve the API root URL (scheme://host:port) for health endpoints."""
    override = st.session_state.get("api_base_override")
    base = override or os.environ.get("API_BASE_URL") or DEFAULT_API_ROOT
    return base.split(DEFAULT_API_PREFIX)[0].rstrip("/")


def api_base_url() -> str:
    """Resolve the versioned API base URL used by business endpoints."""
    override = st.session_state.get("api_base_override")
    base = override or os.environ.get("API_BASE_URL")
    if not base:
        return f"{DEFAULT_API_ROOT}{DEFAULT_API_PREFIX}"
    if DEFAULT_API_PREFIX in base:
        return base.rstrip("/")
    return base.rstrip("/") + DEFAULT_API_PREFIX


@st.cache_resource
def _http_client() -> httpx.Client:
    return httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS, http2=False)


def _fetch(url: str, *, headers: dict[str, str] | None = None) -> dict[str, Any]:
    try:
        response = _http_client().get(url, headers=headers)
    except httpx.RemoteProtocolError:
        # Stale keep-alive connection — clear the cached client and retry once.
        st.cache_resource.clear()
        try:
            response = _http_client().get(url, headers=headers)
        except httpx.HTTPError as error:
            return {"ok": False, "status_code": None, "data": None, "error": str(error)}
    except httpx.HTTPError as error:
        return {"ok": False, "status_code": None, "data": None, "error": str(error)}
    if response.status_code != 200:
        # Retain the API's problem detail for private reads that distinguish
        # a missing resource from a missing endpoint (e.g. OD-2).
        problem = {}
        if headers is not None and response.status_code == 404:
            try:
                body = response.json()
            except ValueError:
                body = None
            if isinstance(body, dict):
                problem = {"problem": body}
        return {
            **problem,
            "ok": False,
            "status_code": response.status_code,
            "data": None,
            "error": f"HTTP {response.status_code}",
        }
    try:
        data: Any = response.json()
    except ValueError:
        return {"ok": False, "status_code": 200, "data": None, "error": "Non-JSON response"}
    return {"ok": True, "status_code": 200, "data": data, "error": None}


@st.cache_data(ttl=30)
def _get_endpoint_cached(base_url: str, path: str) -> dict[str, Any]:
    """Cached fetch — only called when we know the endpoint is reachable."""
    return _fetch(base_url.rstrip("/") + path)


def get_endpoint(base_url: str, path: str) -> dict[str, Any]:
    """GET an endpoint and return a result envelope.

    Successful responses are cached for 30 s. Error responses bypass the cache
    so a transient failure (timeout, connection reset) doesn't poison subsequent
    requests for the full TTL.
    """
    # Probe without cache first to check reachability, then use cached path.
    result = _fetch(base_url.rstrip("/") + path)
    if not result["ok"]:
        return result
    # Success — return via the cached function so repeated renders are cheap.
    return _get_endpoint_cached(base_url, path)


def api_auth_headers() -> dict[str, str]:
    """Return Authorization header dict if an access token is in session state."""
    token: str = st.session_state.get("access_token") or ""
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}


def get_learner_endpoint(base_url: str, path: str) -> dict[str, Any]:
    """Read private, mutable learner state without the shared URL-only cache."""
    return _fetch(base_url.rstrip("/") + path, headers=api_auth_headers())


def post_endpoint(base_url: str, path: str, payload: dict[str, Any]) -> dict[str, Any]:
    """POST ``payload`` as JSON to ``base_url + path``.

    Not cached — mutations must not be served from cache.  Returns the same
    ``{"ok", "status_code", "data", "error"}`` envelope as ``get_endpoint``.
    """
    return _mutate("POST", base_url, path, payload)


def patch_endpoint(base_url: str, path: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Update an existing learner resource with the session's bearer token."""
    return _mutate("PATCH", base_url, path, payload)


def _mutate(method: str, base_url: str, path: str, payload: dict[str, Any]) -> dict[str, Any]:
    url = base_url.rstrip("/") + path
    try:
        response = _http_client().request(method, url, json=payload, headers=api_auth_headers())
    except httpx.HTTPError as error:
        return {"ok": False, "status_code": None, "data": None, "error": str(error)}
    if response.status_code not in (200, 201):
        return {
            "ok": False,
            "status_code": response.status_code,
            "data": None,
            "error": f"HTTP {response.status_code}",
        }
    try:
        data: Any = response.json()
    except ValueError:
        return {
            "ok": False,
            "status_code": response.status_code,
            "data": None,
            "error": "Non-JSON response",
        }
    return {"ok": True, "status_code": response.status_code, "data": data, "error": None}


def unreachable_alert(error: str) -> None:
    """Render the standard offline notice shown when the API cannot be reached."""
    st.error(
        "Start the API stack first, for example "
        "`docker compose up -d postgres redis localstack api`, then refresh this page.",
        title="API unreachable",
    )
    st.caption(f"Last connection error: {error}")
