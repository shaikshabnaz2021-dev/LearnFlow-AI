"""Private profile reads and editable study preferences."""

import os
from datetime import date, datetime
from typing import Literal
from uuid import UUID
from zoneinfo import available_timezones

from pydantic import AliasChoices, BaseModel, Field, model_validator

from streamlit_app import api
from streamlit_app.learning import LearningError, parse

TIMEZONES = sorted(available_timezones() | {"UTC"})
DEPTHS = ("summary", "standard", "deep")


class Preferences(BaseModel):
    full_name: str | None = Field(
        default=None, max_length=200, validation_alias=AliasChoices("full_name", "display_name")
    )
    timezone: str = Field(min_length=1)
    weekly_time_budget_minutes: int = Field(default=300, ge=0, le=10080, strict=True)
    preferred_depth: Literal["summary", "standard", "deep"] = "standard"

    def payload(self) -> dict:
        return {
            "full_name": self.full_name,
            "timezone": self.timezone,
            "preferences": self.model_dump(
                include={"weekly_time_budget_minutes", "preferred_depth"}
            ),
        }


class Profile(Preferences):
    id: UUID
    email: str = Field(min_length=1)
    subscription_tier: str | None = None
    created_at: date | datetime

    @model_validator(mode="before")
    @classmethod
    def unpack_preferences(cls, data):
        if isinstance(data, dict) and isinstance(data.get("preferences"), dict):
            return {
                **{
                    k: v
                    for k, v in data["preferences"].items()
                    if k in ("weekly_time_budget_minutes", "preferred_depth")
                },
                **data,
            }
        return data

    @property
    def display_name(self) -> str:
        return (self.full_name or "").strip() or self.email

    @property
    def initials(self) -> str:
        words = self.display_name.split() or [self.email]
        return (words[0][0] + (words[-1][0] if len(words) > 1 else "")).upper()

    def zones(self) -> list[str]:
        current = self.timezone if self.timezone in TIMEZONES else "UTC"
        return [current, *(zone for zone in TIMEZONES if zone != current)]


def validation_message(problem: object) -> str:
    if not isinstance(problem, dict):
        return ""
    detail = problem.get("validation_errors") or problem.get("errors") or problem.get("detail")
    if isinstance(detail, str):
        return detail
    messages = []
    if isinstance(detail, list):
        for item in detail:
            if not isinstance(item, dict):
                continue
            loc = item.get("loc")
            field = (
                ".".join(str(part) for part in loc if part != "body")
                if isinstance(loc, list)
                else item.get("field")
            )
            message = item.get("msg") or item.get("message")
            if isinstance(message, str):
                messages.append(f"{field} — {message}" if field else message)
    return " · ".join(messages)


class ProfileAPI:
    development = False

    def __init__(self) -> None:
        self.base = api.api_base_url()

    def load(self) -> Profile | None:
        return parse(api.get_learner_endpoint(self.base, "/auth/me"), Profile)

    def save(self, changes: Preferences) -> Profile:
        response = api.patch_endpoint(self.base, "/auth/me", changes.payload())
        if isinstance(response, dict) and response.get("status_code") in (400, 422):
            message = validation_message(response.get("problem") or response.get("data"))
            if message:
                raise LearningError(message, response.get("status_code"))
        return parse(response, Profile)


def profile_api() -> ProfileAPI:
    mode = os.getenv("LEARNFLOW_PROFILE_DEV_FIXTURES")
    if mode in ("sample", "empty"):
        from streamlit_app.profile_fixtures import FixtureAPI

        return FixtureAPI(mode)
    return ProfileAPI()
