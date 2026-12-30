"""Learner profile and the editable subset sent to the account API."""

import os
from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from streamlit_app import api
from streamlit_app.learning import parse

TIMEZONES = (
    "UTC",
    "America/Los_Angeles",
    "America/Denver",
    "America/Chicago",
    "America/New_York",
    "America/Toronto",
    "America/Sao_Paulo",
    "Europe/London",
    "Europe/Paris",
    "Europe/Berlin",
    "Africa/Cairo",
    "Africa/Johannesburg",
    "Asia/Dubai",
    "Asia/Kolkata",
    "Asia/Dhaka",
    "Asia/Bangkok",
    "Asia/Singapore",
    "Asia/Shanghai",
    "Asia/Tokyo",
    "Australia/Sydney",
    "Pacific/Auckland",
)


class Preferences(BaseModel):
    display_name: str = Field(min_length=1)
    daily_new_cards: int = Field(ge=1, le=50, strict=True)
    daily_review_target: int = Field(ge=1, le=200, strict=True)
    timezone: str = Field(min_length=1)


class Profile(Preferences):
    id: UUID
    email: str = Field(min_length=1)
    subscription_tier: Literal["free", "pro"]
    created_at: date | datetime

    @property
    def initials(self) -> str:
        words = self.display_name.split() or [self.email]
        return (words[0][0] + (words[-1][0] if len(words) > 1 else "")).upper()

    def zones(self) -> list[str]:
        return list(dict.fromkeys((self.timezone, *TIMEZONES)))


class ProfileAPI:
    development = False

    def __init__(self) -> None:
        self.base = api.api_base_url()

    def load(self) -> Profile | None:
        return parse(api.get_learner_endpoint(self.base, "/users/me"), Profile)

    def save(self, changes: Preferences) -> Profile:
        payload = changes.model_dump(include=set(Preferences.model_fields))
        return parse(api.patch_endpoint(self.base, "/users/me", payload), Profile)


def profile_api() -> ProfileAPI:
    mode = os.getenv("LEARNFLOW_PROFILE_DEV_FIXTURES")
    if mode in ("sample", "empty"):
        from streamlit_app.profile_fixtures import FixtureAPI

        return FixtureAPI(mode)
    return ProfileAPI()
