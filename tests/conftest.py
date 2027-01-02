# LearnFlow AI - Pytest Configuration
# Shared fixtures and test configuration
#
# IMPORTANT: No src.* imports at module level.
# All src imports are deferred into fixture bodies so that unit/contract
# tests can collect without triggering the full application import chain.
# A broken import in src will only fail jobs that actually use that fixture.

import os
import uuid
from collections.abc import AsyncGenerator
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

# ---------------------------------------------------------------------------
# Database URL
# ---------------------------------------------------------------------------
_TEST_DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://test:test@localhost:5432/learnflow_test",
)


# ---------------------------------------------------------------------------
# Engine / session (DB-dependent jobs only)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
async def test_engine():
    """Session-scoped async database engine."""
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.pool import NullPool

    engine = create_async_engine(_TEST_DATABASE_URL, poolclass=NullPool, echo=False)
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_session(test_engine) -> AsyncGenerator:
    """Function-scoped session with per-test rollback."""
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

    from src.shared.database import Base

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    maker = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        tid = uuid.uuid4()
        await session.execute(text("SELECT set_tenant_context(:uid)"), {"uid": str(tid)})
        yield session
        await session.rollback()

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


# ---------------------------------------------------------------------------
# Shared user IDs
# ---------------------------------------------------------------------------


@pytest.fixture
def test_user_id() -> uuid.UUID:
    return uuid.UUID("550e8400-e29b-41d4-a716-446655440000")


@pytest.fixture
def another_user_id() -> uuid.UUID:
    return uuid.UUID("660e8400-e29b-41d4-a716-446655440001")


# ---------------------------------------------------------------------------
# ORM object fixtures (DB-dependent)
# ---------------------------------------------------------------------------


@pytest.fixture
async def test_user(db_session, test_user_id):
    from src.infrastructure.database.models import User

    user = User(
        id=test_user_id,
        email="test@example.com",
        full_name="Test User",
        timezone="UTC",
        locale="en-IN",
        weekly_time_budget_minutes=300,
        learning_goals=[],
        interests=[],
        preferred_depth="standard",
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture
async def another_user(db_session, another_user_id):
    from src.infrastructure.database.models import User

    user = User(
        id=another_user_id,
        email="other@example.com",
        full_name="Other User",
        timezone="UTC",
        locale="en-IN",
        weekly_time_budget_minutes=300,
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture
async def source_factory(db_session, test_user_id):
    from src.infrastructure.database.models import Source

    async def _create(type_="text", title="Test Source", status="ready", **kw):
        s = Source(
            user_id=test_user_id,
            type=type_,
            title=title,
            status=status,
            language="en",
            metadata={},
            **kw,
        )
        db_session.add(s)
        await db_session.flush()
        return s

    return _create


@pytest.fixture
async def source_repo(db_session):
    from src.infrastructure.repositories.source_repository import SourceRepository

    return SourceRepository(db_session)


@pytest.fixture
async def job_repo(db_session):
    from src.infrastructure.repositories.job_repository import JobRepository

    return JobRepository(db_session)


# ---------------------------------------------------------------------------
# Cross-tenant fixtures (DB-dependent)
# ---------------------------------------------------------------------------


@pytest.fixture
async def cross_tenant_sources(db_session, test_user_id, another_user_id):
    from src.infrastructure.database.models import Source

    result: dict = {"user_a": [], "user_b": []}
    for i in range(3):
        a = Source(user_id=test_user_id, type="text", title=f"A{i}", status="ready", language="en")
        b = Source(
            user_id=another_user_id, type="text", title=f"B{i}", status="ready", language="en"
        )
        db_session.add(a)
        db_session.add(b)
        result["user_a"].append(a)
        result["user_b"].append(b)
    await db_session.flush()
    return result


@pytest.fixture
async def cross_tenant_cards(db_session, test_user_id, another_user_id):
    from src.infrastructure.database.models import Concept, MemoryCard

    cards: dict = {"user_a": [], "user_b": []}
    ca = Concept(user_id=test_user_id, name="CA", definition="defA", mastery_score=0.5)
    cb = Concept(user_id=another_user_id, name="CB", definition="defB", mastery_score=0.5)
    db_session.add(ca)
    db_session.add(cb)
    await db_session.flush()

    for i in range(3):
        a = MemoryCard(
            user_id=test_user_id,
            concept_id=ca.id,
            card_type="basic",
            front_md=f"FA{i}",
            back_md=f"BA{i}",
            status="review",
            fsrs_due=datetime.utcnow(),
        )
        b = MemoryCard(
            user_id=another_user_id,
            concept_id=cb.id,
            card_type="basic",
            front_md=f"FB{i}",
            back_md=f"BB{i}",
            status="review",
            fsrs_due=datetime.utcnow(),
        )
        db_session.add(a)
        db_session.add(b)
        cards["user_a"].append(a)
        cards["user_b"].append(b)
    await db_session.flush()
    return cards


# ---------------------------------------------------------------------------
# Mock fixtures for external services (no src imports needed)
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_cognito():
    mock = AsyncMock()
    mock.verify_access_token.return_value = {
        "sub": "test-user-id",
        "email": "test@example.com",
        "token_use": "access",
        "exp": int(datetime.utcnow().timestamp()) + 3600,
    }
    mock.verify_id_token.return_value = {"sub": "test-user-id", "email": "test@example.com"}
    mock.refresh_access_token.return_value = {
        "access_token": "new-access-token",
        "id_token": "new-id-token",
        "expires_in": 3600,
    }
    mock.get_user_info.return_value = {"sub": "test-user-id", "email": "test@example.com"}
    return mock


@pytest.fixture
def mock_s3():
    mock = AsyncMock()
    mock.generate_presigned_upload_url.return_value = "https://s3.example.com/presigned-url"
    mock.generate_presigned_download_url.return_value = "https://s3.example.com/download-url"
    mock.upload_file.return_value = None
    mock.download_file.return_value = b"test content"
    mock.delete_file.return_value = True
    mock.file_exists.return_value = True
    return mock


@pytest.fixture
def mock_sqs():
    mock = AsyncMock()
    mock.send_job.return_value = "message-id-123"
    mock.send_batch_jobs.return_value = ["msg-1", "msg-2"]
    mock.receive_messages.return_value = []
    mock.delete_message.return_value = True
    mock.get_queue_depth.return_value = 0
    return mock


@pytest.fixture
def mock_model_gateway():
    mock = AsyncMock()
    mock.complete.return_value = MagicMock(
        content='{"title":"Test","content_md":"# Test\n\nContent.","citations":{},"key_concepts":[]}',
        input_tokens=100,
        output_tokens=200,
        latency_ms=500,
        cost_usd=0.001,
        finish_reason="stop",
    )
    mock.embed.return_value = [[0.1] * 1536, [0.2] * 1536]
    mock.embed_batch.return_value = [[0.1] * 1536, [0.2] * 1536]
    mock.estimate_cost.return_value = 0.001
    return mock


@pytest.fixture
def mock_s3_client():
    mock = AsyncMock()
    mock.generate_presigned_upload_url.return_value = "https://s3.example.com/upload"
    mock.generate_presigned_download_url.return_value = "https://s3.example.com/download"
    mock.upload_file.return_value = None
    mock.download_file.return_value = b"test pdf content"
    mock.delete_file.return_value = True
    return mock


# ---------------------------------------------------------------------------
# Golden evaluation fixtures (no src imports)
# ---------------------------------------------------------------------------


@pytest.fixture
def golden_retrieval_queries() -> list[dict]:
    return [
        {
            "id": "ret-001",
            "query": "How does FSRS calculate stability?",
            "expected_chunk_ids": [],
            "baseline_recall_at_10": 0.85,
            "domain": "memory",
        },
        {
            "id": "ret-002",
            "query": "machine learning gradient descent optimization",
            "expected_chunk_ids": [],
            "baseline_recall_at_10": 0.80,
            "domain": "knowledge",
        },
        {
            "id": "ret-003",
            "query": "spaced repetition scheduling algorithm",
            "expected_chunk_ids": [],
            "baseline_recall_at_10": 0.82,
            "domain": "memory",
        },
    ]


@pytest.fixture
def golden_fsrs_cases() -> list[dict]:
    return [
        {
            "id": "fsrs-001",
            "initial": {"stability": 0.0, "difficulty": 0.0, "due_days": 0},
            "rating": 3,
            "expected": {"stability": 1.3, "difficulty": 4.2, "interval_days": 1},
        },
        {
            "id": "fsrs-002",
            "initial": {"stability": 10.0, "difficulty": 5.0, "due_days": 7},
            "rating": 1,
            "expected": {"stability": 4.1, "difficulty": 6.8, "interval_days": 0},
        },
    ]


# ---------------------------------------------------------------------------
# API client (deferred — only used by integration/API tests)
# ---------------------------------------------------------------------------


@pytest.fixture
def api_client():
    """FastAPI test client. Import deferred so unit/contract jobs don't
    need the full application import chain at collection time.
    """
    from fastapi.testclient import TestClient

    from src.api.main import app

    return TestClient(app)
