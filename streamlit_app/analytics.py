"""Memory analytics contracts and presentation data."""

import os
from dataclasses import dataclass
from typing import Annotated

from pydantic import AliasChoices, BaseModel, Field

from streamlit_app import api
from streamlit_app.history import recall_trends
from streamlit_app.learning import parse
from streamlit_app.vault import Mastery, WeakConcepts

Count = Annotated[int, Field(ge=0, strict=True)]


class Topic(BaseModel):
    topic: str = Field(min_length=1, validation_alias=AliasChoices("topic_name", "topic"))
    mastery_pct: float | None = Field(ge=0, le=100, strict=True)
    total_cards: Count
    mature_cards: Count
    young_cards: Count
    new_cards: Count

    def row(self) -> dict:
        return {
            "Topic": self.topic,
            "Mastery": self.mastery_pct,
            "Focus": ["Below 50%"]
            if self.mastery_pct is not None and self.mastery_pct < 50
            else [],
            "Cards": self.total_cards,
            "New": self.new_cards,
            "Young": self.young_cards,
            "Mature": self.mature_cards,
        }


class Summary(BaseModel):
    topics: list[Topic]


class Stats(BaseModel):
    total: Count
    new: Count
    learning: Count
    review: Count
    suspended: Count

    def distribution(self) -> dict[str, int]:
        return {
            "New": self.new,
            "Learning": self.learning,
            "Review": self.review,
            "Suspended": self.suspended,
        }


@dataclass
class Analytics:
    stats: Stats
    topics: list[Topic]
    weak: list[Mastery]

    def metrics(self) -> dict[str, str]:
        total = self.stats.total
        mature = sum(t.mature_cards for t in self.topics)
        young = sum(t.young_cards for t in self.topics)
        return {
            "Total cards": str(total),
            **{
                label: f"{value / total:.0%}" if total else "0%"
                for label, value in (("Mature", mature), ("Young", young), ("New", self.stats.new))
            },
        }

    def weakest(self) -> list[Mastery]:
        assessed = [m for m in self.weak if m.mastery_score is not None]
        return sorted(assessed, key=lambda m: m.mastery_score)[:10]


class AnalyticsAPI:
    development = False

    def __init__(self) -> None:
        self.base = api.api_base_url()

    def trends(self):
        return recall_trends(self.base)

    def load(self) -> Analytics:
        stats = parse(api.get_learner_endpoint(self.base, "/analytics/memory/cards/stats"), Stats)
        if not stats.total:
            return Analytics(stats, [], [])
        summary = parse(api.get_learner_endpoint(self.base, "/analytics/mastery-summary"), Summary)
        response = api.get_learner_endpoint(self.base, "/memory/mastery/weak?limit=10")
        weak = parse(response, WeakConcepts)
        return Analytics(stats, summary.topics, weak.items)


def analytics_api() -> AnalyticsAPI:
    mode = os.getenv("LEARNFLOW_ANALYTICS_DEV_FIXTURES")
    if mode in ("sample", "empty"):
        from streamlit_app.analytics_fixtures import FixtureAPI

        return FixtureAPI(mode)
    return AnalyticsAPI()
