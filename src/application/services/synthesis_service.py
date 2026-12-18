# LearnFlow AI - Synthesis Service
# Application service for cross-source synthesis (P2)

import uuid
from datetime import datetime
from typing import Any

from src.skills.synthesize_sources.extractor import Synthesizer

from src.shared import get_logger
from src.shared.exceptions import InternalError

logger = get_logger("synthesis_service")


class SynthesisService:
    """Application service for cross-source synthesis (P2)."""

    def __init__(self):
        self.synthesizer = None  # Will be initialized on first use

    async def generate_synthesis(
        self,
        user_id: str,
        source_ids: list[str],
        synthesis_type: str = "compare",
        focus_areas: list[str] | None = None,
        model_id: str = "gpt-4o-mini",
    ) -> dict[str, Any]:
        """Generate cross-source synthesis report (P2)."""
        logger.info(
            "Generating synthesis",
            user_id=user_id,
            source_count=len(source_ids),
            type=synthesis_type,
        )

        try:
            # Validate inputs
            if len(source_ids) < 2:
                raise ValueError("At least 2 sources required for synthesis")

            # Fetch sources and their chunks/concepts
            sources_data = await self._fetch_sources_data(user_id, source_ids)

            # Generate synthesis using skill
            synthesizer = Synthesizer()
            result = await synthesizer.generate(
                {
                    "source_ids": source_ids,
                    "synthesis_type": synthesis_type,
                    "model_id": "gpt-4o-mini",
                    "focus_areas": focus_areas or [],
                    "sources_data": sources_data,
                }
            )

            # Save synthesis report
            synthesis_id = str(uuid.uuid4())
            synthesis_record = {
                "id": synthesis_id,
                "user_id": user_id,
                "source_ids": source_ids,
                "synthesis_type": synthesis_type,
                "report": result.get("synthesis_report", ""),
                "key_agreements": result.get("key_agreements", []),
                "key_contradictions": result.get("key_contradictions", []),
                "gap_analysis": result.get("gap_analysis", []),
                "citations": result.get("citations", []),
                "model_id": "gpt-4o-mini",
                "created_at": datetime.utcnow().isoformat(),
            }

            # In production, would save to database
            logger.info(
                "Synthesis generated",
                synthesis_id=synthesis_id,
                user_id=user_id,
                type=synthesis_type,
            )

            return {
                "synthesis_id": synthesis_id,
                "synthesis_report": result.get("synthesis_report", ""),
                "key_agreements": result.get("key_agreements", []),
                "key_contradictions": result.get("key_contradictions", []),
                "gap_analysis": result.get("gap_analysis", []),
                "citations": result.get("citations", []),
                "created_at": datetime.utcnow().isoformat(),
            }

        except Exception as e:
            logger.error("Synthesis generation failed", error=str(e))
            raise InternalError(f"Synthesis generation failed: {e!s}")

    async def list_syntheses(
        self,
        user_id: str,
        cursor: str | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        """List user's synthesis reports with pagination."""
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

    async def get_synthesis(self, synthesis_id: str, user_id: str) -> dict[str, Any]:
        """Get synthesis by ID."""
        # TODO: Implement actual repository query
        raise NotImplementedError("Get synthesis not implemented")


# Global instance
_synthesis_service = None


def get_synthesis_service():
    """Get or create SynthesisService singleton."""
    global _synthesis_service
    if _synthesis_service is None:
        _synthesis_service = SynthesisService()
    return _synthesis_service
