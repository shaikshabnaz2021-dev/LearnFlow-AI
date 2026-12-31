# LearnFlow AI - Q&A endpoint
# POST /ask — synchronous grounded Q&A

# TODO OD-3: This endpoint is synchronous JSON (option a per contract §2.4).
# When streaming is approved, upgrade to SSE (text/event-stream) emitting token deltas
# followed by a final citations event. See OD-3 in knowledge-engine.md.

# TODO OD-5: Q&A interaction persistence. Answers are currently ephemeral. When
# approved, persist each exchange to audit_logs (option a) or qa_interactions table.

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from src.application.services.qa_service import QAService
from src.infrastructure.auth.cognito import get_current_user_id
from src.shared import get_logger
from src.shared.database import get_db_session, get_db_session_for_user
from src.shared.exceptions import (
    AuthenticationError,
    ProviderUnavailableError,
    RateLimitQuotaExhaustedError,
    ValidationError,
)

router = APIRouter(tags=["Q&A"])
logger = get_logger("qa")

security = HTTPBearer(auto_error=False)


async def get_current_user_id_dependency(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> str:
    """FastAPI dependency to get current user ID from JWT."""
    if not credentials:
        raise AuthenticationError("Missing authorization header")
    return await get_current_user_id(credentials.credentials)


# ---------------------------------------------------------------------------
# Request schema
# ---------------------------------------------------------------------------


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    source_ids: list[UUID] | None = None
    k: int = Field(10, ge=1, le=50)


# ---------------------------------------------------------------------------
# Quota helpers
# ---------------------------------------------------------------------------


async def _check_ask_quota(user_id: UUID) -> None:
    """Check whether the user has remaining AI Q&A quota.

    TODO: Wire to plan limits table when quota enforcement infrastructure is
    implemented (Milestone 4). Until then this check always passes. The
    RateLimitQuotaExhaustedError raised here maps to HTTP 429 via the global
    exception handler, satisfying contract §2.4 429 QUOTA_EXHAUSTED path.
    """
    # Placeholder — replace with:
    #   quota_service = QuotaService(session)
    #   used, limit = await quota_service.get_daily_usage(user_id, "ask")
    #   if used >= limit:
    #       raise RateLimitQuotaExhaustedError(resource="ask")
    _ = (user_id, RateLimitQuotaExhaustedError)  # keep import reachable for linters


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


@router.post("/ask", summary="Grounded Q&A — ask a question against your sources")
async def ask(
    body: AskRequest,
    current_user_id: str = Depends(get_current_user_id_dependency),
) -> dict:
    """Synchronous grounded Q&A endpoint (OD-3: sync JSON, not SSE).

    Processing pipeline:
    1. RetrievalPort.hybrid_search → RRF fusion (with FTS fallback for OD-7 defect)
    2. Context assembly from top-k chunks
    3. ModelGateway.complete with citation instructions
    4. Answer validation: strip unsupported claims
    5. Degrade to insufficient_evidence=true if no supported claims remain

    Returns HTTP 200 for both answered and insufficient-evidence outcomes.
    """
    question = body.question.strip()
    if not question:
        raise ValidationError(
            message="question must not be empty after whitespace stripping",
            validation_errors=[
                {
                    "field": "question",
                    "message": "question must not be empty after whitespace stripping",
                    "code": "REQUIRED",
                }
            ],
        )

    # 429: quota check (placeholder; raises RateLimitQuotaExhaustedError when limit reached)
    await _check_ask_quota(UUID(current_user_id))

    try:
        async with get_db_session_for_user(current_user_id) as session:
            service = QAService(session=session)
            result = await service.ask(
                question=question,
                user_id=UUID(current_user_id),
                source_ids=body.source_ids,
                k=body.k,
            )
        return result

    except ProviderUnavailableError:
        raise
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Unexpected error in /ask", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred",
        )
