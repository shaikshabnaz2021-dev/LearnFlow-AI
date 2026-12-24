# LearnFlow AI - Concept Repository
# Repository for concepts, mastery snapshots, and source citations

import base64
import json
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.models import Concept, ConceptMasterySnapshot
from src.shared import get_logger

logger = get_logger("concept_repository")

# TODO: when stabilization branch merges, remove explicit user_id predicates and
# rely on app.current_user_id GUC + RLS instead — OD stabilization


class ConceptRepository:
    """Repository for concept operations.

    All queries include WHERE user_id = :user_id; no cross-tenant leakage.

    TODO: OD-6 — when approved, add unique index on (name, user_id) and replace
    SELECT-then-INSERT with INSERT ... ON CONFLICT DO UPDATE
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, concept_id: UUID, user_id: UUID) -> Concept | None:
        """Get a single concept by ID, scoped to the user."""
        stmt = select(Concept).where(Concept.id == concept_id, Concept.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_paginated(
        self,
        user_id: UUID,
        cursor: str | None = None,
        limit: int = 20,
        source_id: UUID | None = None,
        sort: str = "-created_at",
    ) -> tuple[list[Concept], dict[str, Any]]:
        """List concepts with cursor-based pagination."""
        stmt = select(Concept).where(Concept.user_id == user_id)

        if source_id is not None:
            stmt = stmt.where(Concept.source_id == source_id)

        sort_map = {
            "created_at": Concept.created_at.asc(),
            "-created_at": Concept.created_at.desc(),
            "updated_at": Concept.updated_at.asc(),
            "-updated_at": Concept.updated_at.desc(),
            "name": Concept.name.asc(),
            "-name": Concept.name.desc(),
            "mastery_score": Concept.mastery_score.asc(),
            "-mastery_score": Concept.mastery_score.desc(),
        }
        order_col = sort_map.get(sort, Concept.created_at.desc())
        stmt = stmt.order_by(order_col)

        if cursor:
            try:
                cursor_data = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
                after_id = UUID(cursor_data["after_id"])
                stmt = stmt.where(Concept.id > after_id)
            except Exception:
                pass

        stmt = stmt.limit(limit + 1)
        result = await self.session.execute(stmt)
        items = list(result.scalars().all())

        has_more = len(items) > limit
        if has_more:
            items = items[:limit]

        next_cursor: str | None = None
        if has_more and items:
            last = items[-1]
            cursor_data = {"after_id": str(last.id)}
            next_cursor = base64.urlsafe_b64encode(json.dumps(cursor_data).encode()).decode()

        pagination: dict[str, Any] = {
            "next_cursor": next_cursor,
            "prev_cursor": None,
            "limit": limit,
            "has_more": has_more,
        }
        return items, pagination

    async def get_mastery(self, concept_id: UUID, user_id: UUID) -> ConceptMasterySnapshot | None:
        """Return the most recent mastery snapshot for a concept."""
        stmt = (
            select(ConceptMasterySnapshot)
            .where(
                ConceptMasterySnapshot.concept_id == concept_id,
                ConceptMasterySnapshot.user_id == user_id,
            )
            .order_by(ConceptMasterySnapshot.snapshot_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_source_citations(
        self,
        concept_id: UUID,
        user_id: UUID,
        cursor: str | None = None,
        limit: int = 20,
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        """Return paginated source citations for a concept via concept_source_links.

        Performs a double join: concept_source_links → source_chunks → sources.
        Returns rows as dicts with chunk_id, source_id, source_title, relevance,
        content_preview (first 300 chars).
        """
        base_query = text(
            """
            SELECT
                csl.chunk_id,
                csl.relevance,
                sc.source_id,
                s.title   AS source_title,
                LEFT(sc.content, 300) AS content_preview
            FROM concept_source_links csl
            JOIN source_chunks sc ON sc.id = csl.chunk_id
            JOIN sources s ON s.id = sc.source_id
            WHERE csl.concept_id = :concept_id
              AND sc.user_id = :user_id
            ORDER BY csl.relevance DESC, csl.chunk_id
            LIMIT :limit OFFSET :offset
            """
        )

        offset = 0
        if cursor:
            try:
                cursor_data = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
                offset = int(cursor_data.get("offset", 0))
            except Exception:
                pass

        result = await self.session.execute(
            base_query,
            {
                "concept_id": concept_id,
                "user_id": user_id,
                "limit": limit + 1,
                "offset": offset,
            },
        )
        rows = result.mappings().all()
        rows_list = list(rows)

        has_more = len(rows_list) > limit
        if has_more:
            rows_list = rows_list[:limit]

        items = [
            {
                "chunk_id": row["chunk_id"],
                "source_id": row["source_id"],
                "source_title": row["source_title"],
                "relevance": float(row["relevance"]),
                "content_preview": row["content_preview"] or "",
            }
            for row in rows_list
        ]

        next_cursor: str | None = None
        if has_more:
            next_offset = offset + limit
            next_cursor = base64.urlsafe_b64encode(
                json.dumps({"offset": next_offset}).encode()
            ).decode()

        pagination: dict[str, Any] = {
            "next_cursor": next_cursor,
            "prev_cursor": None,
            "limit": limit,
            "has_more": has_more,
        }
        return items, pagination

    async def upsert_concept(self, concept_data: dict[str, Any], user_id: UUID) -> Concept:
        """SELECT-then-INSERT with application-level dedup on (user_id, name).

        TODO: OD-6 — when approved, add unique index on (name, user_id) and replace
        this SELECT-then-INSERT with INSERT ... ON CONFLICT DO UPDATE to eliminate
        the race condition under concurrent generation.
        """
        name: str = concept_data["name"]

        # Try to find existing concept with same name for this user
        stmt = select(Concept).where(Concept.user_id == user_id, Concept.name == name)
        result = await self.session.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing is not None:
            # Update modifiable fields if force_regenerate or they differ
            if concept_data.get("force_regenerate", False):
                existing.definition = concept_data.get("definition", existing.definition)
                existing.description = concept_data.get("description", existing.description)
                existing.aliases = concept_data.get("aliases", existing.aliases)
                existing.relationships = concept_data.get("relationships", existing.relationships)
                await self.session.flush()
                await self.session.refresh(existing)
            return existing

        concept = Concept(
            user_id=user_id,
            source_id=concept_data.get("source_id"),
            name=name,
            definition=concept_data.get("definition"),
            description=concept_data.get("description"),
            aliases=concept_data.get("aliases", []),
            relationships=concept_data.get("relationships", {}),
            mastery_score=concept_data.get("mastery_score", 0.0),
        )
        self.session.add(concept)
        await self.session.flush()
        await self.session.refresh(concept)
        return concept

    async def count_for_source(self, source_id: UUID, user_id: UUID) -> int:
        """Count concepts for a source owned by user."""
        stmt = (
            select(func.count())
            .select_from(Concept)
            .where(Concept.source_id == source_id, Concept.user_id == user_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar() or 0
