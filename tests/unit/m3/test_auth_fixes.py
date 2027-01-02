# LearnFlow AI - LEARNFLOW-21/22 auth regression tests
#
# Covers:
#   - UserSignupRequest carries the fields the signup route reads (no
#     "'UserSignupRequest' object has no attribute 'timezone'" 500s)
#   - POST /api/v1/auth/signup succeeds (201) or fails with 422/409/503 — never 500
#   - CognitoAuth.sign_up implements a real flow (boto3 mocked) instead of raising
#     NotImplementedError
#   - Local development auth mode (opt-in, default OFF) works end to end
#   - Startup auth configuration validation fails fast in production
#
# Tests are unit tests (no live DB / no network) using FastAPI TestClient with
# patched dependencies, mirroring tests/unit/m3/test_m3_acceptance.py.

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

USER_EMAIL = "newuser@example.com"
PASSWORD = "TestP@ss123!"


def _async_ctx(session_mock):
    ctx = AsyncMock()
    ctx.__aenter__ = AsyncMock(return_value=session_mock)
    ctx.__aexit__ = AsyncMock(return_value=False)
    return ctx


def _db_session_mock(existing_user=None):
    session = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = existing_user
    session.execute = AsyncMock(return_value=result)
    session.commit = AsyncMock()
    session.add = MagicMock()
    return session


def _build_error_handler(app: FastAPI):
    from src.shared.exceptions import LearnFlowError

    @app.exception_handler(LearnFlowError)
    async def _handler(request: Request, exc: LearnFlowError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


def _build_auth_app():
    import src.api.routes.auth as auth_routes

    app = FastAPI()
    _build_error_handler(app)
    app.include_router(auth_routes.router, prefix="/api/v1")
    return app


def _signup_payload():
    return {"email": USER_EMAIL, "password": PASSWORD, "full_name": "Test User"}


class TestSignupSchema:
    """LEARNFLOW-21: schema fields and route handler must agree."""

    def test_optional_profile_fields_default_like_users_table(self):
        from src.api.schemas.auth import UserSignupRequest

        req = UserSignupRequest(**_signup_payload())
        assert req.timezone == "UTC"
        assert req.locale == "en-IN"
        assert req.weekly_time_budget_minutes == 300

    def test_explicit_profile_fields_are_accepted(self):
        import pydantic

        from src.api.schemas.auth import UserSignupRequest

        req = UserSignupRequest(
            email=USER_EMAIL,
            password=PASSWORD,
            full_name="Test User",
            timezone="Asia/Kolkata",
            locale="en",
            weekly_time_budget_minutes=120,
        )
        assert req.timezone == "Asia/Kolkata"
        assert req.weekly_time_budget_minutes == 120

    def test_short_password_is_a_validation_error_not_a_500(self):
        import pydantic

        from src.api.schemas.auth import UserSignupRequest

        with pytest.raises(pydantic.ValidationError):
            UserSignupRequest(email=USER_EMAIL, password="short", full_name=None)


class TestSignupRoute:
    """LEARNFLOW-21: signup endpoint status codes."""

    def _run(self, cognito_stub):
        import src.api.routes.auth as auth_routes

        with patch.object(auth_routes, "get_cognito_auth", return_value=cognito_stub):
            app = _build_auth_app()
            client = TestClient(app)
            return client.post("/api/v1/auth/signup", json=_signup_payload())

    def test_minimal_payload_succeeds_with_201(self):
        stub = MagicMock()
        stub.sign_up = AsyncMock(
            return_value={
                "access_token": "at",
                "refresh_token": "rt",
                "id_token": "it",
                "expires_in": 3600,
            }
        )
        resp = self._run(stub)
        assert resp.status_code == 201, resp.text
        body = resp.json()
        assert body["access_token"] == "at"
        _, kwargs = stub.sign_up.await_args
        assert kwargs["email"] == USER_EMAIL
        assert kwargs["attributes"]["timezone"] == "UTC"
        assert kwargs["attributes"]["locale"] == "en-IN"
        assert kwargs["attributes"]["weekly_time_budget_minutes"] == 300

    def test_duplicate_email_returns_409(self):
        from src.shared.exceptions import DuplicateResourceError

        stub = MagicMock()
        stub.sign_up = AsyncMock(side_effect=DuplicateResourceError("User", "email"))
        resp = self._run(stub)
        assert resp.status_code == 409

    def test_missing_cognito_config_returns_503(self):
        from src.shared.exceptions import ConfigurationError

        stub = MagicMock()
        stub.sign_up = AsyncMock(
            side_effect=ConfigurationError("Cognito is not configured")
        )
        resp = self._run(stub)
        assert resp.status_code == 503

    def test_missing_password_returns_422(self):
        import src.api.routes.auth as auth_routes

        stub = MagicMock()
        stub.sign_up = AsyncMock()
        with patch.object(auth_routes, "get_cognito_auth", return_value=stub):
            app = _build_auth_app()
            client = TestClient(app)
            resp = client.post(
                "/api/v1/auth/signup", json={"email": USER_EMAIL, "full_name": "x"}
            )
        assert resp.status_code == 422


class TestLoginRouteConfigurationError:
    """LEARNFLOW-22 item 4: empty COGNITO_CLIENT_SECRET must surface as 503, not 500."""

    def test_invalid_credentials_map_to_401(self):
        import src.api.routes.auth as auth_routes
        from src.shared.exceptions import InvalidCredentialsError

        stub = MagicMock()
        stub.initiate_auth = AsyncMock(side_effect=InvalidCredentialsError())
        with patch.object(auth_routes, "get_cognito_auth", return_value=stub):
            app = _build_auth_app()
            client = TestClient(app)
            response = client.post(
                "/api/v1/auth/login", json={"email": USER_EMAIL, "password": PASSWORD}
            )

        assert response.status_code == 401

    def test_configuration_error_maps_to_503(self):
        import src.api.routes.auth as auth_routes
        from src.shared.exceptions import ConfigurationError

        stub = MagicMock()
        stub.initiate_auth = AsyncMock(
            side_effect=ConfigurationError("Client secret required for authentication")
        )
        with patch.object(auth_routes, "get_cognito_auth", return_value=stub):
            app = _build_auth_app()
            client = TestClient(app)
            resp = client.post(
                "/api/v1/auth/login", json={"email": USER_EMAIL, "password": PASSWORD}
            )
        assert resp.status_code == 503, resp.text


class TestCognitoSignUpFlow:
    """LEARNFLOW-22: CognitoAuth.sign_up performs a real (mocked SDK) flow."""

    def _make_auth(self, monkeypatch, with_secret=True):
        import src.infrastructure.auth.cognito as cognito_module

        monkeypatch.setattr(
            cognito_module.settings,
            "COGNITO_USER_POOL_ID",
            "pool-id" if with_secret else None,
        )
        monkeypatch.setattr(cognito_module.settings, "COGNITO_CLIENT_ID", "client-id")
        monkeypatch.setattr(
            cognito_module.settings,
            "COGNITO_CLIENT_SECRET",
            "client-secret" if with_secret else None,
        )
        return cognito_module.CognitoAuth()

    def test_sign_up_calls_cognito_sign_up_api_with_secret_hash(self, monkeypatch):
        import src.infrastructure.auth.cognito as cognito_module

        auth = self._make_auth(monkeypatch)

        fake_client = MagicMock()
        fake_client.sign_up = MagicMock(return_value={"UserSub": "sub-1"})

        captured = {}

        def fake_boto_client(service, region_name=None):
            captured["service"] = service
            return fake_client

        monkeypatch.setattr("boto3.client", fake_boto_client)

        auth.initiate_auth = AsyncMock(
            return_value={"access_token": "at", "expires_in": 3600}
        )

        tokens = asyncio.run(
            auth.sign_up(
                USER_EMAIL,
                PASSWORD,
                {"full_name": "Test User", "timezone": "UTC", "locale": "en-IN"},
            )
        )

        assert captured["service"] == "cognito-idp"
        kwargs = fake_client.sign_up.call_args.kwargs
        assert kwargs["ClientId"] == "client-id"
        assert kwargs["Username"] == USER_EMAIL
        assert kwargs["SecretHash"]
        assert {"Name": "email", "Value": USER_EMAIL} in kwargs["UserAttributes"]
        assert tokens["access_token"] == "at"

    def test_sign_up_without_configuration_raises_configuration_error(self, monkeypatch):
        import src.infrastructure.auth.cognito as cognito_module
        from src.shared.exceptions import ConfigurationError

        auth = self._make_auth(monkeypatch, with_secret=False)
        with pytest.raises(ConfigurationError):
            asyncio.run(auth.sign_up(USER_EMAIL, PASSWORD, None))

    def test_existing_username_maps_to_duplicate_resource_error(self, monkeypatch):
        import src.infrastructure.auth.cognito as cognito_module
        from src.shared.exceptions import DuplicateResourceError

        auth = self._make_auth(monkeypatch)

        err = Exception("boom")
        err.response = {"Error": {"Code": "UsernameExistsException"}}
        fake_client = MagicMock()
        fake_client.sign_up = MagicMock(side_effect=err)
        monkeypatch.setattr("boto3.client", MagicMock(return_value=fake_client))

        with pytest.raises(DuplicateResourceError):
            asyncio.run(auth.sign_up(USER_EMAIL, PASSWORD, None))

    def test_unconfirmed_signup_returns_tokenless_result(self, monkeypatch):
        import src.infrastructure.auth.cognito as cognito_module
        from src.shared.exceptions import InvalidCredentialsError

        auth = self._make_auth(monkeypatch)
        fake_client = MagicMock()
        fake_client.sign_up = MagicMock(return_value={"UserSub": "sub-1"})
        monkeypatch.setattr("boto3.client", MagicMock(return_value=fake_client))
        auth.initiate_auth = AsyncMock(side_effect=InvalidCredentialsError)

        tokens = asyncio.run(auth.sign_up(USER_EMAIL, PASSWORD, None))
        assert tokens["access_token"] is None


class TestLocalDevAuthFlow:
    """LEARNFLOW-22: opt-in local-development auth works end to end."""

    def _make_provider(self, monkeypatch, existing_user=None):
        import src.infrastructure.auth.local_dev as local_dev_module

        provider = local_dev_module.LocalDevAuth()
        session = _db_session_mock(existing_user=existing_user)
        ctx = _async_ctx(session)
        monkeypatch.setattr(local_dev_module, "get_db_session_for_user", lambda *a, **k: ctx)
        return provider, session

    def test_signup_then_login_end_to_end(self, monkeypatch):
        provider, session = self._make_provider(monkeypatch)

        tokens = asyncio.run(
            provider.sign_up(
                USER_EMAIL,
                PASSWORD,
                {"full_name": "Test User", "timezone": "UTC", "locale": "en-IN"},
            )
        )
        assert tokens["access_token"]
        assert session.add.called
        tenant_context = session.execute.await_args_list[0]
        # Verify the context was initialized
        assert session.execute.called


        login_tokens = asyncio.run(provider.initiate_auth(USER_EMAIL, PASSWORD))
        assert login_tokens["access_token"]

        claims = asyncio.run(provider.verify_access_token(login_tokens["access_token"]))
        assert claims["sub"]
        assert claims["token_use"] == "access"
        assert provider.get_user_id_from_claims(claims) == claims["sub"]

        refreshed = asyncio.run(provider.refresh_access_token(login_tokens["refresh_token"]))
        assert refreshed["access_token"]

        assert asyncio.run(provider.revoke_token(login_tokens["refresh_token"])) is True

    def test_wrong_password_raises_invalid_credentials(self, monkeypatch):
        from src.shared.exceptions import InvalidCredentialsError

        provider, _ = self._make_provider(monkeypatch)
        asyncio.run(provider.sign_up(USER_EMAIL, PASSWORD, None))
        with pytest.raises(InvalidCredentialsError):
            asyncio.run(provider.initiate_auth(USER_EMAIL, "WrongP@ss123!"))

    def test_duplicate_email_raises_duplicate_resource_error(self, monkeypatch):
        from src.shared.exceptions import DuplicateResourceError

        existing = object()
        provider, _ = self._make_provider(monkeypatch, existing_user=existing)
        with pytest.raises(DuplicateResourceError):
            asyncio.run(provider.sign_up(USER_EMAIL, PASSWORD, None))

    def test_duplicate_email_integrity_error_maps_to_duplicate_resource(self, monkeypatch):
        from sqlalchemy.exc import IntegrityError

        import src.infrastructure.auth.local_dev as local_dev_module
        from src.shared.exceptions import DuplicateResourceError

        provider, _ = self._make_provider(monkeypatch)
        duplicate = Exception('duplicate key violates constraint "uk_users_email"')
        duplicate.sqlstate = "23505"
        integrity_error = IntegrityError("insert", {}, duplicate)
        ctx = _async_ctx(_db_session_mock())
        ctx.__aexit__ = AsyncMock(side_effect=integrity_error)
        monkeypatch.setattr(local_dev_module, "get_db_session_for_user", lambda *a, **k: ctx)

        with pytest.raises(DuplicateResourceError):
            asyncio.run(provider.sign_up(USER_EMAIL, PASSWORD, None))

    def test_refresh_with_unknown_token_is_revoked(self, monkeypatch):
        from src.shared.exceptions import TokenRevokedError

        provider, _ = self._make_provider(monkeypatch)
        with pytest.raises(TokenRevokedError):
            asyncio.run(provider.refresh_access_token("unknown-token"))


class TestAuthConfigurationValidation:
    """LEARNFLOW-22 item 4: fail fast at startup in production."""

    def _set(self, monkeypatch, environment, local_mode, secret="secret", client="client", pool="pool"):
        import src.infrastructure.auth.cognito as cognito_module

        monkeypatch.setattr(cognito_module.settings, "ENVIRONMENT", environment)
        monkeypatch.setattr(cognito_module.settings, "AUTH_LOCAL_DEV_MODE", local_mode)
        monkeypatch.setattr(cognito_module.settings, "COGNITO_USER_POOL_ID", pool)
        monkeypatch.setattr(cognito_module.settings, "COGNITO_CLIENT_ID", client)
        monkeypatch.setattr(cognito_module.settings, "COGNITO_CLIENT_SECRET", secret)

    def test_production_missing_client_secret_raises(self, monkeypatch):
        import src.infrastructure.auth.cognito as cognito_module
        from src.shared.exceptions import ConfigurationError

        self._set(monkeypatch, "production", False, secret=None)
        with pytest.raises(ConfigurationError) as excinfo:
            cognito_module.validate_auth_configuration()
        assert "COGNITO_CLIENT_SECRET" in str(excinfo.value)

    def test_production_with_local_dev_mode_raises(self, monkeypatch):
        import src.infrastructure.auth.cognito as cognito_module
        from src.shared.exceptions import ConfigurationError

        self._set(monkeypatch, "production", True)
        with pytest.raises(ConfigurationError):
            cognito_module.validate_auth_configuration()

    def test_fully_configured_production_passes(self, monkeypatch):
        import src.infrastructure.auth.cognito as cognito_module

        self._set(monkeypatch, "production", False)
        assert cognito_module.validate_auth_configuration() is None

    def test_development_without_cognito_config_does_not_raise(self, monkeypatch):
        import src.infrastructure.auth.cognito as cognito_module

        self._set(monkeypatch, "development", False, secret=None, client=None, pool=None)
        assert cognito_module.validate_auth_configuration() is None

    def test_local_dev_mode_selected_only_when_enabled(self, monkeypatch):
        import src.infrastructure.auth.cognito as cognito_module
        import src.infrastructure.auth.local_dev as local_dev_module

        monkeypatch.setattr(cognito_module, "_cognito_auth", None)
        monkeypatch.setattr(cognito_module, "_local_dev_auth", None)

        monkeypatch.setattr(
            cognito_module.settings, "AUTH_LOCAL_DEV_MODE", False
        )
        provider_off = cognito_module.get_cognito_auth()
        assert isinstance(provider_off, cognito_module.CognitoAuth)

        monkeypatch.setattr(
            cognito_module.settings, "AUTH_LOCAL_DEV_MODE", True
        )
        provider_on = cognito_module.get_cognito_auth()
        assert isinstance(provider_on, local_dev_module.LocalDevAuth)
        assert cognito_module.get_cognito_auth() is provider_on
