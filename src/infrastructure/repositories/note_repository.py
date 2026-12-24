# LearnFlow AI - Note Repository
# Repository for notes with version-chain traversal

import base64
import json
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.models import Note
from src.shared import get_logger

logger = get_logger("note_repository")

# TODO: when stabilization branch merges, remove explicit user_id predicates and
# rely on app.current_user_id GUC + RLS instead — OD stabilization


class NoteRepository:
    """Repository for note operations.

    All queries include WHERE user_id = :user_id; no cross-tenant leakage.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, note_id: UUID, user_id: UUID) -> Note | None:
        """Get a single note by ID, scoped to the user."""
        stmt = select(Note).where(Note.id == note_id, Note.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_current_for_source(self, source_id: UUID, user_id: UUID) -> Note | None:
        """Return the highest-version note for a source owned by the user.

        'Current' note is the one with the highest version number.
        Notes that are prior versions (parent_note_id IS NOT NULL pointing TO them from another)
        are still returned; we select the max version across notes for this source/user.
        """
        stmt = (
            select(Note)
            .where(Note.source_id == source_id, Note.user_id == user_id)
            .order_by(Note.version.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_paginated(
        self,
        user_id: UUID,
        cursor: str | None = None,
        limit: int = 20,
        source_id: UUID | None = None,
        sort: str = "-updated_at",
    ) -> tuple[list[Note], dict[str, Any]]:
        """List notes with cursor-based pagination."""
        # Build base query
        stmt = select(Note).where(Note.user_id == user_id)

        if source_id is not None:
            stmt = stmt.where(Note.source_id == source_id)

        # Apply sort
        sort_map = {
            "updated_at": Note.updated_at.asc(),
            "-updated_at": Note.updated_at.desc(),
            "created_at": Note.created_at.asc(),
            "-created_at": Note.created_at.desc(),
            "title": Note.title.asc(),
            "-title": Note.title.desc(),
        }
        order_col = sort_map.get(sort, Note.updated_at.desc())
        stmt = stmt.order_by(order_col)

        # Apply cursor
        if cursor:
            try:
                cursor_data = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
                after_id = UUID(cursor_data["after_id"])
                stmt = stmt.where(Note.id > after_id)
            except Exception:
                pass  # Invalid cursor — ignore and return from start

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

    async def create(self, note_data: dict[str, Any], user_id: UUID) -> Note:
        """Create a new note row."""
        note = Note(
            user_id=user_id,
            source_id=note_data["source_id"],
            title=note_data["title"],
            content_md=note_data["content_md"],
            version=note_data.get("version", 1),
            parent_note_id=note_data.get("parent_note_id"),
            citations=note_data.get("citations", {}),
        )
        self.session.add(note)
        await self.session.flush()
        await self.session.refresh(note)
        return note

    async def update(self, note_id: UUID, user_id: UUID, **fields: Any) -> Note | None:
        """Update note fields in-place (does NOT create a new version row; callers
        that need versioning should use create() with parent_note_id set).
        """
        allowed = {"title", "content_md", "citations", "version", "parent_note_id"}
        values = {k: v for k, v in fields.items() if k in allowed and v is not None}
        values["updated_at"] = func.now()

        stmt = (
            update(Note)
            .where(Note.id == note_id, Note.user_id == user_id)
            .values(**values)
            .returning(Note)
        )
        result = await self.session.execute(stmt)
        row = result.scalar_one_or_none()
        if row:
            await self.session.refresh(row)
        return row

    async def get_version_chain(
        self,
        note_id: UUID,
        user_id: UUID,
        cursor: str | None = None,
        limit: int = 20,
    ) -> tuple[list[Note], dict[str, Any]]:
        """Traverse the parent_note_id chain starting from note_id.

        Builds the full version chain in-memory (notes table is typically small
        per source; recursive CTE is deferred until stabilization for simplicity).
        Returns notes ordered by version descending (newest first).
        """
        # Collect all notes for this source/user and find the chain
        root = await self.get_by_id(note_id, user_id)
        if root is None:
            return [], {
                "next_cursor": None,
                "prev_cursor": None,
                "limit": limit,
                "has_more": False,
            }

        # Walk the parent chain
        chain: list[Note] = [root]
        visited: set[UUID] = {root.id}
        current = root
        while current.parent_note_id is not None and current.parent_note_id not in visited:
            visited.add(current.parent_note_id)
            stmt = select(Note).where(Note.id == current.parent_note_id, Note.user_id == user_id)
            result = await self.session.execute(stmt)
            parent = result.scalar_one_or_none()
            if parent is None:
                break
            chain.append(parent)
            current = parent

        # Sort by version descending
        chain.sort(key=lambda n: n.version, reverse=True)

        # Apply cursor-based pagination on offset
        offset = 0
        if cursor:
            try:
                cursor_data = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
                offset = int(cursor_data.get("offset", 0))
            except Exception:
                pass

        page = chain[offset : offset + limit + 1]
        has_more = len(page) > limit
        if has_more:
            page = page[:limit]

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
        return page, pagination

    async def count_for_source(self, source_id: UUID, user_id: UUID) -> int:
        """Count notes for a source owned by user."""
        stmt = (
            select(func.count())
            .select_from(Note)
            .where(Note.source_id == source_id, Note.user_id == user_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar() or 0
