# LearnFlow AI - Local Development Auth Provider
# LEARNFLOW-22: opt-in auth backend for non-AWS environments.
#
# Scope and safety:
#   - Active only when settings.AUTH_LOCAL_DEV_MODE is truthy (default OFF).
#   - Startup validation refuses the mode in production environments.
#   - Credentials are held in process memory (PBKDF2 hashes); the provider
#     persists the user row itself but no password material in the database.
#   - Tokens are HS256 JWTs signed with an ephemeral process secret; they are
#     for local development only and never accepted by the Cognito provider.

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
import uuid
from typing import Any

import jwt

from src.shared import DuplicateResourceError, InvalidCredentialsError, get_logger
from src.shared.config import settings
from src.shared.database import get_db_session
from src.shared.exceptions import TokenRevokedError

logger = get_logger("local_dev_auth")

_PBKDF2_ITERATIONS = 200_000
_ACCESS_TOKEN_TTL_S = 60 * 60  # 1 hour, deterministic for local use


def _hash_password(password: str, salt: bytes | None = None) -> str:
    """Return ``salt:dk`` hex encoding of a PBKDF2-SHA256 password hash."""
    if salt is None:
        salt = secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS
    )
    return f"{salt.hex()}:{derived.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        salt_hex, _dk_hex = stored.split(":", 1)
    except ValueError:
        return False
    candidate = _hash_password(password, bytes.fromhex(salt_hex))
    return hmac.compare_digest(candidate, stored)


class LocalDevAuth:
    """Process-local auth provider mirroring the CognitoAuth surface used by
    the auth routes: sign_up, initiate_auth, refresh_access_token,
    revoke_token, verify_token / verify_access_token / verify_id_token,
    get_user_id_from_claims.
    """

    def __init__(self) -> None:
        self.client_id = settings.COGNITO_CLIENT_ID or "local-dev"
        self._jwt_secret = secrets.token_urlsafe(48)
        # email -> {"user_id", "password": salted hash}
        self._users: dict[str, dict[str, str]] = {}
        # refresh token -> user_id
        self._refresh_tokens: dict[str, str] = {}

    # -- token helpers ------------------------------------------------------

    def _issue_tokens(self, user_id: str) -> dict[str, Any]:
        now = int(time.time())
        base_claims = {"sub": user_id, "iat": now, "exp": now + _ACCESS_TOKEN_TTL_S}
        access_token = jwt.encode(
            {**base_claims, "token_use": "access", "aud": self.client_id},
            self._jwt_secret,
            algorithm="HS256",
        )
        id_token = jwt.encode(
            {**base_claims, "token_use": "id", "aud": self.client_id},
            self._jwt_secret,
            algorithm="HS256",
        )
        refresh_token = secrets.token_urlsafe(48)
        self._refresh_tokens[refresh_token] = user_id
        return {
            "access_token": access_token,
            "id_token": id_token,
            "refresh_token": refresh_token,
            "expires_in": _ACCESS_TOKEN_TTL_S,
            "token_type": "Bearer",
        }

    async def verify_token(self, token: str) -> dict[str, Any]:
        try:
            claims: dict[str, Any] = jwt.decode(
                token,
                self._jwt_secret,
                algorithms=["HS256"],
                audience=self.client_id,
                options={"verify_exp": True, "verify_aud": True},
            )
        except jwt.InvalidTokenError as e:
            from src.shared.exceptions import TokenInvalidError

            raise TokenInvalidError(f"Invalid local dev token: {e!s}") from e
        return claims

    async def verify_access_token(self, token: str) -> dict[str, Any]:
        claims = await self.verify_token(token)
        if claims.get("token_use") != "access":
            from src.shared.exceptions import TokenInvalidError

            raise TokenInvalidError
        return claims

    async def verify_id_token(self, token: str) -> dict[str, Any]:
        claims = await self.verify_token(token)
        if claims.get("token_use") != "id":
            from src.shared.exceptions import TokenInvalidError

            raise TokenInvalidError
        return claims

    def get_user_id_from_claims(self, claims: dict[str, Any]) -> str:
        return claims.get("sub", "")

    def get_token_expiry(self, claims: dict[str, Any]) -> int:
        return claims.get("exp", 0)

    # -- credential flows ---------------------------------------------------

    async def sign_up(
        self,
        email: str,
        password: str,
        attributes: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Create the users row and in-process credentials, then issue tokens."""
        attrs = attributes or {}
        user_id = str(uuid.uuid4())

        from sqlalchemy import select, text

        from src.infrastructure.database.models import User

        async with get_db_session() as session:
            existing = await session.execute(select(User).where(User.email == email))
            if existing.scalar_one_or_none() is not None:
                raise DuplicateResourceError("User", "email")
            # Set the RLS context variable to the new user's id before insert.
            # The rls_user_policy() function references the column `user_id` on each
            # table that has it. The `users` table only has `id`, so the INSERT would
            # trigger the policy on the users table itself only if RLS is enforced per
            # row; we set the session variable so the policy evaluates correctly on
            # other tables and the users-table INSERT proceeds via BYPASSRLS on the
            # superuser, or here via setting app.current_user_id = new user_id.
            await session.execute(
                text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": user_id}
            )
            session.add(
                User(
                    id=uuid.UUID(user_id),
                    email=email,
                    full_name=attrs.get("full_name"),
                    timezone=attrs.get("timezone") or "UTC",
                    locale=attrs.get("locale") or "en-IN",
                    weekly_time_budget_minutes=attrs.get("weekly_time_budget_minutes", 300),
                )
            )

        self._users[email] = {"user_id": user_id, "password": _hash_password(password)}
        logger.info("Local dev signup completed", email=email)
        return self._issue_tokens(user_id)

    async def initiate_auth(self, username: str, password: str) -> dict[str, Any]:
        record = self._users.get(username)
        if record is None or not _verify_password(password, record["password"]):
            raise InvalidCredentialsError
        logger.info("Local dev login succeeded", email=username)
        return self._issue_tokens(record["user_id"])

    async def refresh_access_token(self, refresh_token: str) -> dict[str, Any]:
        user_id = self._refresh_tokens.get(refresh_token)
        if user_id is None:
            raise TokenRevokedError
        return self._issue_tokens(user_id)

    async def revoke_token(self, token: str, token_type: str = "refresh_token") -> bool:
        return self._refresh_tokens.pop(token, None) is not None

    # -- unimplemented Cognito-only flows ------------------------------------

    async def forgot_password(self, email: str) -> None:
        raise NotImplementedError("Password reset requires Cognito (local dev mode)")

    async def confirm_forgot_password(
        self, email: str, code: str, password: str
    ) -> dict[str, Any]:
        raise NotImplementedError("Password reset requires Cognito (local dev mode)")

    async def verify_user_attributes(
        self, email: str, attributes: dict[str, Any]
    ) -> None:
        raise NotImplementedError("Email verification requires Cognito (local dev mode)")
