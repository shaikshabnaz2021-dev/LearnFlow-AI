# LearnFlow AI - Security Middleware
# Security headers, CSP, request validation, audit logging

import time
import uuid
from collections.abc import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from src.shared import get_logger, settings

logger = get_logger("security")


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to all responses."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)

        # Security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"

        # Content Security Policy
        csp = self._build_csp()
        response.headers["Content-Security-Policy"] = csp

        # HSTS (only in production with HTTPS)
        if settings.ENVIRONMENT == "production":
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains; preload"
            )

        return response

    def _build_csp(self) -> str:
        """Build Content Security Policy."""
        if settings.ENVIRONMENT == "development":
            # More permissive in development
            return (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.jsdelivr.net; "
                "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                "font-src 'self' https://fonts.gstatic.com; "
                "img-src 'self' data: https:; "
                "connect-src 'self' ws: wss:; "
                "frame-ancestors 'none';"
            )
        # Strict in production
        return (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "img-src 'self' data:; "
            "connect-src 'self'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self';"
        )


class RequestValidationMiddleware(BaseHTTPMiddleware):
    """Validate incoming requests for common attacks."""

    # Maximum request body size (10MB)
    MAX_BODY_SIZE = 10 * 1024 * 1024

    # Suspicious patterns to detect
    SUSPICIOUS_PATTERNS = [
        # SQL Injection
        r"(\b(union|select|insert|update|delete|drop|create|alter|exec|declare)\b)",
        # XSS
        r"(<script|javascript:|on\w+\s*=)",
        # Path traversal
        r"(\.\./|\.\.\\|\%2e\%2e)",
        # Command injection
        r"(\||;|&|\$\(|\`)",
        # LDAP injection
        r"(\(\||\&\(|\!\(|\=\(|\>\(|\<\(|\~\(|\*\(|\+\(|\%\()",
    ]

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Check content length
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > self.MAX_BODY_SIZE:
            logger.warning("Request body too large", size=content_length)
            return Response(
                content='{"error": "Request body too large"}',
                status_code=413,
                media_type="application/json",
            )

        # Validate path for traversal
        if self._has_path_traversal(request.url.path):
            logger.warning(
                "Path traversal attempt", path=request.url.path, client=request.client.host
            )
            return Response(
                content='{"error": "Invalid path"}',
                status_code=400,
                media_type="application/json",
            )

        # Check for suspicious patterns in query params
        if self._has_suspicious_patterns(str(request.query_params)):
            logger.warning(
                "Suspicious query parameters",
                params=str(request.query_params),
                client=request.client.host,
            )
            # Don't block, just log for monitoring

        # Check for suspicious patterns in headers
        for header_name, header_value in request.headers.items():
            if header_name.lower() not in {"authorization", "connection", "user-agent"} and (
                self._has_suspicious_patterns(header_value)
            ):
                logger.warning("Suspicious header", header=header_name, client=request.client.host)

        return await call_next(request)

    def _has_path_traversal(self, path: str) -> bool:
        """Check for path traversal attempts."""
        normalized = path.replace("%2e", ".").replace("%2f", "/").replace("%5c", "\\")
        return ".." in normalized or "\\" in normalized

    def _has_suspicious_patterns(self, text: str) -> bool:
        """Check for suspicious patterns in text."""
        import re

        text_lower = text.lower()
        for pattern in self.SUSPICIOUS_PATTERNS:
            if re.search(pattern, text_lower, re.IGNORECASE):
                return True
        return False


class AuditLoggingMiddleware(BaseHTTPMiddleware):
    """Audit logging for security-relevant operations."""

    # Paths that require audit logging
    AUDIT_PATHS = {
        "/api/v1/auth/login",
        "/api/v1/auth/signup",
        "/api/v1/auth/password-reset",
        "/api/v1/users/me/subscription",
        "/api/v1/users/me/delete",
        "/api/v1/webhooks/",
    }

    # Methods that require audit logging
    AUDIT_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Check if this request should be audited
        should_audit = (
            request.url.path in self.AUDIT_PATHS
            or any(request.url.path.startswith(p) for p in self.AUDIT_PATHS)
            or request.method in self.AUDIT_METHODS
        )

        start_time = time.time()
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id

        # Log request
        if should_audit:
            logger.info(
                "Audit: Request",
                request_id=request_id,
                method=request.method,
                path=request.url.path,
                client_ip=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent"),
            )

        try:
            response = await call_next(request)
        except Exception as e:
            if should_audit:
                logger.error(
                    "Audit: Request failed",
                    request_id=request_id,
                    method=request.method,
                    path=request.url.path,
                    error=str(e),
                    duration_ms=round((time.time() - start_time) * 1000),
                )
            raise

        duration_ms = round((time.time() - start_time) * 1000)

        # Log response
        if should_audit:
            logger.info(
                "Audit: Response",
                request_id=request_id,
                method=request.method,
                path=request.url.path,
                status_code=response.status_code,
                duration_ms=duration_ms,
            )

        # Add request ID to response headers
        response.headers["X-Request-ID"] = request_id

        return response


class RequestSizeLimitMiddleware(BaseHTTPMiddleware):
    """Enforce request size limits per endpoint."""

    # Default limits (bytes)
    DEFAULT_LIMIT = 10 * 1024 * 1024  # 10MB

    # Endpoint-specific limits
    ENDPOINT_LIMITS = {
        "/api/v1/sources": 50 * 1024 * 1024,  # 50MB for file uploads
        "/api/v1/auth/login": 1024 * 1024,  # 1MB for login
        "/api/v1/auth/signup": 1024 * 1024,  # 1MB for signup
    }

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        content_length = request.headers.get("content-length")
        if not content_length:
            return await call_next(request)

        length = int(content_length)
        limit = self.ENDPOINT_LIMITS.get(request.url.path, self.DEFAULT_LIMIT)

        if length > limit:
            logger.warning(
                "Request size exceeded limit",
                path=request.url.path,
                size=length,
                limit=limit,
                client=request.client.host if request.client else None,
            )
            return Response(
                content='{"error": "Request body too large", "limit_mb": limit // (1024*1024)}',
                status_code=413,
                media_type="application/json",
            )

        return await call_next(request)


# Security Headers Configuration
SECURITY_HEADERS_CONFIG = {
    # Content Security Policy
    "csp": {
        "default-src": "'self'",
        "script-src": "'self'",
        "style-src": "'self' 'unsafe-inline' https://fonts.googleapis.com",
        "font-src": "'self' https://fonts.gstatic.com",
        "img-src": "'self' data: https:",
        "connect-src": "'self' ws: wss:",
        "frame-ancestors": "'none'",
        "base-uri": "'self'",
        "form-action": "'self'",
    },
    # HSTS
    "hsts": {
        "max_age": 31536000,
        "include_subdomains": True,
        "preload": True,
    },
    # Other headers
    "headers": {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "X-XSS-Protection": "1; mode=block",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
        "Cross-Origin-Embedder-Policy": "require-corp",
        "Cross-Origin-Opener-Policy": "same-origin",
        "Cross-Origin-Resource-Policy": "same-origin",
    },
}


def get_security_headers() -> dict:
    """Get security headers for response."""
    headers = {}

    # CSP
    csp_parts = []
    for directive, value in SECURITY_HEADERS_CONFIG["csp"].items():
        csp_parts.append(f"{directive} {value}")
    headers["Content-Security-Policy"] = "; ".join(csp_parts)

    # HSTS (production only)
    import os

    if os.getenv("ENVIRONMENT") == "production":
        hsts = SECURITY_HEADERS_CONFIG["hsts"]
        hsts_value = f"max-age={hsts['max_age']}"
        if hsts["include_subdomains"]:
            hsts_value += "; includeSubDomains"
        if hsts["preload"]:
            hsts_value += "; preload"
        headers["Strict-Transport-Security"] = hsts_value

    # Other headers
    for header, value in SECURITY_HEADERS_CONFIG["headers"].items():
        headers[header] = value

    return headers
