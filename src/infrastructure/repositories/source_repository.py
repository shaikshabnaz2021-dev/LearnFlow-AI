# LearnFlow AI - Source Repository
# Repository for Knowledge Bank sources

from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import select, func, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.infrastructure.database.models import Source, SourceChunk
from src.infrastructure.repositories.base import PaginatedRepository


class SourceRepository(PaginatedRepository[Source]):
    """Repository for source operations with RLS enforcement."""

    def __init__(self, session):
        super().__init__(session)

    @property
    def model(self):
        from src.infrastructure.database.models import Source
        return Source

    @property
    def table_name(self) -> str:
        return "sources"

    async def get_by_id(self, source_id: UUID, user_id: UUID) -> Optional[Source]:
        """Get source by ID (RLS enforced)."""
        stmt = select(Source).where(Source.id == source_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_with_chunks(self, source_id: UUID, user_id: UUID) -> Optional[Source]:
        """Get source with chunks loaded."""
        stmt = (
            select(Source)
            .where(Source.id == source_id)
            .options(selectinload(Source.chunks))
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_chunks_paginated(
        self,
        source_id: UUID,
        cursor: Optional[str] = None,
        limit: int = 20,
    ) -> Tuple[List[Any], Dict]:
        """List chunks for a source with pagination."""
        from src.infrastructure.database.models import SourceChunk

        stmt = select(SourceChunk).where(SourceChunk.source_id == source_id)

        if cursor:
            import base64
            import json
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
            import base64
            import json
            cursor_data = {"values": [str(last_item.chunk_index)], "direction": "next"}
            next_cursor = base64.urlsafe_b64encode(
                json.dumps(cursor_data).encode()
            ).decode()

        pagination = {
            "next_cursor": next_cursor,
            "prev_cursor": None,
            "limit": limit,
            "has_more": has_more,
        }

        return items, pagination

    async def count_by_user(self, user_id: UUID) -> int:
        """Count sources for a user."""
        from sqlalchemy import func
        stmt = select(func.count()).select_from(Source).where(Source.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar() or 0

    async def count_by_user_and_status(self, user_id: UUID, status: str) -> int:
        """Count sources for a user with specific status."""
        from sqlalchemy import func
        stmt = (
            select(func.count())
            .select_from(Source)
            .where(Source.user_id == user_id, Source.status == status)
        )
        result = await self.session.execute(stmt)
        return result.scalar() or 0

    async def update_chunk_count(self, source_id: UUID, count: int) -> None:
        """Update source chunk count."""
        from sqlalchemy import update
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
        error_message: Optional[str] = None,
        completed_at: Optional[datetime] = None,
    ) -> None:
        """Update source status."""
        from sqlalchemy import update
        values = {"status": status, "updated_at": func.now()}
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
    ) -> List[Any]:
        """List sources by user and status."""
        stmt = (
            select(Source)
            .where(Source.user_id == user_id, Source.status == status)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())