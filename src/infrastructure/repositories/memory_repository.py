# LearnFlow AI - Memory Card Repository
# Repository for Memory Coach data with RLS enforcement

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import and_, func, or_, select, text

from src.infrastructure.database.models import ConceptMasterySnapshot, MemoryCard, ReviewLog
from src.infrastructure.repositories.base import PaginatedRepository

# M3-F03: Default daily new-card limit for queue
DEFAULT_NEW_CARD_LIMIT = 20


class MemoryCardRepository(PaginatedRepository):
    """Repository for memory card operations with RLS enforcement."""

    def __init__(self, session, new_card_limit: int | None = None):
        super().__init__(session)
        self.new_card_limit = new_card_limit or DEFAULT_NEW_CARD_LIMIT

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
        include_new: bool = True,
        status: str | None = None,
    ) -> list[Any]:
        """Get due cards for review.

        M3-F03 fix: New cards (status='new', fsrs_due IS NULL) are included as immediately due.
        They appear at the END of the ordered list (after all overdue review/learning cards).
        Suspended and buried cards remain excluded.

        Bug fix: The due query must return ONLY cards whose FSRS due time is <= now (for review/learning)
        or are new cards. The previous implementation incorrectly used OR between status and due_date,
        allowing review/learning cards with future due dates to appear in the results.
        """
        # Build base query for review/learning cards that are due
        stmt = select(MemoryCard).where(
            MemoryCard.user_id == user_id,
            MemoryCard.status.not_in(["suspended", "buried"]),
        )

        now = datetime.utcnow()

        # Include: (review/learning cards that are due) OR (new cards)
        # Fixed: properly group the AND conditions for due cards with the OR for new cards
        due_cards = and_(
            MemoryCard.status.in_(["review", "learning"]),
            MemoryCard.fsrs_due <= now,
        )
        new_cards = MemoryCard.status == "new"
        stmt = stmt.where(or_(due_cards, new_cards))

        if status:
            stmt = stmt.where(MemoryCard.status == status)

        # Order: review/learning cards first (by due date), then new cards
        # New cards have fsrs_due = now() or NULL, so they sort last
        stmt = stmt.order_by(MemoryCard.fsrs_due.asc(), MemoryCard.status.asc()).limit(limit)

        result = await self.session.execute(stmt)
        cards = list(result.scalars().all())

        # M3-F03: Limit new cards at the end of the queue
        if include_new and self.new_card_limit > 0:
            # Separate new cards from review/learning cards
            review_cards = [c for c in cards if c.status != "new"]
            new_cards = [c for c in cards if c.status == "new"]

            # Apply limit to new cards
            new_cards = new_cards[:self.new_card_limit]

            # Reorder: review cards first, then new cards
            cards = review_cards + new_cards[:limit - len(review_cards)]

        return cards

    async def count_due_cards(self, user_id: UUID) -> int:
        """Count due cards for user.

        M3-F03 fix: Includes new cards (status='new') as due.
        Excludes suspended and buried cards.
        """
        stmt = (
            select(func.count())
            .select_from(MemoryCard)
            .where(
                MemoryCard.user_id == user_id,
                MemoryCard.status.not_in(["suspended", "buried"]),
            )
        )
        # Count: review/learning due cards OR new cards
        stmt = stmt.where(
            text(
                "(status IN ('review', 'learning') AND fsrs_due <= now()) OR status = 'new'"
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
        scheduled_days: int = 0,
        last_review_date: datetime | None = None,
    ) -> Any | None:
        """Update card after review.

        M3-F02: Persists ALL scheduler outputs from FSRS:
        - fsrs_stability, fsrs_difficulty, fsrs_due
        - fsrs_scheduled_days
        - fsrs_last_review (set to actual review datetime)
        - fsrs_reps, fsrs_lapses
        - status (derived from FSRS output)

        Args:
            card_id: The card UUID
            user_id: The user UUID
            rating: The review rating (1-4)
            new_stability: New stability value (in days)
            new_difficulty: New difficulty value (0-10)
            new_due: New due date
            scheduled_days: Days until next review
            last_review_date: When the review was actually submitted
        """
        from sqlalchemy import update

        now = last_review_date or datetime.utcnow()

        # Derive status from FSRS output:
        # - state 0 (new), 1 (learning), 3 (relearning) → status = "learning"
        # - state 2 (review) with interval >= 1 → status = "review"
        if scheduled_days >= 1:
            new_status = "review"
        else:
            new_status = "learning"

        stmt = (
            update(MemoryCard)
            .where(MemoryCard.id == card_id, MemoryCard.user_id == user_id)
            .values(
                fsrs_stability=new_stability,
                fsrs_difficulty=max(0, min(10, round(new_difficulty))),
                fsrs_due=new_due,
                fsrs_last_review=now,
                fsrs_reps=MemoryCard.fsrs_reps + 1,
                fsrs_lapses=MemoryCard.fsrs_lapses + (1 if rating == 1 else 0),
                fsrs_scheduled_days=scheduled_days,
                status=new_status,
                updated_at=now,
            )
            .returning(MemoryCard)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def submit_review_atomically(
        self,
        card_id: UUID,
        user_id: UUID,
        review_data: dict,
        fsrs_review: Any,
    ) -> dict:
        """Submit a review atomically with all state updates.

        M3-F02: Performs a single DB transaction that:
        1. Updates the card with all FSRS outputs
        2. Inserts a ReviewLog row
        3. Updates the ConceptMasterySnapshot

        Returns dict with card, review_log, and mastery_updated keys.
        """
        from sqlalchemy import update, select
        from src.shared import get_logger

        logger = get_logger("memory")

        now = review_data.get("last_review_date", datetime.utcnow())
        rating = review_data["rating"]

        # Update card with FSRS outputs
        card_stmt = (
            update(MemoryCard)
            .where(MemoryCard.id == card_id, MemoryCard.user_id == user_id)
            .values(
                fsrs_stability=int(fsrs_review.stability * 1000),
                fsrs_difficulty=max(0, min(10, round(fsrs_review.difficulty))),
                fsrs_due=fsrs_review.due,
                fsrs_last_review=now,
                fsrs_reps=MemoryCard.fsrs_reps + 1,
                fsrs_lapses=MemoryCard.fsrs_lapses + (1 if rating == 1 else 0),
                fsrs_scheduled_days=fsrs_review.scheduled_days,
                status="review" if fsrs_review.scheduled_days >= 1 else "learning",
                updated_at=now,
            )
            .returning(MemoryCard)
        )
        card_result = await self.session.execute(card_stmt)
        updated_card = card_result.scalar_one_or_none()

        if not updated_card:
            raise ValueError("Card not found or concurrent update")

        # Create review log
        review_log = ReviewLog(
            user_id=user_id,
            card_id=card_id,
            rating=rating,
            elapsed_ms=review_data.get("elapsed_ms", 0),
            fsrs_stability_before=updated_card.fsrs_stability,
            fsrs_difficulty_before=updated_card.fsrs_difficulty,
            fsrs_stability_after=int(fsrs_review.stability * 1000),
            fsrs_difficulty_after=max(0, min(10, round(fsrs_review.difficulty))),
            fsrs_due_before=updated_card.fsrs_due,
            fsrs_due_after=fsrs_review.due,
        )
        self.session.add(review_log)
        await self.session.flush()

        # Update concept mastery snapshot (atomically in same transaction)
        mastery_updated = False
        if updated_card.concept_id:
            concept_id = updated_card.concept_id

            # Get current stats
            stats_stmt = text(
                """
                SELECT COUNT(*) AS total,
                       COUNT(*) FILTER (WHERE rating >= 3) AS successful
                FROM review_logs
                WHERE user_id = :uid AND card_id = :cid
                """
            )
            stats_result = await self.session.execute(
                stats_stmt, {"uid": user_id, "cid": card_id}
            )
            row = stats_result.fetchone()
            total_reviews = row[0] or 0
            successful_reviews = row[1] or 0

            # Create snapshot
            mastery_score = max(0.0, min(1.0, successful_reviews / max(total_reviews, 1)))
            snapshot = ConceptMasterySnapshot(
                user_id=user_id,
                concept_id=concept_id,
                mastery_score=mastery_score,
                total_reviews=total_reviews,
                successful_reviews=successful_reviews,
            )
            self.session.add(snapshot)
            await self.session.flush()
            mastery_updated = True

        return {
            "card": updated_card,
            "review_log": review_log,
            "mastery_updated": mastery_updated,
        }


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

    async def get_review_stats(self, user_id: UUID, topic_id: UUID | None = None) -> dict:
        """Get review statistics for user, optionally scoped to a topic (source).

        Args:
            user_id: The user ID
            topic_id: Optional source ID to scope stats to a specific topic

        Returns:
            Dict with total_reviews, successful_reviews, avg_rating
        """
        from sqlalchemy import func

        stmt = select(
            func.count().label("total_reviews"),
            func.count().filter(ReviewLog.rating >= 3).label("successful_reviews"),
            func.avg(ReviewLog.rating).label("avg_rating"),
        ).where(ReviewLog.user_id == user_id)

        if topic_id is not None:
            # Join with memory_cards and filter by source_id
            stmt = stmt.join(MemoryCard, ReviewLog.card_id == MemoryCard.id).where(
                MemoryCard.source_id == topic_id
            )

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
