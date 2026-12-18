# LearnFlow AI - Logging Configuration
# Structured JSON logging with trace ID correlation

import asyncio
import functools
import logging
import sys
import time
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

import structlog
from pythonjsonlogger import jsonlogger

from src.shared.config import get_settings

settings = get_settings()

# Context variables for request correlation
trace_id_var: ContextVar[str] = ContextVar("trace_id", default="")
user_id_var: ContextVar[str] = ContextVar("user_id", default="")
request_id_var: ContextVar[str] = ContextVar("request_id", default="")


def get_trace_id() -> str:
    """Get current trace ID or generate new one."""
    trace_id = trace_id_var.get()
    if not trace_id:
        trace_id = uuid.uuid4().hex[:16]
        trace_id_var.set(trace_id)
    return trace_id


def set_trace_id(trace_id: str) -> None:
    """Set trace ID for current context."""
    trace_id_var.set(trace_id)


def get_user_id() -> str:
    """Get current user ID from context."""
    return user_id_var.get()


def set_user_id(user_id: str) -> None:
    """Set user ID for current context."""
    user_id_var.set(user_id)


def clear_context() -> None:
    """Clear all context variables."""
    trace_id_var.set("")
    user_id_var.set("")
    request_id_var.set("")


def add_trace_id(logger: Any, method_name: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    """Add trace_id to log entries."""
    trace_id = get_trace_id()
    if trace_id:
        event_dict["trace_id"] = trace_id
    return event_dict


def add_user_id(logger: Any, method_name: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    """Add user_id to log entries."""
    user_id = get_user_id()
    if user_id:
        event_dict["user_id"] = user_id
    return event_dict


def add_timestamp(logger: Any, method_name: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    """Add ISO timestamp to log entries."""
    event_dict["timestamp"] = datetime.now(UTC).isoformat()
    return event_dict


def setup_logging() -> None:
    """Configure structured logging for the application."""
    # Configure standard library logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    )

    # Configure structlog
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            add_timestamp,
            add_trace_id,
            add_user_id,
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

    # Configure root logger to use JSON format
    root_logger = logging.getLogger()
    root_logger.handlers = []

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        jsonlogger.JsonFormatter(
            fmt="%(timestamp)s %(level)s %(name)s %(message)s",
            rename_fields={"levelname": "level", "name": "logger"},
        )
    )
    root_logger.addHandler(handler)
    root_logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))

    # Reduce noise from noisy libraries
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.pool").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("boto3").setLevel(logging.WARNING)
    logging.getLogger("botocore").setLevel(logging.WARNING)


def get_logger(name: str) -> structlog.BoundLogger:
    """Get a structured logger instance."""
    return structlog.get_logger(name)


# Logging middleware helper
class LoggingMiddleware:
    """FastAPI middleware for request logging with trace correlation."""

    def __init__(self, app: Any) -> None:
        self.app = app
        self.logger = get_logger("request")

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Generate trace ID for this request
        trace_id = uuid.uuid4().hex[:16]
        set_trace_id(trace_id)

        # Extract request info
        method = scope.get("method", "")
        path = scope.get("path", "")
        query_string = scope.get("query_string", b"").decode()

        self.logger.info(
            "Request started",
            method=method,
            path=path,
            query_string=query_string,
            trace_id=trace_id,
        )

        # Track response
        status_code = 500

        async def send_wrapper(message: Any) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            self.logger.info(
                "Request completed",
                method=method,
                path=path,
                status_code=status_code,
                trace_id=trace_id,
            )
            clear_context()


def log_function_call(logger: structlog.BoundLogger) -> Any:
    """Decorator to log function entry/exit with timing."""

    def decorator(func: Any) -> Any:
        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            start = time.perf_counter()
            logger.debug("Function called", function=func.__name__, args_count=len(args))
            try:
                result = await func(*args, **kwargs)
                elapsed = time.perf_counter() - start
                logger.debug(
                    "Function completed",
                    function=func.__name__,
                    elapsed_ms=round(elapsed * 1000, 2),
                )
            except Exception as e:
                elapsed = time.perf_counter() - start
                logger.exception(
                    "Function failed",
                    function=func.__name__,
                    elapsed_ms=round(elapsed * 1000, 2),
                    error=str(e),
                )
                raise
            else:
                return result

        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            start = time.perf_counter()
            logger.debug("Function called", function=func.__name__, args_count=len(args))
            try:
                result = func(*args, **kwargs)
                elapsed = time.perf_counter() - start
                logger.debug(
                    "Function completed",
                    function=func.__name__,
                    elapsed_ms=round(elapsed * 1000, 2),
                )
            except Exception as e:
                elapsed = time.perf_counter() - start
                logger.exception(
                    "Function failed",
                    function=func.__name__,
                    elapsed_ms=round(elapsed * 1000, 2),
                    error=str(e),
                )
                raise
            else:
                return result

        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    return decorator
