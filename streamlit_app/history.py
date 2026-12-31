"""Private review history, streaks and daily recall rates."""

import os
from dataclasses import dataclass
from datetime import date

from pydantic import AliasChoices, BaseModel, Field, model_validator

from streamlit_app import api
from streamlit_app.learning import LearningError, parse

PAGE_SIZE = 20


class Session(BaseModel):
    date: date
    topic: str = Field(min_length=1, validation_alias=AliasChoices("topic_name", "topic"))
    cards_reviewed: int | None = Field(default=None, ge=0, strict=True)
    duration_minutes: int | None = Field(default=None, ge=0, strict=True)
    accuracy: float | None = Field(
        default=None, ge=0, le=1, strict=True, validation_alias=AliasChoices("accuracy", "score")
    )

    @model_validator(mode="before")
    @classmethod
    def normalize_percentage(cls, data):
        if isinstance(data, dict) and "accuracy_pct" in data:
            pct = data["accuracy_pct"]
            if type(pct) not in (int, float) and pct is not None:
                raise ValueError("Invalid accuracy percentage")
            return {**data, "accuracy": pct / 100 if pct is not None else None}
        return data


class SessionPage(BaseModel):
    items: list[Session] = Field(validation_alias=AliasChoices("items", "sessions"))
    total: int | None = Field(default=None, ge=0)
    offset: int | None = Field(default=None, ge=0)


class Streaks(BaseModel):
    current_streak: int = Field(ge=0, strict=True)
    longest_streak: int = Field(ge=0, strict=True)
    last_active_date: date | None = Field(
        default=None, validation_alias=AliasChoices("last_review_date", "last_active_date")
    )


class Trend(BaseModel):
    date: date
    recall_rate: float = Field(ge=0, le=1, strict=True)


class Trends(BaseModel):
    data: list[Trend]


def recall_trends(base: str) -> list[Trend]:
    result = api.get_learner_endpoint(base, "/analytics/recall-trends?days=30")
    return parse(result, Trends).data


@dataclass
class History:
    sessions: list[Session]
    streaks: Streaks | None
    trends: list[Trend]
    errors: tuple[str, ...] = ()

    def trend_data(self) -> list[dict]:
        return [
            {"Date": p.date, "Recall rate (%)": round(p.recall_rate * 100, 1)}
            for p in sorted(self.trends, key=lambda p: p.date)
        ]


class HistoryAPI:
    development = False

    def __init__(self) -> None:
        self.base = api.api_base_url()

    def load(self) -> History:
        # The API exposes no topic index or topic query. Collect all pages once
        # so a topic that first appears on page two can be selected on page one.
        sessions: list[Session] = []
        route = "/learning/history"
        while True:
            query = f"?limit={PAGE_SIZE}&offset={len(sessions)}"
            response = api.get_learner_endpoint(self.base, route + query)
            if not sessions and api.missing_route(response):
                route = "/analytics/sessions/history"
                response = api.get_learner_endpoint(self.base, route + query)
            if isinstance(response, dict) and isinstance(response.get("data"), list):
                response = {**response, "data": {"items": response["data"]}}
            page = parse(response, SessionPage)
            if page.offset is not None and page.offset != len(sessions):
                raise LearningError("Invalid session history offset")
            # A validated offset and total distinguish equally scored sessions on
            # different pages. An unpaginated producer may ignore the query entirely.
            if (
                (page.offset is None or page.total is None)
                and page.items
                and page.items == sessions[-len(page.items) :]
            ):
                raise LearningError("Repeated session history page")
            sessions.extend(page.items)
            if page.total is None:
                if len(page.items) < PAGE_SIZE:
                    break
            elif len(sessions) >= page.total:
                break
            if not page.items:
                raise LearningError("Incomplete session history")

        # Independent panels must not hide a successfully loaded timeline.
        errors = []
        streaks = None
        rates = []
        try:
            streaks = parse(api.get_learner_endpoint(self.base, "/analytics/streaks"), Streaks)
        except LearningError as error:
            errors.append(str(error))
        try:
            rates = recall_trends(self.base)
        except LearningError as error:
            errors.append(str(error))
        return History(sessions, streaks, rates, tuple(errors))


def history_api() -> HistoryAPI:
    mode = os.getenv("LEARNFLOW_HISTORY_DEV_FIXTURES")
    if mode in ("sample", "empty"):
        from streamlit_app.history_fixtures import FixtureAPI

        return FixtureAPI(mode)
    return HistoryAPI()
