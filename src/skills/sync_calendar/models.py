# LearnFlow AI - Calendar Sync Skill Models
# Pydantic models for Google Calendar sync skill

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SyncCalendarInput(BaseModel):
    """Input for calendar sync skill."""

    access_token: str = Field(
        ..., min_length=1, description="Google OAuth access token with calendar scope"
    )
    sync_direction: str = Field(default="both", pattern="^(push|pull|both)$")
    conflict_resolution: str = Field(
        default="newest_wins", pattern="^(learnflow_wins|google_wins|manual|newest_wins)$"
    )
    plan_ids: list[str] | None = Field(default=None, description="Specific plan UUIDs to sync")
    date_range: dict[str, str] | None = Field(None, description="Date range for sync")

    model_config = ConfigDict(extra="forbid")


class CalendarEvent(BaseModel):
    """Calendar event representation."""

    id: str
    summary: str
    description: str | None = None
    location: str | None = None
    start_time: datetime
    end_time: datetime
    timezone: str = "UTC"
    recurrence: str | None = None
    attendees: list[str] = []
    status: str = "confirmed"
    source: str = "learnflow"  # "learnflow" or "google"
    google_event_id: str | None = None
    learnflow_plan_id: str | None = None
    learnflow_plan_item_id: str | None = None

    model_config = ConfigDict(extra="forbid")


class SyncCalendarOutput(BaseModel):
    """Output from calendar sync skill."""

    synced_events: int
    conflicts_resolved: int
    conflicts_manual: int
    last_sync: datetime
    errors: list[dict[str, str]] = []

    model_config = ConfigDict(extra="forbid")


class CalendarEventCreate(BaseModel):
    """Request to create calendar event."""

    summary: str
    description: str | None = None
    location: str | None = None
    start_time: datetime
    end_time: datetime
    timezone: str = "UTC"
    recurrence: str | None = None
    attendees: list[str] = []
    plan_item_id: UUID | None = None

    model_config = ConfigDict(extra="forbid")


class CalendarEventUpdate(BaseModel):
    """Request to update calendar event."""

    summary: str | None = None
    description: str | None = None
    location: str | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    timezone: str | None = None
    recurrence: str | None = None

    model_config = ConfigDict(extra="forbid")


class CalendarSyncRequest(BaseModel):
    """Request to trigger calendar sync."""

    access_token: str
    sync_direction: str = Field(default="both", pattern="^(push|pull|both)$")
    conflict_resolution: str = Field(
        default="newest_wins", pattern="^(learnflow_wins|google_wins|manual|newest_wins)$"
    )
    plan_ids: list[UUID] | None = None
    date_range: dict[str, str] | None = None

    model_config = ConfigDict(extra="forbid")


class CalendarSyncResponse(BaseModel):
    """Response from calendar sync."""

    synced_events: int
    conflicts_resolved: int
    conflicts_manual: int
    last_sync: datetime
    errors: list[dict[str, str]] = []

    model_config = ConfigDict(extra="forbid")


class ICSExportRequest(BaseModel):
    """Request to export calendar as ICS."""

    plan_id: UUID
    include_reviews: bool = True
    date_range: dict[str, str] | None = None

    model_config = ConfigDict(extra="forbid")


class ICSExportResponse(BaseModel):
    """ICS export response."""

    ics_content: str
    filename: str
    events_count: int

    model_config = ConfigDict(extra="forbid")
