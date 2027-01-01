# LearnFlow AI - Knowledge Service
# Orchestrates notes and concepts generation job enqueueing and source retry state machine

import time
from uuid import UUID

from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.models import Job, Source
from src.infrastructure.queue.sqs_client import SQSClient
from src.infrastructure.repositories.job_repository import JobRepository
from src.infrastructure.repositories.source_repository import SourceRepository
from src.shared import get_logger
from src.shared.exceptions import (
    ConflictError,
    NotFoundError,
    QuotaExhaustedError,
    ValidationError,
)

logger = get_logger("knowledge_service")

# TODO: OD-8 — the worker-ai module (src/workers/ai_worker.py) is being created
# by the stabilization workflow. Jobs dispatched here are queued in SQS; the worker
# will dequeue and process them once the stabilization branch is merged.


class KnowledgeService:
    """Application-level service for Knowledge Engine job management."""

    def __init__(
        self,
        session: AsyncSession,
        source_repo: SourceRepository,
        job_repo: JobRepository,
        sqs_client: SQSClient,
    ) -> None:
        self.session = session
        self.source_repo = source_repo
        self.job_repo = job_repo
        self.sqs_client = sqs_client

    async def _get_source_or_404(self, source_id: UUID, user_id: UUID) -> Source:
        """Fetch source scoped to user; raise 404 if not found (no cross-tenant leak)."""
        source = await self.source_repo.get_by_id(source_id, user_id)
        if source is None or source.user_id != user_id:
            raise NotFoundError(resource_type="Source", resource_id=str(source_id))
        return source

    async def _get_source_locked(self, source_id: UUID, user_id: UUID) -> Source:
        """Fetch source with a row-level lock (SELECT ... FOR UPDATE).

        Serializes concurrent enqueue attempts for the same source: whichever
        transaction acquires the lock first proceeds through the active-job check
        and the Job INSERT; the second transaction waits, then sees the in-flight
        job and raises 409.
        """
        stmt = (
            select(Source)
            .where(Source.id == source_id, Source.user_id == user_id)
            .with_for_update()
        )
        result = await self.session.execute(stmt)
        source = result.scalar_one_or_none()
        if source is None:
            raise NotFoundError(resource_type="Source", resource_id=str(source_id))
        return source

    async def _check_ai_generation_quota(self, user_id: UUID, resource: str) -> None:
        """Check whether the user has remaining AI generation quota.

        TODO: Wire to plan limits table when quota enforcement infrastructure is
        implemented (Milestone 4). Until then this check always passes. The
        QuotaExhaustedError raised here maps to HTTP 403 via the global exception
        handler, satisfying contract §2.1 and §2.3 403 QUOTA_EXHAUSTED paths.
        """
        # Placeholder — replace with:
        #   quota_service = QuotaService(self.session)
        #   used, limit = await quota_service.get_daily_usage(user_id, resource)
        #   if used >= limit:
        #       raise QuotaExhaustedError(resource=resource, used=used, limit=limit)
        _ = (user_id, resource, QuotaExhaustedError)  # keep import reachable for linters

    async def _get_active_job_for_source(self, source_id: UUID, job_type: str) -> Job | None:
        """Return an in-flight (queued or processing) job for a source and job type.

        Uses exact JSON path matching on source_id to prevent false matches.
        """
        stmt = (
            select(Job)
            .where(
                Job.job_type == job_type,
                text("(payload->>'source_id')::text = :sid").bindparams(sid=str(source_id)),
                Job.status.in_(["queued", "processing"]),
            )
            .order_by(Job.created_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def _enqueue_generation_job(
        self,
        source: Source,
        job_type: str,
        user_id: UUID,
        force: bool,
        quota_resource: str,
        not_ready_message: str,
        conflict_message: str,
        success_message: str,
    ) -> dict:
        """Shared enqueue body for notes and concepts generation jobs.

        Called after the caller has acquired the source-row lock (via
        _get_source_locked), so the active-job SELECT and Job INSERT run
        inside the same serialized transaction.

        Raises:
          403 QuotaExhaustedError — quota exceeded (placeholder until M4).
          422 ValidationError     — source not in 'ready' status.
          409 ConflictError       — an in-flight job of this type already exists.

        """
        # 403: quota check (placeholder; raises QuotaExhaustedError when limit reached)
        await self._check_ai_generation_quota(user_id, quota_resource)

        # 422: source must be ready
        if source.status != "ready":
            raise ValidationError(
                message=not_ready_message.format(status=source.status),
                validation_errors=[
                    {
                        "field": "source.status",
                        "message": not_ready_message.format(status=source.status),
                        "code": "STATE_CONFLICT",
                    }
                ],
            )

        # 409: already queued or processing — check runs inside the lock
        active = await self._get_active_job_for_source(source.id, job_type)
        if active is not None:
            raise ConflictError(
                message=conflict_message,
                error_code="STATE_CONFLICT",
            )

        source_id = source.id
        idempotency_key = f"{job_type}:{source_id}:{int(time.time())}"
        payload = {
            "source_id": str(source_id),
            "user_id": str(user_id),
            "force_regenerate": force,
        }

        job = Job(
            user_id=user_id,
            job_type=job_type,
            status="queued",
            payload=payload,
            idempotency_key=idempotency_key,
        )
        self.session.add(job)
        await self.session.flush()
        await self.session.refresh(job)
        await self.session.commit()

        # Dispatch to SQS ai-queue (tolerant — outbox relay recovers on failure)
        try:
            await self.sqs_client.send_job(job_type, {**payload, "job_id": str(job.id)})
        except Exception as exc:
            logger.warning("SQS dispatch failed; outbox relay will re-enqueue", error=str(exc))

        logger.info(f"{job_type} job enqueued", job_id=str(job.id), source_id=str(source_id))
        return {
            "job_id": str(job.id),
            "source_id": str(source_id),
            "status": "queued",
            "message": success_message,
        }

    async def enqueue_notes_generation(
        self, source_id: UUID, user_id: UUID, force: bool = False
    ) -> dict:
        """Enqueue a generate_notes job.

        Returns a dict with job_id, source_id, status, message.
        Raises 404 if source not found, 403 if quota exhausted, 422 if not ready,
        409 if already in-flight.
        """
        source = await self._get_source_locked(source_id, user_id)
        return await self._enqueue_generation_job(
            source=source,
            job_type="generate_notes",
            user_id=user_id,
            force=force,
            quota_resource="notes",
            not_ready_message=(
                "Source must be in 'ready' status before generating notes. "
                "Current status: {status}."
            ),
            conflict_message="Note generation already in progress for this source.",
            success_message="Note generation job enqueued",
        )

    async def enqueue_concepts_generation(
        self, source_id: UUID, user_id: UUID, force: bool = False
    ) -> dict:
        """Enqueue a generate_concepts job.

        Returns a dict with job_id, source_id, status, message.
        Raises 404 if source not found, 403 if quota exhausted, 422 if not ready,
        409 if already in-flight.
        """
        source = await self._get_source_locked(source_id, user_id)
        return await self._enqueue_generation_job(
            source=source,
            job_type="generate_concepts",
            user_id=user_id,
            force=force,
            quota_resource="concepts",
            not_ready_message=(
                "Source must be in 'ready' status before generating concepts. "
                "Current status: {status}."
            ),
            conflict_message="Concept generation already in progress for this source.",
            success_message="Concept generation job enqueued",
        )

    async def retry_source_import(
        self, source_id: UUID, user_id: UUID, force: bool = False
    ) -> dict:
        """Retry a failed source import job.

        State machine per contract §4:
          failed + attempt < max_attempts          → queued (normal retry)
          failed + attempt >= max_attempts + force → queued, attempt reset to 0
          failed + attempt >= max_attempts + !force → 409
          queued/processing/completed/dead_letter + !force → 409
          dead_letter + force                      → queued, attempt reset to 0
        """
        source = await self._get_source_locked(source_id, user_id)

        if source.status not in ("failed", "dead_letter"):
            raise ConflictError(
                message=(
                    f"Source import can only be retried when status is 'failed' or 'dead_letter'. "
                    f"Current status: {source.status}."
                ),
                error_code="STATE_CONFLICT",
            )

        # Find the latest ingest job for this source
        stmt = (
            select(Job)
            .where(
                Job.job_type == "ingest_extract",
                Job.user_id == user_id,
                text("(payload->>'source_id')::text = :sid").bindparams(sid=str(source_id)),
            )
            .order_by(Job.created_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        job = result.scalar_one_or_none()

        if job is None:
            raise NotFoundError(
                resource_type="Import job",
                resource_id=str(source_id),
            )

        # Check retryability
        job_status = job.status
        exhausted = job.attempt >= job.max_attempts

        if job_status not in ("failed", "dead_letter"):
            raise ConflictError(
                message=f"Job is not in a retryable state. Current job status: {job_status}.",
                error_code="STATE_CONFLICT",
            )

        if exhausted and not force:
            raise ConflictError(
                message=(
                    f"Max retry attempts reached ({job.max_attempts}). Set force=true to override."
                ),
                error_code="STATE_CONFLICT",
            )

        # Update job and source atomically
        job_values: dict = {
            "status": "queued",
            "locked_by": None,
            "locked_at": None,
            "error_message": None,
        }
        if force:
            job_values["attempt"] = 0

        await self.session.execute(
            update(Job).where(Job.id == job.id, Job.user_id == user_id).values(**job_values)
        )

        await self.session.execute(
            update(Source)
            .where(Source.id == source_id, Source.user_id == user_id)
            .values(status="queued", error_message=None)
        )

        await self.session.commit()

        logger.info(
            "Source import retry enqueued",
            job_id=str(job.id),
            source_id=str(source_id),
            force=force,
        )
        return {
            "id": str(source_id),
            "job_id": str(job.id),
            "status": "queued",
            "message": "Source import retry enqueued",
        }
