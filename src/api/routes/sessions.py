"""Active topic selection shared by API workers via the configured Redis service."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select

from src.api.routes.auth import get_current_user_id_dependency as get_current_user_id
from src.infrastructure.database.models import Source
from src.shared import settings
from src.shared.database import get_db_session

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/sessions", tags=["Sessions"])

# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class StartTopicRequest(BaseModel):
    """Request body for starting / switching the active learning topic."""

    source_id: UUID
    topic_name: str | None = None


class ActiveTopicResponse(BaseModel):
    """Response for the active learning topic."""

    source_id: str
    topic_name: str | None = None
    started_at: str
    user_id: str

    model_config = ConfigDict(from_attributes=True)


def _topic_key(user_id: str) -> str:
    return f"learnflow:user:{user_id}:active-topic"


async def resolve_topic(session: AsyncSession, user_id: str) -> ActiveTopicResponse | None:
    """Prefer a saved selection if the learner still owns the source."""
    try:
        async with Redis.from_url(settings.REDIS_URL) as store:
            raw = await store.get(_topic_key(user_id))
    except RedisError as exc:
        raise HTTPException(status_code=503, detail="Topic store unavailable") from exc

    owned = select(Source).where(Source.user_id == UUID(user_id))
    if raw:
        saved = ActiveTopicResponse.model_validate_json(raw)
        source = await session.scalar(owned.where(Source.id == UUID(saved.source_id)))
        if source and saved.user_id == user_id:
            return saved

    latest = await session.scalar(owned.order_by(Source.created_at.desc()).limit(1))
    if latest is None:
        return None
    return ActiveTopicResponse(
        source_id=str(latest.id),
        topic_name=latest.title,
        started_at=latest.created_at.isoformat(),
        user_id=user_id,
    )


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
    """Save only the selection. Existing plan items, sessions and reviews stay intact."""
    async with get_db_session() as session:
        source = await session.scalar(
            select(Source).where(
                Source.id == body.source_id, Source.user_id == UUID(current_user_id)
            )
        )
    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source not found or does not belong to this user",
        )

    topic = ActiveTopicResponse(
        source_id=str(source.id),
        topic_name=body.topic_name or source.title,
        started_at=datetime.now(UTC).isoformat(),
        user_id=current_user_id,
    )
    try:
        async with Redis.from_url(settings.REDIS_URL) as store:
            await store.set(_topic_key(current_user_id), topic.model_dump_json())
    except RedisError as exc:
        raise HTTPException(status_code=503, detail="Topic store unavailable") from exc
    return topic


@router.get(
    "/active-topic",
    response_model=ActiveTopicResponse,
    summary="Get active learning topic",
)
async def get_active_topic(
    request: Request,
    current_user_id: str = Depends(get_current_user_id),
) -> ActiveTopicResponse:
    """Read the selected topic, defaulting to the latest import for a new learner."""
    async with get_db_session() as session:
        topic = await resolve_topic(session, current_user_id)
    if topic is None:
        raise HTTPException(status_code=404, detail="No active topic — import a source first")
    return topic
