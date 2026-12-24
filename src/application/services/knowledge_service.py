# LearnFlow AI - Knowledge Service
# Orchestrates notes and concepts generation job enqueueing and source retry state machine

import time
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.models import Job, Source
from src.infrastructure.queue.sqs_client import SQSClient
from src.infrastructure.repositories.job_repository import JobRepository
from src.infrastructure.repositories.source_repository import SourceRepository
from src.shared import get_logger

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
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "type": "https://api.learnflow.ai/errors/resource-not-found",
                    "title": "Not Found",
                    "status": 404,
                    "detail": "Source not found.",
                    "error_code": "RESOURCE_NOT_FOUND",
                },
            )
        return source

    async def _get_active_job_for_source(self, source_id: UUID, job_type: str) -> Job | None:
        """Return an in-flight (queued or processing) job for a source and job type."""
        stmt = (
            select(Job)
            .where(
                Job.job_type == job_type,
                Job.payload.contains({"source_id": str(source_id)}),
                Job.status.in_(["queued", "processing"]),
            )
            .order_by(Job.created_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def enqueue_notes_generation(
        self, source_id: UUID, user_id: UUID, force: bool = False
    ) -> dict:
        """Enqueue a generate_notes job.

        Returns a dict with job_id, source_id, status, message.
        Raises 404 if source not found, 422 if not ready, 409 if already in-flight.
        """
        source = await self._get_source_or_404(source_id, user_id)

        # 422: source must be ready
        if source.status != "ready":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "type": "https://api.learnflow.ai/errors/state-conflict",
                    "title": "Unprocessable Entity",
                    "status": 422,
                    "detail": f"Source must be in 'ready' status before generating notes. "
                    f"Current status: {source.status}.",
                    "error_code": "STATE_CONFLICT",
                },
            )

        # 409: already queued or processing
        active = await self._get_active_job_for_source(source_id, "generate_notes")
        if active is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "type": "https://api.learnflow.ai/errors/state-conflict",
                    "title": "Conflict",
                    "status": 409,
                    "detail": "Note generation already in progress for this source.",
                    "error_code": "STATE_CONFLICT",
                },
            )

        idempotency_key = f"generate_notes:{source_id}:{int(time.time())}"
        payload = {
            "source_id": str(source_id),
            "user_id": str(user_id),
            "force_regenerate": force,
        }

        job = Job(
            user_id=user_id,
            job_type="generate_notes",
            status="queued",
            payload=payload,
            idempotency_key=idempotency_key,
        )
        self.session.add(job)
        await self.session.flush()
        await self.session.refresh(job)
        await self.session.commit()

        # Dispatch to SQS ai-queue
        try:
            await self.sqs_client.send_job("generate_notes", {**payload, "job_id": str(job.id)})
        except Exception as exc:
            logger.warning("SQS dispatch failed; outbox relay will re-enqueue", error=str(exc))

        logger.info("generate_notes job enqueued", job_id=str(job.id), source_id=str(source_id))
        return {
            "job_id": str(job.id),
            "source_id": str(source_id),
            "status": "queued",
            "message": "Note generation job enqueued",
        }

    async def enqueue_concepts_generation(
        self, source_id: UUID, user_id: UUID, force: bool = False
    ) -> dict:
        """Enqueue a generate_concepts job.

        Returns a dict with job_id, source_id, status, message.
        Raises 404 if source not found, 422 if not ready, 409 if already in-flight.
        """
        source = await self._get_source_or_404(source_id, user_id)

        if source.status != "ready":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "type": "https://api.learnflow.ai/errors/state-conflict",
                    "title": "Unprocessable Entity",
                    "status": 422,
                    "detail": f"Source must be in 'ready' status before generating concepts. "
                    f"Current status: {source.status}.",
                    "error_code": "STATE_CONFLICT",
                },
            )

        active = await self._get_active_job_for_source(source_id, "generate_concepts")
        if active is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "type": "https://api.learnflow.ai/errors/state-conflict",
                    "title": "Conflict",
                    "status": 409,
                    "detail": "Concept generation already in progress for this source.",
                    "error_code": "STATE_CONFLICT",
                },
            )

        idempotency_key = f"generate_concepts:{source_id}:{int(time.time())}"
        payload = {
            "source_id": str(source_id),
            "user_id": str(user_id),
            "force_regenerate": force,
        }

        job = Job(
            user_id=user_id,
            job_type="generate_concepts",
            status="queued",
            payload=payload,
            idempotency_key=idempotency_key,
        )
        self.session.add(job)
        await self.session.flush()
        await self.session.refresh(job)
        await self.session.commit()

        try:
            await self.sqs_client.send_job("generate_concepts", {**payload, "job_id": str(job.id)})
        except Exception as exc:
            logger.warning("SQS dispatch failed; outbox relay will re-enqueue", error=str(exc))

        logger.info("generate_concepts job enqueued", job_id=str(job.id), source_id=str(source_id))
        return {
            "job_id": str(job.id),
            "source_id": str(source_id),
            "status": "queued",
            "message": "Concept generation job enqueued",
        }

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
        source = await self._get_source_or_404(source_id, user_id)

        if source.status != "failed":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "type": "https://api.learnflow.ai/errors/state-conflict",
                    "title": "Conflict",
                    "status": 409,
                    "detail": f"Source import can only be retried when status is 'failed'. "
                    f"Current status: {source.status}.",
                    "error_code": "STATE_CONFLICT",
                },
            )

        # Find the latest ingest job for this source
        stmt = (
            select(Job)
            .where(
                Job.job_type == "ingest_extract",
                Job.user_id == user_id,
                Job.payload.contains({"source_id": str(source_id)}),
            )
            .order_by(Job.created_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        job = result.scalar_one_or_none()

        if job is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "type": "https://api.learnflow.ai/errors/resource-not-found",
                    "title": "Not Found",
                    "status": 404,
                    "detail": "No import job found for this source.",
                    "error_code": "RESOURCE_NOT_FOUND",
                },
            )

        # Check retryability
        job_status = job.status
        exhausted = job.attempt >= job.max_attempts

        if job_status not in ("failed", "dead_letter"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "type": "https://api.learnflow.ai/errors/state-conflict",
                    "title": "Conflict",
                    "status": 409,
                    "detail": f"Source import can only be retried when status is 'failed'. "
                    f"Current status: {source.status}.",
                    "error_code": "STATE_CONFLICT",
                },
            )

        if exhausted and not force:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "type": "https://api.learnflow.ai/errors/state-conflict",
                    "title": "Conflict",
                    "status": 409,
                    "detail": f"Max retry attempts reached ({job.max_attempts}). "
                    f"Set force=true to override.",
                    "error_code": "STATE_CONFLICT",
                },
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
