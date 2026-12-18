# LearnFlow AI - Tenant Context Middleware
# Sets RLS tenant context for each request

from typing import Callable
from uuid import UUID

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from src.shared import get_logger, get_db_session
from src.shared.exceptions import AuthenticationError

logger = get_logger("tenant_context")


class TenantContextMiddleware(BaseHTTPMiddleware):
    """Middleware to set RLS tenant context for each request."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Skip tenant context for health checks and public endpoints
        if request.url.path in ["/health", "/ready", "/metrics"]:
            return await call_next(request)

        # Skip for auth endpoints (login, refresh, signup)
        if request.url.path.startswith("/api/v1/auth/"):
            return await call_next(request)

        # Extract user_id from request state (set by auth dependency)
        user_id = getattr(request.state, "user_id", None)

        if not user_id:
            # For endpoints that don't require auth, continue without tenant context
            return await call_next(request)

        # Set tenant context for this request's database transaction
        try:
            async with get_db_session() as session:
                # Set the tenant context
                await session.execute(
                    text("SELECT set_tenant_context(:uid)"),
                    {"uid": user_id}
                )
                # Store session in request state for use in route handlers
                request.state.db_session = session
                response = await call_next(request)
                return response
        except Exception as e:
            logger.error("Failed to set tenant context", user_id=user_id, error=str(e))
            raise


# Alternative: Dependency-based approach for more granular control
async def set_tenant_context_dependency(request: Request) -> None:
    """
    Dependency to set tenant context.
    Use this in routes that need database access with RLS.
    """
    user_id = getattr(request.state, "user_id", None)
    if user_id:
        async with get_db_session() as session:
            await session.execute(
                text("SELECT set_tenant_context(:uid)"),
                {"uid": user_id}
            )
            request.state.db_session = session
            try:
                yield
            finally:
                pass  # Context automatically cleared on session close