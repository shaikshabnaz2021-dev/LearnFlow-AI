# LearnFlow AI - Cognito Authentication
# JWT verification, token management, Cognito integration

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
    InvalidCredentialsError,
    TokenExpiredError,
    TokenInvalidError,
    TokenRevokedError,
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
        self, email: str, password: str, attributes: dict[str, str] | None = None
    ) -> dict[str, Any]:
        """Sign up a new user (admin or self-signup)."""
        # For self-signup, use the Cognito hosted UI or admin API
        # This is a placeholder for admin-initiated signup
        raise NotImplementedError("Use Cognito hosted UI for user signup")


# Global instance
_cognito_auth: CognitoAuth | None = None


def get_cognito_auth() -> CognitoAuth:
    """Get or create CognitoAuth singleton."""
    global _cognito_auth
    if _cognito_auth is None:
        _cognito_auth = CognitoAuth()
    return _cognito_auth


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
