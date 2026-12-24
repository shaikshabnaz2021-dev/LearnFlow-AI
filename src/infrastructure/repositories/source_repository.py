# LearnFlow AI - Source Repository
# Repository for Knowledge Bank sources

import base64
import json
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import selectinload

from src.infrastructure.database.models import Source, SourceChunk
from src.infrastructure.repositories.base import PaginatedRepository


class SourceRepository(PaginatedRepository[Source]):
    """Repository for source operations with RLS enforcement."""

    def __init__(self, session: Any) -> None:
        super().__init__(session)

    @property
    def model(self) -> type[Source]:
        return Source

    @property
    def table_name(self) -> str:
        return "sources"

    async def list_paginated(
        self,
        user_id: UUID,
        cursor: str | None = None,
        limit: int = 20,
        sort: str = "-created_at",
        filters: dict | None = None,
    ) -> tuple[list[Source], dict[str, Any]]:
        """List sources with cursor-based pagination and filtering."""
        return await super().list_paginated(
            user_id=user_id,
            cursor=cursor,
            limit=limit,
            sort=sort,
            filters=filters,
        )

    async def get_by_id(self, source_id: UUID, user_id: UUID) -> Source | None:
        """Get source by ID scoped to user (application-level tenant filter)."""
        stmt = select(Source).where(Source.id == source_id, Source.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_with_chunks(self, source_id: UUID, user_id: UUID) -> Source | None:
        """Get source with chunks loaded."""
        stmt = select(Source).where(Source.id == source_id).options(selectinload(Source.chunks))
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_chunks_paginated(
        self,
        source_id: UUID,
        cursor: str | None = None,
        limit: int = 20,
    ) -> tuple[list[Any], dict[str, Any]]:
        """List chunks for a source with pagination."""
        stmt = select(SourceChunk).where(SourceChunk.source_id == source_id)

        if cursor:
            cursor_data = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
            chunk_index = cursor_data["values"][0]
            stmt = stmt.where(SourceChunk.chunk_index > int(chunk_index))

        stmt = stmt.order_by(SourceChunk.chunk_index.asc()).limit(limit + 1)

        result = await self.session.execute(stmt)
        items = list(result.scalars().all())

        has_more = len(items) > limit
        if has_more:
            items = items[:limit]

        next_cursor = None
        if has_more and items:
            last_item = items[-1]
            cursor_data = {"values": [str(last_item.chunk_index)], "direction": "next"}
            next_cursor = base64.urlsafe_b64encode(json.dumps(cursor_data).encode()).decode()

        pagination: dict[str, Any] = {
            "next_cursor": next_cursor,
            "prev_cursor": None,
            "limit": limit,
            "has_more": has_more,
        }

        return items, pagination

    async def count_by_user(self, user_id: UUID) -> int:
        """Count sources for a user."""
        stmt = select(func.count()).select_from(Source).where(Source.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar() or 0

    async def count_by_user_and_status(self, user_id: UUID, status: str) -> int:
        """Count sources for a user with specific status."""
        stmt = (
            select(func.count())
            .select_from(Source)
            .where(Source.user_id == user_id, Source.status == status)
        )
        result = await self.session.execute(stmt)
        return result.scalar() or 0

    async def update_chunk_count(self, source_id: UUID, count: int) -> None:
        """Update source chunk count."""
        stmt = (
            update(Source)
            .where(Source.id == source_id)
            .values(chunk_count=count, updated_at=func.now())
        )
        await self.session.execute(stmt)

    async def update_status(
        self,
        source_id: UUID,
        status: str,
        error_message: str | None = None,
        completed_at: datetime | None = None,
    ) -> None:
        """Update source status."""
        values: dict[str, Any] = {"status": status, "updated_at": func.now()}
        if error_message:
            values["error_message"] = error_message
        if completed_at:
            values["completed_at"] = completed_at

        stmt = update(Source).where(Source.id == source_id).values(**values)
        await self.session.execute(stmt)

    async def list_by_user_and_status(
        self,
        user_id: UUID,
        status: str,
        limit: int = 100,
    ) -> list[Any]:
        """List sources by user and status."""
        stmt = select(Source).where(Source.user_id == user_id, Source.status == status).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
