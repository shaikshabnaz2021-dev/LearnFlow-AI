# LearnFlow AI - Plan Repository
# Repository for Study Coach data with RLS enforcement

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import selectinload

from src.infrastructure.database.models import FocusSession, PlanItem, StudyPlan
from src.infrastructure.repositories.base import PaginatedRepository


class StudyPlanRepository(PaginatedRepository):
    """Repository for study plan operations with RLS enforcement."""

    def __init__(self, session):
        super().__init__(session)

    @property
    def model(self):
        from src.infrastructure.database.models import StudyPlan

        return StudyPlan

    @property
    def table_name(self) -> str:
        return "study_plans"

    async def get_by_id(self, plan_id: UUID, user_id: UUID) -> Any | None:
        stmt = select(StudyPlan).where(StudyPlan.id == plan_id, StudyPlan.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_with_items(self, plan_id: UUID, user_id: UUID) -> Any | None:
        stmt = (
            select(StudyPlan).where(StudyPlan.id == plan_id).options(selectinload(StudyPlan.items))
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_active(self, user_id: UUID) -> list[Any]:
        stmt = (
            select(StudyPlan)
            .where(
                StudyPlan.user_id == user_id,
                StudyPlan.status == "active",
            )
            .order_by(StudyPlan.start_date.asc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update_status(self, plan_id: UUID, user_id: UUID, status: str) -> Any | None:
        stmt = (
            update(StudyPlan)
            .where(StudyPlan.id == plan_id, StudyPlan.user_id == user_id)
            .values(status=status, updated_at=datetime.utcnow())
            .returning(StudyPlan)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()


class PlanItemRepository(PaginatedRepository):
    """Repository for plan item operations with RLS enforcement."""

    def __init__(self, session):
        super().__init__(session)

    @property
    def model(self):
        from src.infrastructure.database.models import PlanItem

        return PlanItem

    @property
    def table_name(self) -> str:
        return "plan_items"

    async def get_by_id(self, item_id: UUID, user_id: UUID) -> Any | None:
        stmt = select(PlanItem).where(PlanItem.id == item_id, PlanItem.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_plan(self, plan_id: UUID, user_id: UUID) -> list[Any]:
        stmt = (
            select(PlanItem)
            .where(
                PlanItem.plan_id == plan_id,
                PlanItem.user_id == user_id,
            )
            .order_by(PlanItem.scheduled_start.asc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_due_today(self, user_id: UUID) -> list[Any]:
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today_start.replace(hour=23, minute=59, second=59)
        stmt = (
            select(PlanItem)
            .where(
                PlanItem.user_id == user_id,
                PlanItem.scheduled_start >= today_start,
                PlanItem.scheduled_end <= today_end,
            )
            .order_by(PlanItem.scheduled_start.asc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update_status(
        self,
        item_id: UUID,
        user_id: UUID,
        status: str,
        actual_session_id: UUID | None = None,
    ) -> Any | None:
        values = {"status": status, "updated_at": datetime.utcnow()}
        if actual_session_id:
            values["actual_session_id"] = actual_session_id

        stmt = (
            update(PlanItem)
            .where(PlanItem.id == item_id, PlanItem.user_id == user_id)
            .values(**values)
            .returning(PlanItem)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def reschedule_items(
        self,
        user_id: UUID,
        item_ids: list[UUID],
        new_start_times: dict[UUID, datetime],
    ) -> int:
        """Reschedule multiple items."""
        count = 0
        for item_id in item_ids:
            if item_id in new_start_times:
                new_start = new_start_times[item_id]
                # Calculate new end based on original duration
                stmt = (
                    update(PlanItem)
                    .where(PlanItem.id == item_id, PlanItem.user_id == user_id)
                    .values(
                        scheduled_start=new_start,
                        scheduled_end=new_start
                        + (PlanItem.scheduled_end - PlanItem.scheduled_start),
                        status="rescheduled",
                        updated_at=datetime.utcnow(),
                    )
                )
                await self.session.execute(stmt)
                count += 1
        return count


class FocusSessionRepository(PaginatedRepository):
    """Repository for focus session operations with RLS enforcement."""

    def __init__(self, session):
        super().__init__(session)

    @property
    def model(self):
        from src.infrastructure.database.models import FocusSession

        return FocusSession

    @property
    def table_name(self) -> str:
        return "focus_sessions"

    async def get_by_id(self, session_id: UUID, user_id: UUID) -> Any | None:
        stmt = select(FocusSession).where(
            FocusSession.id == session_id, FocusSession.user_id == user_id
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_session(
        self,
        user_id: UUID,
        plan_item_id: UUID | None = None,
        concept_id: UUID | None = None,
        planned_duration_minutes: int | None = None,
        session_type: str = "free",
    ) -> Any:
        session = FocusSession(
            user_id=user_id,
            plan_item_id=plan_item_id,
            concept_id=concept_id,
            started_at=datetime.utcnow(),
            planned_duration_minutes=planned_duration_minutes,
            session_type=session_type,
        )
        self.session.add(session)
        await self.session.flush()
        return session

    async def end_session(
        self,
        session_id: UUID,
        user_id: UUID,
        metrics: dict | None = None,
    ) -> Any | None:
        from sqlalchemy import update

        # Fetch the session first so we can compute actual duration
        fetch_stmt = select(FocusSession).where(
            FocusSession.id == session_id, FocusSession.user_id == user_id
        )
        fetch_result = await self.session.execute(fetch_stmt)
        fs = fetch_result.scalar_one_or_none()
        if fs is None:
            return None

        ended = datetime.utcnow()
        actual_minutes = round((ended - fs.started_at).total_seconds() / 60)

        stmt = (
            update(FocusSession)
            .where(FocusSession.id == session_id, FocusSession.user_id == user_id)
            .values(
                ended_at=ended,
                actual_duration_minutes=actual_minutes,
                metrics=metrics or {},
                updated_at=ended,
            )
            .returning(FocusSession)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_user(
        self,
        user_id: UUID,
        limit: int = 50,
        cursor: str | None = None,
    ) -> tuple[list[Any], dict]:
        return await self.list_paginated(
            user_id=user_id,
            cursor=cursor,
            limit=limit,
            sort="-started_at",
        )

    async def get_today_stats(self, user_id: UUID) -> dict:
        """Return session and minute counts for today and this ISO week.

        All integer fields return 0 (not None) when empty.
        """
        from sqlalchemy import text

        stmt = text(
            """
            SELECT
                COUNT(*) FILTER (
                    WHERE started_at >= DATE_TRUNC('day', now() AT TIME ZONE 'UTC')
                ) AS sessions_today,
                COALESCE(SUM(actual_duration_minutes) FILTER (
                    WHERE started_at >= DATE_TRUNC('day', now() AT TIME ZONE 'UTC')
                ), 0) AS minutes_today,
                COUNT(*) FILTER (
                    WHERE started_at >= DATE_TRUNC('week', now() AT TIME ZONE 'UTC')
                ) AS sessions_this_week,
                COALESCE(SUM(actual_duration_minutes) FILTER (
                    WHERE started_at >= DATE_TRUNC('week', now() AT TIME ZONE 'UTC')
                ), 0) AS minutes_this_week,
                MAX(started_at) AS last_session_at
            FROM focus_sessions
            WHERE user_id = :uid
            """
        )
        result = await self.session.execute(stmt, {"uid": user_id})
        row = result.one()
        return {
            "sessions_today": int(row[0] or 0),
            "minutes_today": int(row[1] or 0),
            "sessions_this_week": int(row[2] or 0),
            "minutes_this_week": int(row[3] or 0),
            "last_session_at": row[4],  # datetime | None
        }

    async def get_session_stats(self, user_id: UUID, days: int = 30) -> dict:
        from datetime import timedelta

        since = datetime.utcnow() - timedelta(days=days)
        stmt = select(
            func.count().label("total_sessions"),
            func.sum(FocusSession.actual_duration_minutes).label("total_minutes"),
            func.avg(FocusSession.actual_duration_minutes).label("avg_minutes"),
        ).where(
            FocusSession.user_id == user_id,
            FocusSession.started_at >= since,
        )
        result = await self.session.execute(stmt)
        row = result.one()
        return {
            "total_sessions": row.total_sessions or 0,
            "total_minutes": row.total_minutes or 0,
            "avg_minutes": float(row.avg_minutes) if row.avg_minutes else 0,
        }
