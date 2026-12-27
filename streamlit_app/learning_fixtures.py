"""Opt-in Today demo. It has no network operations and keeps sample history per browser."""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from streamlit_app.learning import Activity, LearningAPI, Method, Session, Source, Topic

_TOPICS = [
    Source(id=UUID(int=1), title="Neural networks"),
    Source(id=UUID(int=2), title="Linear regression"),
    Source(id=UUID(int=3), title="Decision trees"),
]
_TASKS = [
    (
        "Read how a neuron combines its inputs",
        "Explain why a hidden layer helps",
        "Recall the activation functions",
        "Review your backpropagation cards",
        "Trace one forward pass by hand",
    ),
    (
        "Read the least squares notes",
        "Explain the slope in your own words",
        "Recall the loss function",
        "Review residuals and outliers",
        "Fit a line to three points",
    ),
    (
        "Read how a tree splits a dataset",
        "Explain information gain",
        "Recall the stopping rules",
        "Review your pruning cards",
        "Build a two-level classifier",
    ),
]


class FixtureAPI(LearningAPI):
    development = True

    def __init__(self, mode: str, state: Any) -> None:
        self.base = f"fixture-{mode}"
        self.empty = mode == "empty"
        self.state = state.setdefault(
            "_today_demo", {"index": 0, "done": {0: 2, 1: 1}, "sessions": {}}
        )

    def topic(self) -> Topic | None:
        if self.empty:
            return None
        source = _TOPICS[self.state["index"]]
        return Topic(source_id=source.id, topic_name=source.title, user_id="demo")

    def sources(self) -> list[Source]:
        return [] if self.empty else _TOPICS

    def switch(self, source: Source) -> None:
        self.state["index"] = _TOPICS.index(source)

    def activities(self, topic: Topic) -> list[Activity]:
        index = self.state["index"]
        done = self.state["done"].get(index, 0)
        session = self.state["sessions"].get(index)
        stages = ("Learn", "Understand", "Remember", "Revise", "Apply")
        return [
            Activity(
                id=UUID(int=100 + index * 10 + i),
                source_id=topic.source_id,
                title=title,
                item_type="review" if stage == "Revise" else "study",
                stage=stage,
                status="completed"
                if i < done
                else "in_progress"
                if session and i == done
                else "planned",
                actual_session_id=session if i == done else None,
            )
            for i, (stage, title) in enumerate(zip(stages, _TASKS[index], strict=True))
        ]

    def due(self) -> int:
        return 0 if self.empty else 12

    def methods(self) -> list[Method]:
        return [
            Method(
                title="Active recall",
                reason="Try answering from memory before checking your notes.",
                enabled=True,
            )
        ]

    def start(self, item: Activity) -> Session:
        session = Session(id=uuid4(), plan_item_id=item.id)
        self.state["sessions"][self.state["index"]] = session.id
        return session

    def complete(self, item: Activity) -> None:
        index = self.state["index"]
        self.state["sessions"].pop(index, None)
        self.state["done"][index] = self.state["done"].get(index, 0) + 1
