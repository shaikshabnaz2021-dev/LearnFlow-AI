"""Private Smart Revision requests and state for one batch of FSRS reviews."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import UTC, datetime
from time import monotonic
from typing import Any
from uuid import UUID  # noqa: TC003 - Pydantic runtime validation

from pydantic import BaseModel, Field, ValidationError, field_validator

from streamlit_app import api

RATINGS = ("Again", "Hard", "Good", "Easy")


class Card(BaseModel):
    id: UUID
    front_md: str = Field(min_length=1)
    back_md: str = Field(min_length=1)
    fsrs_due: datetime
    mastery_score: float | None = Field(default=None, ge=0, le=1, strict=True)

    @field_validator("fsrs_due")
    @classmethod
    def normalize_due(cls, value: datetime) -> datetime:
        return utc(value)


class DueCount(BaseModel):
    total_due: int = Field(ge=0, strict=True)


class DueQueue(DueCount):
    items: list[Card]


class ReviewResponse(BaseModel):
    card: Card
    next_due: datetime


def utc(value: datetime) -> datetime:
    # Some existing FastAPI timestamps omit the UTC offset.
    return value.replace(tzinfo=value.tzinfo or UTC).astimezone(UTC)


class RevisionError(Exception):
    """A service or contract failure. Never change data sources on failure."""


def parse[T: BaseModel](response: dict[str, Any], schema: type[T]) -> T:
    if not isinstance(response, dict) or not response.get("ok"):
        status = response.get("status_code") if isinstance(response, dict) else None
        if status is None:
            raise RevisionError(api.transport_message(response, "memory"))
        if status >= 400:
            raise RevisionError(api.status_message(response))
        raise RevisionError("Invalid service response")
    try:
        return schema.model_validate(response.get("data"))
    except ValidationError as exc:
        raise RevisionError("Unexpected response format") from exc


class RevisionAPI:
    development = False

    def __init__(self) -> None:
        self.base = api.api_base_url()

    def cards(self) -> list[Card]:
        result = api.get_learner_endpoint(self.base, "/memory/cards/due")
        queue = parse(result, DueQueue)
        if bool(queue.items) != bool(queue.total_due) or len(queue.items) > queue.total_due:
            raise RevisionError("Inconsistent due queue")
        if len({card.id for card in queue.items}) != len(queue.items):
            raise RevisionError("Duplicate cards in the due queue")
        return queue.items

    def total_due(self) -> int:
        result = api.get_learner_endpoint(self.base, "/memory/cards/due?limit=1")
        return parse(result, DueCount).total_due

    def review(self, card: Card, rating: int, elapsed_ms: int) -> datetime:
        result = api.post_endpoint(
            self.base,
            f"/memory/cards/{card.id}/review",
            {"rating": rating, "elapsed_ms": elapsed_ms},
        )
        review = parse(result, ReviewResponse)
        if review.card.id != card.id:
            raise RevisionError("The service confirmed a different card")
        return utc(review.next_due)


def revision_api() -> RevisionAPI:
    """Only an explicit development mode can select synthetic data."""
    mode = os.getenv("LEARNFLOW_REVISION_DEV_FIXTURES")
    if mode in ("sample", "empty"):
        from streamlit_app.revision_fixtures import FixtureAPI

        return FixtureAPI(mode)
    return RevisionAPI()


@dataclass(frozen=True)
class Reviewed:
    prompt: str
    rating: int
    next_due: datetime


@dataclass
class RevisionSession:
    client: RevisionAPI
    queue: list[Card] = field(init=False)
    reviewed: list[Reviewed] = field(default_factory=list)
    revealed: bool = False
    total: int | None = None
    started: float = field(init=False)

    def __post_init__(self) -> None:
        self.queue = sorted(self.client.cards(), key=lambda card: card.fsrs_due)
        self.started = monotonic()

    def flip(self) -> None:
        if self.queue:
            self.revealed = not self.revealed

    def submit(self, rating: int) -> None:
        if not self.queue or not self.revealed or rating not in range(1, 5):
            raise RevisionError("Reveal the answer and choose a rating")
        card = self.queue[0]
        elapsed_ms = int((monotonic() - self.started) * 1000)
        due = self.client.review(card, rating, elapsed_ms)
        # Advance only on confirmation. A later badge failure must not repeat a POST.
        self.reviewed.append(Reviewed(card.front_md, rating, due))
        self.queue.pop(0)
        self.revealed = False
        self.total = None
        self.started = monotonic()
