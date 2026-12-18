# LearnFlow AI - Structured Logging Middleware
# Request/response logging with correlation IDs and structured output

import logging
import sys
import time
import uuid
from collections.abc import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from src.shared import clear_context, get_logger, set_trace_id

logger = get_logger("http")


class StructuredLoggingMiddleware(BaseHTTPMiddleware):
    """Structured HTTP request/response logging with correlation IDs."""

    def __init__(self, app, excluded_paths: list | None = None):
        super().__init__(app)
        self.excluded_paths = excluded_paths or ["/health", "/ready", "/metrics"]

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Skip logging for excluded paths
        if request.url.path in self.excluded_paths:
            return await call_next(request)

        # Generate or extract trace ID
        trace_id = request.headers.get("X-Trace-ID") or str(uuid.uuid4())
        set_trace_id(trace_id)

        # Add trace ID to request state for downstream use
        request.state.trace_id = trace_id

        # Extract user ID if available (set by auth middleware)
        user_id = getattr(request.state, "user_id", None)
        if user_id:
            from src.shared.logging import set_user_id

            set_user_id(str(user_id))

        start_time = time.time()

        # Log request
        logger.info(
            "HTTP Request",
            method=request.method,
            path=request.url.path,
            query_params=dict(request.query_params),
            client_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            trace_id=trace_id,
            user_id=str(user_id) if user_id else None,
        )

        try:
            response = await call_next(request)
        except Exception as e:
            # Log exception
            duration_ms = round((time.time() - start_time) * 1000)
            logger.exception(
                "Request failed",
                method=request.method,
                path=request.url.path,
                duration_ms=duration_ms,
                trace_id=trace_id,
                error=str(e),
            )
            clear_context()
            raise

        # Calculate duration
        duration_ms = round((time.time() - start_time) * 1000)

        # Log response
        logger.info(
            "HTTP Response",
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=duration_ms,
            trace_id=trace_id,
            user_id=str(user_id) if user_id else None,
        )

        # Add trace ID to response headers
        response.headers["X-Trace-ID"] = trace_id

        clear_context()
        return response


class AccessLogMiddleware:
    """Middleware for access logging in combined log format."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return None

        # This would be implemented as ASGI middleware
        # For now, we use the StructuredLoggingMiddleware above
        from starlette.middleware.base import BaseHTTPMiddleware

        class AccessLogMiddleware(BaseHTTPMiddleware):
            async def dispatch(self, request, call_next):
                start = time.time()
                response = await call_next(request)
                time.time() - start

                # Combined log format
                logger.info(
                    f"{request.client.host if request.client else '-'} - - "
                    f"[{time.strftime('%d/%b/%Y:%H:%M:%S %z', time.gmtime())}] "
                    f'"{request.method} {request.url.path} HTTP/1.1" '
                    f"{response.status_code} - "
                    f"{time.time() - self.app.start_time if hasattr(self.app, 'start_time') else '-'} "
                    f"{request.headers.get('user-agent', '-')}"
                )
                return response

        middleware = AccessLogMiddleware(self.app)
        return await middleware(scope, receive, send)


# Utility functions for logging
def log_request_response(
    method: str,
    path: str,
    status_code: int,
    duration_ms: int,
    trace_id: str | None = None,
    user_id: str | None = None,
    request_size: int | None = None,
    response_size: int | None = None,
):
    """Log a single request/response pair."""
    logger.info(
        "HTTP Request/Response",
        method=method,
        path=path,
        status_code=status_code,
        duration_ms=duration_ms,
        trace_id=trace_id,
        user_id=user_id,
        request_size=request_size,
        response_size=response_size,
    )


def log_error(
    error: Exception,
    path: str | None = None,
    method: str | None = None,
    trace_id: str | None = None,
    user_id: str | None = None,
    context: dict | None = None,
):
    """Log an error with context."""
    logger.error(
        "Application error",
        error_type=type(error).__name__,
        error_message=str(error),
        path=path,
        method=method,
        trace_id=trace_id,
        user_id=user_id,
        context=context or {},
    )


def log_business_event(
    event_type: str,
    user_id: str | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    action: str | None = None,
    metadata: dict | None = None,
    trace_id: str | None = None,
):
    """Log a business event for audit trail."""
    logger.info(
        "Business event",
        event_type=event_type,
        user_id=user_id,
        resource_type=resource_type,
        resource_id=resource_id,
        action=action,
        metadata=metadata or {},
        trace_id=trace_id,
    )


# Structured logging configuration
def configure_structured_logging():
    """Configure structured logging for the application."""
    import structlog

    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer(),
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    # Configure standard library logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=logging.INFO,
    )
