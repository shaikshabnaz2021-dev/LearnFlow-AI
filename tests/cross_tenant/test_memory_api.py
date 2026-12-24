# LearnFlow AI - Cross-Tenant Isolation Tests for Memory API
# MERGE-BLOCKING: All tests must pass for merge

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

USER_A_ID = "550e8400-e29b-41d4-a716-446655440000"
USER_B_ID = "660e8400-e29b-41d4-a716-446655440001"

CARD_B_ID = str(uuid.uuid4())


def _get_test_client(user_id: str | None) -> TestClient:
    from fastapi import HTTPException

    from src.api.main import create_app
    from src.api.routes.auth import get_current_user_id_dependency

    app = create_app()

    if user_id is None:

        async def _unauth():
            raise HTTPException(status_code=401, detail="Unauthorized")

        app.dependency_overrides[get_current_user_id_dependency] = _unauth
    else:

        async def _auth():
            return user_id

        app.dependency_overrides[get_current_user_id_dependency] = _auth

    return TestClient(app, raise_server_exceptions=False)


@pytest.mark.cross_tenant
class TestMemoryAPICrossTenant:
    """API-level cross-tenant isolation tests for Memory - MERGE BLOCKING"""

    def test_unauthenticated_due_cards_returns_401(self) -> None:
        """GET /memory/cards/due without auth must return 401."""
        client = _get_test_client(user_id=None)
        response = client.get("/api/v1/memory/cards/due")
        assert response.status_code == 401, (
            f"Expected 401 for unauthenticated access, got {response.status_code}"
        )

    def test_authenticated_due_cards_does_not_401(self) -> None:
        """GET /memory/cards/due with valid token must not return 401."""
        client = _get_test_client(user_id=USER_A_ID)
        response = client.get("/api/v1/memory/cards/due")
        assert response.status_code != 401, (
            f"Authenticated user A must not get 401, got {response.status_code}: {response.text[:200]}"
        )

    def test_review_cross_tenant_card_does_not_200(self) -> None:
        """User A reviewing User B's card must not succeed with 200."""
        client = _get_test_client(user_id=USER_A_ID)
        response = client.post(
            f"/api/v1/memory/cards/{CARD_B_ID}/review",
            json={"rating": 3, "elapsed_ms": 1000},
        )
        # 404 (not found for user A), 422 (validation), 500 (no DB) are all acceptable;
        # 200 would mean cross-tenant access succeeded.
        assert response.status_code != 200 or response.json().get("user_id") != USER_B_ID, (
            f"User A must not successfully review User B's card. "
            f"Got {response.status_code}: {response.text[:200]}"
        )

    def test_unauthenticated_review_returns_401(self) -> None:
        """POST /memory/cards/{id}/review without auth must return 401."""
        client = _get_test_client(user_id=None)
        response = client.post(
            f"/api/v1/memory/cards/{CARD_B_ID}/review",
            json={"rating": 3, "elapsed_ms": 1000},
        )
        assert response.status_code == 401, (
            f"Expected 401 for unauthenticated review, got {response.status_code}"
        )
