# Unit tests for KnowledgeService
# All DB and SQS interactions are mocked.

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from src.shared.exceptions import ConflictError, NotFoundError, ValidationError

USER_ID = uuid4()
SOURCE_ID = uuid4()
JOB_ID = uuid4()


def _make_source(status: str = "ready"):
    source = MagicMock()
    source.id = SOURCE_ID
    source.user_id = USER_ID
    source.status = status
    return source


def _make_job(job_id=None, job_type="ingest_extract", status="failed", attempt=1, max_attempts=3):
    job = MagicMock()
    job.id = job_id or JOB_ID
    job.user_id = USER_ID
    job.job_type = job_type
    job.status = status
    job.attempt = attempt
    job.max_attempts = max_attempts
    return job


def _build_bare_svc(source=None):
    """Build KnowledgeService with mocked deps; no execute side-effect set."""
    from src.application.services.knowledge_service import KnowledgeService

    session = AsyncMock()
    session.add = MagicMock()
    session.flush = AsyncMock()
    session.refresh = AsyncMock()
    session.commit = AsyncMock()

    source_repo = AsyncMock()
    source_repo.get_by_id = AsyncMock(return_value=source or _make_source())
    job_repo = AsyncMock()
    sqs_client = AsyncMock()
    sqs_client.send_job = AsyncMock(return_value="msg-id")

    svc = KnowledgeService(
        session=session,
        source_repo=source_repo,
        job_repo=job_repo,
        sqs_client=sqs_client,
    )
    return svc


class TestEnqueueNotesGeneration:
    @pytest.mark.asyncio
    async def test_success_returns_job_dict(self):
        job = _make_job(job_type="generate_notes", status="queued")
        job.id = JOB_ID

        source = _make_source("ready")
        svc = _build_bare_svc(source=source)

        async def refresh_side(obj):
            obj.id = JOB_ID

        svc.session.refresh.side_effect = refresh_side

        # Patch _get_source_locked so the row-lock execute never runs,
        # patch _get_active_job_for_source so the internal select() never runs,
        # and patch Job so session.add receives our mock object.
        with (
            patch.object(svc, "_get_source_locked", return_value=source),
            patch.object(svc, "_get_active_job_for_source", return_value=None),
            patch("src.application.services.knowledge_service.Job", return_value=job),
        ):
            result = await svc.enqueue_notes_generation(SOURCE_ID, USER_ID)

        assert result["status"] == "queued"
        assert result["message"] == "Note generation job enqueued"

    @pytest.mark.asyncio
    async def test_422_when_source_not_ready(self):
        source = _make_source("extracting")
        svc = _build_bare_svc(source=source)
        with (
            patch.object(svc, "_get_source_locked", return_value=source),
            pytest.raises(ValidationError) as exc_info,
        ):
            await svc.enqueue_notes_generation(SOURCE_ID, USER_ID)
        assert exc_info.value.status_code == 422

    @pytest.mark.asyncio
    async def test_409_when_active_job_exists(self):
        active = _make_job(job_type="generate_notes", status="queued")
        source = _make_source("ready")
        svc = _build_bare_svc(source=source)
        with (
            patch.object(svc, "_get_source_locked", return_value=source),
            patch.object(svc, "_get_active_job_for_source", return_value=active),
            pytest.raises(ConflictError) as exc_info,
        ):
            await svc.enqueue_notes_generation(SOURCE_ID, USER_ID)
        assert exc_info.value.status_code == 409

    @pytest.mark.asyncio
    async def test_404_when_source_not_found(self):
        from src.application.services.knowledge_service import KnowledgeService

        session = AsyncMock()
        # _get_source_locked raises NotFoundError when execute returns None
        result_mock = MagicMock()
        result_mock.scalar_one_or_none = MagicMock(return_value=None)
        session.execute = AsyncMock(return_value=result_mock)

        svc = KnowledgeService(session, AsyncMock(), AsyncMock(), AsyncMock())
        with pytest.raises(NotFoundError) as exc_info:
            await svc.enqueue_notes_generation(SOURCE_ID, USER_ID)
        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_duplicate_submission_notes_raises_409_once(self):
        """Second concurrent enqueue for the same source raises 409; session.add called once."""
        job = _make_job(job_type="generate_notes", status="queued")
        job.id = JOB_ID
        source = _make_source("ready")
        svc = _build_bare_svc(source=source)

        added_jobs: list = []

        def _capture_add(obj):
            added_jobs.append(obj)

        svc.session.add = _capture_add

        async def refresh_side(obj):
            obj.id = JOB_ID

        svc.session.refresh.side_effect = refresh_side

        # First call: active job is None → inserts the job
        # Second call: active job is the one inserted by the first call
        call_count = 0

        async def _active_job_side(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            # First call sees no active job; second call sees the inserted job
            if call_count == 1:
                return None
            return job

        with (
            patch.object(svc, "_get_source_locked", return_value=source),
            patch.object(svc, "_get_active_job_for_source", side_effect=_active_job_side),
            patch("src.application.services.knowledge_service.Job", return_value=job),
        ):
            # First call succeeds
            result = await svc.enqueue_notes_generation(SOURCE_ID, USER_ID)
            assert result["status"] == "queued"

            # Second call raises 409 because active job now exists
            with pytest.raises(ConflictError) as exc_info:
                await svc.enqueue_notes_generation(SOURCE_ID, USER_ID)
            assert exc_info.value.status_code == 409

        # session.add was called exactly once (only the first enqueue)
        assert len(added_jobs) == 1


class TestEnqueueConceptsGeneration:
    @pytest.mark.asyncio
    async def test_success_returns_job_dict(self):
        job = _make_job(job_type="generate_concepts", status="queued")
        job.id = JOB_ID

        source = _make_source("ready")
        svc = _build_bare_svc(source=source)

        async def refresh_side(obj):
            obj.id = JOB_ID

        svc.session.refresh.side_effect = refresh_side

        with (
            patch.object(svc, "_get_source_locked", return_value=source),
            patch.object(svc, "_get_active_job_for_source", return_value=None),
            patch("src.application.services.knowledge_service.Job", return_value=job),
        ):
            result = await svc.enqueue_concepts_generation(SOURCE_ID, USER_ID)

        assert result["status"] == "queued"
        assert result["message"] == "Concept generation job enqueued"

    @pytest.mark.asyncio
    async def test_422_when_source_not_ready(self):
        source = _make_source("extracting")
        svc = _build_bare_svc(source=source)
        with (
            patch.object(svc, "_get_source_locked", return_value=source),
            pytest.raises(ValidationError) as exc_info,
        ):
            await svc.enqueue_concepts_generation(SOURCE_ID, USER_ID)
        assert exc_info.value.status_code == 422

    @pytest.mark.asyncio
    async def test_409_when_active_job_exists(self):
        active = _make_job(job_type="generate_concepts", status="queued")
        source = _make_source("ready")
        svc = _build_bare_svc(source=source)
        with (
            patch.object(svc, "_get_source_locked", return_value=source),
            patch.object(svc, "_get_active_job_for_source", return_value=active),
            pytest.raises(ConflictError) as exc_info,
        ):
            await svc.enqueue_concepts_generation(SOURCE_ID, USER_ID)
        assert exc_info.value.status_code == 409

    @pytest.mark.asyncio
    async def test_404_when_source_not_found(self):
        from src.application.services.knowledge_service import KnowledgeService

        session = AsyncMock()
        result_mock = MagicMock()
        result_mock.scalar_one_or_none = MagicMock(return_value=None)
        session.execute = AsyncMock(return_value=result_mock)

        svc = KnowledgeService(session, AsyncMock(), AsyncMock(), AsyncMock())
        with pytest.raises(NotFoundError) as exc_info:
            await svc.enqueue_concepts_generation(SOURCE_ID, USER_ID)
        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_duplicate_submission_concepts_raises_409_once(self):
        """Second concurrent enqueue for the same source raises 409; session.add called once."""
        job = _make_job(job_type="generate_concepts", status="queued")
        job.id = JOB_ID
        source = _make_source("ready")
        svc = _build_bare_svc(source=source)

        added_jobs: list = []

        def _capture_add(obj):
            added_jobs.append(obj)

        svc.session.add = _capture_add

        async def refresh_side(obj):
            obj.id = JOB_ID

        svc.session.refresh.side_effect = refresh_side

        call_count = 0

        async def _active_job_side(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return None
            return job

        with (
            patch.object(svc, "_get_source_locked", return_value=source),
            patch.object(svc, "_get_active_job_for_source", side_effect=_active_job_side),
            patch("src.application.services.knowledge_service.Job", return_value=job),
        ):
            result = await svc.enqueue_concepts_generation(SOURCE_ID, USER_ID)
            assert result["status"] == "queued"

            with pytest.raises(ConflictError) as exc_info:
                await svc.enqueue_concepts_generation(SOURCE_ID, USER_ID)
            assert exc_info.value.status_code == 409

        assert len(added_jobs) == 1


class TestRetrySourceImport:
    @pytest.mark.asyncio
    async def test_409_when_source_not_failed(self):
        source = _make_source("ready")
        svc = _build_bare_svc(source=source)
        with (
            patch.object(svc, "_get_source_locked", return_value=source),
            pytest.raises(ConflictError) as exc_info,
        ):
            await svc.retry_source_import(SOURCE_ID, USER_ID)
        assert exc_info.value.status_code == 409

    @pytest.mark.asyncio
    async def test_409_max_attempts_without_force(self):
        ingest_job = _make_job(status="failed", attempt=3, max_attempts=3)
        source = _make_source("failed")
        svc = _build_bare_svc(source=source)

        # Patch session.execute to return the ingest job (for the Job query)
        def _r(v):
            r = MagicMock()
            r.scalar_one_or_none = MagicMock(return_value=v)
            return r

        svc.session.execute = AsyncMock(return_value=_r(ingest_job))

        # Patch select so it doesn't try to build a real SQLAlchemy query
        with (
            patch.object(svc, "_get_source_locked", return_value=source),
            patch("src.application.services.knowledge_service.select"),
            pytest.raises(ConflictError) as exc_info,
        ):
            await svc.retry_source_import(SOURCE_ID, USER_ID, force=False)
        assert exc_info.value.status_code == 409
        assert "force" in exc_info.value.message.lower()

    @pytest.mark.asyncio
    async def test_success_normal_retry(self):
        ingest_job = _make_job(status="failed", attempt=1, max_attempts=3)
        source = _make_source("failed")
        svc = _build_bare_svc(source=source)

        def _r(v):
            r = MagicMock()
            r.scalar_one_or_none = MagicMock(return_value=v)
            return r

        svc.session.execute = AsyncMock(return_value=_r(ingest_job))

        with (
            patch.object(svc, "_get_source_locked", return_value=source),
            patch("src.application.services.knowledge_service.select"),
            patch("src.application.services.knowledge_service.update"),
        ):
            result = await svc.retry_source_import(SOURCE_ID, USER_ID, force=False)
        assert result["status"] == "queued"


# ---------------------------------------------------------------------------
# Live DB tests (require learnflow_test DB with non-BYPASSRLS role)
# ---------------------------------------------------------------------------
# TODO: The following tests require a live learnflow_test DB with non-BYPASSRLS role
# — out of scope; run after stabilization branch merges.
#
# async def test_enqueue_notes_live_db(): ...
# async def test_retry_state_machine_live_db(): ...
