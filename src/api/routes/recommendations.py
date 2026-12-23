# LearnFlow AI - Recommendations Routes
# GET /recommendations — context-aware learning method recommendations
#
# Returns a ranked list of recommended learning methods based on the user's
# current active topic and FSRS state. No AI agent is introduced; the ranking
# is deterministic (rule-based on FSRS due count and mastery scores).

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict

from src.shared import get_logger
from src.shared.database import get_db_session

router = APIRouter(prefix="/recommendations", tags=["Recommendations"])
logger = get_logger("recommendations")


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class RecommendationItem(BaseModel):
    """A single learning method recommendation."""

    id: str
    method: str
    title: str
    description: str
    icon: str
    priority: int
    enabled: bool
    reason: str

    model_config = ConfigDict(from_attributes=True)


class RecommendationsResponse(BaseModel):
    """Response envelope for recommendations."""

    items: list[RecommendationItem]
    active_topic: str | None = None
    due_count: int = 0


# ---------------------------------------------------------------------------
# Method catalogue (deterministic — no AI agent)
# ---------------------------------------------------------------------------

_METHOD_CATALOGUE: list[dict[str, Any]] = [
    {
        "id": "active-recall",
        "method": "active_recall",
        "title": "Active Recall",
        "description": "Test yourself on key concepts to strengthen long-term retention.",
        "icon": "🧠",
        "base_priority": 1,
        "enabled": True,
    },
    {
        "id": "smart-notes",
        "method": "smart_notes",
        "title": "Smart Notes",
        "description": "Review AI-generated notes and summaries for your current topic.",
        "icon": "📝",
        "base_priority": 2,
        "enabled": True,
    },
    {
        "id": "mind-map",
        "method": "mind_map",
        "title": "Mind Map",
        "description": "Visualise concept relationships and topic structure.",
        "icon": "🗺️",
        "base_priority": 3,
        "enabled": False,  # feature-flag: visual_studio
    },
    {
        "id": "application-practice",
        "method": "application_practice",
        "title": "Application Practice",
        "description": "Apply what you've learned through targeted exercises.",
        "icon": "⚡",
        "base_priority": 4,
        "enabled": False,  # feature-flag: application_coach
    },
]


# ---------------------------------------------------------------------------
# Dependency
# ---------------------------------------------------------------------------


async def get_current_user_id(request: Request) -> str:
    return getattr(request.state, "user_id", "00000000-0000-0000-0000-000000000001")


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


@router.get(
    "",
    response_model=RecommendationsResponse,
    summary="Get context-aware learning recommendations",
)
async def get_recommendations(
    request: Request,
    current_user_id: str = Depends(get_current_user_id),
) -> RecommendationsResponse:
    """Return ranked learning method recommendations for the current user.

    Ranking is deterministic:
    - If FSRS due count > 0, Active Recall is boosted to priority 1.
    - If mastery average < 0.5, Smart Notes is boosted to priority 2.
    - Mind Map and Application Practice are listed but marked disabled
      (feature flags ``visual_studio`` / ``application_coach`` not yet enabled).

    Returns the active topic name when one is resolvable from the sessions
    router's in-process store or from the most-recent Source.
    """
    logger.debug("Recommendations requested", user_id=current_user_id)

    due_count = 0
    avg_mastery = 0.0
    active_topic: str | None = None

    async with get_db_session() as session:
        from sqlalchemy import func, select

        from src.infrastructure.database.models import (
            ConceptMasterySnapshot,
            MemoryCard,
            Source,
        )

        # FSRS due count
        due_stmt = (
            select(func.count())
            .select_from(MemoryCard)
            .where(
                MemoryCard.user_id == UUID(current_user_id),
                MemoryCard.fsrs_due <= func.now(),
                MemoryCard.status == "active",
            )
        )
        due_result = await session.execute(due_stmt)
        due_count = due_result.scalar_one() or 0

        # Average mastery (last snapshot per concept)
        mastery_stmt = select(func.avg(ConceptMasterySnapshot.mastery_score)).where(
            ConceptMasterySnapshot.user_id == UUID(current_user_id),
        )
        mastery_result = await session.execute(mastery_stmt)
        avg_mastery = float(mastery_result.scalar_one() or 0.0)

        # Active topic fallback: most-recent source title
        source_stmt = (
            select(Source)
            .where(Source.user_id == UUID(current_user_id))
            .order_by(Source.created_at.desc())
            .limit(1)
        )
        source_result = await session.execute(source_stmt)
        latest_source = source_result.scalar_one_or_none()
        if latest_source:
            active_topic = latest_source.title

    # Try in-process active-topic store (from sessions router)
    try:
        from src.api.routes.sessions import _active_topics

        if current_user_id in _active_topics:
            active_topic = _active_topics[current_user_id].get("topic_name", active_topic)
    except ImportError:
        pass

    # Build ranked recommendations
    items: list[RecommendationItem] = []
    for entry in _METHOD_CATALOGUE:
        priority = entry["base_priority"]
        reason = "Standard recommendation for your learning stage."

        if entry["id"] == "active-recall" and due_count > 0:
            priority = 1
            reason = f"You have {due_count} card{'s' if due_count != 1 else ''} due for review."
        elif entry["id"] == "smart-notes" and avg_mastery < 0.5:
            priority = 2
            reason = (
                "Your average mastery is below 50% — reviewing notes helps consolidate concepts."
            )
        elif not entry["enabled"]:
            reason = "Coming soon — this method will be unlocked in a future update."

        items.append(
            RecommendationItem(
                id=entry["id"],
                method=entry["method"],
                title=entry["title"],
                description=entry["description"],
                icon=entry["icon"],
                priority=priority,
                enabled=entry["enabled"],
                reason=reason,
            )
        )

    # Sort by priority (enabled methods first, then disabled)
    items.sort(key=lambda x: (not x.enabled, x.priority))

    return RecommendationsResponse(
        items=items,
        active_topic=active_topic,
        due_count=due_count,
    )
