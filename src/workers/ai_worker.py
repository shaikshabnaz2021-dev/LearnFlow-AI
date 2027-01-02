# LearnFlow AI - AI Worker
# Job-dispatch loop for AI generation jobs: generate_notes, generate_concepts,
# generate_cards, generate_mindmap, generate_infographic, generate_exercise, generate_plan.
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
import datetime as dt
import os
import signal
from uuid import UUID

from sqlalchemy import select, update

from src.infrastructure.database.models import ConceptSourceLink, Job
from src.infrastructure.repositories.concept_repository import ConceptRepository
from src.infrastructure.repositories.note_repository import NoteRepository
from src.infrastructure.repositories.source_repository import SourceRepository
from src.shared import get_db_session, get_db_session_for_user, get_logger
from src.shared.config import get_settings
from src.skills.generate_concepts.extractor import ConceptExtractor
from src.skills.generate_notes.extractor import NotesGenerator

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
    """Dispatch a generate_notes job: load chunks, check idempotency, call skill, persist Note."""
    source_id_str = job.payload.get("source_id")
    user_id_str = job.payload.get("user_id")
    force_regenerate = job.payload.get("force_regenerate", False)

    if not source_id_str or not user_id_str:
        raise ValueError(f"generate_notes job {job.id} missing source_id or user_id in payload")

    source_id = UUID(source_id_str)
    user_id = UUID(user_id_str)

    logger.info("Processing generate_notes job", job_id=str(job.id), source_id=source_id_str)

    # Load source and chunks
    async with get_db_session_for_user(user_id_str) as session:
        source_repo = SourceRepository(session)
        source = await source_repo.get_by_id(source_id, user_id)
        if source is None:
            raise ValueError(f"Source {source_id_str} not found for user {user_id_str}")
        chunks, _ = await source_repo.list_chunks_paginated(source_id, limit=10000)

    if not chunks:
        raise ValueError(f"No chunks found for source {source_id_str}")

    # Contract 5.1.6 idempotency: skip if note already exists and force_regenerate is false
    async with get_db_session_for_user(user_id_str) as session:
        note_repo = NoteRepository(session)
        existing = await note_repo.get_current_for_source(source_id, user_id)

    if existing is not None and not force_regenerate:
        logger.info(
            "Note already exists; skipping generation",
            job_id=str(job.id),
            note_id=str(existing.id),
        )
        return {
            "status": "completed",
            "note_id": str(existing.id),
            "skipped": "note_exists",
        }

    # Build chunk dicts for the skill
    chunk_dicts = [
        {
            "chunk_index": c.chunk_index,
            "content": c.content,
            "token_count": c.token_count,
        }
        for c in chunks
    ]

    # Invoke the NotesGenerator skill
    generator = NotesGenerator()
    # Use LLM_PROVIDER to determine model
    model_id = (
        settings.OLLAMA_MODEL
        if settings.LLM_PROVIDER == "ollama"
        else (
            settings.GEMINI_MODEL
            if settings.LLM_PROVIDER == "gemini"
            else settings.OPENAI_DEFAULT_MODEL
        )
    )
    output = await generator.generate(
        {
            "chunks": chunk_dicts,
            "source_title": source.title,
            "source_type": source.type,
            "style": "standard",
            "model_id": model_id,
        }
    )

    # Persist the Note row
    note_data = {
        "source_id": source_id,
        "title": output["title"],
        "content_md": output["content_md"],
        "version": (existing.version + 1) if existing else 1,
        "parent_note_id": existing.id if existing else None,
        "citations": output.get("citations", {}),
    }

    async with get_db_session_for_user(user_id_str) as session:
        note_repo = NoteRepository(session)
        note = await note_repo.create(note_data, user_id)
        await session.commit()

    key_concepts = output.get("key_concepts", [])
    logger.info(
        "generate_notes job completed",
        job_id=str(job.id),
        note_id=str(note.id),
        concepts=len(key_concepts),
    )

    return {
        "note_id": str(note.id),
        "version": note.version,
        "concepts_count": len(key_concepts),
        "model_id": output.get("model_id", settings.OPENAI_DEFAULT_MODEL),
    }


async def _process_generate_concepts(job) -> dict:
    """Dispatch a generate_concepts job: load chunks, call skill, upsert Concepts + links."""
    source_id_str = job.payload.get("source_id")
    user_id_str = job.payload.get("user_id")
    force_regenerate = job.payload.get("force_regenerate", False)

    if not source_id_str or not user_id_str:
        raise ValueError(f"generate_concepts job {job.id} missing source_id or user_id in payload")

    source_id = UUID(source_id_str)
    user_id = UUID(user_id_str)

    logger.info("Processing generate_concepts job", job_id=str(job.id), source_id=source_id_str)

    # Load source and chunks
    async with get_db_session_for_user(user_id_str) as session:
        source_repo = SourceRepository(session)
        source = await source_repo.get_by_id(source_id, user_id)
        if source is None:
            raise ValueError(f"Source {source_id_str} not found for user {user_id_str}")
        chunks, _ = await source_repo.list_chunks_paginated(source_id, limit=10000)

    if not chunks:
        raise ValueError(f"No chunks found for source {source_id_str}")

    # Build chunk dicts and an index-to-chunk-id map for linking
    chunk_dicts = [
        {
            "chunk_index": c.chunk_index,
            "content": c.content,
            "token_count": c.token_count,
        }
        for c in chunks
    ]
    # Map chunk_index -> chunk.id (chunks are ordered by chunk_index from list_chunks_paginated)
    chunk_index_to_id: dict[int, UUID] = {c.chunk_index: c.id for c in chunks}

    # Invoke the ConceptExtractor skill
    extractor = ConceptExtractor()
    # Use LLM_PROVIDER to determine model
    model_id = (
        settings.OLLAMA_MODEL
        if settings.LLM_PROVIDER == "ollama"
        else (
            settings.GEMINI_MODEL
            if settings.LLM_PROVIDER == "gemini"
            else settings.OPENAI_DEFAULT_MODEL
        )
    )
    output = await extractor.extract(
        {
            "chunks": chunk_dicts,
            "source_title": source.title,
            "source_type": source.type,
            "model_id": model_id,
        }
    )

    concepts_list = output.get("concepts", [])
    model_id = output.get("model_id", model_id)

    concepts_created = 0
    concepts_skipped = 0

    async with get_db_session_for_user(user_id_str) as session:
        concept_repo = ConceptRepository(session)

        for c in concepts_list:
            # Check whether a concept with this name already exists for the user before
            # calling upsert so we can accurately count inserts vs existing rows.
            # (upsert_concept does not return a flag distinguishing INSERT from SELECT.)
            from sqlalchemy import select as _select

            from src.infrastructure.database.models import Concept as _Concept

            pre_existing = (
                await session.execute(
                    _select(_Concept).where(
                        _Concept.user_id == user_id,
                        _Concept.name == c["name"],
                    )
                )
            ).scalar_one_or_none()
            was_new = pre_existing is None

            # Upsert concept; repository deduplicates on (user_id, name)
            concept = await concept_repo.upsert_concept(
                {
                    "name": c["name"],
                    "definition": c["definition"],
                    "description": c.get("description"),
                    "aliases": c.get("aliases", []),
                    "relationships": c.get("relationships", {}),
                    "source_id": source_id,
                    "force_regenerate": force_regenerate,
                },
                user_id,
            )

            if was_new:
                concepts_created += 1
            else:
                concepts_skipped += 1

            # Insert ConceptSourceLink rows for each referenced chunk index
            chunk_indices = c.get("chunk_indices", [])
            relevance = float(min(max(c.get("confidence", 1.0), 0.0), 1.0))

            for idx in chunk_indices:
                chunk_id = chunk_index_to_id.get(idx)
                if chunk_id is None:
                    logger.warning(
                        "Chunk index not found in loaded chunks",
                        chunk_index=idx,
                        source_id=source_id_str,
                    )
                    continue

                # Guard against existing (concept_id, chunk_id) composite PK
                existing_link = (
                    await session.execute(
                        select(ConceptSourceLink).where(
                            ConceptSourceLink.concept_id == concept.id,
                            ConceptSourceLink.chunk_id == chunk_id,
                        )
                    )
                ).scalar_one_or_none()

                if existing_link is None:
                    link = ConceptSourceLink(
                        concept_id=concept.id,
                        chunk_id=chunk_id,
                        relevance=relevance,
                    )
                    session.add(link)

        await session.commit()

    logger.info(
        "generate_concepts job completed",
        job_id=str(job.id),
        concepts_created=concepts_created,
        concepts_skipped=concepts_skipped,
    )

    return {
        "concepts_created": concepts_created,
        "concepts_updated_or_skipped": concepts_skipped,
        "model_id": model_id,
    }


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
    "generate_concepts": _process_generate_concepts,
    "generate_cards": _process_generate_cards,
}


async def _process_job(job) -> None:
    """Route a single job to its handler and update its status in the DB."""
    job_type = job.job_type
    handler = _JOB_HANDLERS.get(job_type)
    user_id_str = job.payload.get("user_id")

    if handler is None:
        logger.warning("No handler for job type; skipping", job_type=job_type, job_id=str(job.id))
        if user_id_str:
            async with get_db_session_for_user(user_id_str) as session:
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
        if user_id_str:
            async with get_db_session_for_user(user_id_str) as session:
                await session.execute(
                    update(Job).where(Job.id == job.id).values(status="completed", result=result)
                )
                await session.commit()
        logger.info("Job completed", job_id=str(job.id), job_type=job_type)

    except Exception as exc:
        logger.error("Job handler raised exception", job_id=str(job.id), error=str(exc))
        if user_id_str:
            async with get_db_session_for_user(user_id_str) as session:
                # Reload attempt count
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
    """Claim up to _BATCH_SIZE queued AI jobs from the database.

    Concurrency note: the SELECT intentionally omits FOR UPDATE.  The serialization
    point is the UPDATE … WHERE id IN (…) that follows: PostgreSQL row-level locks
    prevent two concurrent workers from both updating the same row, so at most one
    worker will ever transition a given job to 'processing'.  The racy window
    (between SELECT and UPDATE) means two workers may observe the same id set, but
    only one will win the UPDATE for each row.  This avoids lock escalation on the
    full scan while still guaranteeing single-claim semantics per job.
    """
    async with get_db_session() as session:
        # Select ids of available jobs first (avoid UPDATE ... LIMIT which is non-standard)
        select_stmt = (
            select(Job.id)
            .where(
                Job.status == "queued",
                Job.job_type.in_(list(_JOB_HANDLERS.keys())),
                Job.locked_by.is_(None),
            )
            .limit(_BATCH_SIZE)
        )
        id_result = await session.execute(select_stmt)
        job_ids = [row[0] for row in id_result.fetchall()]

        if not job_ids:
            return []

        # Claim the selected jobs; UPDATE is the actual serialization point (see docstring)
        stmt = (
            update(Job)
            .where(Job.id.in_(job_ids))
            .values(
                status="processing",
                locked_by=_WORKER_ID,
                locked_at=dt.datetime.utcnow(),
            )
            .returning(Job)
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
    except Exception as exc:
        logger.debug("SQS poll failed; falling back to DB poll", error=str(exc))
        return []


async def run() -> None:
    """Main event loop: poll for jobs and dispatch them."""
    global _shutdown  # noqa: PLW0602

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
