"""Private review history, streaks and daily recall rates."""

import os
from dataclasses import dataclass
from datetime import date

from pydantic import BaseModel, Field, RootModel

from streamlit_app import api
from streamlit_app.learning import LearningError, parse

PAGE_SIZE = 20


class Session(BaseModel):
    date: date
    topic: str = Field(min_length=1)
    cards_reviewed: int = Field(ge=0, strict=True)
    accuracy: float = Field(ge=0, le=1, strict=True)


class Streaks(BaseModel):
    current_streak: int = Field(ge=0, strict=True)
    longest_streak: int = Field(ge=0, strict=True)
    last_active_date: date | None


class Trend(BaseModel):
    date: date
    recall_rate: float = Field(ge=0, le=1, strict=True)


@dataclass
class History:
    sessions: list[Session]
    streaks: Streaks
    trends: list[Trend]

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
        while True:
            path = f"/sessions/history?limit={PAGE_SIZE}&offset={len(sessions)}"
            batch = parse(api.get_learner_endpoint(self.base, path), RootModel[list[Session]]).root
            if len(batch) == PAGE_SIZE and batch == sessions[-PAGE_SIZE:]:
                raise LearningError("Repeated session history page")
            sessions.extend(batch)
            if len(batch) < PAGE_SIZE:
                break
        streaks = parse(api.get_learner_endpoint(self.base, "/analytics/streaks"), Streaks)
        rates = parse(
            api.get_learner_endpoint(self.base, "/analytics/recall-trends?days=30"),
            RootModel[list[Trend]],
        )
        return History(sessions, streaks, rates.root)


def history_api() -> HistoryAPI:
    mode = os.getenv("LEARNFLOW_HISTORY_DEV_FIXTURES")
    if mode in ("sample", "empty"):
        from streamlit_app.history_fixtures import FixtureAPI

        return FixtureAPI(mode)
    return HistoryAPI()
