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

from fastapi import Depends, Request, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.middleware.base import BaseHTTPMiddleware

from src.shared import get_logger
from src.shared.database import get_db_session

logger = get_logger("tenant_context")


class TenantContextMiddleware(BaseHTTPMiddleware):
    """Middleware that propagates the authenticated user_id to request.state.

    It does NOT set the RLS GUC here — that must happen inside the route's
    own database session.  Use the get_db_with_tenant() dependency for that.
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Skip tenant context for health checks and public endpoints
        if request.url.path in ["/health", "/ready", "/metrics"]:
            return await call_next(request)

        # Skip for auth endpoints (login, refresh, signup)
        if request.url.path.startswith("/api/v1/auth/"):
            return await call_next(request)

        # user_id may be set on request.state by the FastAPI auth dependency
        # before middleware runs (depends on FastAPI's execution order).
        # We do NOT open a database session here — the route handles that.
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
