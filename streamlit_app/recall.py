"""Active recall adapter and browser-session progress."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal
from urllib.parse import urlencode
from uuid import UUID  # noqa: TC003 - required by Pydantic at runtime

from pydantic import AliasChoices, BaseModel, Field

from streamlit_app import api
from streamlit_app.learning import LearningError, Pagination, parse

type Verdict = Literal["correct", "partial", "incorrect"]


class Card(BaseModel):
    id: UUID
    concept_id: UUID | None
    front_md: str = Field(min_length=1)
    back_md: str = Field(min_length=1)
    status: str


class Cards(BaseModel):
    items: list[Card]
    pagination: Pagination


class Mastery(BaseModel):
    concept_id: UUID
    concept_name: str
    mastery_score: float | None = Field(ge=0, le=1, strict=True)


class Evaluation(BaseModel):
    verdict: Verdict
    mastery_score: float | None = Field(ge=0, le=1, strict=True)


@dataclass(frozen=True)
class Prompt:
    card: Card
    mastery: Mastery


def weakest_first(prompts: list[Prompt]) -> list[Prompt]:
    # Keep the server's order within ties. Unassessed is outside the scored range.
    return sorted(prompts, key=lambda p: (p.mastery.mastery_score is None, p.mastery.mastery_score))


def mastery_label(score: float | None) -> str:
    return "not yet assessed" if score is None else f"{score:.0%}"


@dataclass
class RecallSession:
    prompts: list[Prompt]
    results: list[Evaluation] = field(default_factory=list)
    answer: str | None = None

    @property
    def remaining(self) -> int:
        return len(self.prompts) - len(self.results)

    @property
    def current(self) -> Prompt | None:
        if self.answer is not None:
            return self.prompts[len(self.results) - 1]
        return self.prompts[len(self.results)] if self.remaining else None

    @property
    def score(self) -> str:
        points = {"correct": 1, "partial": 0.5, "incorrect": 0}
        earned = sum(points[r.verdict] for r in self.results)
        return f"{earned:g} / {len(self.results)}" if self.results else "—"

    def submit(self, client: RecallAPI, answer: str) -> None:
        prompt = self.current
        if prompt and self.answer is None and answer.strip():
            result = client.evaluate(prompt, answer.strip())
            self.results.append(result)
            self.answer = answer.strip()


class RecallAPI:
    development = False

    def __init__(self) -> None:
        self.base = api.api_base_url()

    def _mastery(self, concept_id: UUID) -> Mastery:
        # The list serializer defaults absent scores to 0. Use the actual snapshot.
        response = api.get_learner_endpoint(self.base, f"/concepts/{concept_id}/mastery")
        problem = response.get("problem")
        if (
            response.get("status_code") == 404
            and isinstance(problem, dict)
            and problem.get("error_code") == "RESOURCE_NOT_FOUND"
            and problem.get("detail") == f"Mastery data '{concept_id}' not found"
        ):
            return Mastery(concept_id=concept_id, concept_name="", mastery_score=None)
        snapshot = parse(response, Mastery)
        if snapshot.concept_id != concept_id:
            raise LearningError("Mastery belongs to a different concept")
        return snapshot

    def queue(self) -> list[Prompt]:
        # One practice card per concept. Follow every page before ranking.
        cards: dict[UUID, Card] = {}
        params = {"limit": "100"}
        seen: set[str] = set()
        while True:
            path = "/memory/cards?" + urlencode(params)
            page = parse(api.get_learner_endpoint(self.base, path), Cards)
            for card in page.items:
                if card.concept_id and card.status in ("new", "learning", "review"):
                    cards.setdefault(card.concept_id, card)
            if not page.pagination.has_more:
                break
            cursor = page.pagination.next_cursor
            if not cursor or cursor in seen:
                raise LearningError("Invalid card pagination")
            seen.add(cursor)
            params["cursor"] = cursor
        return weakest_first([Prompt(card, self._mastery(cid)) for cid, card in cards.items()])

    def evaluate(self, prompt: Prompt, answer: str) -> Evaluation:
        # The registered route currently accepts a dict and returns 501. Keep its
        # provisional wire format here, separate from numeric FSRS reviews.
        payload = {
            "concept_id": str(prompt.mastery.concept_id),
            "card_id": str(prompt.card.id),
            "answer": answer,
        }
        response = api.post_endpoint(self.base, "/exercises/free-recall/evaluate", payload)
        return parse(response, Evaluation)


def recall_api() -> RecallAPI:
    """Select once, before any request. No HTTP outcome selects a demo."""
    mode = os.getenv("LEARNFLOW_RECALL_DEV_FIXTURES")
    if mode in ("sample", "empty"):
        from streamlit_app.recall_fixtures import FixtureAPI

        return FixtureAPI(mode)
    return RecallAPI()


# LEARNFLOW-26 uses the scored contract, independent of the legacy mastery queue.
class DueCard(BaseModel):
    id: UUID
    front: str = Field(min_length=1, validation_alias=AliasChoices("front", "front_md"))
    fsrs_due: datetime | None = None


class DuePage(BaseModel):
    items: list[DueCard]
    pagination: Pagination | None = None


class DueCount(BaseModel):
    count: int = Field(
        ge=0, strict=True, validation_alias=AliasChoices("count", "total_due", "due_count")
    )


class Feedback(BaseModel):
    score: float = Field(ge=0, le=1, strict=True)
    correct: bool = Field(strict=True)
    feedback: str
    key_points_hit: list[str]
    key_points_missed: list[str]


class CoachAPI:
    development = False

    def __init__(self) -> None:
        self.base = api.api_base_url()

    def count(self) -> int:
        return parse(api.get_learner_endpoint(self.base, "/memory/cards/due/count"), DueCount).count

    def page(self, offset: int, cursor: str | None) -> DuePage:
        path = "/memory/cards?status=new,learning,review&limit=1"
        if cursor:
            path += "&" + urlencode({"cursor": cursor})
        elif offset:
            path += f"&offset={offset}"
        response = api.get_learner_endpoint(self.base, path)
        if isinstance(response.get("data"), list):
            response = {**response, "data": {"items": response["data"]}}
        return parse(response, DuePage)

    def evaluate(self, card_id: UUID, answer: str) -> Feedback:
        if not answer.strip() or len(answer) > 500:
            raise ValueError("Enter an answer of up to 500 characters.")
        payload = {"card_id": str(card_id), "user_answer": answer.strip()}
        return parse(
            api.post_endpoint(self.base, "/exercises/free-recall/evaluate", payload), Feedback
        )


@dataclass
class CoachSession:
    total: int
    number: int = 0
    card: DueCard | None = None
    result: Feedback | None = None
    seen: set[UUID] = field(default_factory=set)
    cursor: str | None = None
    exhausted: bool = False

    def advance(self, client: CoachAPI) -> None:
        if self.card and self.result is None:
            return
        self.card = None
        self.result = None
        while self.number < self.total and not self.exhausted:
            page = client.page(len(self.seen), self.cursor)
            if not page.items:
                self.exhausted = True
                return
            card = page.items[0]
            if card.id in self.seen:
                raise LearningError("The service repeated a card")
            self.seen.add(card.id)
            if page.pagination:
                self.cursor = page.pagination.next_cursor
                self.exhausted = not page.pagination.has_more
            due = card.fsrs_due
            if due and due.replace(tzinfo=due.tzinfo or UTC) > datetime.now(UTC):
                continue
            self.card = card
            self.number += 1
            return


def coach_api() -> CoachAPI:
    mode = os.getenv("LEARNFLOW_RECALL_DEV_FIXTURES")
    if mode in ("sample", "empty"):
        from streamlit_app.recall_fixtures import CoachFixture

        return CoachFixture(mode)
    return CoachAPI()
