"""Shared API client helpers for the LearnFlow AI Streamlit UI."""

from __future__ import annotations

import os
from typing import Any

import httpx
import streamlit as st

DEFAULT_API_PREFIX = "/api/v1"
DEFAULT_API_ROOT = "http://127.0.0.1:8080"
REQUEST_TIMEOUT_SECONDS = 10.0
TIMEOUT_MESSAGE = "The request timed out"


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


def _transport_failure(error: httpx.HTTPError | httpx.InvalidURL) -> dict[str, Any]:
    """Return a safe message even for timeouts with no exception text."""
    message = TIMEOUT_MESSAGE if isinstance(error, httpx.TimeoutException) else "Service offline"
    return {"ok": False, "status_code": None, "data": None, "error": message}


def transport_message(response: object, service: str) -> str:
    """Preserve timeouts without forwarding arbitrary exception text to the learner."""
    if isinstance(response, dict) and response.get("error") == TIMEOUT_MESSAGE:
        return TIMEOUT_MESSAGE
    return f"The {service} service could not be reached"


def _http_error(response: httpx.Response) -> str:
    """Identify provider failures without forwarding potentially sensitive diagnostics."""
    status = response.status_code
    if status in (429, 502, 503):
        try:
            body = response.json()
        except ValueError:
            body = None
        if isinstance(body, dict) and body.get("error_code") in (
            "PROVIDER_ERROR",
            "PROVIDER_AUTH_FAILED",
            "PROVIDER_UNAVAILABLE",
            "PROVIDER_QUOTA_EXCEEDED",
        ):
            return f"Provider unavailable (HTTP {status})"
    return f"HTTP {status}"


def status_message(response: dict[str, Any]) -> str:
    status = response.get("status_code")
    provider = f"Provider unavailable (HTTP {status})"
    return provider if response.get("error") == provider else f"HTTP {status}"


def _fetch(url: str, *, headers: dict[str, str] | None = None) -> dict[str, Any]:
    try:
        response = _http_client().get(url, headers=headers)
    except httpx.RemoteProtocolError:
        # Stale keep-alive connection — clear the cached client and retry once.
        _http_client.clear()
        try:
            response = _http_client().get(url, headers=headers)
        except (httpx.HTTPError, httpx.InvalidURL) as error:
            return _transport_failure(error)
    except (httpx.HTTPError, httpx.InvalidURL) as error:
        return _transport_failure(error)
    if response.status_code != 200:
        if response.status_code == 401 and headers:
            st.session_state.pop("_session_check", None)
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
            "error": _http_error(response),
        }
    try:
        data: Any = response.json()
    except ValueError:
        return {"ok": False, "status_code": 200, "data": None, "error": "Non-JSON response"}
    return {"ok": True, "status_code": 200, "data": data, "error": None}


class _FetchFailed(Exception):
    """Carry the failure envelope out of cache_data without caching it."""

    def __init__(self, result: dict[str, Any]) -> None:
        self.result = result


@st.cache_data(ttl=30)
def _get_endpoint_cached(base_url: str, path: str) -> dict[str, Any]:
    result = _fetch(base_url.rstrip("/") + path)
    if not result["ok"]:
        raise _FetchFailed(result)
    return result


def get_endpoint(base_url: str, path: str) -> dict[str, Any]:
    """Cache successful public reads only. Never share bearer-authenticated data."""
    headers = api_auth_headers()
    if headers:
        return _fetch(base_url.rstrip("/") + path, headers=headers)
    try:
        return _get_endpoint_cached(base_url, path)
    except _FetchFailed as failure:
        return failure.result


# Preserve the public refresh API while limiting invalidation to endpoint reads.
get_endpoint.clear = _get_endpoint_cached.clear


def api_auth_headers() -> dict[str, str]:
    """Return Authorization header dict if an access token is in session state."""
    token: str = st.session_state.get("access_token") or ""
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}


def get_learner_endpoint(base_url: str, path: str) -> dict[str, Any]:
    """Read private, mutable learner state without the shared URL-only cache."""
    return _fetch(base_url.rstrip("/") + path, headers=api_auth_headers())


def missing_resource(response: dict[str, Any], resource: str, resource_id: str) -> bool:
    """Distinguish a known absent record from a missing route or a missing parent."""
    problem = response.get("problem")
    return (
        response.get("status_code") == 404
        and isinstance(problem, dict)
        and problem.get("error_code") == "RESOURCE_NOT_FOUND"
        and problem.get("detail") == f"{resource} '{resource_id}' not found"
    )


def missing_route(response: dict[str, Any]) -> bool:
    """Only FastAPI's unregistered path permits trying another read route."""
    return (
        isinstance(response, dict)
        and response.get("status_code") == 404
        and response.get("problem") == {"detail": "Not Found"}
    )


def post_endpoint(base_url: str, path: str, payload: dict[str, Any]) -> dict[str, Any]:
    """POST ``payload`` as JSON to ``base_url + path``.

    Not cached — mutations must not be served from cache.  Returns the same
    ``{"ok", "status_code", "data", "error"}`` envelope as ``get_endpoint``.
    """
    return _mutate("POST", base_url, path, payload)


def patch_endpoint(base_url: str, path: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Update an existing learner resource with the session's bearer token."""
    return _mutate("PATCH", base_url, path, payload)


def import_source(base_url: str, title: str, url: str) -> dict[str, Any]:
    """The source import route accepts form fields, unlike JSON mutations."""
    fields = {"source_type": "web", "title": title, "original_url": url}
    return _mutate("POST", base_url, "/sources", fields, form=True)


def _mutate(
    method: str, base_url: str, path: str, payload: dict[str, Any], *, form: bool = False
) -> dict[str, Any]:
    url = base_url.rstrip("/") + path
    try:
        response = _http_client().request(
            method,
            url,
            headers=api_auth_headers(),
            data=payload if form else None,
            json=None if form else payload,
        )
    except (httpx.HTTPError, httpx.InvalidURL) as error:
        return _transport_failure(error)
    if response.status_code not in (200, 201, 202):
        if response.status_code == 401:
            st.session_state.pop("_session_check", None)
        problem = {}
        if response.status_code in (400, 409, 422, 429, 502, 503):
            try:
                body = response.json()
            except ValueError:
                body = None
            if isinstance(body, dict):
                problem["problem"] = body
        return {
            **problem,
            "ok": False,
            "status_code": response.status_code,
            "data": None,
            "error": _http_error(response),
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
    if error == TIMEOUT_MESSAGE:
        st.error(f"{TIMEOUT_MESSAGE}. Please try again.")
    else:
        st.error("Could not connect to the learning service. Please try again.")
