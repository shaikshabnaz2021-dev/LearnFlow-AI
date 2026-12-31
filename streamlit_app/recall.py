"""Active recall adapter and browser-session progress."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Literal
from urllib.parse import urlencode
from uuid import UUID  # noqa: TC003 - required by Pydantic at runtime

from pydantic import AliasChoices, BaseModel, Field

from streamlit_app import api
from streamlit_app.learning import LearningError, Pagination, parse

type Verdict = Literal["correct", "partial", "incorrect", "unevaluable"]


class Card(BaseModel):
    id: UUID
    concept_id: UUID | None = None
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
    return "Not yet assessed" if score is None else f"{score:.0%}"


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
        graded = [points[r.verdict] for r in self.results if r.verdict in points]
        return f"{sum(graded):g} / {len(graded)}" if graded else "—"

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
        problem = response.get("problem") if isinstance(response, dict) else None
        if (
            isinstance(problem, dict)
            and response.get("status_code") == 404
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
        result = evaluate_card(self.base, prompt.card.id, answer)
        if isinstance(result, Unevaluable):
            verdict = "unevaluable"
        elif result.correct:
            verdict = "correct"
        else:
            verdict = "partial" if result.score >= 0.4 else "incorrect"
        return Evaluation(verdict=verdict, mastery_score=result.mastery_score)


def recall_api() -> RecallAPI:
    """Select once, before any request. No HTTP outcome selects a demo."""
    mode = os.getenv("LEARNFLOW_RECALL_DEV_FIXTURES")
    if mode in ("sample", "empty"):
        from streamlit_app.recall_fixtures import FixtureAPI

        return FixtureAPI(mode)
    return RecallAPI()


# LEARNFLOW-26 uses the scored contract, independent of the legacy mastery queue.
class DueCard(BaseModel):
    id: UUID = Field(validation_alias=AliasChoices("id", "card_id", "question_id"))
    front: str = Field(min_length=1, validation_alias=AliasChoices("front_md", "front", "question"))
    mastery_score: float | None = Field(default=None, ge=0, le=1, strict=True)


class Question(DueCard):
    # A single prompt may also reference a memory card with a different ID.
    id: UUID = Field(validation_alias=AliasChoices("question_id", "id", "card_id"))


class DuePage(BaseModel):
    items: list[DueCard]


class Unevaluable(BaseModel):
    evaluation_status: Literal["unevaluable"]
    mastery_score: float | None = Field(default=None, ge=0, le=1, strict=True)


class Feedback(BaseModel):
    score: float = Field(ge=0, le=1, strict=True)
    correct: bool = Field(strict=True)
    feedback: str
    key_points_hit: list[str] = Field(default_factory=list)
    key_points_missed: list[str] = Field(default_factory=list)
    mastery_score: float | None = Field(default=None, ge=0, le=1, strict=True)


def evaluate_card(base: str, card_id: UUID, answer: str) -> Feedback | Unevaluable:
    if not answer.strip() or len(answer) > 10000:
        raise ValueError("Enter an answer of up to 10,000 characters.")
    payload = {"card_id": str(card_id), "user_answer": answer.strip()}
    response = api.post_endpoint(base, "/exercises/free-recall/evaluate", payload)
    return parse_feedback(response)


def parse_feedback(response: dict) -> Feedback | Unevaluable:
    data = response.get("data") if isinstance(response, dict) else None
    if isinstance(data, dict) and data.get("evaluation_status") == "unevaluable":
        return parse(response, Unevaluable)
    return parse(response, Feedback)


class CoachAPI:
    development = False

    def __init__(self) -> None:
        self.base = api.api_base_url()

    def session(self) -> CoachSession:
        response = api.get_learner_endpoint(self.base, "/active-recall/question")
        if api.missing_route(response):
            # This checkout serves questions as one stable batch of due cards.
            page = parse(api.get_learner_endpoint(self.base, "/memory/cards/due"), DuePage)
            return CoachSession(page.items)
        if (
            isinstance(response, dict)
            and response.get("ok")
            and "data" in response
            and response["data"] is None
        ):
            return CoachSession([])
        return CoachSession([parse(response, Question)], single_question=True)

    def evaluate(self, card_id: UUID, answer: str) -> Feedback | Unevaluable:
        return evaluate_card(self.base, card_id, answer)


@dataclass
class CoachSession:
    cards: list[DueCard]
    single_question: bool = False
    index: int = 0
    result: Feedback | Unevaluable | None = None

    @property
    def card(self) -> DueCard | None:
        return self.cards[self.index] if self.index < len(self.cards) else None

    def submit(self, client: CoachAPI, answer: str) -> None:
        if not self.card or self.result is not None:
            return
        if not answer.strip() or len(answer) > 500:
            raise ValueError("Enter an answer of up to 500 characters.")
        if self.single_question:
            payload = {"question_id": str(self.card.id), "user_answer": answer.strip()}
            self.result = parse_feedback(
                api.post_endpoint(client.base, "/active-recall/attempt", payload)
            )
        else:
            self.result = client.evaluate(self.card.id, answer)


def coach_api() -> CoachAPI:
    mode = os.getenv("LEARNFLOW_RECALL_DEV_FIXTURES")
    if mode in ("sample", "empty"):
        from streamlit_app.recall_fixtures import CoachFixture

        return CoachFixture(mode)
    return CoachAPI()
