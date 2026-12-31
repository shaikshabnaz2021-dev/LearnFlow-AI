# LearnFlow AI - Sessions Routes
# Active topic selection and Today's Learning plan.
#
# Active-topic state is stored in two places:
#   1. users.learning_goals JSONB (key: 'active_topic') — survives restarts.
#   2. An in-process dict (keyed by user_id string) — fast in-process cache.
# Write-through: start_topic() writes to both.
# Read path: in-process cache first; on miss, query DB; fall back to most-recent source.

from __future__ import annotations

import json
from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select, text

from src.api.routes.auth import get_current_user_id_dependency as get_current_user_id
from src.api.schemas.sessions import (
    ActiveTopicResponse,
    CoachAdviceRequest,
    CoachAdviceResponse,
    DueReviewsResponse,
    DueTopicItem,
    SessionProgressResponse,
    StageInfo,
    StageProgressionResponse,
    StartTopicRequest,
    TodayLearningResponse,
)
from src.shared import get_logger
from src.shared.database import get_db_session, get_db_session_for_user

router = APIRouter(prefix="/sessions", tags=["Sessions"])
logger = get_logger("sessions")

# In-process active-topic cache: user_id (str) → topic dict
_active_topics: dict[str, dict[str, Any]] = {}

# Ordered stage names used in both /today and /coach-advice
_STAGES = ["Learn", "Understand", "Remember", "Revise", "Apply"]


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


async def _resolve_active_topic(current_user_id: str) -> dict[str, Any] | None:
    """Return active topic dict or None.

    Checks in-process cache first, then DB, then falls back to most-recent source.
    """
    # 1. In-process cache
    if current_user_id in _active_topics:
        return _active_topics[current_user_id]

    # 2. DB: users.learning_goals->'active_topic'
    async with get_db_session_for_user(current_user_id) as session:
        from src.infrastructure.database.models import Source, User

        stmt = select(User.learning_goals).where(User.id == UUID(current_user_id))
        result = await session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is not None:
            goals = row if isinstance(row, dict) else {}
            at = goals.get("active_topic") if isinstance(goals, dict) else None
            if at and isinstance(at, dict) and at.get("source_id"):
                _active_topics[current_user_id] = at
                return at

        # 3. Fallback: most-recent source
        stmt2 = (
            select(Source)
            .where(Source.user_id == UUID(current_user_id))
            .order_by(Source.created_at.desc())
            .limit(1)
        )
        result2 = await session.execute(stmt2)
        source = result2.scalar_one_or_none()
        if source:
            entry = {
                "source_id": str(source.id),
                "topic_name": source.title,
                "started_at": source.created_at.isoformat(),
                "user_id": current_user_id,
            }
            # Populate cache so subsequent requests on the fallback path avoid a DB query
            _active_topics[current_user_id] = entry
            return entry

    return None


async def resolve_topic(session: Any, user_id: str) -> ActiveTopicResponse | None:
    """Public compatibility wrapper used by recommendations.py.

    Delegates to _resolve_active_topic; the ``session`` parameter is accepted
    but not used (the new implementation manages its own session context).
    """
    entry = await _resolve_active_topic(user_id)
    if not entry:
        return None
    return ActiveTopicResponse(
        source_id=entry["source_id"],
        topic_name=entry.get("topic_name"),
        started_at=entry.get("started_at", ""),
        user_id=entry.get("user_id", user_id),
    )


def _compute_stage_progression(total_reviews: int, avg_mastery: float) -> StageProgressionResponse:
    """Return stage progression based on review count and average mastery."""
    if total_reviews == 0:
        stages = [StageInfo(name=s, status="not_started", score=None) for s in _STAGES]
        return StageProgressionResponse(current_stage=None, stages=stages)

    if avg_mastery < 0.4:
        current = "Understand"
    elif avg_mastery < 0.65:
        current = "Remember"
    elif avg_mastery < 0.8:
        current = "Revise"
    else:
        current = "Apply"

    stages: list[StageInfo] = []
    for s in _STAGES:
        idx_s = _STAGES.index(s)
        idx_c = _STAGES.index(current)
        if idx_s < idx_c:
            stages.append(StageInfo(name=s, status="completed", score=avg_mastery))
        elif idx_s == idx_c:
            stages.append(StageInfo(name=s, status="in_progress", score=None))
        else:
            stages.append(StageInfo(name=s, status="locked", score=None))

    return StageProgressionResponse(current_stage=current, stages=stages)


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

    Validates that the source belongs to the authenticated user, then:
    - Writes to users.learning_goals JSONB (persists across restarts).
    - Updates the in-process cache (fast subsequent reads).
    """
    logger.info("Start topic requested", user_id=current_user_id, source_id=body.source_id)

    async with get_db_session_for_user(current_user_id) as session:
        from src.infrastructure.database.models import Source, User

        # Verify source ownership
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

        topic_entry = {
            "source_id": body.source_id,
            "topic_name": topic_name,
            "started_at": started_at,
            "user_id": current_user_id,
        }

        # Write-through: persist to users.learning_goals JSONB
        topic_json = json.dumps(topic_entry)
        update_stmt = text(
            """
            UPDATE users
            SET learning_goals = jsonb_set(
                CASE
                    WHEN jsonb_typeof(CAST(learning_goals AS jsonb)) = 'object'
                        THEN CAST(learning_goals AS jsonb)
                    WHEN jsonb_typeof(CAST(learning_goals AS jsonb)) = 'array'
                        THEN jsonb_build_object('goals', learning_goals)
                    ELSE '{}'::jsonb
                END,
                '{active_topic}',
                CAST(:topic_json AS jsonb)
            )
            WHERE id = :user_id
            """
        )
        await session.execute(
            update_stmt,
            {"topic_json": topic_json, "user_id": UUID(current_user_id)},
        )
        await session.commit()

    # Update in-process cache
    _active_topics[current_user_id] = topic_entry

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

    Checks in-process cache, then DB (users.learning_goals), then falls back
    to the most-recently created Source.
    """
    logger.debug("Active topic requested", user_id=current_user_id)

    entry = await _resolve_active_topic(current_user_id)
    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active topic — import a source first",
        )

    return ActiveTopicResponse(
        source_id=entry["source_id"],
        topic_name=entry.get("topic_name"),
        started_at=entry.get("started_at", ""),
        user_id=entry.get("user_id", current_user_id),
    )


@router.get(
    "/today",
    response_model=TodayLearningResponse,
    summary="Get today's learning plan",
)
async def get_today_learning(
    request: Request,
    current_user_id: str = Depends(get_current_user_id),
) -> TodayLearningResponse:
    """Return today's full learning plan for the authenticated user.

    Returns 404 when no active topic exists.
    """
    logger.debug("Today learning requested", user_id=current_user_id)

    # 1. Resolve active topic
    topic_entry = await _resolve_active_topic(current_user_id)
    if not topic_entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active topic — set one with POST /sessions/start-topic",
        )

    active_source_id = UUID(topic_entry["source_id"])
    uid = UUID(current_user_id)

    async with get_db_session_for_user(current_user_id) as session:
        from src.infrastructure.database.models import Source
        from src.infrastructure.repositories.memory_repository import (
            ConceptMasteryRepository,
            MemoryCardRepository,
            ReviewLogRepository,
        )
        from src.infrastructure.repositories.plan_repository import (
            FocusSessionRepository,
            PlanItemRepository,
        )

        card_repo = MemoryCardRepository(session)
        review_repo = ReviewLogRepository(session)
        mastery_repo = ConceptMasteryRepository(session)
        session_repo = FocusSessionRepository(session)
        item_repo = PlanItemRepository(session)

        # 2. Session progress
        today_stats = await session_repo.get_today_stats(uid)
        session_progress = SessionProgressResponse(**today_stats)

        # 3. Due reviews
        total_due = await card_repo.count_due_cards(uid)
        due_by_source = await card_repo.list_due_cards_by_source(uid)
        earliest_overdue = await card_repo.get_earliest_overdue(uid)

        cross_topic_due = sum(cnt for src_id, cnt in due_by_source if src_id != active_source_id)

        # Build DueTopicItem list (join source titles)
        topic_items: list[DueTopicItem] = []
        for src_id, cnt in due_by_source:
            stmt_src = select(Source).where(Source.id == src_id, Source.user_id == uid)
            src_res = await session.execute(stmt_src)
            src_obj = src_res.scalar_one_or_none()
            topic_items.append(
                DueTopicItem(
                    source_id=src_id,
                    topic_name=src_obj.title if src_obj else None,
                    due_count=cnt,
                )
            )

        due_reviews = DueReviewsResponse(
            total_due=total_due,
            cross_topic_due=cross_topic_due,
            topics=topic_items,
            earliest_overdue_at=earliest_overdue,
        )

        # 4. Stage progression from review stats
        # MVP deviation: get_review_stats aggregates all topics for this user, not just
        # active_source_id. A multi-topic learner gets a blended stage rather than a
        # per-topic stage. Scoping requires a source filter on review_logs (not yet added).
        review_stats = await review_repo.get_review_stats(uid)
        total_reviews = review_stats["total_reviews"]
        successful = review_stats["successful_reviews"]
        avg_mastery = successful / total_reviews if total_reviews > 0 else 0.0
        stage_progression = _compute_stage_progression(total_reviews, avg_mastery)

        # 5. Recommended activities (inline — avoids circular import with recommendations.py)
        from sqlalchemy import func as sqlfunc

        from src.infrastructure.database.models import ConceptMasterySnapshot, MemoryCard

        due_stmt = (
            select(sqlfunc.count())
            .select_from(MemoryCard)
            .where(
                MemoryCard.user_id == uid,
                MemoryCard.fsrs_due <= sqlfunc.now(),
                MemoryCard.status.in_(["review", "learning"]),
            )
        )
        due_res = await session.execute(due_stmt)
        due_count_rec = due_res.scalar_one() or 0

        mastery_stmt = select(sqlfunc.avg(ConceptMasterySnapshot.mastery_score)).where(
            ConceptMasterySnapshot.user_id == uid,
        )
        mastery_res = await session.execute(mastery_stmt)
        avg_mastery_rec = float(mastery_res.scalar_one() or 0.0)

        _method_catalogue = [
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
                "enabled": False,
            },
            {
                "id": "application-practice",
                "method": "application_practice",
                "title": "Application Practice",
                "description": "Apply what you've learned through targeted exercises.",
                "icon": "⚡",
                "base_priority": 4,
                "enabled": False,
            },
        ]
        recommended_activities: list[dict] = []
        for entry in _method_catalogue:
            priority = entry["base_priority"]
            reason = "Standard recommendation for your learning stage."
            if entry["id"] == "active-recall" and due_count_rec > 0:
                priority = 1
                reason = f"You have {due_count_rec} card{'s' if due_count_rec != 1 else ''} due for review."
            elif entry["id"] == "smart-notes" and avg_mastery_rec < 0.5:
                priority = 2
                reason = "Your average mastery is below 50% — reviewing notes helps consolidate concepts."
            elif not entry["enabled"]:
                reason = "Coming soon — this method will be unlocked in a future update."
            recommended_activities.append(
                {
                    "id": entry["id"],
                    "method": entry["method"],
                    "title": entry["title"],
                    "description": entry["description"],
                    "icon": entry["icon"],
                    "priority": priority,
                    "enabled": entry["enabled"],
                    "reason": reason,
                }
            )
        recommended_activities.sort(key=lambda x: (not x["enabled"], x["priority"]))

        # 6. Plan items due today
        plan_items_raw = await item_repo.list_due_today(uid)
        plan_items = [
            {
                "id": str(item.id),
                "plan_id": str(item.plan_id) if item.plan_id else None,
                "activity_type": item.activity_type,
                "status": item.status,
                "scheduled_start": item.scheduled_start.isoformat()
                if item.scheduled_start
                else None,
                "scheduled_end": item.scheduled_end.isoformat() if item.scheduled_end else None,
            }
            for item in plan_items_raw
        ]

    # 7. Estimated minutes
    total_estimated_minutes = len(plan_items) * 30 + total_due * 5

    active_topic_resp = ActiveTopicResponse(
        source_id=topic_entry["source_id"],
        topic_name=topic_entry.get("topic_name"),
        started_at=topic_entry.get("started_at", ""),
        user_id=topic_entry.get("user_id", current_user_id),
    )

    return TodayLearningResponse(
        active_topic=active_topic_resp,
        session_progress=session_progress,
        due_reviews=due_reviews,
        stage_progression=stage_progression,
        recommended_activities=recommended_activities,
        plan_items=plan_items,
        total_estimated_minutes=total_estimated_minutes,
    )


@router.post(
    "/coach-advice",
    response_model=CoachAdviceResponse,
    summary="Get deterministic Study Coach advice",
)
async def get_coach_advice(
    request: Request,
    body: CoachAdviceRequest,
    current_user_id: str = Depends(get_current_user_id),
) -> CoachAdviceResponse:
    """Return deterministic coach advice based on stage and due count.

    D-016: Study Coach scheduling is deterministic Python for MVP — no LLM call.
    Returns 404 when no active topic exists.
    """
    logger.debug("Coach advice requested", user_id=current_user_id)

    # 1. Resolve active topic
    topic_entry = await _resolve_active_topic(current_user_id)
    if not topic_entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active topic — set one with POST /sessions/start-topic",
        )

    topic_name = topic_entry.get("topic_name") or "your topic"
    uid = UUID(current_user_id)

    async with get_db_session_for_user(current_user_id) as session:
        from src.infrastructure.repositories.memory_repository import (
            MemoryCardRepository,
            ReviewLogRepository,
        )

        card_repo = MemoryCardRepository(session)
        review_repo = ReviewLogRepository(session)

        due_count = await card_repo.count_due_cards(uid)
        review_stats = await review_repo.get_review_stats(uid)

    total_reviews = review_stats["total_reviews"]
    successful = review_stats["successful_reviews"]
    avg_mastery = successful / total_reviews if total_reviews > 0 else 0.0

    # Compute stage
    if total_reviews == 0:
        stage: str | None = None
    elif avg_mastery < 0.4:
        stage = "Understand"
    elif avg_mastery < 0.65:
        stage = "Remember"
    elif avg_mastery < 0.8:
        stage = "Revise"
    else:
        stage = "Apply"

    # Deterministic advice rules (evaluated in priority order)
    if stage is None or stage == "Learn":
        advice = f"Start by reviewing your notes and key concepts for {topic_name}."
        recommended_method = "smart_notes"
    elif due_count > 0:
        advice = f"You have {due_count} card{'s' if due_count != 1 else ''} due — begin with Active Recall to strengthen retention."
        recommended_method = "active_recall"
    elif stage in ("Understand", "Remember"):
        advice = "Practice Active Recall to consolidate your understanding."
        recommended_method = "active_recall"
    else:
        advice = "You are progressing well — keep reviewing spaced-repetition cards."
        recommended_method = "active_recall"

    return CoachAdviceResponse(
        advice=advice,
        stage=stage,
        due_count=due_count,
        recommended_method=recommended_method,
    )
