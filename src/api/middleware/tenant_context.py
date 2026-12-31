# LearnFlow AI - Tenant Context Middleware
# Propagates user_id from JWT to request.state so downstream dependencies
# can apply the RLS GUC inside the correct route session.
#
# Architecture note (C-5 fix):
#   The previous implementation opened its own db session via get_db_session()
#   and called SET LOCAL app.current_user_id there.  Route handlers open their
#   own separate sessions, so the GUC never reached any repository query.
#
#   Correct pattern:
#     1. This middleware sets request.state.user_id from the auth dependency
#        result (the dependency itself is now Depends(get_current_user_id_dependency)
#        on each route — see C-3 fix).  For the middleware pass, user_id may
#        still be None for unauthenticated requests; that is fine.
#     2. get_db_with_tenant() (below) is a FastAPI dependency that opens a
#        session AND immediately sets the GUC inside the SAME session, ensuring
#        the GUC is visible to every repository call within that request.

from collections.abc import AsyncGenerator, Callable

from fastapi import Request, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.middleware.base import BaseHTTPMiddleware

from src.shared import get_logger
from src.shared.database import get_db_session, _current_user_id

logger = get_logger("tenant_context")


class TenantContextMiddleware(BaseHTTPMiddleware):
    """Middleware that extracts user_id from the JWT Authorization header and
    stores it in the _current_user_id ContextVar so that every get_db_session()
    call within this request automatically sets the RLS GUC.
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Extract user_id from JWT without full verification (signature checked
        # by the auth dependency on each route).
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
            try:
                import jwt as _jwt
                claims = _jwt.decode(token, options={"verify_signature": False})
                user_id = claims.get("sub")
                if user_id:
                    request.state.user_id = user_id
                    token_ctx = _current_user_id.set(user_id)
                    try:
                        return await call_next(request)
                    finally:
                        _current_user_id.reset(token_ctx)
            except Exception:
                pass  # Malformed token; auth dependency will reject the request.

        return await call_next(request)


class TenantContextMiddleware(BaseHTTPMiddleware):
    """Middleware that extracts the user_id from the JWT Authorization header
    and stores it on request.state.user_id so that get_db_with_tenant() can
    propagate it into the database session's RLS GUC.
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Skip tenant context for health checks and public endpoints
        if request.url.path in ["/health", "/ready", "/metrics"]:
            return await call_next(request)

        # Extract user_id from JWT without full verification (middleware only
        # needs the sub claim for GUC propagation; auth routes verify properly).
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
            try:
                # Decode without verification (signature checked by auth dependency).
                import jwt as _jwt
                claims = _jwt.decode(token, options={"verify_signature": False})
                user_id = claims.get("sub")
                if user_id:
                    request.state.user_id = user_id
            except Exception:
                pass  # If decode fails, leave user_id unset; auth dependency will reject.

        return await call_next(request)


# ---------------------------------------------------------------------------
# Session dependency that applies the tenant GUC in the route's own session
# ---------------------------------------------------------------------------


async def get_db_with_tenant(
    request: Request,
) -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency: open a DB session and set the tenant GUC.

    Usage in routes:
        async def my_route(session: AsyncSession = Depends(get_db_with_tenant)):
            ...

    The GUC is set with set_config(..., true) which makes it transaction-local,
    matching the requirement in D-039.  The session is committed / rolled back
    by the context manager in get_db_session().
    """
    user_id = getattr(request.state, "user_id", None)
    async with get_db_session() as session:
        if user_id:
            try:
                await session.execute(
                    text("SELECT set_config('app.current_user_id', :uid, true)"),
                    {"uid": str(user_id)},
                )
            except Exception as exc:
                logger.warning(
                    "Failed to set tenant GUC in route session",
                    user_id=str(user_id),
                    error=str(exc),
                )
        yield session


# ---------------------------------------------------------------------------
# Legacy dependency shim (kept for compatibility; routes prefer get_db_with_tenant)
# ---------------------------------------------------------------------------


async def set_tenant_context_dependency(request: Request) -> None:
    """Dependency that sets the tenant context GUC in its own session.

    Deprecated: use get_db_with_tenant() instead so the GUC and the
    repository queries share the same session.
    """
    user_id = getattr(request.state, "user_id", None)
    if user_id:
        async with get_db_session() as session:
            await session.execute(
                text("SELECT set_config('app.current_user_id', :uid, true)"),
                {"uid": str(user_id)},
            )
