# LearnFlow AI - Pytest Configuration
# Shared fixtures and test configuration

import uuid
from collections.abc import AsyncGenerator
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from src.infrastructure.database.models import (
    Concept,
    MemoryCard,
    Source,
    User,
)
from src.infrastructure.repositories.job_repository import JobRepository
from src.infrastructure.repositories.source_repository import SourceRepository
from src.shared.database import Base

# Test database URL — overridden by DATABASE_URL env var in CI
TEST_DATABASE_URL = "postgresql+asyncpg://test:test@localhost:5432/learnflow_test"


# NOTE: Do NOT define a custom event_loop fixture here.
# pytest-asyncio >= 0.21 manages the event loop automatically when
# asyncio_mode = "auto" is set in pyproject.toml. A custom event_loop
# fixture is deprecated and raises a PytestDeprecationWarning that
# --strict-config converts to an error, breaking every test job.


@pytest.fixture(scope="session")
async def test_engine():
    """Create test database engine (session-scoped)."""
    import os

    db_url = os.getenv("DATABASE_URL", TEST_DATABASE_URL)
    engine = create_async_engine(
        db_url,
        poolclass=NullPool,
        echo=False,
    )
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """Create database session with transaction rollback."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async_session_maker = async_sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )

    async with async_session_maker() as session:
        # Set tenant context for RLS testing
        test_user_id = uuid.uuid4()
        await session.execute(text("SELECT set_tenant_context(:uid)"), {"uid": str(test_user_id)})
        yield session
        await session.rollback()

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
def test_user_id() -> uuid.UUID:
    """Fixed test user ID for consistent testing."""
    return uuid.UUID("550e8400-e29b-41d4-a716-446655440000")


@pytest.fixture
def another_user_id() -> uuid.UUID:
    """Another test user ID for cross-tenant tests."""
    return uuid.UUID("660e8400-e29b-41d4-a716-446655440001")


@pytest.fixture
async def test_user(db_session: AsyncSession, test_user_id: uuid.UUID) -> User:
    """Create test user."""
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
async def another_user(db_session: AsyncSession, another_user_id: uuid.UUID) -> User:
    """Create another test user."""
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
async def source_factory(db_session: AsyncSession, test_user_id: uuid.UUID):
    """Factory for creating test sources."""

    async def _create_source(
        source_type: str = "text",
        title: str = "Test Source",
        status: str = "ready",
        **kwargs,
    ) -> Source:
        source = Source(
            user_id=test_user_id,
            type=source_type,
            title=title,
            status=status,
            language="en",
            metadata={},
            **kwargs,
        )
        db_session.add(source)
        await db_session.flush()
        return source

    return _create_source


@pytest.fixture
async def source_repo(db_session: AsyncSession) -> SourceRepository:
    """Source repository instance."""
    return SourceRepository(db_session)


@pytest.fixture
async def job_repo(db_session: AsyncSession) -> JobRepository:
    """Job repository instance."""
    return JobRepository(db_session)


# Cross-tenant test fixtures
@pytest.fixture
async def cross_tenant_sources(
    db_session: AsyncSession,
    test_user_id: uuid.UUID,
    another_user_id: uuid.UUID,
) -> dict[str, list[Source]]:
    """Create sources for both users for cross-tenant testing."""
    sources: dict[str, list[Source]] = {"user_a": [], "user_b": []}

    for i in range(3):
        source_a = Source(
            user_id=test_user_id,
            type="text",
            title=f"User A Source {i}",
            status="ready",
            language="en",
        )
        source_b = Source(
            user_id=another_user_id,
            type="text",
            title=f"User B Source {i}",
            status="ready",
            language="en",
        )
        db_session.add(source_a)
        db_session.add(source_b)
        sources["user_a"].append(source_a)
        sources["user_b"].append(source_b)

    await db_session.flush()
    return sources


@pytest.fixture
async def cross_tenant_cards(
    db_session: AsyncSession,
    test_user_id: uuid.UUID,
    another_user_id: uuid.UUID,
) -> dict[str, list[MemoryCard]]:
    """Create memory cards for both users for cross-tenant testing."""
    cards: dict[str, list[MemoryCard]] = {"user_a": [], "user_b": []}

    concept_a = Concept(
        user_id=test_user_id,
        name="Test Concept A",
        definition="Test definition A",
        mastery_score=0.5,
    )
    concept_b = Concept(
        user_id=another_user_id,
        name="Test Concept B",
        definition="Test definition B",
        mastery_score=0.5,
    )
    db_session.add(concept_a)
    db_session.add(concept_b)
    await db_session.flush()

    for i in range(3):
        card_a = MemoryCard(
            user_id=test_user_id,
            concept_id=concept_a.id,
            card_type="basic",
            front_md=f"Front A {i}",
            back_md=f"Back A {i}",
            status="review",
            fsrs_due=datetime.utcnow(),
        )
        card_b = MemoryCard(
            user_id=another_user_id,
            concept_id=concept_b.id,
            card_type="basic",
            front_md=f"Front B {i}",
            back_md=f"Back B {i}",
            status="review",
            fsrs_due=datetime.utcnow(),
        )
        db_session.add(card_a)
        db_session.add(card_b)
        cards["user_a"].append(card_a)
        cards["user_b"].append(card_b)

    await db_session.flush()
    return cards


# Mock fixtures for external services
@pytest.fixture
def mock_cognito():
    """Mock Cognito auth."""
    mock = AsyncMock()
    mock.verify_access_token.return_value = {
        "sub": "test-user-id",
        "email": "test@example.com",
        "token_use": "access",
        "exp": int(datetime.utcnow().timestamp()) + 3600,
    }
    mock.verify_id_token.return_value = {
        "sub": "test-user-id",
        "email": "test@example.com",
    }
    mock.refresh_access_token.return_value = {
        "access_token": "new-access-token",
        "id_token": "new-id-token",
        "expires_in": 3600,
    }
    mock.get_user_info.return_value = {
        "sub": "test-user-id",
        "email": "test@example.com",
    }
    return mock


@pytest.fixture
def mock_s3():
    """Mock S3 client."""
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
    """Mock SQS client."""
    mock = AsyncMock()
    mock.send_job.return_value = "message-id-123"
    mock.send_batch_jobs.return_value = ["msg-1", "msg-2"]
    mock.receive_messages.return_value = []
    mock.delete_message.return_value = True
    mock.get_queue_depth.return_value = 0
    return mock


@pytest.fixture
def mock_model_gateway():
    """Mock ModelGateway."""
    mock = AsyncMock()
    mock.complete.return_value = MagicMock(
        content='{"title": "Test Notes", "content_md": "# Test Notes\n\nContent here.", "citations": {"claim1": 0}, "key_concepts": []}',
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
    """Mock S3 client for file operations."""
    mock = AsyncMock()
    mock.generate_presigned_upload_url.return_value = "https://s3.example.com/upload"
    mock.generate_presigned_download_url.return_value = "https://s3.example.com/download"
    mock.upload_file.return_value = None
    mock.download_file.return_value = b"test pdf content"
    mock.delete_file.return_value = True
    return mock


# Golden evaluation fixtures
@pytest.fixture
def golden_retrieval_queries() -> list[dict]:
    """Golden retrieval evaluation queries."""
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
    """Golden FSRS evaluation cases."""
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


@pytest.fixture
def api_client():
    """FastAPI test client.

    Import is deferred to fixture body so that test jobs that don't use this
    fixture (unit, contract, golden) can still collect tests even when the
    full application import chain is not available.
    """
    from fastapi.testclient import TestClient

    from src.api.main import app

    return TestClient(app)


# Helper functions for tests
def create_test_source(
    user_id: uuid.UUID,
    source_type: str = "text",
    title: str = "Test Source",
    status: str = "ready",
) -> Source:
    """Create a test source instance."""
    return Source(
        user_id=user_id,
        type=source_type,
        title=title,
        status=status,
        language="en",
    )


def create_test_concept(
    user_id: uuid.UUID,
    name: str = "Test Concept",
    mastery_score: float = 0.5,
) -> Concept:
    """Create a test concept instance."""
    return Concept(
        user_id=user_id,
        name=name,
        definition="Test definition",
        mastery_score=mastery_score,
    )


def create_test_memory_card(
    user_id: uuid.UUID,
    concept_id: uuid.UUID | None = None,
    status: str = "review",
) -> MemoryCard:
    """Create a test memory card instance."""
    return MemoryCard(
        user_id=user_id,
        concept_id=concept_id,
        card_type="basic",
        front_md="Front",
        back_md="Back",
        status=status,
        fsrs_due=datetime.utcnow(),
    )
