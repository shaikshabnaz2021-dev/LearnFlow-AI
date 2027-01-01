# LearnFlow AI - Custom Exceptions
# RFC 9457 ProblemDetail compliant error hierarchy

from typing import Any
from uuid import UUID


class SkillExecutionError(Exception):
    """Raised when a skill encounters an execution error."""

    def __init__(self, message: str = "Skill execution failed") -> None:
        self.message = message
        super().__init__(message)


class LearnFlowError(Exception):
    """Base exception for LearnFlow AI with RFC 9457 support."""

    def __init__(
        self,
        message: str,
        error_code: str,
        status_code: int = 500,
        details: dict[str, Any] | None = None,
        validation_errors: list[dict[str, Any]] | None = None,
        **kwargs: Any,
    ):
        self.message = message
        self.error_code = error_code
        # Allow callers to override status_code via kwargs without conflict
        if "status_code" in kwargs:
            status_code = kwargs.pop("status_code")
        self.status_code = status_code
        self.details = details or {}
        self.validation_errors = validation_errors or []
        super().__init__(message)

    def to_problem_detail(self, instance: str, trace_id: str) -> dict[str, Any]:
        """Convert to RFC 9457 ProblemDetail format."""
        return {
            "type": f"https://api.learnflow.ai/errors/{self.error_code.lower().replace('_', '-')}",
            "title": self.error_code.replace("_", " ").title(),
            "status": self.status_code,
            "detail": self.message,
            "instance": instance,
            "error_code": self.error_code,
            "validation_errors": self.validation_errors or None,
            "trace_id": trace_id,
        }


# Validation Errors (422)
class ValidationError(LearnFlowError):
    """Request validation failed."""

    def __init__(
        self,
        message: str = "Validation failed",
        validation_errors: list[dict[str, Any]] | None = None,
        **kwargs: Any,
    ):
        super().__init__(
            message=message,
            error_code="VALIDATION_FAILED",
            status_code=422,
            validation_errors=validation_errors or [],
            **kwargs,
        )


class RequiredFieldError(ValidationError):
    """Required field missing."""

    def __init__(self, field: str, **kwargs):
        super().__init__(
            message=f"Field '{field}' is required",
            validation_errors=[
                {"field": field, "message": f"Field '{field}' is required", "code": "REQUIRED"}
            ],
            **kwargs,
        )


class InvalidTypeError(ValidationError):
    """Invalid field type."""

    def __init__(self, field: str, expected_type: str, **kwargs):
        super().__init__(
            message=f"Field '{field}' must be {expected_type}",
            validation_errors=[
                {
                    "field": field,
                    "message": f"Field '{field}' must be {expected_type}",
                    "code": "INVALID_TYPE",
                }
            ],
            **kwargs,
        )


class InvalidEnumError(ValidationError):
    """Invalid enum value."""

    def __init__(self, field: str, allowed_values: list[str], **kwargs):
        super().__init__(
            message=f"Field '{field}' must be one of: {', '.join(allowed_values)}",
            validation_errors=[
                {
                    "field": field,
                    "message": f"Field '{field}' must be one of: {', '.join(allowed_values)}",
                    "code": "INVALID_ENUM",
                }
            ],
            **kwargs,
        )


class InvalidFormatError(ValidationError):
    """Invalid field format."""

    def __init__(self, field: str, format_name: str, **kwargs):
        super().__init__(
            message=f"Field '{field}' has invalid format: {format_name}",
            validation_errors=[
                {
                    "field": field,
                    "message": f"Field '{field}' has invalid format: {format_name}",
                    "code": "INVALID_FORMAT",
                }
            ],
            **kwargs,
        )


class InvalidLengthError(ValidationError):
    """Invalid field length."""

    def __init__(self, field: str, min_length: int, max_length: int, **kwargs):
        super().__init__(
            message=f"Field '{field}' must be between {min_length} and {max_length} characters",
            validation_errors=[
                {
                    "field": field,
                    "message": f"Field '{field}' must be between {min_length} and {max_length} characters",
                    "code": "INVALID_LENGTH",
                }
            ],
            **kwargs,
        )


class InvalidRangeError(ValidationError):
    """Invalid numeric range."""

    def __init__(self, field: str, min_val: float, max_val: float, **kwargs):
        super().__init__(
            message=f"Field '{field}' must be between {min_val} and {max_val}",
            validation_errors=[
                {
                    "field": field,
                    "message": f"Field '{field}' must be between {min_val} and {max_val}",
                    "code": "INVALID_RANGE",
                }
            ],
            **kwargs,
        )


class InvalidJSONError(ValidationError):
    """Invalid JSON in request body."""

    def __init__(self, **kwargs):
        super().__init__(
            message="Request body must be valid JSON",
            validation_errors=[
                {"field": "body", "message": "Invalid JSON", "code": "INVALID_JSON"}
            ],
            **kwargs,
        )


# Authentication Errors (401)
class AuthenticationError(LearnFlowError):
    """Authentication failed."""

    def __init__(
        self,
        message: str = "Authentication required",
        error_code: str = "AUTHENTICATION_REQUIRED",
        **kwargs,
    ):
        super().__init__(message=message, error_code=error_code, status_code=401, **kwargs)


class TokenExpiredError(AuthenticationError):
    """JWT token expired."""

    def __init__(self, **kwargs):
        super().__init__(
            message="Authentication token has expired", error_code="TOKEN_EXPIRED", **kwargs
        )


class TokenInvalidError(AuthenticationError):
    """JWT token invalid."""

    def __init__(self, **kwargs):
        super().__init__(
            message="Authentication token is invalid or malformed",
            error_code="TOKEN_INVALID",
            **kwargs,
        )


class TokenRevokedError(AuthenticationError):
    """JWT token revoked."""

    def __init__(self, **kwargs):
        super().__init__(
            message="Authentication token has been revoked", error_code="TOKEN_REVOKED", **kwargs
        )


class InvalidCredentialsError(AuthenticationError):
    """Invalid login credentials."""

    def __init__(self, **kwargs):
        super().__init__(
            message="Invalid email or password", error_code="INVALID_CREDENTIALS", **kwargs
        )


# Authorization Errors (403)
class AuthorizationError(LearnFlowError):
    """Authorization failed."""

    def __init__(
        self,
        message: str = "Insufficient permissions",
        error_code: str = "INSUFFICIENT_PERMISSIONS",
        **kwargs,
    ):
        super().__init__(message=message, error_code=error_code, status_code=403, **kwargs)


class PlanRequiredError(AuthorizationError):
    """Feature requires higher plan."""

    def __init__(self, feature: str, required_plan: str, **kwargs):
        super().__init__(
            message=f"This feature requires {required_plan} plan",
            error_code="PLAN_REQUIRED",
            details={"feature": feature, "required_plan": required_plan},
            **kwargs,
        )


class FeatureDisabledError(AuthorizationError):
    """Feature disabled for user."""

    def __init__(self, feature: str, **kwargs):
        super().__init__(
            message="This feature is not available",
            error_code="FEATURE_DISABLED",
            details={"feature": feature},
            **kwargs,
        )


class QuotaExhaustedError(AuthorizationError):
    """Usage quota exhausted."""

    def __init__(self, resource: str, used: int, limit: int, **kwargs):
        super().__init__(
            message=f"Daily {resource} quota exhausted ({used}/{limit})",
            error_code="QUOTA_EXHAUSTED",
            details={"resource": resource, "used": used, "limit": limit},
            **kwargs,
        )


# Not Found Errors (404)
class NotFoundError(LearnFlowError):
    """Resource not found."""

    def __init__(self, resource_type: str, resource_id: str | None = None, **kwargs):
        msg = f"{resource_type} not found"
        if resource_id:
            msg = f"{resource_type} '{resource_id}' not found"
        super().__init__(
            message=msg,
            error_code="RESOURCE_NOT_FOUND",
            status_code=404,
            details={"resource_type": resource_type, "resource_id": resource_id}
            if resource_id
            else {"resource_type": resource_type},
            **kwargs,
        )


class JobNotFoundError(NotFoundError):
    """Job not found."""

    def __init__(self, job_id: UUID, **kwargs):
        super().__init__(resource_type="Job", resource_id=str(job_id), **kwargs)


# Conflict Errors (409)
class ConflictError(LearnFlowError):
    """Resource conflict."""

    def __init__(self, message: str = "Resource conflict", error_code: str = "CONFLICT", **kwargs):
        super().__init__(message=message, error_code=error_code, status_code=409, **kwargs)


class VersionConflictError(ConflictError):
    """Optimistic locking failure."""

    def __init__(self, current_version: int, provided_version: int, **kwargs):
        super().__init__(
            message=f"Resource was modified by another request. Current version: {current_version}, provided: {provided_version}",
            error_code="VERSION_CONFLICT",
            details={"current_version": current_version, "provided_version": provided_version},
            **kwargs,
        )


class IdempotencyKeyReusedError(ConflictError):
    """Idempotency key reused with different payload."""

    def __init__(self, **kwargs):
        super().__init__(
            message="Idempotency key already used with different payload",
            error_code="IDEMPOTENCY_KEY_REUSED",
            **kwargs,
        )


class DuplicateResourceError(ConflictError):
    """Duplicate resource creation."""

    def __init__(self, resource_type: str, field: str, **kwargs):
        super().__init__(
            message=f"{resource_type} with this {field} already exists",
            error_code="DUPLICATE_RESOURCE",
            details={"resource_type": resource_type, "field": field},
            **kwargs,
        )


class StateConflictError(ConflictError):
    """Invalid state transition."""

    def __init__(self, resource_type: str, current_state: str, action: str, **kwargs):
        super().__init__(
            message=f"Cannot {action} {resource_type} in {current_state} state",
            error_code="STATE_CONFLICT",
            details={
                "resource_type": resource_type,
                "current_state": current_state,
                "action": action,
            },
            **kwargs,
        )


# Rate Limit Errors (429)
class RateLimitError(LearnFlowError):
    """Rate limit exceeded."""

    def __init__(self, retry_after: int, limit: int, **kwargs):
        super().__init__(
            message=f"Rate limit exceeded. Try again in {retry_after} seconds",
            error_code="RATE_LIMIT_EXCEEDED",
            status_code=429,
            details={"retry_after": retry_after, "limit": limit},
            **kwargs,
        )


class RateLimitQuotaExhaustedError(LearnFlowError):
    """Daily quota exhausted (rate-limit 429)."""

    def __init__(self, resource: str, reset_time: str | None = None, **kwargs: Any) -> None:
        msg = f"Daily {resource} quota exhausted"
        if reset_time:
            msg += f". Resets at {reset_time}"
        super().__init__(
            message=msg,
            error_code="QUOTA_EXHAUSTED",
            status_code=429,
            details={"resource": resource, "reset_time": reset_time}
            if reset_time
            else {"resource": resource},
            **kwargs,
        )


# Provider Errors (502/503)
class ProviderError(LearnFlowError):
    """External provider error."""

    def __init__(
        self,
        provider: str,
        message: str,
        error_code: str = "PROVIDER_ERROR",
        retryable: bool = True,
        **kwargs,
    ):
        super().__init__(
            message=f"External service error ({provider}): {message}",
            error_code=error_code,
            status_code=503 if retryable else 502,
            details={"provider": provider, "retryable": retryable},
            **kwargs,
        )


class ProviderUnavailableError(ProviderError):
    """Provider temporarily unavailable."""

    def __init__(self, provider: str, **kwargs):
        super().__init__(
            provider=provider,
            message="Service temporarily unavailable",
            error_code="PROVIDER_UNAVAILABLE",
            **kwargs,
        )


class ProviderAuthFailedError(ProviderError):
    """Provider authentication failed."""

    def __init__(self, provider: str, **kwargs):
        super().__init__(
            provider=provider,
            message="Authentication failed",
            error_code="PROVIDER_AUTH_FAILED",
            retryable=False,
            status_code=502,
            **kwargs,
        )


class ProviderQuotaExceededError(ProviderError):
    """Provider quota exceeded."""

    def __init__(self, provider: str, **kwargs):
        super().__init__(
            provider=provider,
            message="API quota exceeded",
            error_code="PROVIDER_QUOTA_EXCEEDED",
            **kwargs,
        )


class WebhookVerificationError(ProviderError):
    """Webhook signature verification failed."""

    def __init__(self, provider: str, **kwargs):
        super().__init__(
            provider=provider,
            message="Webhook signature verification failed",
            error_code="WEBHOOK_VERIFICATION_FAILED",
            retryable=False,
            status_code=400,
            **kwargs,
        )


# Internal Errors (500)
class InternalError(LearnFlowError):
    """Internal server error."""

    def __init__(
        self, message: str = "An unexpected error occurred", trace_id: str | None = None, **kwargs
    ):
        super().__init__(
            message=message,
            error_code="INTERNAL_ERROR",
            status_code=500,
            details={"trace_id": trace_id} if trace_id else {},
            **kwargs,
        )


class DatabaseError(LearnFlowError):
    """Database operation failed."""

    def __init__(self, operation: str, trace_id: str | None = None, **kwargs):
        super().__init__(
            message=f"Database operation failed: {operation}",
            error_code="DATABASE_ERROR",
            status_code=500,
            details={"operation": operation, "trace_id": trace_id}
            if trace_id
            else {"operation": operation},
            **kwargs,
        )


class ConfigurationError(LearnFlowError):
    """Service misconfiguration."""

    def __init__(self, message: str, **kwargs):
        super().__init__(
            message=message, error_code="CONFIGURATION_ERROR", status_code=500, **kwargs
        )


class MigrationError(LearnFlowError):
    """Database migration failed."""

    def __init__(self, message: str, trace_id: str | None = None, **kwargs):
        super().__init__(
            message=message,
            error_code="MIGRATION_ERROR",
            status_code=500,
            details={"trace_id": trace_id} if trace_id else {},
            **kwargs,
        )


# Job Errors
class JobError(LearnFlowError):
    """Async job error."""

    def __init__(
        self, job_id: UUID, error_code: str, message: str, retryable: bool = False, **kwargs
    ):
        super().__init__(
            message=message,
            error_code=error_code,
            status_code=200,  # Job errors returned in job result, not HTTP error
            details={"job_id": str(job_id), "retryable": retryable},
            **kwargs,
        )


class JobFailedError(JobError):
    """Job handler raised exception."""

    def __init__(self, job_id: UUID, message: str, **kwargs):
        super().__init__(
            job_id=job_id, error_code="JOB_FAILED", message=message, retryable=True, **kwargs
        )


class JobTimeoutError(JobError):
    """Job exceeded max execution time."""

    def __init__(self, job_id: UUID, **kwargs):
        super().__init__(
            job_id=job_id,
            error_code="JOB_TIMEOUT",
            message="Job exceeded maximum execution time",
            retryable=True,
            **kwargs,
        )


class JobCancelledError(JobError):
    """Job cancelled by user/admin."""

    def __init__(self, job_id: UUID, **kwargs):
        super().__init__(
            job_id=job_id,
            error_code="JOB_CANCELLED",
            message="Job cancelled",
            retryable=False,
            **kwargs,
        )


class JobMaxRetriesError(JobError):
    """Job exhausted all retry attempts."""

    def __init__(self, job_id: UUID, **kwargs):
        super().__init__(
            job_id=job_id,
            error_code="JOB_MAX_RETRIES",
            message="Job exhausted all retry attempts",
            retryable=False,
            **kwargs,
        )


# Domain Validation Errors
class DomainValidationError(LearnFlowError):
    """Domain validation failed."""

    def __init__(
        self,
        code: str,
        message: str,
        field: str | None = None,
        context: dict | None = None,
        **kwargs,
    ):
        validation_errors = None
        if field:
            validation_errors = [{"field": field, "message": message, "code": code}]
        super().__init__(
            message=message,
            error_code=code,
            status_code=422,
            validation_errors=validation_errors,
            details=context or {},
            **kwargs,
        )


class BusinessRuleViolationError(LearnFlowError):
    """Business rule violated."""

    def __init__(
        self, code: str, message: str, resource_type: str, resource_id: str | None = None, **kwargs
    ):
        super().__init__(
            message=message,
            error_code=code,
            status_code=409,
            details={"resource_type": resource_type, "resource_id": resource_id}
            if resource_id
            else {"resource_type": resource_type},
            **kwargs,
        )
