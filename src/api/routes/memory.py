# LearnFlow AI - Memory Routes
# Memory Coach API endpoints

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi import status as http_status

from src.api.routes.auth import get_current_user_id_dependency as get_current_user_id
from src.api.schemas.memory import (
    CardReviewRequest,
    CardReviewResponse,
    MasteryListResponse,
    MasteryResponse,
    MemoryCardCreate,
    MemoryCardDueResponse,
    MemoryCardListResponse,
    MemoryCardResponse,
    MemoryCardUpdate,
    ReviewLogListResponse,
    ReviewLogResponse,
    ReviewStatsResponse,
    WeakConceptsResponse,
)
from src.application.services.memory_service import MemoryService
from src.domain.fsrs.service import get_fsrs_service
from src.infrastructure.database.models import MemoryCard, ReviewLog
from src.infrastructure.repositories.memory_repository import (
    MemoryCardRepository,
    ReviewLogRepository,
)
from src.shared import get_logger
from src.shared.database import get_db_session_for_user

router = APIRouter(prefix="/memory", tags=["Memory Coach"])
logger = get_logger("memory")


async def _update_concept_mastery_snapshot(
    session: Any,
    user_id: UUID,
    concept_id: UUID,
) -> None:
    """Recompute and store a mastery snapshot for concept_id after a card review.

    OD-2: creates no snapshot when total == 0 (unassessed).
    """
    from src.infrastructure.repositories.memory_repository import (
        ConceptMasteryRepository,
        ReviewLogRepository,
    )

    review_repo = ReviewLogRepository(session)
    total, successful = await review_repo.count_reviews_for_concept(user_id, concept_id)
    if total == 0:
        return

    mastery = max(0.0, min(1.0, successful / total))
    mastery_repo = ConceptMasteryRepository(session)
    await mastery_repo.create_snapshot(
        user_id=user_id,
        concept_id=concept_id,
        mastery_score=mastery,
        total_reviews=total,
        successful_reviews=successful,
    )


async def get_memory_service(current_user_id: str = Depends(get_current_user_id)):
    """Get memory service instance."""
    async with get_db_session_for_user(current_user_id) as session:
        yield MemoryService(session)


@router.post(
    "/cards",
    response_model=MemoryCardResponse,
    status_code=http_status.HTTP_201_CREATED,
    summary="Create memory card",
)
async def create_memory_card(
    request: Request,
    card_data: MemoryCardCreate,
    current_user_id: str = Depends(get_current_user_id),
    memory_service: MemoryService = Depends(get_memory_service),
) -> MemoryCardResponse:
    """Create a new memory card manually."""
    logger.info("Memory card creation requested", user_id=current_user_id)

    async with get_db_session_for_user(current_user_id) as session:
        card_repo = MemoryCardRepository(session)
        card = await card_repo.create(
            MemoryCard(
                user_id=UUID(current_user_id),
                concept_id=card_data.concept_id,
                source_id=card_data.source_id,
                chunk_id=card_data.chunk_id,
                card_type=card_data.card_type,
                front_md=card_data.front_md,
                back_md=card_data.back_md,
                extra_data=card_data.extra_data or {},
                status="new",
                fsrs_stability=0,
                fsrs_difficulty=0,
                fsrs_due=datetime.utcnow(),
                fsrs_reps=0,
                fsrs_lapses=0,
            )
        )
        await session.commit()

    return MemoryCardResponse.model_validate(card)


@router.get(
    "/cards",
    response_model=MemoryCardListResponse,
    summary="List memory cards",
)
async def list_memory_cards(
    request: Request,
    cursor: str | None = Query(None, description="Pagination cursor"),
    limit: int = Query(20, ge=1, le=100),
    status: str | None = Query(None, pattern="^(new|learning|review|suspended|buried)$"),
    concept_id: str | None = Query(None),
    source_id: str | None = Query(None),
    current_user_id: str = Depends(get_current_user_id),
) -> MemoryCardListResponse:
    """List user's memory cards with pagination and filtering."""
    logger.debug("Memory cards list requested", user_id=current_user_id)

    filters: dict[str, str | UUID] = {}
    if status:
        filters["status"] = status
    if concept_id:
        filters["concept_id"] = UUID(concept_id)
    if source_id:
        filters["source_id"] = UUID(source_id)

    async with get_db_session_for_user(current_user_id) as session:
        card_repo = MemoryCardRepository(session)
        cards, pagination = await card_repo.list_paginated(
            user_id=UUID(current_user_id),
            cursor=cursor,
            limit=limit,
            sort="-created_at",
            filters=filters or None,
        )

    return MemoryCardListResponse(
        items=[MemoryCardResponse.model_validate(c) for c in cards],
        pagination=pagination,
    )


@router.get(
    "/cards/due",
    response_model=MemoryCardDueResponse,
    summary="Get due cards for review",
)
async def get_due_cards(
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    current_user_id: str = Depends(get_current_user_id),
) -> MemoryCardDueResponse:
    """Get cards due for review (FSRS due date <= now)."""
    logger.debug("Due cards requested", user_id=current_user_id)

    async with get_db_session_for_user(current_user_id) as session:
        card_repo = MemoryCardRepository(session)
        due_cards = await card_repo.list_due_cards(UUID(current_user_id), limit=limit)
        total_due = await card_repo.count_due_cards(UUID(current_user_id))

    # Group by status
    by_status: dict[str, int] = {}
    for card in due_cards:
        by_status[card.status] = by_status.get(card.status, 0) + 1

    return MemoryCardDueResponse(
        items=[MemoryCardResponse.model_validate(c) for c in due_cards],
        total_due=total_due,
        by_status=by_status,
    )


@router.get(
    "/cards/{card_id}",
    response_model=MemoryCardResponse,
    summary="Get memory card",
)
async def get_memory_card(
    request: Request,
    card_id: str,
    current_user_id: str = Depends(get_current_user_id),
) -> MemoryCardResponse:
    """Get memory card by ID."""
    logger.debug("Memory card requested", user_id=current_user_id, card_id=card_id)

    async with get_db_session_for_user(current_user_id) as session:
        card_repo = MemoryCardRepository(session)
        card = await card_repo.get_by_id(UUID(card_id), UUID(current_user_id))
        if not card:
            raise HTTPException(status_code=404, detail="Memory card not found")

    return MemoryCardResponse.model_validate(card)


@router.patch(
    "/cards/{card_id}",
    response_model=MemoryCardResponse,
    summary="Update memory card",
)
async def update_memory_card(
    request: Request,
    card_id: str,
    update_data: MemoryCardUpdate,
    current_user_id: str = Depends(get_current_user_id),
) -> MemoryCardResponse:
    """Update memory card."""
    logger.info("Memory card update requested", user_id=current_user_id, card_id=card_id)

    async with get_db_session_for_user(current_user_id) as session:
        card_repo = MemoryCardRepository(session)
        card = await card_repo.get_by_id(UUID(card_id), UUID(current_user_id))
        if not card:
            raise HTTPException(status_code=404, detail="Memory card not found")

        update_dict = update_data.model_dump(exclude_unset=True)
        for key, value in update_dict.items():
            setattr(card, key, value)
        card.updated_at = datetime.utcnow()
        await session.commit()
        await session.refresh(card)

    return MemoryCardResponse.model_validate(card)


@router.delete(
    "/cards/{card_id}",
    status_code=http_status.HTTP_204_NO_CONTENT,
    summary="Delete memory card",
)
async def delete_memory_card(
    request: Request,
    card_id: str,
    current_user_id: str = Depends(get_current_user_id),
) -> None:
    """Delete memory card."""
    logger.warning("Memory card deletion requested", user_id=current_user_id, card_id=card_id)

    async with get_db_session_for_user(current_user_id) as session:
        card_repo = MemoryCardRepository(session)
        card = await card_repo.get_by_id(UUID(card_id), UUID(current_user_id))
        if not card:
            raise HTTPException(status_code=404, detail="Memory card not found")

        await card_repo.delete(card)
        await session.commit()


@router.post(
    "/cards/{card_id}/review",
    response_model=CardReviewResponse,
    summary="Submit card review (FSRS)",
)
async def review_memory_card(
    request: Request,
    card_id: str,
    review_data: CardReviewRequest,
    current_user_id: str = Depends(get_current_user_id),
) -> CardReviewResponse:
    """Submit a card review with FSRS grading."""
    logger.info(
        "Card review submitted", user_id=current_user_id, card_id=card_id, rating=review_data.rating
    )

    # Validate rating
    if review_data.rating not in [1, 2, 3, 4]:
        raise HTTPException(
            status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Rating must be 1 (Again), 2 (Hard), 3 (Good), or 4 (Easy)",
        )

    now = datetime.utcnow()

    async with get_db_session_for_user(current_user_id) as session:
        card_repo = MemoryCardRepository(session)
        review_repo = ReviewLogRepository(session)
        fsrs_service = get_fsrs_service()

        # Get card
        card = await card_repo.get_by_id(UUID(card_id), UUID(current_user_id))
        if not card:
            raise HTTPException(status_code=404, detail="Memory card not found")

        # Get the last review date for elapsed_days calculation (M3-F01 fix)
        _lr_raw = getattr(card, "fsrs_last_review", None)
        last_review_date = _lr_raw if isinstance(_lr_raw, datetime) else card.fsrs_due
        now = datetime.now(tz=last_review_date.tzinfo)

        # Convert card to FSRS state
        card_state = fsrs_service.get_state_from_card(card)

        # Process review with FSRS, passing last_review_date for correct elapsed_days
        fsrs_review = fsrs_service.review_card(
            card_state, review_data.rating, now=now, last_review_date=last_review_date
        )

        # Determine status based on FSRS output
        # State 0 (new), 1 (learning), 3 (relearning) → status = "learning"
        # State 2 (review) with interval >= 1 → status = "review"
        if fsrs_review.state == fsrs_service.REVIEW and fsrs_review.interval_days >= 1:
            new_status = "review"
        else:
            new_status = "learning"

        # Create review log entry (captures state before review)
        review = await review_repo.create_review(
            user_id=UUID(current_user_id),
            card_id=UUID(card_id),
            rating=review_data.rating,
            elapsed_ms=review_data.elapsed_ms,
        )

        # Update card atomically with all FSRS outputs (M3-F02)
        from sqlalchemy import update

        updated_card_stmt = (
            update(MemoryCard)
            .where(MemoryCard.id == UUID(card_id), MemoryCard.user_id == UUID(current_user_id))
            .values(
                fsrs_stability=int(fsrs_review.stability * 1000),
                fsrs_difficulty=max(0, min(10, round(fsrs_review.difficulty))),
                fsrs_due=fsrs_review.due,
                fsrs_last_review=now,
                fsrs_reps=fsrs_review.reps,
                fsrs_lapses=fsrs_review.lapses,
                fsrs_scheduled_days=fsrs_review.scheduled_days,
                status=new_status,
                updated_at=now,
            )
            .returning(MemoryCard)
        )
        result = await session.execute(updated_card_stmt)
        updated_card = result.scalar_one_or_none()

        if not updated_card:
            raise HTTPException(
                status_code=404, detail="Memory card not found or concurrent update"
            )

        # Update review log with after state
        from sqlalchemy import update as sql_update

        stmt = (
            sql_update(ReviewLog)
            .where(ReviewLog.id == review.id)
            .values(
                fsrs_stability_after=int(fsrs_review.stability * 1000),
                fsrs_difficulty_after=max(0, min(10, round(fsrs_review.difficulty))),
                fsrs_due_after=fsrs_review.due,
            )
        )
        await session.execute(stmt)

        # Update concept mastery snapshot (OD-2/OD-4)
        if updated_card.concept_id:
            await _update_concept_mastery_snapshot(
                session, UUID(current_user_id), updated_card.concept_id
            )

        await session.commit()
        await session.refresh(updated_card)

    return CardReviewResponse(
        card=MemoryCardResponse.model_validate(updated_card),
        next_due=fsrs_review.due,
        stability_change=fsrs_review.stability - (card.fsrs_stability / 1000.0),
        difficulty_change=fsrs_review.difficulty - card.fsrs_difficulty,
        interval_days=fsrs_review.interval_days,
    )


@router.get(
    "/reviews",
    response_model=ReviewLogListResponse,
    summary="List review history",
)
async def list_reviews(
    request: Request,
    cursor: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    current_user_id: str = Depends(get_current_user_id),
) -> ReviewLogListResponse:
    """List review history with pagination."""
    logger.debug("Review history requested", user_id=current_user_id)

    async with get_db_session_for_user(current_user_id) as session:
        review_repo = ReviewLogRepository(session)
        reviews, pagination = await review_repo.list_by_user(
            user_id=UUID(current_user_id),
            limit=limit,
            cursor=cursor,
        )

    return ReviewLogListResponse(
        items=[ReviewLogResponse.model_validate(r) for r in reviews],
        pagination=pagination,
    )


@router.get(
    "/reviews/stats",
    response_model=ReviewStatsResponse,
    summary="Get review statistics",
)
async def get_review_stats(
    request: Request,
    topic_id: str | None = Query(None, description="Optional topic/source ID to scope stats"),
    current_user_id: str = Depends(get_current_user_id),
) -> ReviewStatsResponse:
    """Get review statistics (streak, total reviews, etc.).

    When topic_id is provided, stats are scoped to cards from that source.
    When omitted, stats are global across all topics.
    """
    logger.debug("Review stats requested", user_id=current_user_id, topic_id=topic_id)

    async with get_db_session_for_user(current_user_id) as session:
        review_repo = ReviewLogRepository(session)
        stats = await review_repo.get_review_stats(
            UUID(current_user_id),
            UUID(topic_id) if topic_id else None
        )

    return ReviewStatsResponse(
        total_reviews=stats["total_reviews"],
        successful_reviews=stats["successful_reviews"],
        avg_rating=stats["avg_rating"],
        reviews_today=0,  # TODO: implement
        cards_due_today=0,  # TODO: implement
        current_streak=0,  # TODO: implement
        longest_streak=0,  # TODO: implement
    )


@router.get(
    "/mastery",
    response_model=MasteryListResponse,
    summary="Get concept mastery overview",
)
async def get_mastery_overview(
    request: Request,
    current_user_id: str = Depends(get_current_user_id),
) -> MasteryListResponse:
    """Get concept mastery overview."""
    logger.debug("Mastery overview requested", user_id=current_user_id)

    async with get_db_session_for_user(current_user_id) as session:
        from src.infrastructure.repositories.memory_repository import ConceptMasteryRepository

        mastery_repo = ConceptMasteryRepository(session)
        # Get weak concepts count
        weak = await mastery_repo.get_weak_concepts(
            UUID(current_user_id), threshold=0.5, limit=1000
        )
        weak_count = len(weak)
        # Total concepts would need a separate query
        # For now, return empty list
        return MasteryListResponse(
            items=[],
            weak_concepts_count=weak_count,
            strong_concepts_count=0,
        )


@router.get(
    "/mastery/weak",
    response_model=WeakConceptsResponse,
    summary="Get weak concepts",
)
async def get_weak_concepts(
    request: Request,
    threshold: float = Query(0.5, ge=0.0, le=1.0),
    limit: int = Query(20, ge=1, le=100),
    current_user_id: str = Depends(get_current_user_id),
) -> WeakConceptsResponse:
    """Get weak concepts below mastery threshold."""
    logger.debug("Weak concepts requested", user_id=current_user_id, threshold=threshold)

    async with get_db_session_for_user(current_user_id) as session:
        from src.infrastructure.repositories.memory_repository import ConceptMasteryRepository

        mastery_repo = ConceptMasteryRepository(session)
        weak_concepts = await mastery_repo.get_weak_concepts(
            UUID(current_user_id), threshold, limit
        )

    items = []
    for snapshot, concept in weak_concepts:
        items.append(
            MasteryResponse(
                concept_id=concept.id,
                concept_name=concept.name,
                mastery_score=float(snapshot.mastery_score),
                total_reviews=snapshot.total_reviews,
                successful_reviews=snapshot.successful_reviews,
                last_reviewed=snapshot.snapshot_at,
                trend="stable",  # TODO: calculate trend
            )
        )

    return WeakConceptsResponse(
        items=items,
        total=len(items),
    )
