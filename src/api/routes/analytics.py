# LearnFlow AI - Analytics Routes
# Learning Analytics API endpoints

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from src.api.routes.auth import get_current_user_id_dependency as get_current_user_id
from src.api.schemas.analytics import (
    AnalyticsDashboardExpandedResponse,
    AnalyticsDashboardResponse,
    AnalyticsExportRequest,
    AnalyticsExportResponse,
    ConceptMasteryListResponse,
    LearningHistoryResponse,
    LearningSessionItem,
    MasterySummaryResponse,
    MasterySummaryTopic,
    MemoryCardStatsResponse,
    PlanAdherenceResponse,
    RecallTrendItem,
    RecallTrendsResponse,
    ReviewHistoryResponse,
    StreakResponse,
)
from src.infrastructure.repositories.memory_repository import (
    MemoryCardRepository,
    ReviewLogRepository,
)
from src.infrastructure.repositories.source_repository import SourceRepository
from src.shared import get_logger
from src.shared.database import get_db_session, get_db_session_for_user

router = APIRouter(prefix="/analytics", tags=["Learning Analytics"])
logger = get_logger("analytics")


@router.get(
    "/dashboard",
    response_model=AnalyticsDashboardResponse,
    summary="Get core analytics dashboard (MVP)",
)
async def get_dashboard(
    request: Request,
    current_user_id: str = Depends(get_current_user_id),
) -> AnalyticsDashboardResponse:
    """Get core analytics dashboard with key metrics."""
    logger.debug("Analytics dashboard requested", user_id=current_user_id)

    async with get_db_session_for_user(current_user_id) as session:
        card_repo = MemoryCardRepository(session)
        review_repo = ReviewLogRepository(session)
        source_repo = SourceRepository(session)

        # Get review stats
        review_stats = await review_repo.get_review_stats(UUID(current_user_id))

        # Get due cards count
        cards_due = await card_repo.count_due_cards(UUID(current_user_id))

        # Get total sources count
        sources_count = await source_repo.count_by_user(UUID(current_user_id))

        # Get ready sources count
        ready_sources = await source_repo.count_by_user_and_status(UUID(current_user_id), "ready")

    return AnalyticsDashboardResponse(
        total_reviews=review_stats["total_reviews"],
        successful_reviews=review_stats["successful_reviews"],
        avg_rating=review_stats["avg_rating"],
        cards_due=cards_due,
        sources_total=sources_count,
        sources_ready=ready_sources,
        current_streak=0,  # TODO: implement streak calculation
        longest_streak=0,  # TODO: implement streak calculation
        weak_concepts_count=0,  # TODO: implement weak concepts count
    )


@router.get(
    "/dashboard/expanded",
    response_model=AnalyticsDashboardExpandedResponse,
    summary="Get expanded analytics dashboard (P1)",
)
async def get_expanded_dashboard(
    request: Request,
    current_user_id: str = Depends(get_current_user_id),
) -> AnalyticsDashboardExpandedResponse:
    """Get expanded analytics dashboard with detailed metrics."""
    logger.debug("Expanded analytics dashboard requested", user_id=current_user_id)

    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Expanded analytics dashboard not implemented yet",
    )


@router.get(
    "/streak",
    response_model=StreakResponse,
    summary="Get streak data",
)
async def get_streak(
    request: Request,
    current_user_id: str = Depends(get_current_user_id),
) -> StreakResponse:
    """Get user's learning streak data."""
    logger.debug("Streak data requested", user_id=current_user_id)

    # TODO: Implement actual streak calculation from review logs
    return StreakResponse(
        current_streak=0,
        longest_streak=0,
        total_days=0,
        last_review_date=None,
        streak_start_date=None,
    )


@router.get(
    "/concepts/mastery",
    response_model=ConceptMasteryListResponse,
    summary="Get concept mastery trends",
)
async def get_concept_mastery(
    request: Request,
    cursor: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    current_user_id: str = Depends(get_current_user_id),
) -> ConceptMasteryListResponse:
    """Get concept mastery trends over time."""
    logger.debug("Concept mastery requested", user_id=current_user_id)

    # TODO: Implement actual concept mastery trends
    return ConceptMasteryListResponse(
        items=[],
        pagination={"next_cursor": None, "prev_cursor": None, "limit": limit, "has_more": False},
    )


@router.get(
    "/reviews/history",
    response_model=ReviewHistoryResponse,
    summary="Get review history",
)
async def get_review_history(
    request: Request,
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    current_user_id: str = Depends(get_current_user_id),
) -> ReviewHistoryResponse:
    """Get review history with daily stats."""
    logger.debug("Review history requested", user_id=current_user_id)

    async with get_db_session_for_user(current_user_id) as session:
        review_repo = ReviewLogRepository(session)
        _reviews, pagination = await review_repo.list_by_user(
            user_id=UUID(current_user_id),
            limit=100,
        )

    return ReviewHistoryResponse(
        items=[],
        pagination=pagination,
        daily_stats={},
    )


@router.get(
    "/plans/adherence",
    response_model=PlanAdherenceResponse,
    summary="Get plan adherence",
)
async def get_plan_adherence(
    request: Request,
    weeks: int = Query(12, ge=1, le=52),
    current_user_id: str = Depends(get_current_user_id),
) -> PlanAdherenceResponse:
    """Get plan adherence metrics."""
    logger.debug("Plan adherence requested", user_id=current_user_id)

    # TODO: Implement actual plan adherence calculation
    return PlanAdherenceResponse(
        overall_adherence=0.0,
        weekly_adherence={},
        sessions_planned=0,
        sessions_completed=0,
        weeks_analyzed=weeks,
    )


@router.post(
    "/export",
    response_model=AnalyticsExportResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Export analytics data",
)
async def export_analytics(
    request: Request,
    export_data: AnalyticsExportRequest,
    current_user_id: str = Depends(get_current_user_id),
) -> AnalyticsExportResponse:
    """Export analytics data as JSON or CSV."""
    logger.info("Analytics export requested", user_id=current_user_id, format=export_data.format)

    return AnalyticsExportResponse(
        export_id="export-" + datetime.utcnow().strftime("%Y%m%d-%H%M%S"),
        status="processing",
        estimated_completion=datetime.utcnow().isoformat(),
    )


# ============================================================
# Task 5: Learning History and Memory Analytics endpoints
# ============================================================


@router.get(
    "/sessions/history",
    response_model=LearningHistoryResponse,
    summary="Get learning session history",
)
async def get_learning_history(
    request: Request,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user_id: str = Depends(get_current_user_id),
) -> LearningHistoryResponse:
    """Get learning session history with pagination."""
    logger.debug("Learning history requested", user_id=current_user_id, limit=limit, offset=offset)

    async with get_db_session_for_user(current_user_id) as session:
        from sqlalchemy import select, func, text
        from src.infrastructure.database.models import FocusSession, MemoryCard, ReviewLog, Source

        uid = UUID(current_user_id)

        # Get review logs grouped by date and source to build session history
        # Each session is a day where reviews happened for a specific source
        stmt = text("""
            SELECT
                DATE(rl.reviewed_at AT TIME ZONE 'UTC') as review_date,
                s.title as topic_name,
                s.id as source_id,
                COUNT(*) as cards_reviewed,
                COUNT(*) FILTER (WHERE rl.rating >= 3) as correct_count,
                ROUND(100.0 * COUNT(*) FILTER (WHERE rl.rating >= 3) / COUNT(*), 2) as accuracy_pct,
                CEIL(SUM(rl.elapsed_ms) / 60000.0)::int as duration_minutes
            FROM review_logs rl
            JOIN memory_cards mc ON rl.card_id = mc.id
            LEFT JOIN sources s ON mc.source_id = s.id
            WHERE rl.user_id = :uid
            GROUP BY DATE(rl.reviewed_at AT TIME ZONE 'UTC'), s.id, s.title
            ORDER BY review_date DESC, s.id
            LIMIT :lim OFFSET :off
        """)
        result = await session.execute(stmt, {"uid": uid, "lim": limit, "off": offset})
        rows = result.fetchall()

        # Get total count
        count_stmt = text("""
            SELECT COUNT(DISTINCT (DATE(rl.reviewed_at AT TIME ZONE 'UTC'), s.id))
            FROM review_logs rl
            JOIN memory_cards mc ON rl.card_id = mc.id
            LEFT JOIN sources s ON mc.source_id = s.id
            WHERE rl.user_id = :uid
        """)
        count_result = await session.execute(count_stmt, {"uid": uid})
        total = count_result.scalar() or 0

        items = []
        for row in rows:
            items.append(
                LearningSessionItem(
                    id=UUID(int=0),  # Review aggregates have no focus-session ID.
                    date=row.review_date,
                    topic_name=row.topic_name or "Unknown",
                    source_id=row.source_id,
                    cards_reviewed=row.cards_reviewed,
                    correct_count=row.correct_count,
                    accuracy_pct=float(row.accuracy_pct),
                    duration_minutes=row.duration_minutes or 0,
                )
            )

    return LearningHistoryResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/streaks",
    response_model=StreakResponse,
    summary="Get streak data",
)
async def get_streaks(
    request: Request,
    current_user_id: str = Depends(get_current_user_id),
) -> StreakResponse:
    """Get user's learning streak data."""
    logger.debug("Streak data requested", user_id=current_user_id)

    async with get_db_session_for_user(current_user_id) as session:
        from sqlalchemy import text, func
        from datetime import date, timedelta

        uid = UUID(current_user_id)

        # Get all review dates
        stmt = text("""
            SELECT DISTINCT DATE(reviewed_at AT TIME ZONE 'UTC') as review_date
            FROM review_logs
            WHERE user_id = :uid
            ORDER BY review_date
        """)
        result = await session.execute(stmt, {"uid": uid})
        review_dates = [row.review_date for row in result.fetchall()]

        if not review_dates:
            return StreakResponse(
                current_streak=0,
                longest_streak=0,
                total_days=0,
                last_review_date=None,
                streak_start_date=None,
            )

        # Calculate streaks
        current_streak = 0
        longest_streak = 0
        current_streak_start = None
        today = datetime.now(UTC).date()

        for i, d in enumerate(review_dates):
            if i == 0:
                current_streak = 1
                longest_streak = 1
                current_streak_start = d
            else:
                prev_d = review_dates[i - 1]
                if (d - prev_d).days == 1:
                    current_streak += 1
                else:
                    current_streak = 1
                    current_streak_start = d

                longest_streak = max(longest_streak, current_streak)

        # Check if current streak is active (last review was today or yesterday)
        last_review = review_dates[-1]
        if (today - last_review).days > 1:
            current_streak = 0
            current_streak_start = None

        return StreakResponse(
            current_streak=current_streak,
            longest_streak=longest_streak,
            total_days=len(set(review_dates)),
            last_review_date=last_review,
            streak_start_date=current_streak_start,
        )


@router.get(
    "/recall-trends",
    response_model=RecallTrendsResponse,
    summary="Get recall rate trends",
)
async def get_recall_trends(
    request: Request,
    days: int = Query(30, ge=1, le=365),
    current_user_id: str = Depends(get_current_user_id),
) -> RecallTrendsResponse:
    """Get recall rate trends over the specified number of days."""
    logger.debug("Recall trends requested", user_id=current_user_id, days=days)

    async with get_db_session_for_user(current_user_id) as session:
        from sqlalchemy import text

        uid = UUID(current_user_id)
        start_date = datetime.now(UTC).date() - timedelta(days=days - 1)

        stmt = text("""
            SELECT
                DATE(rl.reviewed_at AT TIME ZONE 'UTC') as review_date,
                COUNT(*) as total_reviews,
                COUNT(*) FILTER (WHERE rl.rating >= 3) as successful_reviews
            FROM review_logs rl
            WHERE rl.user_id = :uid
              AND DATE(rl.reviewed_at AT TIME ZONE 'UTC') >= :start_date
            GROUP BY DATE(rl.reviewed_at AT TIME ZONE 'UTC')
            ORDER BY review_date
        """)
        result = await session.execute(stmt, {"uid": uid, "start_date": start_date})
        rows = result.fetchall()

        data = []
        for row in rows:
            recall_rate = (
                row.successful_reviews / row.total_reviews if row.total_reviews > 0 else 0.0
            )
            data.append(
                RecallTrendItem(
                    date=row.review_date,
                    recall_rate=recall_rate,
                    reviews=row.total_reviews,
                )
            )

    return RecallTrendsResponse(data=data)


@router.get(
    "/mastery-summary",
    response_model=MasterySummaryResponse,
    summary="Get mastery summary by topic",
)
async def get_mastery_summary(
    request: Request,
    current_user_id: str = Depends(get_current_user_id),
) -> MasterySummaryResponse:
    """Get mastery summary across topics."""
    logger.debug("Mastery summary requested", user_id=current_user_id)

    async with get_db_session_for_user(current_user_id) as session:
        from sqlalchemy import text, func, select
        from src.infrastructure.database.models import Source, Concept, MemoryCard, ConceptMasterySnapshot

        uid = UUID(current_user_id)

        # Get mastery per topic (source)
        # Use concept mastery snapshots aggregated by source
        stmt = text("""
            SELECT
                s.title as topic_name,
                ROUND(AVG(cms.mastery_score) * 100, 2) as mastery_pct,
                COUNT(DISTINCT mc.id) as total_cards,
                COUNT(DISTINCT mc.id) FILTER (WHERE mc.fsrs_stability >= 21000) as mature_cards,
                COUNT(DISTINCT mc.id) FILTER (WHERE mc.fsrs_stability >= 1000 AND mc.fsrs_stability < 21000) as young_cards,
                COUNT(DISTINCT mc.id) FILTER (WHERE mc.fsrs_stability = 0) as new_cards
            FROM sources s
            LEFT JOIN memory_cards mc ON mc.source_id = s.id AND mc.user_id = :uid
            LEFT JOIN (
                SELECT DISTINCT ON (concept_id) concept_id, mastery_score
                FROM concept_mastery_snapshots
                WHERE user_id = :uid
                ORDER BY concept_id, snapshot_at DESC, id DESC
            ) cms ON cms.concept_id = mc.concept_id
            WHERE s.user_id = :uid
            GROUP BY s.id, s.title
            ORDER BY mastery_pct DESC NULLS LAST, s.title
        """)
        result = await session.execute(stmt, {"uid": uid})
        rows = result.fetchall()

        topics = []
        for row in rows:
            topics.append(
                MasterySummaryTopic(
                    topic_name=row.topic_name or "Unknown",
                    mastery_pct=row.mastery_pct,
                    total_cards=int(row.total_cards or 0),
                    mature_cards=int(row.mature_cards or 0),
                    young_cards=int(row.young_cards or 0),
                    new_cards=int(row.new_cards or 0),
                )
            )

    return MasterySummaryResponse(topics=topics)


@router.get(
    "/memory/cards/stats",
    response_model=MemoryCardStatsResponse,
    summary="Get memory card statistics",
)
async def get_memory_card_stats(
    request: Request,
    current_user_id: str = Depends(get_current_user_id),
) -> MemoryCardStatsResponse:
    """Get memory card counts by status."""
    logger.debug("Memory card stats requested", user_id=current_user_id)

    async with get_db_session_for_user(current_user_id) as session:
        from sqlalchemy import select, func
        from src.infrastructure.database.models import MemoryCard

        uid = UUID(current_user_id)

        # Get counts by status
        stmt = select(
            func.count().label("total"),
            func.count().filter(MemoryCard.status == "new").label("new"),
            func.count().filter(MemoryCard.status == "learning").label("learning"),
            func.count().filter(MemoryCard.status == "review").label("review"),
            func.count().filter(MemoryCard.status == "suspended").label("suspended"),
        ).where(MemoryCard.user_id == uid)

        result = await session.execute(stmt)
        row = result.one()

        return MemoryCardStatsResponse(
            total=row.total or 0,
            new=row.new or 0,
            learning=row.learning or 0,
            review=row.review or 0,
            suspended=row.suspended or 0,
        )
