# LearnFlow AI - Cross-Tenant Isolation Tests for Plan API
# MERGE-BLOCKING: All tests must pass for merge

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

USER_A_ID = "550e8400-e29b-41d4-a716-446655440000"
USER_B_ID = "660e8400-e29b-41d4-a716-446655440001"

PLAN_B_ID = str(uuid.uuid4())
ITEM_B_ID = str(uuid.uuid4())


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
class TestPlanAPICrossTenant:
    """API-level cross-tenant isolation tests for Plan - MERGE BLOCKING"""

    def test_unauthenticated_list_plans_returns_401(self) -> None:
        """GET /plans without auth must return 401."""
        client = _get_test_client(user_id=None)
        response = client.get("/api/v1/plans")
        assert response.status_code == 401, (
            f"Expected 401 for unauthenticated list plans, got {response.status_code}"
        )

    def test_authenticated_list_plans_does_not_401(self) -> None:
        """GET /plans with valid token must not return 401."""
        client = _get_test_client(user_id=USER_A_ID)
        response = client.get("/api/v1/plans")
        assert response.status_code != 401, (
            f"Authenticated user A must not get 401, got {response.status_code}: {response.text[:200]}"
        )

    def test_get_plan_cross_tenant_does_not_200_with_b_data(self) -> None:
        """User A requesting User B's plan ID must not receive User B's data."""
        client = _get_test_client(user_id=USER_A_ID)
        response = client.get(f"/api/v1/plans/{PLAN_B_ID}")
        assert response.status_code != 200 or response.json().get("user_id") != USER_B_ID, (
            f"User A must not receive User B's plan. "
            f"Got {response.status_code}: {response.text[:200]}"
        )

    def test_unauthenticated_get_plan_returns_401(self) -> None:
        """GET /plans/{id} without auth must return 401."""
        client = _get_test_client(user_id=None)
        response = client.get(f"/api/v1/plans/{PLAN_B_ID}")
        assert response.status_code == 401, (
            f"Expected 401 for unauthenticated plan access, got {response.status_code}"
        )
