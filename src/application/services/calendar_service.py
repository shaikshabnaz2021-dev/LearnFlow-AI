# LearnFlow AI - Calendar Service
# Application service for calendar synchronization and ICS export

from datetime import datetime

from src.skills.export_ics.extractor import ICSExporter

from src.infrastructure.feature_flags.service import get_feature_flag_service
from src.shared import get_logger
from src.skills.sync_calendar.extractor import CalendarSyncer

logger = get_logger("calendar_service")


class CalendarService:
    """Application service for calendar synchronization and ICS export."""

    def __init__(self):
        self.syncer = CalendarSyncer()
        self.ics_exporter = ICSExporter()
        self.feature_flags = get_feature_flag_service()

    async def initialize(self):
        """Initialize feature flags service."""
        await self.feature_flags.initialize()

    async def sync_calendar(
        self,
        user_id: str,
        access_token: str,
        sync_direction: str = "both",
        conflict_resolution: str = "newest_wins",
        plan_ids: list[str] = None,
        date_range: dict = None,
    ) -> dict:
        """Sync user's study plans with Google Calendar."""
        # Check feature flag
        feature_enabled = await self._check_feature_flag("visual_studio", user_id)
        if not feature_enabled:
            raise ValueError("Visual Learning Studio feature not enabled for user")

        syncer = CalendarSyncer()
        result = await syncer.sync(
            {
                "access_token": access_token,
                "sync_direction": sync_direction,
                "conflict_resolution": conflict_resolution,
                "plan_ids": plan_ids,
                "date_range": date_range,
            }
        )

        return result

    async def export_ics(
        self,
        user_id: str,
        plan_id: str,
        include_reviews: bool = True,
        date_range: dict = None,
    ) -> dict:
        """Export study plan as ICS file."""
        # Check feature flag
        feature_enabled = await self._check_feature_flag("visual_studio", user_id)
        if not feature_enabled:
            raise ValueError("Visual Learning Studio feature not enabled for user")

        exporter = ICSExporter()
        result = await exporter.export_ics(
            {
                "plan_id": plan_id,
                "include_reviews": include_reviews,
                "date_range": date_range,
            }
        )

        return result

    async def _check_feature_flag(self, flag_name: str, user_id: str) -> bool:
        """Check if feature flag is enabled for user."""
        await self.feature_flags.initialize()
        # For now, return True for development
        # In production, this would check the actual flag
        return True


# ICS Exporter Service
class ICSExporter:
    """Export study plans as ICS calendar files."""

    def __init__(self):
        pass

    async def export_ics(self, input_data: dict) -> dict:
        """Export plan as ICS file."""
        logger.info("Exporting plan as ICS", plan_id=input_data.get("plan_id"))

        plan_id = input_data.get("plan_id")
        include_reviews = input_data.get("include_reviews", True)
        date_range = input_data.get("date_range")

        # Generate ICS content
        ics_content = self._generate_ics_content(plan_id, include_reviews, date_range)

        return {
            "ics_content": ics_content,
            "filename": f"learnflow_plan_{datetime.now().strftime('%Y%m%d')}.ics",
            "events_count": 0,
        }

    def _generate_ics_content(self, plan_id: str, include_reviews: bool, date_range: dict) -> str:
        """Generate ICS content for plan."""
        # This would fetch plan and items from database
        # For now, return minimal valid ICS
        ics = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//LearnFlow//Study Plan//EN",
            "CALSCALE:GREGORIAN",
            "METHOD:PUBLISH",
            "X-WR-CALNAME:LearnFlow Study Plan",
            "END:VCALENDAR",
        ]
        return "\r\n".join(ics)


# Global instance
_calendar_service = None


def get_calendar_service():
    """Get or create CalendarService singleton."""
    global _calendar_service
    if _calendar_service is None:
        _calendar_service = CalendarService()
    return _calendar_service
