# LearnFlow AI - Export ICS Skill
# Exports study plan sessions to iCalendar (.ics) format.
# Phase 2 Sprint 2 — scaffold implementation.

from src.shared import get_logger
from src.shared.exceptions import SkillExecutionError

logger = get_logger("export_ics")


class ICSExportError(SkillExecutionError):
    """ICS export specific error."""


class ICSExporter:
    """Exports study sessions to iCalendar format."""

    def _get_model_gateway(self):
        """Return model gateway instance (lazy import to allow mocking)."""
        from src.infrastructure.ai.model_gateway import get_model_gateway

        return get_model_gateway()

    async def export(self, input_data: dict) -> dict:
        """Export sessions to ICS format.

        Scaffold — not yet implemented.
        """
        raise NotImplementedError("ICS export not yet implemented (Phase 2 Sprint 2 scaffold)")


async def execute(input_data: dict) -> dict:
    """Skill entry point."""
    return await ICSExporter().export(input_data)
