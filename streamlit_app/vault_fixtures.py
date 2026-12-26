"""Synthetic, read-only Memory Vault development data. No network operations."""

from datetime import UTC, datetime
from uuid import UUID

from streamlit_app.vault import Card, Concept, Mastery, Review, VaultAPI

_CONCEPTS = [
    ("Gradient descent", "An iterative method for minimizing a loss function.", 0.28),
    ("Overfitting", "A model learns training noise and generalizes poorly.", 0.0),
    ("Cross-validation", "Estimate performance by rotating the validation fold.", None),
    ("Regularization", "A penalty on model complexity helps control overfitting.", 0.44),
    ("Linear regression", "A linear model predicts a continuous response.", 0.86),
]
_CARDS = [
    (
        1,
        "learning",
        "Which way does gradient descent move?",
        "In the direction of the negative gradient.",
        [1, 2],
    ),
    (
        2,
        "learning",
        "How can you spot overfitting?",
        "Training loss falls while validation loss rises.",
        [1],
    ),
    (3, "new", "What changes between folds?", "Each fold takes a turn as the validation set.", []),
    (
        1,
        "review",
        "What does the learning rate control?",
        "The step size of each parameter update.",
        [3],
    ),
    (
        4,
        "review",
        "What does an L2 penalty discourage?",
        "Large weights. It adds their squared magnitudes to the loss.",
        [2, 3],
    ),
    (5, "review", "What is a residual?", "The observed value minus the prediction.", [3, 4]),
]


class FixtureAPI(VaultAPI):
    development = True

    def __init__(self, mode: str) -> None:
        self.empty = mode == "empty"

    def cards(self) -> list[Card]:
        if self.empty:
            return []
        return [
            Card(
                id=UUID(int=100 + i),
                concept_id=UUID(int=concept),
                status=status,
                front_md=front,
                back_md=back,
                fsrs_due=datetime(2026, 12, 20 + i, 9, tzinfo=UTC),
                fsrs_reps=len(grades),
                fsrs_lapses=grades.count(1),
            )
            for i, (concept, status, front, back, grades) in enumerate(_CARDS)
        ]

    def concepts(self) -> list[Concept]:
        if self.empty:
            return []
        return [
            Concept(id=UUID(int=i), name=name, definition=definition)
            for i, (name, definition, _) in enumerate(_CONCEPTS, 1)
        ]

    def mastery(self, concept_id: UUID) -> Mastery | None:
        if self.empty or not 1 <= concept_id.int <= len(_CONCEPTS):
            return None
        name, _, score = _CONCEPTS[concept_id.int - 1]
        if score is None:
            return None
        return Mastery(concept_id=concept_id, concept_name=name, mastery_score=score)

    def weak(self) -> list[Mastery]:
        return [
            m
            for c in self.concepts()
            if (m := self.mastery(c.id)) and m.mastery_score is not None and m.mastery_score < 0.5
        ]

    def reviews(self) -> list[Review]:
        if self.empty:
            return []
        return [
            Review(
                card_id=UUID(int=100 + i),
                rating=rating,
                reviewed_at=datetime(2026, 12, 10 + i + offset * 3, 9, 30, tzinfo=UTC),
            )
            for i, (*_, grades) in enumerate(_CARDS)
            for offset, rating in enumerate(grades)
        ]
