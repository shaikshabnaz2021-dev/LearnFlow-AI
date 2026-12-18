# LearnFlow AI - Calendar Sync Skill
# Two-way Google Calendar synchronization for study plans

import asyncio
from datetime import UTC, datetime, timedelta

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from src.shared import get_logger
from src.shared.exceptions import SkillExecutionError
from src.skills.sync_calendar.models import (
    ICSExportRequest,
    SyncCalendarInput,
)

logger = get_logger("sync_calendar")


class CalendarSyncError(SkillExecutionError):
    """Calendar sync specific error."""


class CalendarSyncer:
    """Two-way Google Calendar synchronization for study plans."""

    def __init__(self):
        self.service = None

    def _get_service(self, access_token: str):
        """Get or create Google Calendar service."""
        if self.service is None:
            credentials = Credentials(token=access_token)
            self.service = build("calendar", "v3", credentials=credentials, cache_discovery=False)
        return self.service

    async def sync(self, input_data: dict) -> dict:
        """Perform two-way calendar synchronization."""
        input_model = SyncCalendarInput(**input_data)

        logger.info("Starting calendar sync", direction=input_model.sync_direction)

        try:
            service = self._get_service(input_model.access_token)

            synced_count = 0
            conflicts_resolved = 0
            conflicts_manual = 0
            errors = []

            if input_model.sync_direction in ["push", "both"]:
                # Push local events to Google Calendar
                push_result = await self._push_events(input_model)
                synced_count += push_result["synced"]
                conflicts_resolved += push_result["conflicts_resolved"]
                conflicts_manual += push_result["conflicts_manual"]
                errors.extend(push_result["errors"])

            if input_model.sync_direction in ["pull", "both"]:
                # Pull events from Google Calendar
                pull_result = await self._pull_events(input_model)
                synced_count += pull_result["synced"]
                conflicts_resolved += pull_result["conflicts_resolved"]
                conflicts_manual += pull_result["conflicts_manual"]
                errors.extend(pull_result["errors"])

            return {
                "synced_events": synced_count,
                "conflicts_resolved": conflicts_resolved,
                "conflicts_manual": conflicts_manual,
                "last_sync": datetime.now(UTC).isoformat(),
                "errors": errors,
            }

        except CalendarSyncError:
            raise
        except Exception as e:
            logger.error("Calendar sync failed", error=str(e))
            raise CalendarSyncError(f"Calendar sync failed: {e!s}")

    async def _push_events(self, input_model) -> dict:
        """Push local events to Google Calendar."""
        # This would fetch local events from the database
        # For now, return mock result
        logger.info("Pushing events to Google Calendar")
        return {
            "synced": 0,
            "conflicts_resolved": 0,
            "conflicts_manual": 0,
            "errors": [],
        }

    async def _pull_events(self, input_model) -> dict:
        """Pull events from Google Calendar."""
        logger.info("Pulling events from Google Calendar")

        # Get date range
        start_date = datetime.now(UTC).isoformat() + "Z"
        end_date = (datetime.now() + timedelta(days=30)).isoformat() + "Z"

        try:
            service = self._get_service(input_model.access_token)

            # List events from primary calendar
            events_result = (
                service.events()
                .list(
                    calendarId="primary",
                    timeMin=datetime.now(UTC).isoformat() + "Z",
                    timeMax=(datetime.now() + timedelta(days=30)).isoformat() + "Z",
                    singleEvents=True,
                    orderBy="startTime",
                )
                .execute()
            )

            events = events_result.get("items", [])
            logger.info("Pulled events from Google Calendar", count=len(events))

            return {
                "synced": 0,
                "conflicts_resolved": 0,
                "conflicts_manual": 0,
                "errors": [],
            }

        except HttpError as e:
            logger.error("Failed to pull events", error=str(e))
            raise CalendarSyncError(f"Failed to pull events: {e!s}")

    def _get_service(self, access_token: str):
        """Get Google Calendar service."""
        credentials = Credentials(token=access_token)
        return build("calendar", "v3", credentials=credentials, cache_discovery=False)

    # ICS Export Methods

    async def export_ics(self, input_data: dict) -> dict:
        """Export plan as ICS file."""
        input_model = ICSExportRequest(**input_data)

        logger.info("Exporting plan as ICS", plan_id=input_model.plan_id)

        # This would fetch plan and items from database
        # For now, return mock ICS content

        ics_content = self._generate_ics_content(input_model)

        return {
            "ics_content": ics_content,
            "filename": f"learnflow_plan_{datetime.now().strftime('%Y%m%d')}.ics",
            "events_count": 0,
        }

    def _generate_ics_content(self, input_model) -> str:
        """Generate ICS content for plan."""
        # This would generate proper ICS format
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


# Skill entry points


async def execute(input_data: dict) -> dict:
    """Skill entry point for sync_calendar."""
    syncer = CalendarSyncer()
    return await syncer.sync(input_data)


async def execute_export_ics(input_data: dict) -> dict:
    """Skill entry point for ICS export."""
    syncer = CalendarSyncer()
    return await syncer.export_ics(input_data)


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        print("Calendar Sync Skill - Ready for integration")
        print("Requires: Google OAuth access_token with calendar scope")

    asyncio.run(test())
