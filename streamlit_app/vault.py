"""Memory Vault reads. Private GET and fixture selection follow LEARNFLOW-16."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode
from uuid import UUID  # noqa: TC003 - Pydantic runtime validation

from pydantic import BaseModel, Field, ValidationError

from streamlit_app import api


class Card(BaseModel):
    id: UUID
    concept_id: UUID | None = None
    front_md: str = Field(min_length=1)
    back_md: str = Field(min_length=1)
    status: str = Field(min_length=1)
    fsrs_due: datetime
    fsrs_reps: int = Field(ge=0)
    fsrs_lapses: int = Field(ge=0)


class Concept(BaseModel):
    # The legacy concepts list serializes missing mastery as zero. Never use
    # that field to assess a concept. Only a snapshot can establish a score.
    id: UUID
    name: str = Field(min_length=1)
    definition: str | None = None


class Mastery(BaseModel):
    concept_id: UUID
    concept_name: str = Field(min_length=1)
    mastery_score: float | None = Field(default=None, ge=0, le=1, strict=True)
    last_reviewed: datetime | None = None


class Review(BaseModel):
    card_id: UUID
    rating: int = Field(ge=1, le=4, strict=True)
    reviewed_at: datetime


class Pagination(BaseModel):
    next_cursor: str | None = None
    has_more: bool


class Page[T](BaseModel):
    items: list[T]
    pagination: Pagination


class WeakConcepts(BaseModel):
    items: list[Mastery]


class VaultError(Exception):
    """A failed request or unexpected response. Never switch data sources."""


def parse[T: BaseModel](response: dict[str, Any], schema: type[T]) -> T:
    if not isinstance(response, dict) or not response.get("ok"):
        status = response.get("status_code") if isinstance(response, dict) else None
        if status is None:
            raise VaultError(api.transport_message(response, "memory"))
        if status >= 400:
            raise VaultError(f"HTTP {status}")
        raise VaultError("Invalid service response")
    try:
        return schema.model_validate(response.get("data"))
    except ValidationError as exc:
        raise VaultError("Unexpected response format") from exc


def timestamp(value: datetime | None) -> float:
    if value is None:
        return float("-inf")
    return value.replace(tzinfo=value.tzinfo or UTC).timestamp()


def ranked(items: list[Mastery]) -> list[Mastery]:
    # The current weak endpoint can return several snapshots per concept.
    latest: dict[UUID, Mastery] = {}
    for item in items:
        previous = latest.get(item.concept_id)
        if previous is None or timestamp(item.last_reviewed) > timestamp(previous.last_reviewed):
            latest[item.concept_id] = item
    assessed = [m for m in latest.values() if m.mastery_score is not None and m.mastery_score < 0.5]
    return sorted(assessed, key=lambda m: (float(m.mastery_score), m.concept_name.casefold()))


def matching(
    cards: list[Card], concepts: dict[UUID, Concept], query: str, status: str
) -> list[Card]:
    needle = query.strip().casefold()
    result = []
    for card in cards:
        if status and card.status != status:
            continue
        concept = concepts.get(card.concept_id) if card.concept_id else None
        fields = (card.front_md, card.back_md, concept.name if concept else "")
        if any(needle in field.casefold() for field in fields):
            result.append(card)
    return result


class VaultAPI:
    development = False

    def __init__(self) -> None:
        self.base = api.api_base_url()

    def _pages[T: BaseModel](self, path: str, schema: type[Page[T]]) -> list[T]:
        items: list[T] = []
        params = {"limit": "100"}
        seen: set[str] = set()
        while True:
            page = parse(
                api.get_learner_endpoint(self.base, path + "?" + urlencode(params)), schema
            )
            items.extend(page.items)
            if not page.pagination.has_more:
                return items
            cursor = page.pagination.next_cursor
            if not cursor or cursor in seen:
                raise VaultError("Invalid pagination cursor")
            seen.add(cursor)
            params["cursor"] = cursor

    def cards(self) -> list[Card]:
        return self._pages("/memory/cards", Page[Card])

    def concepts(self) -> list[Concept]:
        return self._pages("/concepts", Page[Concept])

    def weak(self) -> list[Mastery]:
        result = api.get_learner_endpoint(self.base, "/memory/mastery/weak?limit=100")
        return parse(result, WeakConcepts).items

    def mastery(self, concept_id: UUID) -> Mastery | None:
        result = api.get_learner_endpoint(self.base, f"/concepts/{concept_id}/mastery")
        problem = result.get("problem", {})
        # Only this specific OD-2 response denotes an absent assessment.
        if (
            result.get("status_code") == 404
            and problem.get("error_code") == "RESOURCE_NOT_FOUND"
            and problem.get("detail") == f"Mastery data '{concept_id}' not found"
        ):
            return None
        snapshot = parse(result, Mastery)
        if snapshot.concept_id != concept_id:
            raise VaultError("Mastery belongs to a different concept")
        return snapshot

    def reviews(self) -> list[Review]:
        return self._pages("/memory/reviews", Page[Review])


def vault_api() -> VaultAPI:
    mode = os.getenv("LEARNFLOW_VAULT_DEV_FIXTURES")
    if mode in ("sample", "empty"):
        from streamlit_app.vault_fixtures import FixtureAPI

        return FixtureAPI(mode)
    return VaultAPI()
