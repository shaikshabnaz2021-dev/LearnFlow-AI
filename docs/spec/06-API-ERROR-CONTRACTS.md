# 06 — LearnFlow AI — API Validation & Error Contracts

- **Status:** Wave 0.6 — Draft
- **Version:** 0.1
- **Dependencies:** ADR-002, 03-SYSTEM-ARCHITECTURE §4 (error taxonomy), 06-API-RESOURCE-DESIGN.md, RFC 9457, RFC 7807
- **Standard:** RFC 9457 ProblemDetail (application/problem+json)

## 1. Error Contract Overview

All API errors follow RFC 9457 ProblemDetail format with LearnFlow-specific extensions. Every error response includes:

```json
{
  "type": "https://api.learnflow.ai/errors/validation-failed",
  "title": "Validation Failed",
  "status": 422,
  "detail": "Request validation failed for 2 fields",
  "instance": "/api/v1/sources",
  "error_code": "VALIDATION_FAILED",
  "validation_errors": [
    {"field": "title", "message": "Title is required", "code": "REQUIRED"},
    {"field": "type", "message": "Invalid source type", "code": "INVALID_ENUM"}
  ],
  "trace_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

## 2. Error Taxonomy (from 03-SYSTEM-ARCHITECTURE §4)

### 2.1 Error Categories

| Category | HTTP Status | Error Code Prefix | Description |
|----------|-------------|-------------------|-------------|
| **Validation** | 400, 422 | `VALIDATION_` | Request format/content invalid |
| **Authentication** | 401 | `AUTH_` | Missing/invalid credentials |
| **Authorization** | 403 | `AUTHZ_` | Valid auth, insufficient permissions |
| **Not Found** | 404 | `NOT_FOUND_` | Resource doesn't exist (or cross-tenant) |
| **Conflict** | 409 | `CONFLICT_` | Resource state conflict |
| **Rate Limited** | 429 | `RATE_LIMIT_` | Quota/rate limit exceeded |
| **Provider Error** | 502, 503 | `PROVIDER_` | External service failure |
| **Internal** | 500 | `INTERNAL_` | Unexpected server error |
| **Job Failed** | 200/422 | `JOB_` | Async job failure (in job result) |

### 2.2 Standard Error Types (RFC 9457 `type` URIs)

```
https://api.learnflow.ai/errors/validation-failed
https://api.learnflow.ai/errors/authentication-required
https://api.learnflow.ai/errors/token-expired
https://api.learnflow.ai/errors/insufficient-permissions
https://api.learnflow.ai/errors/resource-not-found
https://api.learnflow.ai/errors/resource-conflict
https://api.learnflow.ai/errors/rate-limit-exceeded
https://api.learnflow.ai/errors/quota-exhausted
https://api.learnflow.ai/errors/provider-unavailable
https://api.learnflow.ai/errors/internal-error
https://api.learnflow.ai/errors/job-failed
```

## 3. Error Response Schema

### 3.1 Base ProblemDetail (RFC 9457)

```yaml
ProblemDetail:
  type: object
  required: [type, title, status, detail]
  properties:
    type:
      type: string
      format: uri
      description: "URI identifying the error type"
    title:
      type: string
      description: "Short, human-readable summary (constant per type)"
    status:
      type: integer
      description: "HTTP status code"
    detail:
      type: string
      description: "Human-readable explanation specific to this occurrence"
    instance:
      type: string
      format: uri
      description: "Request-specific URI (path + query)"
```

### 3.2 LearnFlow Extensions

```yaml
LearnFlowProblemDetail:
  allOf:
    - $ref: '#/components/schemas/ProblemDetail'
    - type: object
      properties:
        error_code:
          type: string
          description: "Application-specific error code for programmatic handling"
        validation_errors:
          type: array
          items:
            $ref: '#/components/schemas/ValidationError'
          nullable: true
          description: "Field-level validation errors (only for VALIDATION_FAILED)"
        trace_id:
          type: string
          description: "Distributed trace ID for debugging"
        retry_after:
          type: integer
          nullable: true
          description: "Seconds until retry recommended (for 429, 503)"
        help_url:
          type: string
          format: uri
          nullable: true
          description: "Link to documentation for this error"
```

### 3.3 ValidationError

```yaml
ValidationError:
  type: object
  required: [field, message, code]
  properties:
    field:
      type: string
      description: "Field name (dot-notation for nested: 'metadata.tags')"
    message:
      type: string
      description: "Human-readable error message"
    code:
      type: string
      description: "Machine-readable validation code"
    value:
      type: any
      nullable: true
      description: "The invalid value (omitted for sensitive fields)"
```

## 4. Standard Error Definitions

### 4.1 Validation Errors (400/422)

| Error Code | HTTP | Title | Detail Template | When |
|------------|------|-------|-----------------|------|
| `VALIDATION_FAILED` | 422 | Validation Failed | "Request validation failed for {count} fields" | Pydantic validation error |
| `REQUIRED_FIELD` | 422 | Required Field Missing | "Field '{field}' is required" | Missing required field |
| `INVALID_TYPE` | 422 | Invalid Type | "Field '{field}' must be {expected_type}" | Type mismatch |
| `INVALID_ENUM` | 422 | Invalid Enum Value | "Field '{field}' must be one of: {values}" | Enum validation failed |
| `INVALID_FORMAT` | 422 | Invalid Format | "Field '{field}' has invalid format: {format}" | Format validation (email, UUID, URI) |
| `INVALID_LENGTH` | 422 | Invalid Length | "Field '{field}' must be between {min} and {max} characters" | String length |
| `INVALID_RANGE` | 422 | Invalid Range | "Field '{field}' must be between {min} and {max}" | Numeric range |
| `INVALID_JSON` | 400 | Invalid JSON | "Request body must be valid JSON" | JSON parse error |
| `MISSING_CONTENT_TYPE` | 400 | Missing Content-Type | "Content-Type header required" | Missing header |

### 4.2 Authentication Errors (401)

| Error Code | HTTP | Title | Detail Template | When |
|------------|------|-------|-----------------|------|
| `AUTHENTICATION_REQUIRED` | 401 | Authentication Required | "Valid authentication token required" | No Authorization header |
| `TOKEN_EXPIRED` | 401 | Token Expired | "Authentication token has expired" | JWT exp claim passed |
| `TOKEN_INVALID` | 401 | Invalid Token | "Authentication token is invalid or malformed" | JWT signature/format invalid |
| `TOKEN_REVOKED` | 401 | Token Revoked | "Authentication token has been revoked" | Token in revocation list |
| `INVALID_CREDENTIALS` | 401 | Invalid Credentials | "Invalid email or password" | Login failure |

### 4.3 Authorization Errors (403)

| Error Code | HTTP | Title | Detail Template | When |
|------------|------|-------|-----------------|------|
| `INSUFFICIENT_PERMISSIONS` | 403 | Insufficient Permissions | "Insufficient permissions for this operation" | Valid token, wrong scope |
| `PLAN_REQUIRED` | 403 | Plan Upgrade Required | "This feature requires {plan} plan" | Free user accessing Pro feature |
| `FEATURE_DISABLED` | 403 | Feature Disabled | "This feature is not available in your region/plan" | Feature flag off |
| `QUOTA_EXHAUSTED` | 403 | Quota Exhausted | "Daily {resource} quota exhausted ({used}/{limit})" | Daily limit reached |

### 4.4 Not Found Errors (404)

| Error Code | HTTP | Title | Detail Template | When |
|------------|------|-------|-----------------|------|
| `RESOURCE_NOT_FOUND` | 404 | Resource Not Found | "{resource_type} not found" | Resource doesn't exist OR cross-tenant (security) |
| `JOB_NOT_FOUND` | 404 | Job Not Found | "Job not found" | Job ID doesn't exist |

**Security Note**: Cross-tenant access returns 404 (not 403) to avoid information leakage about resource existence.

### 4.5 Conflict Errors (409)

| Error Code | HTTP | Title | Detail Template | When |
|------------|------|-------|-----------------|------|
| `VERSION_CONFLICT` | 409 | Version Conflict | "Resource was modified by another request. Current version: {current}, provided: {provided}" | Optimistic locking failure |
| `IDEMPOTENCY_KEY_REUSED` | 409 | Idempotency Key Reused | "Idempotency key already used with different payload" | Same key, different request |
| `DUPLICATE_RESOURCE` | 409 | Duplicate Resource | "{resource_type} with this {field} already exists" | Unique constraint violation |
| `STATE_CONFLICT` | 409 | State Conflict | "Cannot {action} {resource} in {current_state} state" | Invalid state transition |

### 4.6 Rate Limit Errors (429)

| Error Code | HTTP | Title | Detail Template | When |
|------------|------|-------|-----------------|------|
| `RATE_LIMIT_EXCEEDED` | 429 | Rate Limit Exceeded | "Rate limit exceeded. Try again in {retry_after} seconds" | Per-minute/hour limit |
| `QUOTA_EXHAUSTED` | 429 | Quota Exhausted | "Daily {resource} quota exhausted. Resets at {reset_time}" | Daily AI generation limit |
| `PROVIDER_RATE_LIMITED` | 503 | Provider Rate Limited | "External service rate limited. Retry after {retry_after} seconds" | Upstream 429 |

### 4.7 Provider Errors (502/503)

| Error Code | HTTP | Title | Detail Template | When |
|------------|------|-------|-----------------|------|
| `PROVIDER_UNAVAILABLE` | 503 | Provider Unavailable | "External service temporarily unavailable: {provider}" | Upstream 5xx, timeout |
| `PROVIDER_AUTH_FAILED` | 502 | Provider Auth Failed | "Failed to authenticate with {provider}" | OAuth token invalid/expired |
| `PROVIDER_QUOTA_EXCEEDED` | 503 | Provider Quota Exceeded | "{provider} API quota exceeded" | Upstream quota error |
| `WEBHOOK_VERIFICATION_FAILED` | 400 | Webhook Verification Failed | "Webhook signature verification failed" | Invalid signature |

### 4.8 Internal Errors (500)

| Error Code | HTTP | Title | Detail Template | When |
|------------|------|-------|-----------------|------|
| `INTERNAL_ERROR` | 500 | Internal Server Error | "An unexpected error occurred. Reference: {trace_id}" | Unhandled exception |
| `DATABASE_ERROR` | 500 | Database Error | "Database operation failed. Reference: {trace_id}" | DB connection/query error |
| `CONFIGURATION_ERROR` | 500 | Configuration Error | "Service misconfigured. Reference: {trace_id}" | Missing env var, invalid config |
| `MIGRATION_ERROR` | 500 | Migration Error | "Database migration failed. Reference: {trace_id}" | Alembic migration failure |

### 4.9 Job Errors (in Job Result)

```yaml
JobResult:
  type: object
  properties:
    status: {type: string, enum: [completed, failed]}
    result: {type: object}  # On success
    error:  # On failure
      type: object
      properties:
        error_code: {type: string}  # JOB_FAILED, JOB_TIMEOUT, JOB_CANCELLED
        message: {type: string}
        details: {type: object}
        retryable: {type: boolean}
        trace_id: {type: string}
```

| Job Error Code | Description |
|----------------|-------------|
| `JOB_FAILED` | Job handler raised exception |
| `JOB_TIMEOUT` | Job exceeded max execution time |
| `JOB_CANCELLED` | Job cancelled by user/admin |
| `JOB_MAX_RETRIES` | Job exhausted all retry attempts |
| `JOB_DEPENDENCY_FAILED` | Upstream job failed |

## 5. Request Validation (Pydantic v2)

### 5.1 Validation Layers

```
Request → Content-Type Check → JSON Parse → Pydantic Model Validation → Business Logic Validation
```

### 5.2 Pydantic Configuration

```python
# src/api/schemas/base.py
from pydantic import BaseModel, ConfigDict, field_validator
from typing import Annotated
from pydantic.types import StringConstraints

class BaseSchema(BaseModel):
    model_config = ConfigDict(
        extra="forbid",           # Reject unknown fields
        validate_by_name=True,    # Allow alias and field name
        validate_by_alias=True,
        str_strip_whitespace=True,
        str_min_length=1,
        use_enum_values=True,
        ser_mode="json",
        val_mode="python",
    )

# Constrained types
NonEmptyStr = Annotated[str, StringConstraints(min_length=1, strip_whitespace=True)]
TitleStr = Annotated[str, StringConstraints(min_length=1, max_length=500, strip_whitespace=True)]
DescriptionStr = Annotated[str, StringConstraints(max_length=5000, strip_whitespace=True)]
```

### 5.3 Custom Validators

```python
# src/api/schemas/validators.py
from pydantic import field_validator, ValidationInfo
from urllib.parse import urlparse
import uuid

def validate_uuid(value: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError:
        raise ValueError("Invalid UUID format")

def validate_url(value: str) -> str:
    parsed = urlparse(value)
    if not parsed.scheme or not parsed.netloc:
        raise ValueError("Invalid URL format")
    if parsed.scheme not in ("http", "https"):
        raise ValueError("URL must use http or https")
    return value

def validate_iso_datetime(value: str) -> str:
    try:
        datetime.fromisoformat(value.replace('Z', '+00:00'))
        return value
    except ValueError:
        raise ValueError("Invalid ISO 8601 datetime format")
```

### 5.4 Error Formatting Middleware

```python
# src/api/middleware/validation_errors.py
from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
import uuid

async def validation_exception_handler(request: Request, exc: RequestValidationError):
    trace_id = getattr(request.state, "trace_id", str(uuid.uuid4()))
    
    errors = []
    for error in exc.errors():
        field = ".".join(str(loc) for loc in error["loc"])
        errors.append(ValidationError(
            field=field,
            message=error["msg"],
            code=error["type"].upper().replace(".", "_"),
            value=error.get("input")
        ))
    
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=LearnFlowProblemDetail(
            type="https://api.learnflow.ai/errors/validation-failed",
            title="Validation Failed",
            status=422,
            detail=f"Request validation failed for {len(errors)} fields",
            instance=str(request.url),
            error_code="VALIDATION_FAILED",
            validation_errors=errors,
            trace_id=trace_id
        ).model_dump(mode="json", exclude_none=True)
    )

async def pydantic_validation_exception_handler(request: Request, exc: ValidationError):
    # Handle validation errors from response models (shouldn't happen in production)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=LearnFlowProblemDetail(
            type="https://api.learnflow.ai/errors/internal-error",
            title="Internal Server Error",
            status=500,
            detail="Response validation failed",
            instance=str(request.url),
            error_code="INTERNAL_ERROR",
            trace_id=getattr(request.state, "trace_id", str(uuid.uuid4()))
        ).model_dump(mode="json", exclude_none=True)
    )
```

## 6. Business Logic Validation (Domain Layer)

### 6.1 Domain Validation Errors

```python
# src/domain/exceptions.py
class DomainValidationError(Exception):
    def __init__(self, code: str, message: str, field: str = None, context: dict = None):
        self.code = code
        self.message = message
        self.field = field
        self.context = context or {}
        super().__init__(message)

class BusinessRuleViolationError(Exception):
    def __init__(self, code: str, message: str, resource_type: str, resource_id: str = None):
        self.code = code
        self.message = message
        self.resource_type = resource_type
        self.resource_id = resource_id
        super().__init__(message)

# Example domain validations
async def create_source(user_id: UUID, data: SourceCreate, session: AsyncSession):
    # Check user source limit
    count = await source_repo.count_by_user(user_id)
    plan = await subscription_service.get_user_plan(user_id)
    limit = get_source_limit(plan)
    
    if count >= limit:
        raise BusinessRuleViolationError(
            code="SOURCE_LIMIT_EXCEEDED",
            message=f"Source limit reached ({count}/{limit}). Upgrade to Pro for unlimited sources.",
            resource_type="source"
        )
    
    # Validate YouTube URL if type is youtube
    if data.type == "youtube" and data.original_url:
        if not is_valid_youtube_url(data.original_url):
            raise DomainValidationError(
                code="INVALID_YOUTUBE_URL",
                message="Invalid YouTube URL format",
                field="original_url"
            )
```

### 6.2 Exception Handlers for Domain Errors

```python
# src/api/middleware/domain_errors.py
async def domain_validation_error_handler(request: Request, exc: DomainValidationError):
    trace_id = getattr(request.state, "trace_id", str(uuid.uuid4()))
    
    validation_errors = None
    if exc.field:
        validation_errors = [ValidationError(
            field=exc.field,
            message=exc.message,
            code=exc.code
        )]
    
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=LearnFlowProblemDetail(
            type="https://api.learnflow.ai/errors/validation-failed",
            title="Validation Failed",
            status=422,
            detail=exc.message,
            instance=str(request.url),
            error_code=exc.code,
            validation_errors=validation_errors,
            trace_id=trace_id
        ).model_dump(mode="json", exclude_none=True)
    )

async def business_rule_error_handler(request: Request, exc: BusinessRuleViolationError):
    trace_id = getattr(request.state, "trace_id", str(uuid.uuid4()))
    
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content=LearnFlowProblemDetail(
            type="https://api.learnflow.ai/errors/resource-conflict",
            title="Resource Conflict",
            status=409,
            detail=exc.message,
            instance=str(request.url),
            error_code=exc.code,
            trace_id=trace_id
        ).model_dump(mode="json", exclude_none=True)
    )
```

## 7. Error Codes Registry

### 7.1 Complete Error Code List

| Code | Category | HTTP | Retryable | User Action |
|------|----------|------|-----------|-------------|
| VALIDATION_FAILED | Validation | 422 | No | Fix request |
| REQUIRED_FIELD | Validation | 422 | No | Provide field |
| INVALID_TYPE | Validation | 422 | No | Fix type |
| INVALID_ENUM | Validation | 422 | No | Use valid value |
| INVALID_FORMAT | Validation | 422 | No | Fix format |
| INVALID_LENGTH | Validation | 422 | No | Adjust length |
| INVALID_RANGE | Validation | 422 | No | Adjust value |
| INVALID_JSON | Validation | 400 | No | Fix JSON |
| AUTHENTICATION_REQUIRED | Auth | 401 | No | Login |
| TOKEN_EXPIRED | Auth | 401 | Yes (refresh) | Refresh token |
| TOKEN_INVALID | Auth | 401 | No | Re-login |
| TOKEN_REVOKED | Auth | 401 | No | Re-login |
| INSUFFICIENT_PERMISSIONS | Authz | 403 | No | Check scopes |
| PLAN_REQUIRED | Authz | 403 | No | Upgrade plan |
| FEATURE_DISABLED | Authz | 403 | No | Wait/Contact |
| RESOURCE_NOT_FOUND | Not Found | 404 | No | Verify ID |
| VERSION_CONFLICT | Conflict | 409 | Yes (retry) | Re-fetch & retry |
| IDEMPOTENCY_KEY_REUSED | Conflict | 409 | No | New key |
| DUPLICATE_RESOURCE | Conflict | 409 | No | Use existing |
| STATE_CONFLICT | Conflict | 409 | No | Check state |
| RATE_LIMIT_EXCEEDED | Rate Limit | 429 | Yes (wait) | Wait & retry |
| QUOTA_EXHAUSTED | Rate Limit | 429 | Yes (next day) | Wait/Upgrade |
| PROVIDER_UNAVAILABLE | Provider | 503 | Yes | Retry later |
| PROVIDER_AUTH_FAILED | Provider | 502 | No | Reconnect |
| PROVIDER_QUOTA_EXCEEDED | Provider | 503 | Yes | Wait |
| WEBHOOK_VERIFICATION_FAILED | Provider | 400 | No | Check config |
| INTERNAL_ERROR | Internal | 500 | Yes | Retry/Report |
| DATABASE_ERROR | Internal | 500 | Yes | Retry |
| CONFIGURATION_ERROR | Internal | 500 | No | Contact admin |
| JOB_FAILED | Job | 200/422 | Depends | Check details |
| JOB_TIMEOUT | Job | 200/422 | Yes | Retry |
| JOB_CANCELLED | Job | 200/422 | No | N/A |

## 8. Client SDK Error Handling

### 8.1 TypeScript Error Classes

```typescript
// packages/api-client/src/errors.ts
export class LearnFlowError extends Error {
  constructor(
    public readonly errorCode: string,
    public readonly status: number,
    public readonly detail: string,
    public readonly traceId: string,
    public readonly validationErrors?: ValidationError[],
    public readonly retryAfter?: number
  ) {
    super(detail);
    this.name = this.constructor.name;
  }
}

export class ValidationError extends LearnFlowError {
  constructor(detail: string, traceId: string, validationErrors: ValidationError[]) {
    super("VALIDATION_FAILED", 422, detail, traceId, validationErrors);
  }
}

export class AuthenticationError extends LearnFlowError {
  constructor(errorCode: string, detail: string, traceId: string, retryAfter?: number) {
    super(errorCode, 401, detail, traceId, undefined, retryAfter);
  }
}

export class RateLimitError extends LearnFlowError {
  constructor(detail: string, traceId: string, retryAfter: number) {
    super("RATE_LIMIT_EXCEEDED", 429, detail, traceId, undefined, retryAfter);
  }
}

// Error code to class mapping
export const ERROR_CLASSES: Record<string, new (...args: any[]) => LearnFlowError> = {
  VALIDATION_FAILED: ValidationError,
  REQUIRED_FIELD: ValidationError,
  INVALID_TYPE: ValidationError,
  AUTHENTICATION_REQUIRED: AuthenticationError,
  TOKEN_EXPIRED: AuthenticationError,
  RATE_LIMIT_EXCEEDED: RateLimitError,
  QUOTA_EXHAUSTED: RateLimitError,
  // ... others map to base LearnFlowError
};

export function createErrorFromResponse(response: Response, data: any): LearnFlowError {
  const ErrorClass = ERROR_CLASSES[data.error_code] || LearnFlowError;
  return new ErrorClass(
    data.error_code,
    response.status,
    data.detail,
    data.trace_id,
    data.validation_errors,
    data.retry_after
  );
}
```

### 8.2 Retry Logic

```typescript
// packages/api-client/src/retry.ts
export async function withRetry<T>(
  fn: () => Promise<T>,
  options: { maxRetries: number; baseDelay: number; maxDelay: number } = { maxRetries: 3, baseDelay: 1000, maxDelay: 10000 }
): Promise<T> {
  let lastError: Error;
  
  for (let attempt = 0; attempt <= options.maxRetries; attempt++) {
    try {
      return await fn();
    } catch (error) {
      lastError = error;
      
      if (error instanceof LearnFlowError) {
        // Don't retry non-retryable errors
        if (!isRetryableError(error)) throw error;
        
        // Use retry_after from server if available
        const delay = error.retryAfter 
          ? error.retryAfter * 1000 
          : Math.min(options.baseDelay * Math.pow(2, attempt), options.maxDelay);
        
        // Add jitter
        await sleep(delay + Math.random() * 1000);
        continue;
      }
      
      // Network errors - retry
      if (attempt < options.maxRetries) {
        await sleep(Math.min(options.baseDelay * Math.pow(2, attempt), options.maxDelay));
        continue;
      }
    }
  }
  
  throw lastError;
}

function isRetryableError(error: LearnFlowError): boolean {
  const retryableCodes = [
    "RATE_LIMIT_EXCEEDED",
    "QUOTA_EXHAUSTED",
    "PROVIDER_UNAVAILABLE",
    "PROVIDER_QUOTA_EXCEEDED",
    "INTERNAL_ERROR",
    "DATABASE_ERROR",
    "JOB_TIMEOUT",
    "VERSION_CONFLICT"
  ];
  return retryableCodes.includes(error.errorCode);
}
```

## 9. Testing Strategy

### 9.1 Contract Tests

```python
# tests/api/contract/test_error_contracts.py
import pytest
from tests.factories import UserFactory

class TestErrorContracts:
    """Verify all error responses conform to RFC 9457 + LearnFlow extensions"""
    
    @pytest.mark.parametrize("endpoint,method,payload,expected_code", [
        ("/api/v1/sources", "POST", {}, "VALIDATION_FAILED"),
        ("/api/v1/sources", "POST", {"type": "invalid", "title": "Test"}, "INVALID_ENUM"),
        ("/api/v1/sources/00000000-0000-0000-0000-000000000000", "GET", None, "RESOURCE_NOT_FOUND"),
    ])
    async def test_error_response_structure(self, client, endpoint, method, payload, expected_code):
        if method == "POST":
            response = await client.post(endpoint, json=payload)
        else:
            response = await client.get(endpoint)
        
        assert response.status_code in [400, 401, 403, 404, 422, 429, 500]
        data = response.json()
        
        # RFC 9457 required fields
        assert "type" in data
        assert "title" in data
        assert "status" in data
        assert "detail" in data
        assert "instance" in data
        
        # LearnFlow extensions
        assert "error_code" in data
        assert "trace_id" in data
        assert data["error_code"] == expected_code
        assert data["status"] == response.status_code
        assert data["type"].startswith("https://api.learnflow.ai/errors/")
        
        # Validation errors array for 422
        if response.status_code == 422:
            assert "validation_errors" in data
            assert isinstance(data["validation_errors"], list)
            for ve in data["validation_errors"]:
                assert "field" in ve
                assert "message" in ve
                assert "code" in ve
    
    async def test_rate_limit_headers(self, client_free):
        # Make requests up to limit
        for _ in range(60):
            await client_free.get("/api/v1/sources")
        
        # Next request should be 429
        response = await client_free.get("/api/v1/sources")
        assert response.status_code == 429
        
        # Check headers
        assert "X-RateLimit-Limit" in response.headers
        assert "X-RateLimit-Remaining" in response.headers
        assert "X-RateLimit-Reset" in response.headers
        assert "Retry-After" in response.headers
        
        # Check body
        data = response.json()
        assert data["error_code"] == "RATE_LIMIT_EXCEEDED"
        assert data["retry_after"] is not None
        assert data["retry_after"] == int(response.headers["Retry-After"])
    
    async def test_cross_tenant_returns_404(self, client_a, client_b, source_b):
        response = await client_a.get(f"/api/v1/sources/{source_b.id}")
        assert response.status_code == 404
        data = response.json()
        assert data["error_code"] == "RESOURCE_NOT_FOUND"
        # Not 403 - security through obscurity
```

### 9.2 Validation Edge Cases

```python
# tests/api/test_validation_edge_cases.py
class TestValidationEdgeCases:
    async def test_extra_fields_rejected(self, client):
        response = await client.post("/api/v1/sources", json={
            "type": "text",
            "title": "Test",
            "extra_field": "not allowed"
        })
        assert response.status_code == 422
        data = response.json()
        assert data["error_code"] == "VALIDATION_FAILED"
        assert any(ve["code"] == "EXTRA_FIELDS" for ve in data["validation_errors"])
    
    async def test_empty_string_rejected(self, client):
        response = await client.post("/api/v1/sources", json={
            "type": "text",
            "title": "   "  # whitespace only
        })
        assert response.status_code == 422
    
    async def test_unicode_handling(self, client):
        response = await client.post("/api/v1/sources", json={
            "type": "text",
            "title": "机器学习 🤖"
        })
        assert response.status_code == 201  # Unicode allowed
    
    async def test_large_payload_rejected(self, client):
        # > 1MB payload
        large_title = "x" * (1024 * 1024)
        response = await client.post("/api/v1/sources", json={
            "type": "text",
            "title": large_title
        })
        assert response.status_code == 413  # Payload too large (nginx limit)
```

## 10. OpenAPI Error Schema Generation

```python
# src/api/openapi.py
from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

def custom_openapi(app: FastAPI):
    if app.openapi_schema:
        return app.openapi_schema
    
    openapi_schema = get_openapi(
        title="LearnFlow AI API",
        version="1.0.0",
        description="API for LearnFlow AI Learning Platform",
        routes=app.routes,
    )
    
    # Add ProblemDetail schema
    openapi_schema["components"]["schemas"]["ProblemDetail"] = {
        "type": "object",
        "required": ["type", "title", "status", "detail"],
        "properties": {
            "type": {"type": "string", "format": "uri"},
            "title": {"type": "string"},
            "status": {"type": "integer"},
            "detail": {"type": "string"},
            "instance": {"type": "string", "format": "uri"},
            "error_code": {"type": "string"},
            "validation_errors": {
                "type": "array",
                "items": {"$ref": "#/components/schemas/ValidationError"},
                "nullable": True
            },
            "trace_id": {"type": "string"},
            "retry_after": {"type": "integer", "nullable": True},
            "help_url": {"type": "string", "format": "uri", "nullable": True}
        }
    }
    
    openapi_schema["components"]["schemas"]["ValidationError"] = {
        "type": "object",
        "required": ["field", "message", "code"],
        "properties": {
            "field": {"type": "string"},
            "message": {"type": "string"},
            "code": {"type": "string"},
            "value": {"type": "object", "nullable": True}
        }
    }
    
    # Apply to all error responses
    for path_data in openapi_schema["paths"].values():
        for method_data in path_data.values():
            if "responses" in method_data:
                for status_code, response_data in method_data["responses"].items():
                    if status_code.startswith("4") or status_code.startswith("5"):
                        if "content" in response_data:
                            for media_type, media_data in response_data["content"].items():
                                if "schema" in media_data:
                                    # Wrap in ProblemDetail for error responses
                                    pass  # Already handled by exception handlers
    
    app.openapi_schema = openapi_schema
    return app.openapi_schema
```

## 11. Migration Guide (v1 → v2)

When introducing breaking error contract changes:
1. Add new error codes without removing old ones
2. Support both `error_code` and legacy `code` fields for 1 version
3. Document changes in CHANGELOG.md
4. Provide 12-month overlap before removing old codes

## 12. Monitoring Error Rates

### 12.1 Key Metrics

| Metric | PromQL | Alert |
|--------|--------|-------|
| 4xx rate | `rate(http_requests_total{status=~"4.."}[5m])` | > 10% |
| 5xx rate | `rate(http_requests_total{status=~"5.."}[5m])` | > 1% |
| Validation errors | `rate(validation_errors_total[5m])` | > 5% of requests |
| Auth failures | `rate(auth_errors_total[5m])` | > 20/min |
| Rate limit hits | `rate(rate_limit_exceeded_total[5m])` | > 5% of requests |

### 12.2 Error Budget

- **Availability SLO**: 99.5% (NFR-3)
- **Error budget**: 0.5% of requests can be 5xx
- **Validation errors not counted** in error budget (client errors)