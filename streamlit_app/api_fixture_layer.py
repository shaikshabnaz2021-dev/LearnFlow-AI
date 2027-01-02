"""Fixture layer for the Knowledge Engine frontend.

Fixtures are an **explicit development-mode opt-in** that defaults to OFF.

Set the environment variable ``LEARNFLOW_DEV_FIXTURES=1`` (or ``true`` / ``yes`` /
``on``) to enable fixture fallbacks during local development against unimplemented
backend endpoints.  When the flag is off — including in production — no code path
in this module can return fixture data or set the fixture-used session flag;
every failing API call returns the genuine error envelope so callers fall through
to their error-state rendering (``api_state.render_error`` / ``render_empty``).

A DEV FIXTURE banner is exposed for pages to render when fixture data is in use
(enabled dev runs only); callers check ``is_fixture_response(result)`` and call
``render_fixture_banner()`` accordingly.
"""

from __future__ import annotations

import json
import logging
import os
import pathlib
from typing import Any

import streamlit as st

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Fixture data root — repo-relative path; streamlit_app/ is one level below
# the repository root so parents[1] resolves to the repo root.
# ---------------------------------------------------------------------------

_FIXTURE_ROOT = (
    pathlib.Path(__file__).resolve().parents[1]
    / "docs"
    / "spec"
    / "contracts"
    / "fixtures"
    / "knowledge-engine"
)

# ---------------------------------------------------------------------------
# Fixture map — keyed by (method, path_pattern)
# path_pattern uses {id} as a placeholder for UUID segments
# ---------------------------------------------------------------------------

_FIXTURE_MAP: dict[tuple[str, str], str] = {
    # Sources sub-resources
    ("GET", "/sources/{id}/notes"): "GET-sources-id-notes-success.json",
    ("GET", "/sources/{id}/concepts"): "GET-sources-id-concepts-success.json",
    ("POST", "/sources/{id}/retry"): "POST-sources-id-retry-success.json",
    # Notes
    ("GET", "/notes"): "GET-notes-success.json",
    ("GET", "/notes/{id}"): "GET-notes-id-success.json",
    ("GET", "/notes/{id}/versions"): "GET-notes-id-versions-success.json",
    ("PATCH", "/notes/{id}"): "PATCH-notes-id-success.json",
    ("POST", "/notes/{id}/restore"): "POST-notes-id-restore-success.json",
    # Concepts
    ("GET", "/concepts"): "GET-concepts-success.json",
    ("GET", "/concepts/{id}"): "GET-concepts-id-success.json",
    ("GET", "/concepts/{id}/mastery"): "GET-concepts-id-mastery-success.json",
    ("GET", "/concepts/{id}/sources"): "GET-concepts-id-sources-success.json",
    # Q&A
    ("POST", "/ask"): "POST-ask-success.json",
}

# Status codes that trigger a fixture fallback (when fixtures are enabled)
_FIXTURE_TRIGGER_CODES = {404, 501, 503}

# Session-state key set when any fixture was used in a page render cycle
_FIXTURE_USED_KEY = "_ke_fixture_used"

# Sentinel returned by get_fixture_direct when fixtures are disabled
_FIXTURES_DISABLED_SENTINEL: dict[str, Any] = {
    "ok": False,
    "status_code": None,
    "data": None,
    "error": "Fixtures disabled: set LEARNFLOW_DEV_FIXTURES=1",
}


# ---------------------------------------------------------------------------
# Opt-in gate
# ---------------------------------------------------------------------------


def _fixtures_enabled() -> bool:
    """Return True only when an explicit dev-fixture opt-in env var is set.

    Reads ``LEARNFLOW_DEV_FIXTURES`` (canonical) or ``DEV_FIXTURES_ENABLED``
    (alias).  Truthy values are ``1``, ``true``, ``yes``, ``on`` (case-
    insensitive).  Any other value — including unset — means disabled.
    """
    _truthy = {"1", "true", "yes", "on"}
    raw = os.environ.get("LEARNFLOW_DEV_FIXTURES") or os.environ.get("DEV_FIXTURES_ENABLED", "")
    return raw.strip().lower() in _truthy


# ---------------------------------------------------------------------------
# Internal fixture helpers
# ---------------------------------------------------------------------------


def _load_fixture(filename: str) -> Any:
    """Load and parse a fixture JSON file."""
    path = _FIXTURE_ROOT / filename
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _ok_fixture(filename: str) -> dict[str, Any]:
    """Return a successful-looking envelope wrapping fixture data."""
    data = _load_fixture(filename)
    return {"ok": True, "status_code": 200, "data": data, "error": None, "_fixture": True}


def _mark_fixture_used() -> None:
    """Record that fixture data was used during this render cycle."""
    st.session_state[_FIXTURE_USED_KEY] = True
    logger.warning("KE fixture fallback active — serving pre-built fixture data")


def is_fixture_response(result: dict[str, Any]) -> bool:
    """Return True when *result* came from the fixture layer."""
    return bool(result.get("_fixture"))


def render_fixture_banner() -> None:
    """Render a visible DEV FIXTURE banner inside the current Streamlit container."""
    st.info(
        "⚠️ **DEV FIXTURE** — This page is showing pre-built fixture data because the "
        "backend endpoint is not yet available. Data is realistic but not real.",
        icon="🔧",
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def get_or_fixture(
    base_url: str,
    path: str,
    *,
    get_endpoint_fn: Any,
) -> dict[str, Any]:
    """Call ``get_endpoint_fn`` and fall back to a fixture on fixture-trigger status codes.

    When fixtures are disabled (default), the upstream result is always returned
    unchanged — including 404/501/503 and None-status transport failures — so
    callers fall through to their error-state rendering.

    When fixtures are enabled and the upstream status is a fixture-trigger code
    and a fixture file exists for the path, the fixture envelope is returned.

    Parameters
    ----------
    base_url:
        The versioned API base URL (e.g. ``http://127.0.0.1:8000/api/v1``).
    path:
        The endpoint path relative to *base_url* (e.g. ``/notes``).
    get_endpoint_fn:
        The ``api.get_endpoint`` callable.

    """
    result = get_endpoint_fn(base_url, path)

    if result["ok"]:
        return result

    # When fixtures are disabled, return the genuine error envelope unchanged.
    if not _fixtures_enabled():
        return result

    # Only fall back when the status code is one of the fixture-trigger codes.
    # Network errors (None status_code) are returned as-is even when fixtures are enabled.
    status = result.get("status_code")
    if status not in _FIXTURE_TRIGGER_CODES:
        return result

    fixture_filename = _resolve_fixture("GET", path)
    if fixture_filename is None:
        return result

    if not (_FIXTURE_ROOT / fixture_filename).exists():
        logger.warning("Fixture file missing: %s", fixture_filename)
        return result

    _mark_fixture_used()
    return _ok_fixture(fixture_filename)


def post_or_fixture(
    base_url: str,
    path: str,
    payload: dict[str, Any],
    *,
    post_endpoint_fn: Any,
    fixture_override: str | None = None,
) -> dict[str, Any]:
    """POST to the API and fall back to a fixture on fixture-trigger status codes.

    ``post_endpoint_fn`` is **always** called first.  When fixtures are
    disabled (default), the upstream result is returned unchanged regardless
    of status code, so ``fixture_override`` has no effect.  When fixtures are
    enabled and the real API call failed with a fixture-trigger status,
    ``fixture_override`` (if provided) or the path-based fixture map is used.

    Parameters
    ----------
    base_url:
        The versioned API base URL.
    path:
        The endpoint path (e.g. ``/ask``).
    payload:
        The JSON body to POST.
    post_endpoint_fn:
        The ``api.post_endpoint`` callable.
    fixture_override:
        When fixtures are enabled and the API fails with a trigger status,
        serve this specific fixture filename instead of the path-mapped one.

    """
    result = post_endpoint_fn(base_url, path, payload)

    if result["ok"]:
        return result

    # When fixtures are disabled, return the genuine error envelope unchanged.
    if not _fixtures_enabled():
        return result

    status = result.get("status_code")
    if status not in _FIXTURE_TRIGGER_CODES:
        return result

    fixture_filename = fixture_override or _resolve_fixture("POST", path)
    if fixture_filename is None:
        return result

    if not (_FIXTURE_ROOT / fixture_filename).exists():
        logger.warning("Fixture file missing: %s", fixture_filename)
        return result

    _mark_fixture_used()
    return _ok_fixture(fixture_filename)


def get_fixture_direct(pattern: str, method: str = "GET") -> dict[str, Any]:
    """Return fixture data directly for a path pattern without hitting the API.

    When fixtures are disabled, returns a sentinel error envelope.

    ``pattern`` is a key from ``_FIXTURE_MAP`` such as ``"/notes"`` or
    ``"/concepts/{id}"``.
    """
    if not _fixtures_enabled():
        return dict(_FIXTURES_DISABLED_SENTINEL)

    filename = _FIXTURE_MAP.get((method, pattern))
    if filename is None:
        return {
            "ok": False,
            "status_code": None,
            "data": None,
            "error": f"No fixture for {method} {pattern}",
        }
    if not (_FIXTURE_ROOT / filename).exists():
        return {
            "ok": False,
            "status_code": None,
            "data": None,
            "error": f"Fixture file missing: {filename}",
        }
    _mark_fixture_used()
    return _ok_fixture(filename)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _resolve_fixture(method: str, path: str) -> str | None:
    """Map a concrete path to a fixture filename.

    Replaces UUID-looking path segments with ``{id}`` to match the fixture map.
    """
    import re  # local import to keep module-level imports lean

    normalised = re.sub(
        r"/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
        "/{id}",
        path,
        flags=re.IGNORECASE,
    )
    normalised = normalised.split("?")[0]
    return _FIXTURE_MAP.get((method, normalised))
