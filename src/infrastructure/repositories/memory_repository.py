# LearnFlow AI - Memory Card Repository
# Repository for Memory Coach data with RLS enforcement

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, text

from src.infrastructure.database.models import ConceptMasterySnapshot, MemoryCard, ReviewLog
from src.infrastructure.repositories.base import PaginatedRepository


class MemoryCardRepository(PaginatedRepository):
    """Repository for memory card operations with RLS enforcement."""

    def __init__(self, session):
        super().__init__(session)

    @property
    def model(self):
        from src.infrastructure.database.models import MemoryCard

        return MemoryCard

    @property
    def table_name(self) -> str:
        return "memory_cards"

    async def get_by_id(self, card_id: UUID, user_id: UUID) -> Any | None:
        """Get memory card by ID scoped to user (application-level tenant filter)."""
        stmt = select(MemoryCard).where(MemoryCard.id == card_id, MemoryCard.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_due_cards(
        self,
        user_id: UUID,
        limit: int = 50,
        status: str | None = None,
    ) -> list[Any]:
        """Get due cards for review."""
        stmt = select(MemoryCard).where(
            MemoryCard.user_id == user_id,
            MemoryCard.status.in_(["review", "learning"]),
            MemoryCard.fsrs_due <= datetime.utcnow(),
        )
        if status:
            stmt = stmt.where(MemoryCard.status == status)
        stmt = stmt.order_by(MemoryCard.fsrs_due.asc()).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_due_cards(self, user_id: UUID) -> int:
        """Count due cards for user."""
        stmt = (
            select(func.count())
            .select_from(MemoryCard)
            .where(
                MemoryCard.user_id == user_id,
                MemoryCard.status.in_(["review", "learning"]),
                MemoryCard.fsrs_due <= datetime.utcnow(),
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar() or 0

    async def list_by_concept(self, concept_id: UUID, user_id: UUID) -> list[Any]:
        """List cards for a concept."""
        stmt = select(MemoryCard).where(
            MemoryCard.user_id == user_id,
            MemoryCard.concept_id == concept_id,
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_by_source(self, source_id: UUID, user_id: UUID) -> list[Any]:
        """List cards from a source."""
        stmt = select(MemoryCard).where(
            MemoryCard.user_id == user_id,
            MemoryCard.source_id == source_id,
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_due_cards_by_source(
        self,
        user_id: UUID,
        limit: int = 200,
    ) -> list[tuple[UUID, int]]:
        """Return [(source_id, count)] for all due cards grouped by source_id."""
        stmt = text(
            """
            SELECT source_id, COUNT(*) AS cnt
            FROM memory_cards
            WHERE user_id = :uid
              AND status IN ('review', 'learning')
              AND fsrs_due <= now()
              AND source_id IS NOT NULL
            GROUP BY source_id
            LIMIT :lim
            """
        )
        result = await self.session.execute(stmt, {"uid": user_id, "lim": limit})
        return [(UUID(str(row[0])), int(row[1])) for row in result.fetchall()]

    async def get_earliest_overdue(self, user_id: UUID) -> datetime | None:
        """Return MIN(fsrs_due) for overdue cards, or None when there are none."""
        stmt = text(
            """
            SELECT MIN(fsrs_due)
            FROM memory_cards
            WHERE user_id = :uid
              AND status IN ('review', 'learning')
              AND fsrs_due < now()
            """
        )
        result = await self.session.execute(stmt, {"uid": user_id})
        val = result.scalar_one_or_none()
        return val  # datetime or None

    async def update_card_after_review(
        self,
        card_id: UUID,
        user_id: UUID,
        rating: int,
        new_stability: int,
        new_difficulty: int,
        new_due: datetime,
    ) -> Any | None:
        """Update card after review."""
        from sqlalchemy import update

        stmt = (
            update(MemoryCard)
            .where(MemoryCard.id == card_id, MemoryCard.user_id == user_id)
            .values(
                fsrs_stability=new_stability,
                fsrs_difficulty=new_difficulty,
                fsrs_due=new_due,
                fsrs_last_review=datetime.utcnow(),
                fsrs_reps=MemoryCard.fsrs_reps + 1,
                fsrs_lapses=MemoryCard.fsrs_lapses + (1 if rating == 1 else 0),
                status="review" if rating >= 3 else "learning",
                updated_at=datetime.utcnow(),
            )
            .returning(MemoryCard)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()


class ReviewLogRepository(PaginatedRepository):
    """Repository for review log operations with RLS enforcement."""

    def __init__(self, session):
        super().__init__(session)

    @property
    def model(self):
        from src.infrastructure.database.models import ReviewLog

        return ReviewLog

    @property
    def table_name(self) -> str:
        return "review_logs"

    async def get_by_id(self, review_id: UUID, user_id: UUID) -> Any | None:
        stmt = select(ReviewLog).where(ReviewLog.id == review_id, ReviewLog.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_review(
        self,
        user_id: UUID,
        card_id: UUID,
        rating: int,
        elapsed_ms: int = 0,
    ) -> Any:
        """Create a review log entry."""
        from src.infrastructure.database.models import MemoryCard, ReviewLog

        # Get card state before review
        stmt = select(MemoryCard).where(MemoryCard.id == card_id)
        result = await self.session.execute(stmt)
        card = result.scalar_one_or_none()
        if not card:
            raise ValueError("Card not found")

        review = ReviewLog(
            user_id=user_id,
            card_id=card_id,
            rating=rating,
            elapsed_ms=elapsed_ms,
            fsrs_stability_before=card.fsrs_stability,
            fsrs_difficulty_before=card.fsrs_difficulty,
            fsrs_stability_after=0,  # Will be updated after FSRS calculation
            fsrs_difficulty_after=0,
            fsrs_due_before=card.fsrs_due,
            fsrs_due_after=None,  # Will be updated
        )
        self.session.add(review)
        await self.session.flush()
        return review

    async def list_by_user(
        self,
        user_id: UUID,
        limit: int = 100,
        cursor: str | None = None,
    ) -> tuple[list[Any], dict]:
        """List reviews for user with pagination."""
        return await self.list_paginated(
            user_id=user_id,
            cursor=cursor,
            limit=limit,
            sort="-reviewed_at",
        )

    async def list_by_card(self, card_id: UUID, user_id: UUID) -> list[Any]:
        """List reviews for a specific card."""
        stmt = (
            select(ReviewLog)
            .where(
                ReviewLog.card_id == card_id,
                ReviewLog.user_id == user_id,
            )
            .order_by(ReviewLog.reviewed_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_reviews_for_concept(
        self, user_id: UUID, concept_id: UUID
    ) -> tuple[int, int]:
        """Return (total, successful) reviews for all cards linked to concept_id."""
        stmt = text(
            """
            SELECT COUNT(*) AS total,
                   COUNT(*) FILTER (WHERE rl.rating >= 3) AS successful
            FROM review_logs rl
            JOIN memory_cards mc ON rl.card_id = mc.id
            WHERE rl.user_id = :uid
              AND mc.concept_id = :cid
            """
        )
        result = await self.session.execute(stmt, {"uid": user_id, "cid": concept_id})
        row = result.one()
        return (int(row[0] or 0), int(row[1] or 0))

    async def get_review_stats(self, user_id: UUID) -> dict:
        """Get review statistics for user."""
        from sqlalchemy import func

        stmt = select(
            func.count().label("total_reviews"),
            func.count().filter(ReviewLog.rating >= 3).label("successful_reviews"),
            func.avg(ReviewLog.rating).label("avg_rating"),
        ).where(ReviewLog.user_id == user_id)
        result = await self.session.execute(stmt)
        row = result.one()
        return {
            "total_reviews": row.total_reviews or 0,
            "successful_reviews": row.successful_reviews or 0,
            "avg_rating": float(row.avg_rating) if row.avg_rating else 0.0,
        }


class ConceptMasteryRepository:
    """Repository for concept mastery snapshots."""

    def __init__(self, session):
        self.session = session

    async def get_by_user_and_concept(self, user_id: UUID, concept_id: UUID) -> Any | None:
        stmt = (
            select(ConceptMasterySnapshot)
            .where(
                ConceptMasterySnapshot.user_id == user_id,
                ConceptMasterySnapshot.concept_id == concept_id,
            )
            .order_by(ConceptMasterySnapshot.snapshot_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_mastery_history(
        self, user_id: UUID, concept_id: UUID, limit: int = 100
    ) -> list[Any]:
        stmt = (
            select(ConceptMasterySnapshot)
            .where(
                ConceptMasterySnapshot.user_id == user_id,
                ConceptMasterySnapshot.concept_id == concept_id,
            )
            .order_by(ConceptMasterySnapshot.snapshot_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def create_snapshot(
        self,
        user_id: UUID,
        concept_id: UUID,
        mastery_score: float,
        total_reviews: int,
        successful_reviews: int,
    ) -> None:
        snapshot = ConceptMasterySnapshot(
            user_id=user_id,
            concept_id=concept_id,
            mastery_score=mastery_score,
            total_reviews=total_reviews,
            successful_reviews=successful_reviews,
        )
        self.session.add(snapshot)
        await self.session.flush()

    async def get_weak_concepts(
        self, user_id: UUID, threshold: float = 0.5, limit: int = 20
    ) -> list[Any]:
        from src.infrastructure.database.models import Concept

        stmt = (
            select(ConceptMasterySnapshot, Concept)
            .join(Concept, Concept.id == ConceptMasterySnapshot.concept_id)
            .where(
                ConceptMasterySnapshot.user_id == user_id,
                ConceptMasterySnapshot.mastery_score < threshold,
            )
            .order_by(ConceptMasterySnapshot.mastery_score.asc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.all())
