from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from src.application.services.source_service import SourceService


@pytest.mark.asyncio
async def test_web_source_is_queued_for_ingestion():
    session = MagicMock()
    session.flush = AsyncMock()
    source_repo = MagicMock()
    source_repo.count_by_user = AsyncMock(return_value=0)
    source_repo.create = AsyncMock()
    job_repo = MagicMock()
    s3_client = MagicMock()
    sqs_client = MagicMock()
    service = SourceService(session, source_repo, job_repo, s3_client, sqs_client)
    service._get_user_source_limit = AsyncMock(return_value=10)
    service._get_active_embedding_version = AsyncMock(
        return_value=SimpleNamespace(version=1)
    )
    job = MagicMock()
    service._create_import_job = AsyncMock(return_value=job)
    service._publish_outbox_event = AsyncMock()

    source, created_job = await service.create_source(
        user_id=uuid4(),
        source_type="web",
        title="Rag",
        original_url="https://www.educative.io/courses/advanced-rag-techniques/what-is-rag",
    )

    assert source.type == "web"
    assert created_job is job
    service._create_import_job.assert_awaited_once_with(source, "web")
