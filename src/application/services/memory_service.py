# LearnFlow AI - Memory Service
# Application service for Memory Coach (P1+P2)

import uuid
from datetime import datetime

from src.domain.fsrs.service import get_fsrs_service
from src.shared import get_logger
from src.shared.exceptions import InternalError

logger = get_logger("memory_service")


class MemoryService:
    """Application service for Memory Coach (P1+P2)."""

    def __init__(self, session):
        self.session = session
        self.fsrs_service = get_fsrs_service()

    async def create_card(
        self,
        user_id: str,
        concept_id: str = None,
        source_id: str = None,
        chunk_id: str = None,
        card_type: str = "basic",
        front_md: str = "",
        back_md: str = "",
        extra_data: dict = None,
    ) -> dict:
        """Create a new memory card."""
        logger.info("Creating memory card", user_id=user_id)

        # TODO: Implement actual repository call
        card = {
            "id": str(uuid.uuid4()),
            "user_id": user_id,
            "concept_id": concept_id,
            "source_id": source_id,
            "chunk_id": chunk_id,
            "card_type": card_type,
            "front_md": front_md,
            "back_md": back_md,
            "extra_data": extra_data or {},
            "status": "new",
            "fsrs_stability": 0,
            "fsrs_difficulty": 0,
            "fsrs_due": datetime.utcnow().isoformat(),
            "fsrs_reps": 0,
            "fsrs_lapses": 0,
            "created_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat(),
        }
        return card

    async def list_cards(
        self,
        user_id: str,
        cursor: str = None,
        limit: int = 20,
        status: str = None,
        concept_id: str = None,
        source_id: str = None,
    ) -> dict:
        """List user's memory cards with pagination."""
        # TODO: Implement actual repository query
        return {
            "items": [],
            "pagination": {
                "next_cursor": None,
                "prev_cursor": None,
                "limit": limit,
                "has_more": False,
            },
        }

    async def get_card(self, card_id: str, user_id: str) -> dict:
        """Get memory card by ID."""
        raise NotImplementedError("Get card not implemented")

    async def update_card(self, card_id: str, user_id: str, update_data: dict) -> dict:
        """Update memory card."""
        raise NotImplementedError("Update card not implemented")

    async def delete_card(self, card_id: str, user_id: str) -> bool:
        """Delete memory card."""
        raise NotImplementedError("Delete card not implemented")

    async def get_due_cards(
        self,
        user_id: str,
        limit: int = 50,
    ) -> list:
        """Get cards due for review."""
        raise NotImplementedError("Get due cards not implemented")

    async def review_card(
        self,
        card_id: str,
        user_id: str,
        rating: int,
        elapsed_ms: int = 0,
    ) -> dict:
        """Submit a card review (FSRS)."""
        logger.info("Card review submitted", user_id=user_id, card_id=card_id, rating=rating)

        if rating not in [1, 2, 3, 4]:
            raise ValueError("Rating must be 1 (Again), 2 (Hard), 3 (Good), or 4 (Easy)")

        # Get card
        # card = await self.get_card(card_id, user_id)  # TODO

        # Apply FSRS algorithm
        fsrs = get_fsrs_service()
        card_state = {
            "stability": 0.0,
            "difficulty": 0.0,
            "due": datetime.utcnow(),
        }

        review = fsrs.review_card(card_state, rating)

        # Update card with new FSRS state
        # await self.update_card(card_id, user_id, { ... })  # TODO

        return {
            "card": {
                "fsrs_stability": review.stability,
                "fsrs_difficulty": review.difficulty,
                "fsrs_due": review.due.isoformat(),
                "fsrs_reps": review.reps,
                "fsrs_lapses": review.lapses,
            },
            "next_due": review.due.isoformat(),
            "stability_change": review.stability - 0,
            "difficulty_change": review.difficulty - 0,
        }

    async def list_reviews(
        self,
        user_id: str,
        cursor: str = None,
        limit: int = 50,
    ) -> dict:
        raise NotImplementedError("List reviews not implemented")

    async def get_review_stats(self, user_id: str) -> dict:
        raise NotImplementedError("Review stats not implemented")

    async def get_mastery_overview(self, user_id: str) -> dict:
        raise NotImplementedError("Mastery overview not implemented")

    async def get_weak_concepts(self, user_id: str, limit: int = 20) -> list:
        raise NotImplementedError("Weak concepts not implemented")

    # Free Recall (P2)
    async def generate_free_recall(
        self,
        user_id: str,
        concept_ids: list,
        prompt_type: str = "broad",
        time_limit_minutes: int = 10,
        include_cues: bool = False,
    ) -> dict:
        """Generate free-recall prompts for concepts (P2)."""
        logger.info("Generating free-recall prompts", user_id=user_id, concepts=len(concept_ids))

        try:
            from src.skills.generate_free_recall.extractor import FreeRecallGenerator

            generator = FreeRecallGenerator()

            # Get concept details (would fetch from DB)
            concepts_data = []
            for cid in concept_ids:
                concepts_data.append(
                    {
                        "concept_id": cid,
                        "name": f"Concept {cid}",
                        "definition": "Sample definition",
                    }
                )

            result = await FreeRecallGenerator().execute(
                {
                    "concept_ids": concept_ids,
                    "prompt_type": "broad",
                    "time_limit_minutes": 10,
                    "include_cues": False,
                }
            )

            return result

        except Exception as e:
            logger.error("Free-recall generation failed", error=str(e))
            raise InternalError(f"Free-recall generation failed: {e!s}")


# Global instance
_memory_service = None


def get_memory_service():
    """Get or create MemoryService singleton."""
    global _memory_service
    if _memory_service is None:
        _memory_service = MemoryService()
    return _memory_service
