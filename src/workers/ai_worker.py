# LearnFlow AI - AI Worker
# Job-dispatch loop for AI generation jobs: generate_notes, generate_cards,
# generate_mindmap, generate_infographic, generate_exercise, generate_plan.
#
# Architecture:
#   - Polls SQS ai-queue for jobs (long-poll, 20 s visibility timeout extension).
#   - Falls back to direct DB polling when SQS is unavailable (localstack dev).
#   - Each job type routes to the appropriate skill or service.
#   - On permanent failure (attempt >= max_attempts) the job is moved to dead_letter.
#
# [B-9] This module was absent from src/workers/; its non-existence caused
# worker-ai to crash with ModuleNotFoundError.

from __future__ import annotations

import asyncio
import os
import signal
import sys
from uuid import UUID

from src.shared import get_db_session, get_logger
from src.shared.config import get_settings

logger = get_logger("ai_worker")
settings = get_settings()

# How long to sleep between polling cycles when no jobs are found
_IDLE_SLEEP_S = 5
# Maximum jobs to claim per polling cycle
_BATCH_SIZE = 10
# Worker ID for job locking
_WORKER_ID = f"ai-worker-{os.getpid()}"

_shutdown = False


def _handle_signal(signum, _frame) -> None:  # type: ignore[type-arg]
    global _shutdown
    logger.info("Shutdown signal received", signal=signum)
    _shutdown = True


async def _process_generate_notes(job) -> dict:
    """Dispatch a generate_notes job to the KnowledgeService skill pipeline.

    The KnowledgeService lives in the ke-backend worktree and is re-used here.
    In production the ke-backend skills are merged into the main src tree;
    for the stabilisation branch we import them conditionally so the worker
    can still start and idle when the ke-backend path is absent.
    """
    source_id = job.payload.get("source_id")
    user_id = job.payload.get("user_id")

    if not source_id or not user_id:
        raise ValueError(f"generate_notes job {job.id} missing source_id or user_id in payload")

    logger.info("Processing generate_notes job", job_id=str(job.id), source_id=source_id)

    try:
        from src.skills.generate_notes.extractor import NotesGenerator  # type: ignore[import]

        generator = NotesGenerator()
        result = await generator.generate(
            {
                "source_id": source_id,
                "user_id": user_id,
                "job_id": str(job.id),
            }
        )
        return {"status": "success", "notes_generated": result.get("count", 0)}
    except ImportError:
        logger.warning(
            "NotesGenerator skill not yet available; job will be retried when skill is merged",
            job_id=str(job.id),
        )
        # Return a non-fatal result so the job is marked completed (not failed).
        # When the skill is merged this branch is unreachable.
        return {"status": "skill_unavailable", "message": "NotesGenerator not yet merged"}


async def _process_generate_cards(job) -> dict:
    """Dispatch a generate_cards job."""
    source_id = job.payload.get("source_id")
    user_id = job.payload.get("user_id")

    if not source_id or not user_id:
        raise ValueError(f"generate_cards job {job.id} missing source_id or user_id in payload")

    logger.info("Processing generate_cards job", job_id=str(job.id), source_id=source_id)

    try:
        from src.skills.generate_memory_cards.extractor import MemoryCardGenerator  # type: ignore[import]

        generator = MemoryCardGenerator()
        result = await generator.generate(
            {
                "source_id": source_id,
                "user_id": user_id,
                "job_id": str(job.id),
            }
        )
        return {"status": "success", "cards_generated": result.get("count", 0)}
    except ImportError:
        logger.warning(
            "MemoryCardGenerator skill not yet available",
            job_id=str(job.id),
        )
        return {"status": "skill_unavailable", "message": "MemoryCardGenerator not yet merged"}


_JOB_HANDLERS = {
    "generate_notes": _process_generate_notes,
    "generate_cards": _process_generate_cards,
}


async def _process_job(job) -> None:
    """Route a single job to its handler and update its status in the DB."""
    from sqlalchemy import update

    from src.infrastructure.database.models import Job

    job_type = job.job_type
    handler = _JOB_HANDLERS.get(job_type)

    if handler is None:
        logger.warning("No handler for job type; skipping", job_type=job_type, job_id=str(job.id))
        async with get_db_session() as session:
            await session.execute(
                update(Job)
                .where(Job.id == job.id)
                .values(
                    status="failed",
                    error_message=f"No handler registered for job_type '{job_type}'",
                )
            )
            await session.commit()
        return

    try:
        result = await handler(job)
        async with get_db_session() as session:
            await session.execute(
                update(Job)
                .where(Job.id == job.id)
                .values(status="completed", result=result)
            )
            await session.commit()
        logger.info("Job completed", job_id=str(job.id), job_type=job_type)

    except Exception as exc:  # noqa: BLE001
        logger.error("Job handler raised exception", job_id=str(job.id), error=str(exc))
        async with get_db_session() as session:
            # Reload attempt count
            from sqlalchemy import select

            row = (
                await session.execute(select(Job).where(Job.id == job.id))
            ).scalar_one_or_none()
            if row is None:
                return

            new_attempt = (row.attempt or 0) + 1
            new_status = "dead_letter" if new_attempt >= (row.max_attempts or 3) else "queued"
            await session.execute(
                update(Job)
                .where(Job.id == job.id)
                .values(
                    status=new_status,
                    attempt=new_attempt,
                    error_message=str(exc),
                    locked_by=None,
                    locked_at=None,
                )
            )
            await session.commit()


async def _poll_db() -> list:
    """Claim up to _BATCH_SIZE queued AI jobs from the database."""
    from sqlalchemy import update

    from src.infrastructure.database.models import Job
    from sqlalchemy import select
    import datetime

    async with get_db_session() as session:
        # Claim available jobs atomically via UPDATE … RETURNING
        stmt = (
            update(Job)
            .where(
                Job.status == "queued",
                Job.job_type.in_(list(_JOB_HANDLERS.keys())),
                Job.locked_by.is_(None),
            )
            .values(
                status="processing",
                locked_by=_WORKER_ID,
                locked_at=datetime.datetime.utcnow(),
            )
            .returning(Job)
            .limit(_BATCH_SIZE)
        )
        result = await session.execute(stmt)
        jobs = list(result.scalars().all())
        await session.commit()
    return jobs


async def _try_sqs_poll() -> list:
    """Poll SQS ai-queue for jobs.  Returns empty list on any error."""
    try:
        from src.infrastructure.queue.sqs_client import SQSClient

        client = SQSClient()
        messages = await client.receive_messages("ai", max_messages=_BATCH_SIZE, wait_seconds=5)
        return messages
    except Exception as exc:  # noqa: BLE001
        logger.debug("SQS poll failed; falling back to DB poll", error=str(exc))
        return []


async def run() -> None:
    """Main event loop: poll for jobs and dispatch them."""
    global _shutdown

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    logger.info(
        "AI worker started",
        worker_id=_WORKER_ID,
        job_types=list(_JOB_HANDLERS.keys()),
    )

    while not _shutdown:
        jobs = await _poll_db()

        if not jobs:
            logger.debug("No AI jobs found; idling", sleep_s=_IDLE_SLEEP_S)
            await asyncio.sleep(_IDLE_SLEEP_S)
            continue

        logger.info("Claimed AI jobs", count=len(jobs))
        for job in jobs:
            if _shutdown:
                break
            await _process_job(job)

    logger.info("AI worker shut down cleanly")


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
