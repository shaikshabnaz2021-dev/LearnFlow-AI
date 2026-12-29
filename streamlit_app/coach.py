"""Uncached, authenticated Study Coach reads. The API owns the advice rules."""

from __future__ import annotations

import os
from typing import Annotated, Literal
from uuid import UUID  # noqa: TC003 - Pydantic runtime validation

from pydantic import BaseModel, Field, StringConstraints, field_validator

from streamlit_app import api
from streamlit_app.components.learning_plan import LEARNING_STAGES
from streamlit_app.learning import Due, Stage, parse

Count = Annotated[int, Field(ge=0, strict=True)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ActiveTopic(BaseModel):
    source_id: UUID
    topic_name: str | None = None


class StageInfo(BaseModel):
    name: Stage
    status: Literal["not_started", "in_progress", "completed", "locked"]
    score: float | None = Field(default=None, ge=0, le=1, strict=True)


class Progression(BaseModel):
    current_stage: Stage | None
    stages: list[StageInfo]

    @field_validator("stages")
    @classmethod
    def validate_stages(cls, stages: list[StageInfo]) -> list[StageInfo]:
        if [stage.name for stage in stages] != [step[0] for step in LEARNING_STAGES]:
            raise ValueError("Expected the five learning stages in order")
        return stages


class Sessions(BaseModel):
    sessions_today: Count
    minutes_today: Count
    sessions_this_week: Count
    minutes_this_week: Count


class Today(BaseModel):
    active_topic: ActiveTopic
    stage_progression: Progression
    session_progress: Sessions
    due_reviews: Due
    total_estimated_minutes: Count


class Advice(BaseModel):
    advice: Text
    stage: Stage | None
    due_count: Count
    recommended_method: Text


class CoachAPI:
    development = False

    def __init__(self) -> None:
        self.base = api.api_base_url()

    def today(self) -> Today | None:
        result = api.get_learner_endpoint(self.base, "/sessions/today")
        # Only the route's explicit no-topic problem means an empty account.
        # An unregistered endpoint also returns 404 and must remain an error.
        if result.get("status_code") == 404 and result.get("problem", {}).get("detail") in (
            "No active topic — set one with POST /sessions/start-topic",
            "No active topic — import a source first",
        ):
            return None
        return parse(result, Today)

    def advice(self, topic: ActiveTopic) -> Advice:
        result = api.post_endpoint(
            self.base, "/sessions/coach-advice", {"source_id": str(topic.source_id)}
        )
        return parse(result, Advice)


def coach_api() -> CoachAPI:
    """Select the source once, before any requests. Never fall back on errors."""
    mode = os.getenv("LEARNFLOW_COACH_DEV_FIXTURES")
    if mode in ("sample", "empty"):
        from streamlit_app.coach_fixtures import FixtureAPI

        return FixtureAPI(mode)
    return CoachAPI()
