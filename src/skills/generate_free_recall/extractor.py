# LearnFlow AI - Generate Free Recall Skill
# Generates free-recall prompts for spaced repetition practice.
# Phase 2 Sprint 2 — scaffold implementation.

from src.shared import get_logger
from src.shared.exceptions import SkillExecutionError
from src.skills.generate_free_recall.models import GenerateFreeRecallInput

logger = get_logger("generate_free_recall")


class FreeRecallGenerationError(SkillExecutionError):
    """Free recall generation specific error."""


class FreeRecallGenerator:
    """Generates free-recall prompts for concept revision."""

    def _get_model_gateway(self):
        """Return model gateway instance (lazy import to allow mocking)."""
        from src.infrastructure.ai.model_gateway import get_model_gateway

        return get_model_gateway()

    async def generate(self, input_data: dict) -> dict:
        """Generate free-recall prompts.

        Scaffold — not yet implemented.
        """
        GenerateFreeRecallInput(**input_data)
        raise NotImplementedError(
            "Free recall generation not yet implemented (Phase 2 Sprint 2 scaffold)"
        )


async def execute(input_data: dict) -> dict:
    """Skill entry point."""
    return await FreeRecallGenerator().generate(input_data)
