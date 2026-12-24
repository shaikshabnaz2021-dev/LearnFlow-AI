"""Fixture layer for the Knowledge Engine frontend.

When the backend returns 404, 501, or is unreachable, this module serves
pre-built fixture JSON so pages render with realistic data during development.

The switch is transparent at the call site: callers receive the same
``{"ok", "status_code", "data", "error"}`` envelope as ``api.get_endpoint``.

A DEV FIXTURE banner is exposed for pages to render when fixture data is in
use; callers check ``is_fixture_response(result)`` and call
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
# Fixture data root
# ---------------------------------------------------------------------------

_FIXTURE_ROOT = (
    pathlib.Path(__file__).resolve().parents[3]  # repo root
    / ".worktrees"
    / "spec-ke-contracts"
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

# Status codes that trigger a fixture fallback
_FIXTURE_TRIGGER_CODES = {404, 501, 503}

# Session-state key set when any fixture was used in a page render cycle
_FIXTURE_USED_KEY = "_ke_fixture_used"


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
    """Call ``get_endpoint_fn`` and fall back to a fixture on 404/501.

    Parameters
    ----------
    base_url:
        The versioned API base URL (e.g. ``http://127.0.0.1:8080/api/v1``).
    path:
        The endpoint path relative to *base_url* (e.g. ``/notes``).
    get_endpoint_fn:
        The ``api.get_endpoint`` callable.
    """
    result = get_endpoint_fn(base_url, path)

    if result["ok"]:
        return result

    # Only fall back when the status code is one of the fixture-trigger codes.
    # Network errors (None status_code) are returned as-is.
    status = result.get("status_code")
    if status not in _FIXTURE_TRIGGER_CODES:
        return result

    # Resolve fixture filename
    fixture_filename = _resolve_fixture("GET", path)
    if fixture_filename is None:
        return result  # no fixture for this path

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
    """POST to the API and fall back to a fixture on 404/501.

    Parameters
    ----------
    fixture_override:
        When provided, always serve this fixture filename regardless of the
        API response (useful when the entire endpoint is not implemented yet).
    """
    if fixture_override and not _api_online():
        _mark_fixture_used()
        return _ok_fixture(fixture_override)

    result = post_endpoint_fn(base_url, path, payload)

    if result["ok"]:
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

    ``pattern`` is a key from ``_FIXTURE_MAP`` such as ``"/notes"`` or
    ``"/concepts/{id}"``.
    """
    filename = _FIXTURE_MAP.get((method, pattern))
    if filename is None:
        return {"ok": False, "status_code": None, "data": None, "error": f"No fixture for {method} {pattern}"}
    if not (_FIXTURE_ROOT / filename).exists():
        return {"ok": False, "status_code": None, "data": None, "error": f"Fixture file missing: {filename}"}
    _mark_fixture_used()
    return _ok_fixture(filename)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

_UUID_SEGMENT_PATTERNS = (
    "/notes/",
    "/concepts/",
    "/sources/",
)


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
    # Strip query string
    normalised = normalised.split("?")[0]
    return _FIXTURE_MAP.get((method, normalised))


def _api_online() -> bool:
    """Best-effort check: return True when the API base URL env var is set and
    looks like a real host (not localhost/127.0.0.1)."""
    base = os.environ.get("API_BASE_URL", "")
    if not base:
        return False
    return "127.0.0.1" not in base and "localhost" not in base
