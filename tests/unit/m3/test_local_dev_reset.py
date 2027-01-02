# Regression tests for POST /api/v1/auth/local-dev/reset (LEARNFLOW-22).

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

USER_EMAIL = "resetuser@example.com"
PASSWORD = "TestP@ss123!"


def _build_auth_app():
    import src.api.routes.auth as auth_routes

    app = FastAPI()
    app.include_router(auth_routes.router, prefix="/api/v1")
    return app


class TestLocalDevResetRoute:
    def _run(self, auth_stub, monkeypatch=None, env_overrides=None):
        import src.api.routes.auth as auth_routes
        import src.shared.config as config_mod

        if env_overrides:
            for k, v in env_overrides.items():
                setattr(config_mod.settings, k, v)

        with patch.object(auth_routes, "get_cognito_auth", return_value=auth_stub):
            app = _build_auth_app()
            client = TestClient(app)
            return client.post(
                "/api/v1/auth/local-dev/reset",
                json={"email": USER_EMAIL, "password": PASSWORD},
            )

    def test_happy_path_returns_tokens(self, monkeypatch):
        import src.shared.config as config_mod

        monkeypatch.setattr(config_mod.settings, "AUTH_LOCAL_DEV_MODE", True)
        monkeypatch.setattr(config_mod.settings, "ENVIRONMENT", "development")

        from src.infrastructure.auth.local_dev import LocalDevAuth

        stub = MagicMock(spec=LocalDevAuth)
        stub.reset_password = AsyncMock(
            return_value={
                "access_token": "at",
                "refresh_token": "rt",
                "id_token": "it",
                "expires_in": 3600,
            }
        )
        resp = self._run(stub)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["access_token"] == "at"
        assert body["refresh_token"] == "rt"
        assert body["id_token"] == "it"

    def test_disabled_local_dev_mode_returns_404(self, monkeypatch):
        import src.shared.config as config_mod

        monkeypatch.setattr(config_mod.settings, "AUTH_LOCAL_DEV_MODE", False)
        monkeypatch.setattr(config_mod.settings, "ENVIRONMENT", "development")

        stub = MagicMock()
        resp = self._run(stub)
        assert resp.status_code == 404

    def test_production_environment_returns_404(self, monkeypatch):
        import src.shared.config as config_mod

        monkeypatch.setattr(config_mod.settings, "AUTH_LOCAL_DEV_MODE", True)
        monkeypatch.setattr(config_mod.settings, "ENVIRONMENT", "production")

        stub = MagicMock()
        resp = self._run(stub)
        assert resp.status_code == 404

    def test_non_localdev_provider_returns_404(self, monkeypatch):
        import src.shared.config as config_mod

        monkeypatch.setattr(config_mod.settings, "AUTH_LOCAL_DEV_MODE", True)
        monkeypatch.setattr(config_mod.settings, "ENVIRONMENT", "development")

        stub = MagicMock()  # not a LocalDevAuth instance
        resp = self._run(stub)
        assert resp.status_code == 404

    def test_unknown_email_maps_to_404(self, monkeypatch):
        import src.shared.config as config_mod
        from src.shared.exceptions import InvalidCredentialsError

        monkeypatch.setattr(config_mod.settings, "AUTH_LOCAL_DEV_MODE", True)
        monkeypatch.setattr(config_mod.settings, "ENVIRONMENT", "development")

        from src.infrastructure.auth.local_dev import LocalDevAuth

        stub = MagicMock(spec=LocalDevAuth)
        stub.reset_password = AsyncMock(side_effect=InvalidCredentialsError())
        resp = self._run(stub)
        assert resp.status_code == 404


class TestLocalDevAuthResetPasswordUnit:
    def _provider(self, monkeypatch, existing_user_id=None):
        import src.infrastructure.auth.local_dev as local_dev_module

        provider = local_dev_module.LocalDevAuth()
        session = AsyncMock()
        result = MagicMock()
        result.scalar_one_or_none.return_value = existing_user_id
        session.execute = AsyncMock(return_value=result)
        session.commit = AsyncMock()
        ctx = AsyncMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=False)
        monkeypatch.setattr(local_dev_module, "get_db_session", lambda *a, **k: ctx)
        monkeypatch.setattr(provider, "_store_credentials", AsyncMock())
        return provider, session

    @pytest.mark.asyncio
    async def test_existing_account_returns_tokens(self, monkeypatch):
        import uuid

        uid = str(uuid.uuid4())
        provider, session = self._provider(monkeypatch, existing_user_id=uid)
        # patch _issue_tokens to avoid redis
        provider._issue_tokens = MagicMock(return_value={"access_token": "at", "refresh_token": "rt", "id_token": "it", "expires_in": 3600})
        tokens = await provider.reset_password(USER_EMAIL, PASSWORD)
        assert tokens["access_token"] == "at"
        provider._store_credentials.assert_awaited_once()
        session.execute.assert_awaited()

    @pytest.mark.asyncio
    async def test_unknown_email_raises_invalid_credentials(self, monkeypatch):
        from src.shared.exceptions import InvalidCredentialsError

        provider, session = self._provider(monkeypatch, existing_user_id=None)
        with pytest.raises(InvalidCredentialsError):
            await provider.reset_password(USER_EMAIL, PASSWORD)
