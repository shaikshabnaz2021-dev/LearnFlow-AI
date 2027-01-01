# LearnFlow AI - Job Repository
# Repository for async job management

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select, text, update

from src.infrastructure.database.models import Job, OutboxEvent, ProcessedEvent
from src.infrastructure.repositories.base import PaginatedRepository


class JobRepository(PaginatedRepository[Job]):
    """Repository for job operations with RLS enforcement."""

    def __init__(self, session):
        super().__init__(session)

    @property
    def model(self):
        from src.infrastructure.database.models import Job

        return Job

    @property
    def table_name(self) -> str:
        return "jobs"

    async def get_by_id(self, job_id: UUID, user_id: UUID) -> Job | None:
        """Get job by ID scoped to user (application-level tenant filter)."""
        from src.infrastructure.database.models import Job

        stmt = select(Job).where(Job.id == job_id, Job.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_idempotency_key(self, idempotency_key: str) -> Job | None:
        """Get job by idempotency key."""
        stmt = select(Job).where(Job.idempotency_key == idempotency_key)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_latest_for_source(self, source_id: UUID) -> Job | None:
        """Get latest job for a source using exact JSON path matching.

        Uses jsonb ->> 'source_id' for exact string matching instead of
        JSONB containment to prevent false matches when source_id appears
        in other JSON values (e.g., in a user_id field or nested structure).
        """
        from src.infrastructure.database.models import Job

        # Exact JSON path match: payload->>'source_id' = 'uuid-string'
        # This ensures we match only on the explicit source_id key, not
        # any occurrence of the same string value elsewhere in the JSON.
        stmt = (
            select(Job)
            .where(text("(payload->>'source_id')::text = :sid"))
            .bindparams(sid=str(source_id))
            .order_by(Job.created_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_queued_jobs(self, job_type: str | None = None, limit: int = 100) -> list[Job]:
        """Get queued jobs for processing."""
        stmt = select(Job).where(Job.status == "queued")
        if job_type:
            stmt = stmt.where(Job.job_type == job_type)
        stmt = stmt.order_by(Job.queued_at.asc()).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def claim_job(self, job_id: UUID, worker_id: str) -> Job | None:
        """Claim a job for processing (atomic)."""
        stmt = (
            update(Job)
            .where(
                Job.id == job_id,
                Job.status == "queued",
                Job.locked_by.is_(None),
            )
            .values(
                status="processing",
                locked_by=worker_id,
                locked_at=datetime.utcnow(),
                started_at=datetime.utcnow(),
            )
            .returning(Job)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def complete_job(
        self,
        job_id: UUID,
        result: dict[str, Any],
        status: str = "completed",
        error_message: str | None = None,
    ) -> Job | None:
        """Mark job as completed or failed."""
        values: dict[str, Any] = {
            "status": status,
            "result": result,
            "completed_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }
        if error_message:
            values["error_message"] = error_message

        stmt = update(Job).where(Job.id == job_id).values(**values).returning(Job)
        execute_result = await self.session.execute(stmt)
        return execute_result.scalar_one_or_none()

    async def increment_attempt(self, job_id: UUID) -> Job | None:
        """Increment job attempt counter."""
        stmt = (
            update(Job)
            .where(Job.id == job_id)
            .values(attempt=Job.attempt + 1, updated_at=datetime.utcnow())
            .returning(Job)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def release_job(self, job_id: UUID) -> Job | None:
        """Release a locked job back to queue."""
        stmt = (
            update(Job)
            .where(Job.id == job_id)
            .values(
                status="queued",
                locked_by=None,
                locked_at=None,
                updated_at=datetime.utcnow(),
            )
            .returning(Job)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_outbox_event(
        self,
        job_id: UUID,
        event_type: str,
        payload: dict,
    ) -> None:
        """Create outbox event for reliable publishing."""
        from src.infrastructure.database.models import OutboxEvent

        event = OutboxEvent(
            job_id=job_id,
            event_type=event_type,
            payload=payload,
        )
        self.session.add(event)

    async def get_unsent_outbox_events(self, limit: int = 100) -> list[Any]:
        """Get unsent outbox events for relay."""
        from src.infrastructure.database.models import OutboxEvent

        stmt = (
            select(OutboxEvent)
            .where(OutboxEvent.sent == False)  # noqa: E712
            .order_by(OutboxEvent.created_at.asc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def mark_outbox_sent(self, event_id: UUID) -> None:
        """Mark outbox event as sent."""
        stmt = (
            update(OutboxEvent)
            .where(OutboxEvent.id == event_id)
            .values(sent=True, sent_at=datetime.utcnow())
        )
        await self.session.execute(stmt)

    async def increment_outbox_attempts(self, event_id: UUID) -> None:
        """Increment outbox send attempts."""
        stmt = (
            update(OutboxEvent)
            .where(OutboxEvent.id == event_id)
            .values(send_attempts=OutboxEvent.send_attempts + 1)
        )
        await self.session.execute(stmt)

    async def is_event_processed(self, event_id: str, provider: str) -> bool:
        """Check if event has been processed (idempotency)."""
        stmt = select(ProcessedEvent).where(
            ProcessedEvent.event_id == event_id,
            ProcessedEvent.provider == provider,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def mark_event_processed(
        self,
        event_id: str,
        provider: str,
        event_type: str,
        user_id: UUID | None = None,
        payload: dict | None = None,
    ) -> None:
        """Mark event as processed."""
        event = ProcessedEvent(
            event_id=event_id,
            provider=provider,
            event_type=event_type,
            user_id=user_id,
            payload=payload,
        )
        self.session.add(event)
