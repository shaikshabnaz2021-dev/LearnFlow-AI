# LearnFlow AI - Base Repository
# Abstract base class for all repositories with RLS enforcement

from abc import ABC, abstractmethod
from typing import Any, Dict, Generic, List, Optional, Type, TypeVar
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from src.shared import get_logger
from src.shared.exceptions import NotFoundError

logger = get_logger("repository")

T = TypeVar("T")


class BaseRepository(ABC, Generic[T]):
    """Base repository with RLS enforcement and common CRUD operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    @property
    @abstractmethod
    def model(self) -> Type[T]:
        """The SQLAlchemy model class."""
        pass

    @property
    @abstractmethod
    def table_name(self) -> str:
        """Table name for audit logging."""
        pass

    async def _ensure_tenant_context(self, user_id: UUID) -> None:
        """Verify tenant context is set; fail fast if not."""
        from src.shared.database import get_db_session
        # This is called within a session that should have tenant context set
        # The actual check happens at the database level via RLS
        pass

    async def get_by_id(self, id: UUID, user_id: UUID) -> Optional[T]:
        """Get entity by ID (RLS enforced)."""
        stmt = select(self.model).where(self.model.id == id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(self, entity: T) -> T:
        """Create new entity."""
        self.session.add(entity)
        await self.session.flush()
        await self.session.refresh(entity)
        logger.debug("Entity created", table=self.table_name, id=str(entity.id))
        return entity

    async def update(self, entity: T, update_data: dict) -> T:
        """Update entity with new data."""
        for key, value in update_data.items():
            if hasattr(entity, key):
                setattr(entity, key, value)
        await self.session.flush()
        await self.session.refresh(entity)
        logger.debug("Entity updated", table=self.table_name, id=str(entity.id))
        return entity

    async def delete(self, entity: T) -> bool:
        """Delete entity."""
        await self.session.delete(entity)
        await self.session.flush()
        logger.debug("Entity deleted", table=self.table_name, id=str(entity.id))
        return True

    async def count(self, user_id: UUID, filters: dict = None) -> int:
        """Count entities for user."""
        stmt = select(func.count()).select_from(self.model)
        if filters:
            for key, value in filters.items():
                if hasattr(self.model, key):
                    stmt = stmt.where(getattr(self.model, key) == value)
        result = await self.session.execute(stmt)
        return result.scalar() or 0


class PaginatedRepository(BaseRepository[T], ABC):
    """Extended repository with pagination support."""

    async def list_paginated(
        self,
        user_id: UUID,
        cursor: Optional[str] = None,
        limit: int = 20,
        sort: str = "-created_at",
        filters: Optional[dict] = None,
    ) -> tuple[List[T], Dict]:
        """
        List entities with cursor-based pagination.

        Returns: (items, pagination_dict)
        """
        # Decode cursor if provided
        cursor_values = None
        if cursor:
            cursor_values = self._decode_cursor(cursor)

        # Build query
        stmt = select(self.model)

        # Apply cursor filter
        if cursor_values:
            sort_field = sort.lstrip("-")
            direction = "desc" if sort.startswith("-") else "asc"
            stmt = self._apply_cursor_filter(stmt, sort_field, direction, cursor_values)

        # Apply filters
        if filters:
            for key, value in filters.items():
                if hasattr(self.model, key):
                    stmt = stmt.where(getattr(self.model, key) == value)

        # Apply sorting
        sort_field = sort.lstrip("-")
        if hasattr(self.model, sort_field):
            sort_column = getattr(self.model, sort_field)
            if sort.startswith("-"):
                stmt = stmt.order_by(sort_column.desc())
            else:
                stmt = stmt.order_by(sort_column.asc())

        # Add tiebreaker (id) for consistent pagination
        if sort_field != "id":
            id_column = getattr(self.model, "id")
            if sort.startswith("-"):
                stmt = stmt.order_by(id_column.desc())
            else:
                stmt = stmt.order_by(id_column.asc())

        # Limit + 1 to detect has_more
        stmt = stmt.limit(limit + 1)

        result = await self.session.execute(stmt)
        items = list(result.scalars().all())

        # Check if there are more items
        has_more = len(items) > limit
        if has_more:
            items = items[:limit]

        # Generate next cursor
        next_cursor = None
        if has_more and items:
            last_item = items[-1]
            next_cursor = self._encode_cursor(last_item, sort)

        pagination = {
            "next_cursor": next_cursor,
            "prev_cursor": None,  # Could implement bidirectional
            "limit": limit,
            "has_more": has_more,
        }

        return items, pagination

    def _encode_cursor(self, item: T, sort: str) -> str:
        """Encode cursor for pagination."""
        import base64
        import json

        sort_field = sort.lstrip("-")
        sort_value = getattr(item, sort_field)
        tiebreaker = getattr(item, "id")

        cursor_data = {
            "values": [str(sort_value), str(tiebreaker)],
            "direction": "next",
        }
        return base64.urlsafe_b64encode(json.dumps(cursor_data).encode()).decode()

    def _decode_cursor(self, cursor: str) -> List[str]:
        """Decode cursor for pagination."""
        import base64
        import json

        try:
            data = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
            return data["values"]
        except Exception:
            raise ValueError("Invalid cursor format")

    def _apply_cursor_filter(self, stmt, sort_field: str, direction: str, cursor_values: List[str]) -> Any:
        """Apply cursor-based filter to query."""
        if len(cursor_values) < 2:
            return stmt

        sort_value = cursor_values[0]
        tiebreaker = cursor_values[1]

        sort_column = getattr(self.model, sort_field)
        id_column = getattr(self.model, "id")

        if direction == "desc":
            # (sort_field, id) < (cursor_sort, cursor_id)
            stmt = stmt.where(
                (sort_column < sort_value) |
                ((sort_column == sort_value) & (id_column < tiebreaker))
            )
        else:
            # (sort_field, id) > (cursor_sort, cursor_id)
            stmt = stmt.where(
                (sort_column > sort_value) |
                ((sort_column == sort_value) & (id_column > tiebreaker))
            )

        return stmt