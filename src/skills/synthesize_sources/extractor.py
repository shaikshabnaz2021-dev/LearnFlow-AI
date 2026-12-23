# LearnFlow AI - Synthesize Sources Skill
# Cross-source synthesis: compare, contrast, integrate, gap analysis.
# Phase 2 Sprint 2 — scaffold implementation.

from src.shared import get_logger
from src.shared.exceptions import SkillExecutionError
from src.skills.synthesize_sources.models import SynthesizeSourcesInput

logger = get_logger("synthesize_sources")


class SynthesisError(SkillExecutionError):
    """Synthesis specific error."""


class Synthesizer:
    """Synthesizes content across multiple sources."""

    def _get_model_gateway(self):
        """Return model gateway instance (lazy import to allow mocking)."""
        from src.infrastructure.ai.model_gateway import get_model_gateway

        return get_model_gateway()

    async def generate(self, input_data: dict) -> dict:
        """Synthesize sources.

        Scaffold — not yet implemented.
        """
        SynthesizeSourcesInput(**input_data)
        raise NotImplementedError(
            "Source synthesis not yet implemented (Phase 2 Sprint 2 scaffold)"
        )


async def execute(input_data: dict) -> dict:
    """Skill entry point."""
    return await Synthesizer().generate(input_data)
