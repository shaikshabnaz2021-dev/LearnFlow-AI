# LearnFlow AI - Job Repository
# Repository for async job management

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import select, func, update, and_
from sqlalchemy.ext.asyncio import AsyncSession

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

    async def get_by_id(self, job_id: UUID, user_id: UUID) -> Optional[Job]:
        """Get job by ID (RLS enforced)."""
        from src.infrastructure.database.models import Job
        stmt = select(Job).where(Job.id == job_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_idempotency_key(self, idempotency_key: str) -> Optional[Job]:
        """Get job by idempotency key."""
        stmt = select(Job).where(Job.idempotency_key == idempotency_key)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_latest_for_source(self, source_id: UUID) -> Optional[Job]:
        """Get latest job for a source."""
        from src.infrastructure.database.models import Job
        stmt = (
            select(Job)
            .where(Job.payload.contains({"source_id": str(source_id)}))
            .order_by(Job.created_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_queued_jobs(self, job_type: str = None, limit: int = 100) -> List[Job]:
        """Get queued jobs for processing."""
        stmt = select(Job).where(Job.status == "queued")
        if job_type:
            stmt = stmt.where(Job.job_type == job_type)
        stmt = stmt.order_by(Job.queued_at.asc()).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def claim_job(self, job_id: UUID, worker_id: str) -> Optional[Job]:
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
        result: Dict,
        status: str = "completed",
        error_message: Optional[str] = None,
    ) -> Optional[Job]:
        """Mark job as completed or failed."""
        values = {
            "status": status,
            "result": result,
            "completed_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }
        if error_message:
            values["error_message"] = error_message

        stmt = (
            update(Job)
            .where(Job.id == job_id)
            .values(**values)
            .returning(Job)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def increment_attempt(self, job_id: UUID) -> Optional[Job]:
        """Increment job attempt counter."""
        stmt = (
            update(Job)
            .where(Job.id == job_id)
            .values(attempt=Job.attempt + 1, updated_at=datetime.utcnow())
            .returning(Job)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def release_job(self, job_id: UUID) -> Optional[Job]:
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
        payload: Dict,
    ) -> None:
        """Create outbox event for reliable publishing."""
        from src.infrastructure.database.models import OutboxEvent
        event = OutboxEvent(
            job_id=job_id,
            event_type=event_type,
            payload=payload,
        )
        self.session.add(event)

    async def get_unsent_outbox_events(self, limit: int = 100) -> List[Any]:
        """Get unsent outbox events for relay."""
        from src.infrastructure.database.models import OutboxEvent
        stmt = (
            select(OutboxEvent)
            .where(OutboxEvent.sent == False)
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
        user_id: Optional[UUID] = None,
        payload: Optional[Dict] = None,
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