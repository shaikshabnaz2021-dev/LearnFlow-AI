# LearnFlow AI - Ingest Worker
# Processes source import jobs: extract → chunk → embed
# After embed completes (source ready), enqueues AI generation jobs.

import asyncio
import datetime as dt
import os
import signal
from uuid import UUID

from sqlalchemy import select, update

from src.application.services.knowledge_service import KnowledgeService
from src.infrastructure.database.models import Embedding, Embedding768, Job, SourceChunk
from src.infrastructure.queue.sqs_client import SQSClient
from src.infrastructure.repositories.job_repository import JobRepository
from src.infrastructure.repositories.source_repository import SourceRepository
from src.shared import get_db_session, get_db_session_for_user, get_logger, settings
from src.shared.exceptions import ConflictError, ValidationError
from src.skills.chunk_text.extractor import TextChunker
from src.skills.embed_text.extractor import TextEmbedder
from src.skills.extract_pdf.extractor import PDFExtractor
from src.skills.extract_pdf.models import ExtractPDFInput
from src.skills.extract_text.extractor import TextExtractor
from src.skills.extract_web.extractor import WebExtractor
from src.skills.extract_youtube.extractor import YouTubeExtractor

logger = get_logger("ingest_worker")

# Ingest job types handled by this worker
_INGEST_JOB_TYPES = ("ingest_extract", "ingest_chunk", "ingest_embed")

# How long to sleep between polling cycles when no jobs are found
_IDLE_SLEEP_S = 5
# Maximum jobs to claim per polling cycle
_BATCH_SIZE = 10
# Worker ID for job locking
_WORKER_ID = f"ingest-worker-{os.getpid()}"

_shutdown = False


def _handle_signal(signum, _frame) -> None:  # type: ignore[type-arg]
    global _shutdown
    logger.info("Shutdown signal received", signal=signum)
    _shutdown = True


class IngestWorker:
    """Worker for processing source ingestion jobs."""

    def __init__(self):
        self.pdf_extractor = PDFExtractor()
        self.text_extractor = TextExtractor()
        self.youtube_extractor = YouTubeExtractor()
        self.chunker = TextChunker()
        self.embedder = TextEmbedder()

    async def process_job(self, job) -> dict:
        """Process an ingestion job."""
        logger.info("Processing ingest job", job_id=str(job.id), job_type=job.job_type)

        try:
            if job.job_type == "ingest_extract":
                return await self._process_extract(job)
            if job.job_type == "ingest_chunk":
                return await self._process_chunk(job)
            if job.job_type == "ingest_embed":
                return await self._process_embed(job)
            raise ValueError(f"Unknown job type: {job.job_type}")

        except Exception as e:
            logger.error("Job processing failed", job_id=str(job.id), error=str(e))
            raise

    async def _process_extract(self, job) -> dict:
        """Extract content from source (PDF, YouTube, text, etc.)."""
        payload = job.payload
        source_id = payload.get("source_id")
        source_type = payload.get("source_type")

        logger.info("Extracting content", source_id=source_id, type=source_type)

        # Get source from database
        async with get_db_session_for_user(str(job.user_id)) as session:
            source_repo = SourceRepository(session)
            source = await source_repo.get_by_id(UUID(source_id), job.user_id)

        if not source:
            raise ValueError(f"Source {source_id} not found")

        async with get_db_session_for_user(str(job.user_id)) as session:
            source_repo = SourceRepository(session)
            await source_repo.update_status(UUID(source_id), "extracting")
            await session.commit()

        # Extract based on source type
        extracted_chunks = []
        extraction_method = ""

        if source.type == "pdf":
            if not source.s3_bucket or not source.s3_key:
                raise ValueError(f"PDF source {source_id} is missing its S3 location")
            result = await self.pdf_extractor.extract(
                ExtractPDFInput(
                    file_path=source.s3_key,
                    s3_bucket=source.s3_bucket,
                    s3_key=source.s3_key,
                )
            )
            extracted_chunks = [chunk.model_dump() for chunk in result.chunks]
            extraction_method = result.extraction_method

        elif source.type == "youtube":
            result = await YouTubeExtractor().extract(
                {
                    "url": source.original_url,
                    "prefer_captions": True,
                }
            )
            extracted_chunks = result.get("chunks", [])
            extraction_method = result.get("extraction_method", "youtube-transcript-api")

        elif source.type == "web":
            result = await WebExtractor().extract({"url": source.original_url})
            extracted_chunks = result.get("chunks", [])
            extraction_method = result.get("extraction_method", "trafilatura")

        elif source.type in ["text", "markdown"]:
            # Get content from S3 or metadata
            content = ""
            if source.s3_key and source.s3_bucket:
                from src.infrastructure.storage.s3_client import get_s3_client

                s3_client = get_s3_client()
                content = (await s3_client.download_file(source.s3_bucket, source.s3_key)).decode(
                    "utf-8"
                )
            else:
                content = source.metadata.get("content", "")

            result = await TextExtractor().extract(
                {
                    "content": content,
                    "source_type": source.type,
                }
            )
            extracted_chunks = result.get("chunks", [])
            extraction_method = "text-extraction"

        else:
            raise ValueError(f"Unsupported source type: {source.type}")

        if not extracted_chunks:
            raise ValueError("No content extracted from source")

        logger.info("Extraction completed", source_id=source_id, chunks=len(extracted_chunks))

        # Chunk the extracted text
        all_chunks = []
        for chunk in extracted_chunks:
            chunk_result = await TextChunker().chunk(
                {
                    "text": chunk["content"],
                    "target_tokens": 500,
                    "overlap_ratio": 0.15,
                }
            )
            for chunk_data in chunk_result["chunks"]:
                all_chunks.append({**chunk_data, "chunk_index": len(all_chunks)})

        # Store chunks in database
        await self._store_chunks(source_id, job.user_id, all_chunks)

        # Update source with chunk count
        async with get_db_session_for_user(str(job.user_id)) as session:
            source_repo = SourceRepository(session)
            await source_repo.update_chunk_count(source_id, len(all_chunks))
            await source_repo.update_status(UUID(source_id), "embedding")
            await session.commit()

        logger.info("Extraction phase complete", source_id=source_id, chunks=len(all_chunks))

        return {
            "status": "success",
            "chunks_extracted": len(extracted_chunks),
            "chunks_after_chunking": len(all_chunks),
            "extraction_method": extraction_method,
        }

    async def _process_chunk(self, job) -> dict:
        """Chunk extracted text (if separate step)."""
        # This is now handled in _process_extract
        # But could be a separate step for very large documents
        return {"status": "success", "message": "Chunking handled in extract phase"}

    async def _process_embed(self, job) -> dict:
        """Generate embeddings for source chunks."""
        source_id = job.payload.get("source_id")

        logger.info("Generating embeddings", source_id=source_id)

        # Get chunks for source
        async with get_db_session_for_user(str(job.user_id)) as session:
            source_repo = SourceRepository(session)
            chunks, _ = await source_repo.list_chunks_paginated(UUID(source_id), limit=10000)

        if not chunks:
            raise ValueError(f"No chunks found for source {source_id}")

        # Prepare chunks for embedding
        chunks_data = []
        for chunk in chunks:
            chunks_data.append(
                {
                    "chunk_index": chunk.chunk_index,
                    "content": chunk.content,
                    "token_count": chunk.token_count,
                }
            )

        # Generate embeddings - use provider from settings
        provider = settings.EMBEDDING_PROVIDER
        if provider == "ollama":
            model_id = settings.OLLAMA_EMBED_MODEL
            dimensions = 768  # nomic-embed-text is 768 dims
        elif provider == "openai":
            model_id = settings.OPENAI_EMBEDDING_MODEL
            dimensions = settings.OPENAI_EMBEDDING_DIMENSIONS
        else:
            raise ValueError(f"Unknown embedding provider: {provider}")

        embed_result = await TextEmbedder().embed(
            {
                "chunks": chunks_data,
                "model_id": model_id,
                "dimensions": dimensions,
            }
        )

        embeddings = embed_result.get("embeddings", [])

        # Store embeddings
        await self._store_embeddings(source_id, job.user_id, embeddings, embed_result["model_id"])

        # Update source status to ready
        async with get_db_session_for_user(str(job.user_id)) as session:
            source_repo = SourceRepository(session)
            await source_repo.update_status(
                UUID(source_id), "ready", completed_at=dt.datetime.utcnow()
            )
            await session.commit()

        logger.info("Embedding completed", source_id=source_id, embeddings=len(embeddings))

        return {
            "status": "success",
            "embeddings_generated": len(embeddings),
            "model": embed_result.get("model_id"),
        }

    async def _store_chunks(self, source_id: UUID, user_id: UUID, chunks: list[dict]) -> None:
        """Store chunks in database (idempotent: delete-by-source before insert)."""
        async with get_db_session() as session:
            # Remove any existing chunks for this source to make retries idempotent
            from sqlalchemy import delete as sa_delete

            await session.execute(
                sa_delete(SourceChunk).where(
                    SourceChunk.source_id == source_id,
                    SourceChunk.user_id == user_id,
                )
            )
            for chunk_data in chunks:
                chunk = SourceChunk(
                    source_id=source_id,
                    user_id=user_id,
                    chunk_index=chunk_data["chunk_index"],
                    content=chunk_data["content"],
                    token_count=chunk_data["token_count"],
                    metadata=chunk_data.get("metadata", {}),
                )
                session.add(chunk)
            await session.commit()

    async def _store_embeddings(
        self,
        source_id: UUID,
        user_id: UUID,
        embeddings: list[dict],
        model_id: str,
    ) -> None:
        """Store embeddings in database."""
        async with get_db_session() as session:
            for emb_data in embeddings:
                # Get chunk by index
                result = await session.execute(
                    select(SourceChunk).where(
                        SourceChunk.source_id == source_id,
                        SourceChunk.chunk_index == emb_data["chunk_index"],
                    )
                )
                chunk = result.scalar_one_or_none()
                if not chunk:
                    logger.warning(
                        "Chunk not found for embedding", chunk_index=emb_data["chunk_index"]
                    )
                    continue

                dim = emb_data["dimension"]
                vec = emb_data["embedding"]
                if len(vec) != dim:
                    from src.shared.exceptions import ConfigurationError

                    raise ConfigurationError(
                        f"Embedding dimension mismatch: vector len {len(vec)} != stamped {dim}"
                    )
                if dim == 768:
                    from src.shared.exceptions import ConfigurationError

                    if emb_data["model_id"] != "nomic-embed-text":
                        raise ConfigurationError(
                            f"Only nomic-embed-text (768) may write embeddings_768, got {emb_data['model_id']}"
                        )
                    embedding = Embedding768(
                        chunk_id=chunk.id,
                        embedding=vec,
                        model_id=emb_data["model_id"],
                        dimension=dim,
                    )
                elif dim == 1536:
                    embedding = Embedding(
                        chunk_id=chunk.id,
                        embedding=vec,
                        model_id=emb_data["model_id"],
                        dimension=dim,
                    )
                else:
                    from src.shared.exceptions import ConfigurationError

                    raise ConfigurationError(
                        "Unsupported embedding dimension/store combination: "
                        f"model={emb_data['model_id']} dim={dim}"
                    )
                # Upsert semantics: embeddings.chunk_id has a UNIQUE constraint, so
                # delete any prior row for this chunk before inserting to avoid
                # UniqueViolationError on a retried embed job.
                from sqlalchemy import delete as sa_delete

                await session.execute(sa_delete(Embedding).where(Embedding.chunk_id == chunk.id))
                await session.execute(
                    sa_delete(Embedding768).where(Embedding768.chunk_id == chunk.id)
                )
                session.add(embedding)

                # Update chunk with embedding_id
                chunk.embedding_id = embedding.id

            await session.commit()


async def _poll_db() -> list:
    """Claim up to _BATCH_SIZE queued ingest jobs from the database atomically.

    Concurrency note: the SELECT intentionally omits FOR UPDATE.  The serialization
    point is the UPDATE … WHERE id IN (…) that follows: PostgreSQL row-level locks
    prevent two concurrent workers from both updating the same row, so at most one
    worker will ever transition a given job to 'processing'.  The racy window
    (between SELECT and UPDATE) means two workers may observe the same id set, but
    only one will win the UPDATE for each row.  This avoids lock escalation on the
    full scan while still guaranteeing single-claim semantics per job.
    """
    async with get_db_session() as session:
        # Select ids first to avoid UPDATE ... LIMIT which does not compile on PostgreSQL
        select_stmt = (
            select(Job.id)
            .where(
                Job.status == "queued",
                Job.job_type.in_(list(_INGEST_JOB_TYPES)),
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


async def _process_ingest_job(worker: IngestWorker, job) -> None:
    """Route a single ingest job, update status, and trigger AI enqueue on embed success."""
    try:
        result = await worker.process_job(job)

        async with get_db_session_for_user(str(job.user_id)) as session:
            await session.execute(
                update(Job).where(Job.id == job.id).values(status="completed", result=result)
            )
            await session.commit()

        logger.info("Ingest job completed", job_id=str(job.id), job_type=job.job_type)

        # After a successful ingest_embed, enqueue the AI generation follow-on jobs
        if job.job_type == "ingest_embed":
            await _enqueue_ai_generation(job)

    except Exception as exc:
        logger.error("Ingest job handler raised exception", job_id=str(job.id), error=str(exc))
        async with get_db_session_for_user(str(job.user_id)) as session:
            from sqlalchemy import select as sa_select

            from src.infrastructure.database.models import Source

            row = (
                await session.execute(sa_select(Job).where(Job.id == job.id))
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

            # When the job is permanently dead, mark the source 'failed' so that
            # retry_source_import can find it.  Other terminal states (queued for
            # retry) leave the source in its current status so the pipeline resumes.
            if new_status == "dead_letter":
                source_id_str = job.payload.get("source_id") if job.payload else None
                if source_id_str:
                    await session.execute(
                        update(Source)
                        .where(Source.id == UUID(source_id_str))
                        .values(status="failed", error_message=str(exc))
                    )

            await session.commit()


async def _enqueue_ai_generation(embed_job) -> None:
    """Enqueue generate_notes and generate_concepts after a source becomes ready."""
    source_id_str = embed_job.payload.get("source_id")
    user_id = embed_job.user_id

    if not source_id_str:
        logger.warning(
            "ingest_embed job missing source_id; cannot enqueue AI jobs",
            job_id=str(embed_job.id),
        )
        return

    source_id = UUID(source_id_str)

    for job_type_label, enqueue_fn_name in (
        ("generate_notes", "enqueue_notes_generation"),
        ("generate_concepts", "enqueue_concepts_generation"),
    ):
        try:
            async with get_db_session() as session:
                source_repo = SourceRepository(session)
                job_repo = JobRepository(session)
                sqs_client = SQSClient()
                svc = KnowledgeService(
                    session=session,
                    source_repo=source_repo,
                    job_repo=job_repo,
                    sqs_client=sqs_client,
                )
                enqueue_fn = getattr(svc, enqueue_fn_name)
                await enqueue_fn(source_id, user_id)
                logger.info(
                    "AI generation job enqueued after ingest",
                    job_type=job_type_label,
                    source_id=source_id_str,
                )
        except (ConflictError, ValidationError) as exc:
            # Duplicate in-flight job or source not ready — not a failure
            logger.info(
                "AI generation enqueue skipped (duplicate or state conflict)",
                job_type=job_type_label,
                source_id=source_id_str,
                reason=str(exc),
            )
        except Exception as exc:
            logger.warning(
                "AI generation enqueue failed; outbox relay will retry",
                job_type=job_type_label,
                source_id=source_id_str,
                error=str(exc),
            )


async def run() -> None:
    """Main event loop: poll for ingest jobs and dispatch them."""
    global _shutdown  # noqa: PLW0602

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    logger.info(
        "Ingest worker started",
        worker_id=_WORKER_ID,
        job_types=list(_INGEST_JOB_TYPES),
    )

    worker = IngestWorker()

    while not _shutdown:
        jobs = await _poll_db()

        if not jobs:
            logger.debug("No ingest jobs found; idling", sleep_s=_IDLE_SLEEP_S)
            await asyncio.sleep(_IDLE_SLEEP_S)
            continue

        logger.info("Claimed ingest jobs", count=len(jobs))
        for job in jobs:
            if _shutdown:
                break
            await _process_ingest_job(worker, job)

    logger.info("Ingest worker shut down cleanly")


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
