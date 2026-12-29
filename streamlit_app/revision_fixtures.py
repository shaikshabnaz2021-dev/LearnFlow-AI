"""Synthetic development data for Smart Revision. Never used for API recovery."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from streamlit_app.revision import Card, RevisionAPI

_SAMPLE = [
    (
        "What is the purpose of a validation set?",
        "It lets you compare models and tune settings without using the test set.",
        5,
        0.0,
    ),
    (
        "Why does the Moon appear to change shape?",
        "As the Moon orbits Earth, we see different portions of its sunlit half.",
        76,
        None,
    ),
    (
        "What does a database index do?",
        "It helps the database find matching rows without scanning the entire table.",
        1,
        0.8,
    ),
    (
        "How does active recall strengthen memory?",
        "Retrieving an idea from memory makes it easier to retrieve again later.",
        30,
        0.65,
    ),
]


class FixtureAPI(RevisionAPI):
    development = True

    def __init__(self, mode: str) -> None:
        now = datetime.now(UTC)
        self.remaining = [
            Card(
                id=UUID(int=index, version=4),
                front_md=front,
                back_md=back,
                fsrs_due=now - timedelta(hours=hours),
                mastery_score=score,
            )
            for index, (front, back, hours, score) in enumerate(_SAMPLE, 1)
            if mode == "sample"
        ]

    def cards(self) -> list[Card]:
        return self.remaining

    def total_due(self) -> int:
        return len(self.remaining)

    def review(self, card: Card, rating: int, elapsed_ms: int) -> datetime:
        self.remaining.remove(card)
        intervals = (timedelta(minutes=10), timedelta(days=1), timedelta(days=4), timedelta(days=9))
        return datetime.now(UTC) + intervals[rating - 1]
