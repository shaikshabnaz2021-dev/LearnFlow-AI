# LearnFlow AI - Cognito Authentication
# JWT verification, token management, Cognito integration

import base64
import hashlib
import hmac
import time
from typing import Any

import httpx
import jwt
from fastapi import Request
from jwt.algorithms import RSAAlgorithm
from jwt.exceptions import ExpiredSignatureError, InvalidTokenError, PyJWTError

from src.shared import get_logger, settings
from src.shared.exceptions import (
    AuthenticationError,
    ConfigurationError,
    DuplicateResourceError,
    InvalidCredentialsError,
    TokenExpiredError,
    TokenInvalidError,
    TokenRevokedError,
    ValidationError,
)


logger = get_logger("cognito")


class CognitoAuth:
    """Cognito authentication handler for JWT verification and token management."""

    def __init__(self):
        self.user_pool_id = settings.COGNITO_USER_POOL_ID
        self.client_id = settings.COGNITO_CLIENT_ID
        self.client_secret = settings.COGNITO_CLIENT_SECRET
        self.region = settings.COGNITO_REGION
        self.jwks_url = (
            settings.COGNITO_JWKS_URL
            or f"https://cognito-idp.{self.region}.amazonaws.com/{self.user_pool_id}/.well-known/jwks.json"
        )
        self._jwks_cache: dict | None = None
        self._jwks_fetched_at: float = 0
        self._jwks_ttl = 3600  # 1 hour cache

    async def _fetch_jwks(self) -> dict:
        """Fetch JWKS from Cognito with caching."""
        now = time.time()
        if self._jwks_cache and (now - self._jwks_fetched_at) < self._jwks_ttl:
            return self._jwks_cache

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(self.jwks_url)
            response.raise_for_status()
            self._jwks_cache = response.json()
            self._jwks_fetched_at = now
            logger.info("JWKS fetched and cached")
            return self._jwks_cache

    def _get_signing_key(self, kid: str) -> Any:
        """Get RSA public key from JWKS by key ID."""
        jwks = self._jwks_cache or {}
        for key in jwks.get("keys", []):
            if key.get("kid") == kid:
                return RSAAlgorithm.from_jwk(key)
        raise TokenInvalidError  # Signing key not found in JWKS

    async def verify_token(self, token: str) -> dict[str, Any]:
        """Verify Cognito JWT token.
        Returns decoded claims if valid.
        """
        try:
            # Get unverified header to extract kid
            unverified_header = jwt.get_unverified_header(token)
            kid = unverified_header.get("kid")
            if not kid:
                raise TokenInvalidError  # Token missing 'kid' header

            # Fetch JWKS and convert JWK → RSA public key object
            await self._fetch_jwks()
            signing_key = self._get_signing_key(kid)

            # Verify and decode token (PyJWT 2.x API)
            claims = jwt.decode(
                token,
                signing_key,
                algorithms=["RS256"],
                audience=self.client_id,
                issuer=f"https://cognito-idp.{self.region}.amazonaws.com/{self.user_pool_id}",
                options={"verify_exp": True, "verify_aud": True},
            )

            logger.debug("Token verified", sub=claims.get("sub"), token_use=claims.get("token_use"))
            return claims

        except ExpiredSignatureError:
            raise TokenExpiredError  # Token has expired
        except InvalidTokenError as e:
            raise TokenInvalidError(f"Invalid token claims: {e!s}")
        except PyJWTError as e:
            raise TokenInvalidError(f"Token verification failed: {e!s}")
        except (TokenExpiredError, TokenInvalidError):
            raise
        except Exception as e:
            logger.error("Token verification error", error=str(e))
            raise TokenInvalidError  # Token verification failed

    async def verify_access_token(self, token: str) -> dict[str, Any]:
        """Verify access token specifically."""
        claims = await self.verify_token(token)
        if claims.get("token_use") != "access":
            raise TokenInvalidError  # Token is not an access token
        return claims

    async def verify_id_token(self, token: str) -> dict[str, Any]:
        """Verify ID token specifically."""
        claims = await self.verify_token(token)
        if claims.get("token_use") != "id":
            raise TokenInvalidError  # Token is not an ID token
        return claims

    def get_user_id_from_claims(self, claims: dict[str, Any]) -> str:
        """Extract user ID (sub) from claims."""
        return claims.get("sub", "")

    def get_token_expiry(self, claims: dict[str, Any]) -> int:
        """Get token expiry timestamp."""
        return claims.get("exp", 0)

    def _require_client_config(self) -> None:
        """Fail fast (before any network call) when Cognito is not configured."""
        missing = [
            name
            for name, value in (
                ("COGNITO_USER_POOL_ID", self.user_pool_id),
                ("COGNITO_CLIENT_ID", self.client_id),
                ("COGNITO_CLIENT_SECRET", self.client_secret),
            )
            if not value
        ]
        if missing:
            raise ConfigurationError(
                "Cognito is not configured; missing: " + ", ".join(missing)
            )

    def _secret_hash(self, username: str) -> str:
        """Cognito SECRET_HASH for a confidential client (RFC 2104 HMAC-SHA256)."""
        message = f"{username}{self.client_id}".encode("utf-8")
        digest = hmac.new(self.client_secret.encode("utf-8"), message, hashlib.sha256).digest()
        return base64.b64encode(digest).decode("ascii")

    def _boto_client(self):  # noqa: ANN202 - boto3 client type is dynamic
        """Create a cognito-idp SDK client (boto3 is a declared dependency)."""
        import boto3

        return boto3.client("cognito-idp", region_name=self.region)

    async def refresh_access_token(self, refresh_token: str) -> dict[str, Any]:
        """Refresh access token using refresh token."""
        if not self.client_secret:
            raise ConfigurationError("Client secret required for token refresh")

        token_url = (
            f"https://cognito-idp.{self.region}.amazonaws.com/{self.user_pool_id}/oauth2/token"
        )

        data = {
            "grant_type": "refresh_token",
            "client_id": self.client_id,
            "refresh_token": refresh_token,
        }

        auth = (self.client_id, self.client_secret)

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(token_url, data=data, auth=auth)

        if response.status_code != 200:
            logger.error(
                "Token refresh failed", status=response.status_code, response=response.text
            )
            if response.status_code == 400:
                raise TokenRevokedError  # Refresh token revoked or invalid
            raise AuthenticationError("Token refresh failed")

        tokens = response.json()
        logger.info("Access token refreshed")
        return {
            "access_token": tokens.get("access_token"),
            "id_token": tokens.get("id_token"),
            "expires_in": tokens.get("expires_in", 3600),
            "token_type": tokens.get("token_type", "Bearer"),
        }

    async def revoke_token(self, token: str, token_type: str = "refresh_token") -> bool:
        """Revoke a token (access or refresh)."""
        if not self.client_secret:
            raise ConfigurationError("Client secret required for token revocation")

        revoke_url = (
            f"https://cognito-idp.{self.region}.amazonaws.com/{self.user_pool_id}/oauth2/revoke"
        )

        data = {
            "client_id": self.client_id,
            "token": token,
            "token_type_hint": token_type,
        }

        auth = (self.client_id, self.client_secret)

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(revoke_url, data=data, auth=auth)

        return response.status_code == 200

    async def get_user_info(self, access_token: str) -> dict[str, Any]:
        """Get user info from Cognito UserInfo endpoint."""
        userinfo_url = (
            f"https://cognito-idp.{self.region}.amazonaws.com/{self.user_pool_id}/oauth2/userInfo"
        )

        headers = {"Authorization": f"Bearer {access_token}"}

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(userinfo_url, headers=headers)

        if response.status_code != 200:
            raise AuthenticationError("Failed to fetch user info")

        return response.json()

    async def initiate_auth(self, username: str, password: str) -> dict[str, Any]:
        """Initiate authentication flow (USER_PASSWORD_AUTH)."""
        if not self.client_secret:
            raise ConfigurationError("Client secret required for authentication")

        auth_url = (
            f"https://cognito-idp.{self.region}.amazonaws.com/{self.user_pool_id}/oauth2/token"
        )

        data = {
            "grant_type": "password",
            "client_id": self.client_id,
            "username": username,
            "password": password,
            "scope": "openid email profile",
        }

        auth = (self.client_id, self.client_secret)

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(auth_url, data=data, auth=auth)

        if response.status_code != 200:
            logger.warning("Authentication failed", username=username, status=response.status_code)
            raise InvalidCredentialsError

        tokens = response.json()
        logger.info("User authenticated", username=username)
        return {
            "access_token": tokens.get("access_token"),
            "id_token": tokens.get("id_token"),
            "refresh_token": tokens.get("refresh_token"),
            "expires_in": tokens.get("expires_in", 3600),
            "token_type": tokens.get("token_type", "Bearer"),
        }

    async def sign_up(
        self, email: str, password: str, attributes: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Self-signup through the Cognito SignUp API, then authenticate.

        LEARNFLOW-22: replaces the previous unconditional NotImplementedError.
        Real flow only — the local-development path is provided by
        LocalDevAuth (see get_cognito_auth below).
        """
        self._require_client_config()

        client = self._boto_client()
        user_attributes = [{"Name": "email", "Value": email}]
        attrs = attributes or {}
        if attrs.get("full_name"):
            user_attributes.append({"Name": "name", "Value": str(attrs["full_name"])})
        if attrs.get("timezone"):
            user_attributes.append({"Name": "custom:timezone", "Value": str(attrs["timezone"])})
        if attrs.get("locale"):
            user_attributes.append({"Name": "locale", "Value": str(attrs["locale"])})

        params: dict[str, Any] = {
            "ClientId": self.client_id,
            "Username": email,
            "Password": password,
            "UserAttributes": user_attributes,
        }
        if self.client_secret:
            params["SecretHash"] = self._secret_hash(email)

        try:
            client.sign_up(**params)
        except Exception as e:  # noqa: BLE001 - botocore ClientError mapping
            name = getattr(e, "response", {}).get("Error", {}).get("Code", "")
            if name == "UsernameExistsException":
                raise DuplicateResourceError("User", "email") from e
            if name == "InvalidPasswordException":
                raise ValidationError(message="Password does not meet the policy") from e
            raise AuthenticationError(f"Cognito signup failed: {name or e!s}") from e

        logger.info("Cognito signup completed", email=email)

        # Auto-confirmed pools issue tokens immediately; otherwise the caller
        # follows the verification flow before authenticating.
        try:
            return await self.initiate_auth(email, password)
        except InvalidCredentialsError:
            logger.info(
                "Signup stored but user not yet confirmed; returning no tokens",
                email=email,
            )
            return {
                "access_token": None,
                "id_token": None,
                "refresh_token": None,
                "expires_in": 0,
                "token_type": "Bearer",
            }

    async def forgot_password(self, email: str) -> None:
        """Trigger the Cognito ForgotPassword flow."""
        self._require_client_config()
        params: dict[str, Any] = {"ClientId": self.client_id, "Username": email}
        if self.client_secret:
            params["SecretHash"] = self._secret_hash(email)
        self._boto_client().forgot_password(**params)

    async def confirm_forgot_password(
        self, email: str, code: str, password: str
    ) -> dict[str, Any]:
        """Confirm the Cognito ForgotPassword flow and authenticate."""
        self._require_client_config()
        params: dict[str, Any] = {
            "ClientId": self.client_id,
            "Username": email,
            "ConfirmationCode": code,
            "Password": password,
        }
        if self.client_secret:
            params["SecretHash"] = self._secret_hash(email)
        try:
            self._boto_client().confirm_forgot_password(**params)
        except Exception as e:  # noqa: BLE001 - botocore ClientError mapping
            name = getattr(e, "response", {}).get("Error", {}).get("Code", "")
            raise AuthenticationError(
                f"Cognito password reset failed: {name or e!s}"
            ) from e
        return await self.initiate_auth(email, password)

    async def verify_user_attributes(
        self, email: str, attributes: dict[str, Any]
    ) -> None:
        """Email verification is performed through the Cognito hosted UI."""
        raise NotImplementedError("Email verification uses the Cognito hosted UI")



# Global instance
_cognito_auth: CognitoAuth | None = None
_local_dev_auth: "LocalDevAuth | None" = None  # type: ignore[name-defined]


def get_cognito_auth() -> "CognitoAuth | LocalDevAuth":
    """Get or create the active auth provider.

    LEARNFLOW-22: returns the opt-in LocalDevAuth when
    settings.AUTH_LOCAL_DEV_MODE is enabled; otherwise the real CognitoAuth.
    """
    global _cognito_auth, _local_dev_auth
    if settings.AUTH_LOCAL_DEV_MODE:
        from src.infrastructure.auth.local_dev import LocalDevAuth

        if _local_dev_auth is None:
            _local_dev_auth = LocalDevAuth()
        return _local_dev_auth
    if _cognito_auth is None:
        _cognito_auth = CognitoAuth()
    return _cognito_auth


def validate_auth_configuration() -> None:
    """Startup fail-fast check for the auth configuration.

    Production: local dev auth must be OFF and the full Cognito client
    configuration (pool id, client id, client secret) must be present.
    Non-production: never raises; local dev mode logs a visible warning.
    Only environment-variable NAMES are reported — never secret values.
    """
    environment = (settings.ENVIRONMENT or "development").lower()
    local_mode = bool(settings.AUTH_LOCAL_DEV_MODE)

    if local_mode and environment == "production":
        raise ConfigurationError(
            "AUTH_LOCAL_DEV_MODE must be disabled in production environments"
        )

    if environment == "production":
        missing = [
            name
            for name, value in (
                ("COGNITO_USER_POOL_ID", settings.COGNITO_USER_POOL_ID),
                ("COGNITO_CLIENT_ID", settings.COGNITO_CLIENT_ID),
                ("COGNITO_CLIENT_SECRET", settings.COGNITO_CLIENT_SECRET),
            )
            if not value
        ]
        if missing:
            raise ConfigurationError(
                "Authentication is not configured for production; missing: "
                + ", ".join(missing)
            )
    elif local_mode:
        logger.warning(
            "AUTH_LOCAL_DEV_MODE is active: signup/login use the local "
            "development auth provider, not AWS Cognito"
        )



# Dependency for FastAPI
async def get_current_user_id(token: str | None = None) -> str:
    """Extract user ID from JWT token."""
    if not token:
        raise AuthenticationError("Missing authorization token")

    cognito = get_cognito_auth()
    claims = await cognito.verify_access_token(token)
    user_id = cognito.get_user_id_from_claims(claims)

    if not user_id:
        raise TokenInvalidError  # Token missing user ID (sub)

    return user_id


# Auth middleware helper
async def verify_token_dependency(request: Request) -> str:
    """FastAPI dependency to verify JWT and return user_id."""
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise AuthenticationError("Missing or invalid Authorization header")

    token = auth_header[7:]  # Remove "Bearer "
    return await get_current_user_id(token)
