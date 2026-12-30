"""Opt-in, synthetic recall practice. No network access or persistent changes."""

from __future__ import annotations

import re
from uuid import UUID

from streamlit_app.recall import (
    Card,
    CoachAPI,
    DueCard,
    DuePage,
    Evaluation,
    Feedback,
    Mastery,
    Prompt,
    RecallAPI,
    weakest_first,
)

# Deliberately unsorted. The demo uses the same queue ordering as live practice.
_SAMPLE = [
    (
        "Spaced repetition",
        "How does spaced repetition change the timing of reviews?",
        "Review material at increasing intervals as you remember it more reliably.",
        0.55,
        ("increasing", "intervals"),
    ),
    (
        "Active recall",
        "What is active recall?",
        "Retrieve an answer from memory before checking your notes.",
        0.0,
        ("memory", "notes"),
    ),
    (
        "Interleaving",
        "How would you use interleaving in a study session?",
        "Mix different types of problems instead of practising one type at a time.",
        None,
        ("mix", "problems"),
    ),
    (
        "Elaboration",
        "How does elaboration help you learn a new idea?",
        "Connect the new idea to prior knowledge and explain the link in your own words.",
        0.25,
        ("connect", "knowledge"),
    ),
]


class FixtureAPI(RecallAPI):
    development = True

    def __init__(self, mode: str) -> None:
        self.base = f"fixture:{mode}"

    def queue(self) -> list[Prompt]:
        if self.base == "fixture:empty":
            return []
        prompts = []
        for i, (name, front, back, score, _) in enumerate(_SAMPLE, 1):
            concept_id = UUID(int=i)
            card = Card(
                id=UUID(int=i + 100),
                concept_id=concept_id,
                front_md=front,
                back_md=back,
                status="review",
            )
            mastery = Mastery(concept_id=concept_id, concept_name=name, mastery_score=score)
            prompts.append(Prompt(card, mastery))
        return weakest_first(prompts)

    def evaluate(self, prompt: Prompt, answer: str) -> Evaluation:
        keywords = _SAMPLE[prompt.mastery.concept_id.int - 1][-1]
        matches = len(set(keywords).intersection(re.findall(r"\w+", answer.casefold())))
        score = prompt.mastery.mastery_score
        if score is not None:
            score = min(1, max(0, score + (matches - 1) * 0.15))
        return Evaluation(
            verdict=("incorrect", "partial", "correct")[matches],
            mastery_score=score,
        )


class CoachFixture(CoachAPI):
    development = True

    def __init__(self, mode: str) -> None:
        self.base = f"fixture:{mode}"

    def count(self) -> int:
        return 0 if self.base == "fixture:empty" else len(_SAMPLE)

    def page(self, offset: int, cursor: str | None) -> DuePage:
        if offset >= self.count():
            return DuePage(items=[])
        return DuePage(items=[DueCard(id=UUID(int=offset + 1), front=_SAMPLE[offset][1])])

    def evaluate(self, card_id: UUID, answer: str) -> Feedback:
        _, _, reference, _, keywords = _SAMPLE[card_id.int - 1]
        words = set(re.findall(r"\w+", answer.casefold()))
        hit = [k for k in keywords if k in words]
        missed = [k for k in keywords if k not in words]
        return Feedback(
            score=len(hit) / len(keywords),
            correct=not missed,
            feedback=reference,
            key_points_hit=hit,
            key_points_missed=missed,
        )
