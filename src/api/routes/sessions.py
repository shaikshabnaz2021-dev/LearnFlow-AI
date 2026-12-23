# LearnFlow AI - Sessions Routes
# Active topic selection: POST /sessions/start-topic, GET /sessions/active-topic
#
# Active-topic state is stored in two places:
#   1. An in-process dict (keyed by user_id string) for the current server process — fast,
#      no migration required, lost on restart.
#   2. A DB fallback: when no in-process selection exists we return the user's most-recently
#      created Source (matches the proxy the frontend already uses).
# This satisfies the MVP requirement without requiring a new migration.

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict

from src.shared import get_logger
from src.shared.database import get_db_session

router = APIRouter(prefix="/sessions", tags=["Sessions"])
logger = get_logger("sessions")

# In-process active-topic store: user_id (str) → topic dict
_active_topics: dict[str, dict[str, Any]] = {}


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class StartTopicRequest(BaseModel):
    """Request body for starting / switching the active learning topic."""

    source_id: str
    topic_name: str | None = None


class ActiveTopicResponse(BaseModel):
    """Response for the active learning topic."""

    source_id: str
    topic_name: str | None = None
    started_at: str
    user_id: str

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Dependency
# ---------------------------------------------------------------------------


async def get_current_user_id(request: Request) -> str:
    return getattr(request.state, "user_id", "00000000-0000-0000-0000-000000000001")


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/start-topic",
    response_model=ActiveTopicResponse,
    status_code=status.HTTP_200_OK,
    summary="Start or switch learning topic",
)
async def start_topic(
    request: Request,
    body: StartTopicRequest,
    current_user_id: str = Depends(get_current_user_id),
) -> ActiveTopicResponse:
    """Store the learner's active topic selection.

    Validates that the source belongs to the authenticated user, then records
    the selection in the in-process store. The selection persists for the
    lifetime of the server process; the frontend should re-call on page load
    if it needs persistence across restarts.
    """
    logger.info("Start topic requested", user_id=current_user_id, source_id=body.source_id)

    # Verify source ownership
    async with get_db_session() as session:
        from sqlalchemy import select

        from src.infrastructure.database.models import Source

        stmt = select(Source).where(
            Source.id == UUID(body.source_id),
            Source.user_id == UUID(current_user_id),
        )
        result = await session.execute(stmt)
        source = result.scalar_one_or_none()

    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source not found or does not belong to this user",
        )

    topic_name = body.topic_name or source.title
    started_at = datetime.utcnow().isoformat()

    _active_topics[current_user_id] = {
        "source_id": body.source_id,
        "topic_name": topic_name,
        "started_at": started_at,
        "user_id": current_user_id,
    }

    logger.info("Active topic set", user_id=current_user_id, topic=topic_name)

    return ActiveTopicResponse(
        source_id=body.source_id,
        topic_name=topic_name,
        started_at=started_at,
        user_id=current_user_id,
    )


@router.get(
    "/active-topic",
    response_model=ActiveTopicResponse,
    summary="Get active learning topic",
)
async def get_active_topic(
    request: Request,
    current_user_id: str = Depends(get_current_user_id),
) -> ActiveTopicResponse:
    """Return the learner's current active topic.

    Returns the in-process selection when available. Falls back to the
    most-recently created Source for this user when no explicit selection
    has been made in this server process (matches the proxy the frontend
    dashboard currently uses).
    """
    logger.debug("Active topic requested", user_id=current_user_id)

    # Fast path: in-process selection
    if current_user_id in _active_topics:
        entry = _active_topics[current_user_id]
        return ActiveTopicResponse(**entry)

    # DB fallback: most-recent source
    async with get_db_session() as session:
        from sqlalchemy import select

        from src.infrastructure.database.models import Source

        stmt = (
            select(Source)
            .where(Source.user_id == UUID(current_user_id))
            .order_by(Source.created_at.desc())
            .limit(1)
        )
        result = await session.execute(stmt)
        source = result.scalar_one_or_none()

    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active topic — import a source first",
        )

    return ActiveTopicResponse(
        source_id=str(source.id),
        topic_name=source.title,
        started_at=source.created_at.isoformat(),
        user_id=current_user_id,
    )
