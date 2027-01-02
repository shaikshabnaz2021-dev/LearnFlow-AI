"""Today's Learning adapter for the existing sessions, study and memory APIs."""

from __future__ import annotations

import os
from typing import Any, Literal
from urllib.parse import urlencode
from uuid import UUID  # noqa: TC003 - required by Pydantic at runtime

import streamlit as st
from pydantic import BaseModel, Field, ValidationError

from streamlit_app import api

type Stage = Literal["Learn", "Understand", "Remember", "Revise", "Apply"]


class Topic(BaseModel):
    source_id: UUID
    topic_name: str | None = None
    user_id: str


class Source(BaseModel):
    id: UUID
    title: str


class Pagination(BaseModel):
    next_cursor: str | None = None
    has_more: bool = False


class Sources(BaseModel):
    items: list[Source]
    pagination: Pagination


class Activity(BaseModel):
    id: UUID
    source_id: UUID | None = None
    title: str = Field(min_length=1)
    description: str | None = None
    status: Literal["planned", "in_progress", "completed", "skipped", "rescheduled"]
    actual_session_id: UUID | None = None
    item_type: str
    stage: Stage | None = None

    @property
    def learning_stage(self) -> Stage:
        # Today's plan does not yet carry explicit stages for every item.
        if self.stage:
            return self.stage
        if self.item_type == "review":
            return "Revise"
        if self.item_type == "exercise":
            return "Apply"
        return "Learn"


class Plan(BaseModel):
    plan_items: list[Activity]

    def for_topic(self, topic: Topic) -> list[Activity]:
        return [
            item
            for item in self.plan_items
            if item.source_id == topic.source_id
            and item.item_type != "break"
            and item.status not in ("skipped", "rescheduled")
        ]


class Method(BaseModel):
    title: str
    reason: str
    enabled: bool


class Recommendations(BaseModel):
    items: list[Method]


class Due(BaseModel):
    total_due: int = Field(ge=0, strict=True)


class Session(BaseModel):
    id: UUID
    plan_item_id: UUID | None = None


class LearningError(Exception):
    """A failed request or unexpected success payload, never a reason to use fixtures."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


def parse[T: BaseModel](response: dict[str, Any], schema: type[T]) -> T:
    if not isinstance(response, dict) or not response.get("ok"):
        status = response.get("status_code") if isinstance(response, dict) else None
        if status is None:
            raise LearningError(api.transport_message(response, "learning"))
        if status >= 400:
            raise LearningError(api.status_message(response), status)
        raise LearningError("Invalid service response")
    try:
        return schema.model_validate(response.get("data"))
    except ValidationError as exc:
        raise LearningError("Unexpected response format") from exc


class LearningAPI:
    development = False

    def __init__(self) -> None:
        self.base = api.api_base_url()

    def _get[T: BaseModel](self, path: str, schema: type[T]) -> T:
        return parse(api.get_learner_endpoint(self.base, path), schema)

    def topic(self) -> Topic | None:
        result = api.get_learner_endpoint(self.base, "/sessions/active-topic")
        if result.get("status_code") == 404 and result.get("problem") == {
            "detail": "No active topic — import a source first"
        }:
            return None
        return parse(result, Topic)

    def sources(self) -> list[Source]:
        sources = []
        params = {"limit": "100"}
        seen: set[str] = set()
        while True:
            page = self._get("/sources?" + urlencode(params), Sources)
            sources.extend(page.items)
            if not page.pagination.has_more:
                return sources
            cursor = page.pagination.next_cursor
            if not cursor or cursor in seen:
                raise LearningError("Invalid topic pagination")
            seen.add(cursor)
            params["cursor"] = cursor

    def switch(self, source: Source) -> None:
        result = api.post_endpoint(
            self.base, "/sessions/start-topic", {"source_id": str(source.id)}
        )
        if parse(result, Topic).source_id != source.id:
            raise LearningError("Topic change was not confirmed")

    def activities(self, topic: Topic) -> list[Activity]:
        return self._get("/plans/today", Plan).for_topic(topic)

    def methods(self) -> list[Method]:
        return [m for m in self._get("/recommendations", Recommendations).items if m.enabled]

    def due(self) -> int:
        return self._get("/memory/cards/due?limit=1", Due).total_due

    def start(self, item: Activity) -> Session:
        payload = {
            "plan_item_id": str(item.id),
            "session_type": "review" if item.item_type == "review" else "free",
        }
        session = parse(api.post_endpoint(self.base, "/plans/sessions", payload), Session)
        if session.plan_item_id != item.id:
            raise LearningError("Session was not linked to this activity")
        return session

    def complete(self, item: Activity) -> None:
        result = api.patch_endpoint(self.base, f"/plans/items/{item.id}", {"status": "completed"})
        updated = parse(result, Activity)
        if updated.id != item.id or updated.status != "completed":
            raise LearningError("Activity completion was not confirmed")


def learning_api() -> LearningAPI:
    """Select a data source before any request. Never change it on transport or HTTP errors."""
    mode = os.getenv("LEARNFLOW_TODAY_DEV_FIXTURES")
    if mode in ("sample", "empty"):
        from streamlit_app.learning_fixtures import FixtureAPI

        return FixtureAPI(mode, st.session_state)
    return LearningAPI()
