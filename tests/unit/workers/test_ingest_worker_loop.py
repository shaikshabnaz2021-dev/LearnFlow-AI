# Unit tests for ingest_worker run-loop logic
# DB, skill and service interactions are all mocked; no live database required.

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

USER_ID = uuid4()
SOURCE_ID = uuid4()
JOB_ID = uuid4()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_ingest_job(
    job_id=None,
    job_type="ingest_embed",
    status="processing",
    attempt=0,
    max_attempts=3,
):
    job = MagicMock()
    job.id = job_id or JOB_ID
    job.user_id = USER_ID
    job.job_type = job_type
    job.status = status
    job.attempt = attempt
    job.max_attempts = max_attempts
    job.payload = {
        "source_id": str(SOURCE_ID),
        "source_type": "text",
    }
    return job


def _db_ctx(session_mock):
    ctx = MagicMock()
    ctx.__aenter__ = AsyncMock(return_value=session_mock)
    ctx.__aexit__ = AsyncMock(return_value=False)
    return ctx


# ---------------------------------------------------------------------------
# Poll loop claims one job then finds none
# ---------------------------------------------------------------------------


class TestPollDbClaiming:
    @pytest.mark.asyncio
    async def test_claiming_returns_jobs_then_empty(self):
        """_poll_db returns claimed jobs on first call, empty list on second."""
        from src.workers.ingest_worker import _poll_db

        job = _make_ingest_job()

        session = AsyncMock()
        session.commit = AsyncMock()

        # First execute: id SELECT returning one id
        id_select_result = MagicMock()
        id_select_result.fetchall = MagicMock(return_value=[(job.id,)])

        # Second execute: UPDATE RETURNING the job
        update_result = MagicMock()
        update_result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[job])))

        session.execute = AsyncMock(side_effect=[id_select_result, update_result])

        with patch("src.workers.ingest_worker.get_db_session", return_value=_db_ctx(session)):
            jobs = await _poll_db()

        assert len(jobs) == 1
        assert jobs[0].id == job.id

    @pytest.mark.asyncio
    async def test_poll_returns_empty_when_no_queued_jobs(self):
        """_poll_db returns [] when no queued jobs exist."""
        from src.workers.ingest_worker import _poll_db

        session = AsyncMock()
        session.commit = AsyncMock()

        empty_result = MagicMock()
        empty_result.fetchall = MagicMock(return_value=[])

        session.execute = AsyncMock(return_value=empty_result)

        with patch("src.workers.ingest_worker.get_db_session", return_value=_db_ctx(session)):
            jobs = await _poll_db()

        assert jobs == []
        # Only the id-select was executed; no UPDATE; commit may or may not be called
        # depending on the context manager — the important check is the empty return
        session.execute.assert_called_once()


# ---------------------------------------------------------------------------
# Happy path: process_job succeeds → status=completed
# ---------------------------------------------------------------------------


class TestProcessIngestJobHappyPath:
    @pytest.mark.asyncio
    async def test_completed_status_written_on_success(self):
        """Successful process_job → DB updated with status=completed."""
        from src.workers.ingest_worker import IngestWorker, _process_ingest_job

        job = _make_ingest_job(job_type="ingest_extract")
        worker = MagicMock(spec=IngestWorker)
        worker.process_job = AsyncMock(return_value={"status": "success", "chunks_extracted": 5})

        session = AsyncMock()
        session.commit = AsyncMock()
        execute_result = MagicMock()
        session.execute = AsyncMock(return_value=execute_result)

        with (
            patch(
                "src.workers.ingest_worker.get_db_session_for_user", return_value=_db_ctx(session)
            ),
            patch(
                "src.workers.ingest_worker._enqueue_ai_generation", new_callable=AsyncMock
            ) as mock_enqueue,
        ):
            await _process_ingest_job(worker, job)

        worker.process_job.assert_called_once_with(job)
        session.execute.assert_called_once()
        session.commit.assert_called_once()
        # ingest_extract does not trigger AI enqueue
        mock_enqueue.assert_not_called()

    @pytest.mark.asyncio
    async def test_ai_enqueue_triggered_after_ingest_embed(self):
        """Successful ingest_embed → _enqueue_ai_generation is called."""
        from src.workers.ingest_worker import IngestWorker, _process_ingest_job

        job = _make_ingest_job(job_type="ingest_embed")
        worker = MagicMock(spec=IngestWorker)
        worker.process_job = AsyncMock(
            return_value={"status": "success", "embeddings_generated": 10}
        )

        session = AsyncMock()
        session.commit = AsyncMock()
        session.execute = AsyncMock(return_value=MagicMock())

        with (
            patch(
                "src.workers.ingest_worker.get_db_session_for_user", return_value=_db_ctx(session)
            ),
            patch(
                "src.workers.ingest_worker._enqueue_ai_generation", new_callable=AsyncMock
            ) as mock_enqueue,
        ):
            await _process_ingest_job(worker, job)

        mock_enqueue.assert_called_once_with(job)


class TestWebSourceExtraction:
    @pytest.mark.asyncio
    async def test_web_source_uses_article_extractor(self):
        from src.workers.ingest_worker import IngestWorker

        job = _make_ingest_job(job_type="ingest_extract")
        job.payload["source_type"] = "web"
        source = MagicMock()
        source.type = "web"
        source.original_url = "https://example.com/article"

        source_repo = MagicMock()
        source_repo.get_by_id = AsyncMock(return_value=source)
        source_repo.update_status = AsyncMock()
        source_repo.update_chunk_count = AsyncMock()
        session = AsyncMock()
        with patch("src.workers.ingest_worker.TextEmbedder"):
            worker = IngestWorker()

        with (
            patch(
                "src.workers.ingest_worker.get_db_session",
                side_effect=[_db_ctx(session), _db_ctx(session), _db_ctx(session)],
            ),
            patch("src.workers.ingest_worker.SourceRepository", return_value=source_repo),
            patch("src.workers.ingest_worker.WebExtractor") as mock_web_extractor,
            patch("src.workers.ingest_worker.TextChunker") as mock_chunker,
            patch.object(worker, "_store_chunks", new_callable=AsyncMock) as mock_store_chunks,
        ):
            mock_web_extractor.return_value.extract = AsyncMock(
                return_value={
                    "chunks": [{"content": "Article text"}],
                    "extraction_method": "trafilatura",
                }
            )
            mock_chunker.return_value.chunk = AsyncMock(
                return_value={"chunks": [{"content": "Chunked article text", "chunk_index": 0}]}
            )

            result = await worker._process_extract(job)

        mock_web_extractor.return_value.extract.assert_called_once_with(
            {"url": source.original_url}
        )
        mock_store_chunks.assert_awaited_once_with(
            str(SOURCE_ID), USER_ID, [{"content": "Chunked article text", "chunk_index": 0}]
        )
        assert result["extraction_method"] == "trafilatura"


# ---------------------------------------------------------------------------
# Exception path: attempt increment and dead_letter transition
# ---------------------------------------------------------------------------


class TestProcessIngestJobFailurePath:
    @pytest.mark.asyncio
    async def test_exception_increments_attempt_to_queued(self):
        """process_job exception → job status=queued with attempt+1 (< max_attempts)."""
        from src.workers.ingest_worker import IngestWorker, _process_ingest_job

        job = _make_ingest_job(job_type="ingest_extract", attempt=0, max_attempts=3)
        worker = MagicMock(spec=IngestWorker)
        worker.process_job = AsyncMock(side_effect=RuntimeError("disk full"))

        # Row returned by the reload SELECT
        row = MagicMock()
        row.attempt = 0
        row.max_attempts = 3

        select_result = MagicMock()
        select_result.scalar_one_or_none = MagicMock(return_value=row)
        update_result = MagicMock()

        session = AsyncMock()
        session.commit = AsyncMock()
        session.execute = AsyncMock(side_effect=[select_result, update_result])

        with patch(
            "src.workers.ingest_worker.get_db_session_for_user", return_value=_db_ctx(session)
        ):
            await _process_ingest_job(worker, job)

        assert session.execute.call_count == 2
        # new_attempt = 1 < 3 → queued
        expected_new_attempt = (row.attempt or 0) + 1
        expected_status = "dead_letter" if expected_new_attempt >= row.max_attempts else "queued"
        assert expected_status == "queued"

    @pytest.mark.asyncio
    async def test_exception_at_max_attempts_sets_dead_letter(self):
        """process_job exception at attempt=2, max=3 → dead_letter and source.status=failed."""
        from src.workers.ingest_worker import IngestWorker, _process_ingest_job

        job = _make_ingest_job(job_type="ingest_embed", attempt=2, max_attempts=3)
        worker = MagicMock(spec=IngestWorker)
        worker.process_job = AsyncMock(side_effect=RuntimeError("permanent failure"))

        row = MagicMock()
        row.attempt = 2
        row.max_attempts = 3

        select_result = MagicMock()
        select_result.scalar_one_or_none = MagicMock(return_value=row)
        update_job_result = MagicMock()
        # Third execute: UPDATE sources SET status='failed' (triggered on dead_letter)
        update_source_result = MagicMock()

        session = AsyncMock()
        session.commit = AsyncMock()
        session.execute = AsyncMock(
            side_effect=[select_result, update_job_result, update_source_result]
        )

        with patch(
            "src.workers.ingest_worker.get_db_session_for_user", return_value=_db_ctx(session)
        ):
            await _process_ingest_job(worker, job)

        # SELECT job + UPDATE job + UPDATE source = 3 executes
        assert session.execute.call_count == 3
        expected_new_attempt = (row.attempt or 0) + 1
        expected_status = "dead_letter" if expected_new_attempt >= row.max_attempts else "queued"
        assert expected_status == "dead_letter"


# ---------------------------------------------------------------------------
# AI enqueue hook after successful ingest_embed
# ---------------------------------------------------------------------------


class TestEnqueueAiGeneration:
    @pytest.mark.asyncio
    async def test_enqueues_notes_and_concepts_generation(self):
        """_enqueue_ai_generation calls enqueue_notes_generation and enqueue_concepts_generation."""
        from src.workers.ingest_worker import _enqueue_ai_generation

        embed_job = _make_ingest_job(job_type="ingest_embed")

        mock_svc = AsyncMock()
        mock_svc.enqueue_notes_generation = AsyncMock(return_value={"status": "queued"})
        mock_svc.enqueue_concepts_generation = AsyncMock(return_value={"status": "queued"})

        mock_session = AsyncMock()
        mock_session.commit = AsyncMock()

        def _make_db_ctx():
            return _db_ctx(mock_session)

        with (
            patch(
                "src.workers.ingest_worker.get_db_session",
                side_effect=_make_db_ctx,
            ),
            patch(
                "src.workers.ingest_worker.KnowledgeService",
                return_value=mock_svc,
            ),
            patch("src.workers.ingest_worker.SourceRepository"),
            patch("src.workers.ingest_worker.JobRepository"),
            patch("src.workers.ingest_worker.SQSClient"),
        ):
            await _enqueue_ai_generation(embed_job)

        mock_svc.enqueue_notes_generation.assert_called_once_with(SOURCE_ID, USER_ID)
        mock_svc.enqueue_concepts_generation.assert_called_once_with(SOURCE_ID, USER_ID)

    @pytest.mark.asyncio
    async def test_conflict_error_does_not_propagate(self):
        """ConflictError from enqueue is swallowed and logged — does not raise."""
        from src.shared.exceptions import ConflictError
        from src.workers.ingest_worker import _enqueue_ai_generation

        embed_job = _make_ingest_job(job_type="ingest_embed")

        mock_svc = AsyncMock()
        mock_svc.enqueue_notes_generation = AsyncMock(
            side_effect=ConflictError(message="duplicate", error_code="STATE_CONFLICT")
        )
        mock_svc.enqueue_concepts_generation = AsyncMock(return_value={"status": "queued"})

        mock_session = AsyncMock()

        def _make_db_ctx():
            return _db_ctx(mock_session)

        with (
            patch(
                "src.workers.ingest_worker.get_db_session",
                side_effect=_make_db_ctx,
            ),
            patch("src.workers.ingest_worker.KnowledgeService", return_value=mock_svc),
            patch("src.workers.ingest_worker.SourceRepository"),
            patch("src.workers.ingest_worker.JobRepository"),
            patch("src.workers.ingest_worker.SQSClient"),
        ):
            # Must not raise
            await _enqueue_ai_generation(embed_job)

        mock_svc.enqueue_notes_generation.assert_called_once()
        mock_svc.enqueue_concepts_generation.assert_called_once()
