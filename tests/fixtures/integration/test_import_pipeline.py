# LearnFlow AI - Integration Test Fixtures
# Test fixtures for Phase 2 Sprint 1 import pipeline

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.services.source_service import SourceService
from src.infrastructure.database.models import (
    Concept,
    Source,
    SourceChunk,
    User,
)
from src.infrastructure.queue.sqs_client import SQSClient
from src.infrastructure.repositories.job_repository import JobRepository
from src.infrastructure.repositories.source_repository import SourceRepository
from src.infrastructure.storage.s3_client import S3Client

# Test fixtures for import pipeline


@pytest.fixture
async def test_user(db_session: AsyncSession) -> User:
    """Create a test user."""
    user = User(
        id=uuid4(),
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
async def test_user_b(db_session: AsyncSession) -> User:
    """Create another test user for cross-tenant testing."""
    user = User(
        id=uuid4(),
        email="test2@example.com",
        full_name="Test User 2",
        timezone="UTC",
        locale="en-IN",
        weekly_time_budget_minutes=300,
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture
def source_repo(db_session: AsyncSession) -> SourceRepository:
    """Create source repository."""
    return SourceRepository(db_session)


@pytest.fixture
def job_repo(db_session: AsyncSession) -> JobRepository:
    """Create job repository."""
    return JobRepository(db_session)


@pytest.fixture
def source_service(
    db_session: AsyncSession,
    source_repo: SourceRepository,
    job_repo: JobRepository,
) -> SourceService:
    """Create source service with mocked dependencies."""
    s3_client = MagicMock(spec=S3Client)
    s3_client.upload_file = AsyncMock()
    s3_client.delete_file = AsyncMock()

    sqs_client = MagicMock(spec=SQSClient)

    return SourceService(
        session=db_session,
        source_repo=source_repo,
        job_repo=job_repo,
        s3_client=s3_client,
        sqs_client=sqs_client,
    )


# Fixtures for import skills testing


@pytest.fixture
def sample_pdf_content() -> bytes:
    """Sample PDF content for testing."""
    return b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>\nendobj\n4 0 obj\n<< /Length 44 >>\nstream\nBT /F1 12 Tf 100 700 Td (Test PDF Content) Tj ET\nendstream\nendobj\nxref\n0 5\n0000000000 65535 f \n0000000010 00000 n \n0000000059 00000 n \n0000000110 00000 n \n0000000201 00000 n \ntrailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n297\n%%EOF"


@pytest.fixture
def sample_docx_content() -> bytes:
    """Sample DOCX content for testing."""
    # This is a minimal valid DOCX (ZIP with document.xml)
    import zipfile
    from io import BytesIO

    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr(
            "[Content_Types].xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="xml" ContentType="application/xml"/>
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>""",
        )
        z.writestr(
            "_rels/.rels",
            """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/package/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>""",
        )
        z.writestr(
            "word/document.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:body><w:p><w:r><w:t>Test DOCX Content</w:t></w:r></w:p></w:body></w:document>""",
        )
    return buffer.getvalue()


@pytest.fixture
def sample_pptx_content() -> bytes:
    """Sample PPTX content for testing."""
    import zipfile
    from io import BytesIO

    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr(
            "[Content_Types].xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="xml" ContentType="application/xml"/>
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
<Override PartName="/ppt/slides/slide1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>
</Types>""",
        )
        z.writestr(
            "_rels/.rels",
            """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/package/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>
</Relationships>""",
        )
        z.writestr(
            "ppt/presentation.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
<p:sldIdLst><p:sldId id="256" r:id="rId1"/></p:sldIdLst>
</p:presentation>""",
        )
        z.writestr(
            "ppt/slides/slide1.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:cSld><p:spTree></p:spTree></p:cSld></p:sld>""",
        )
    return buffer.getvalue()


@pytest.fixture
def sample_epub_content() -> bytes:
    """Sample EPUB content for testing."""
    import zipfile
    from io import BytesIO

    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr(
            "META-INF/container.xml",
            """<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>""",
        )
        z.writestr(
            "OEBPS/content.opf",
            """<?xml version="1.0"?>
<package xmlns="http://www.idpf.org/2007/opf" unique-identifier="bookid" version="3.0">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:title>Test Book</dc:title><dc:creator>Test Author</dc:creator>
<dc:language>en</dc:language><dc:identifier id="bookid">test-book-123</dc:identifier>
</metadata><manifest><item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>
<item id="chapter1" href="chapter1.xhtml" media-type="application/xhtml+xml"/>
</manifest><spine toc="ncx"><itemref idref="chapter1"/></spine></package>""",
        )
        z.writestr(
            "OEBPS/toc.ncx",
            """<?xml version="1.0"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/"><head><meta name="dtb:uid" content="test-book-123"/></head>
<docTitle><text>Test Book</text></docTitle><navMap><navPoint id="navpoint-1" playOrder="1"><navLabel><text>Chapter 1</text></navLabel><content src="chapter1.xhtml"/></navPoint></navMap></ncx>""",
        )
        z.writestr(
            "OEBPS/chapter1.xhtml",
            """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml"><head><title>Chapter 1</title></head>
<body><h1>Chapter 1</h1><p>Test content for chapter 1.</p></body></html>""",
        )
    return buffer.getvalue()


# Mock fixtures for external services


@pytest.fixture
def mock_s3_client():
    """Mock S3 client."""
    client = MagicMock()
    client.upload_file = AsyncMock(return_value=None)
    client.delete_file = AsyncMock(return_value=True)
    client.generate_presigned_upload_url = AsyncMock(
        return_value="https://s3.example.com/presigned"
    )
    client.generate_presigned_download_url = AsyncMock(
        return_value="https://s3.example.com/download"
    )
    client.upload_file = AsyncMock()
    client.download_file = AsyncMock(return_value=b"test content")
    client.file_exists = AsyncMock(return_value=True)
    return client


@pytest.fixture
def mock_sqs_client():
    """Mock SQS client."""
    client = MagicMock()
    client.send_job = AsyncMock(return_value="message-id-123")
    client.send_batch_jobs = AsyncMock(return_value=["msg-1", "msg-2"])
    client.receive_messages = AsyncMock(return_value=[])
    client.delete_message = AsyncMock(return_value=True)
    client.change_message_visibility = AsyncMock(return_value=True)
    client.get_queue_depth = AsyncMock(return_value=0)
    client.get_dlq_depth = AsyncMock(return_value=0)
    return client


@pytest.fixture
def mock_model_gateway():
    """Mock ModelGateway for testing."""
    gateway = MagicMock()
    gateway.complete = AsyncMock(
        return_value=MagicMock(
            content='{"title": "Test Notes", "content_md": "# Test Notes\n\nContent here.", "citations": {"claim1": 0}, "key_concepts": []}',
            input_tokens=100,
            output_tokens=200,
            latency_ms=500,
            cost_usd=0.001,
            finish_reason="stop",
        )
    )
    gateway.embed = AsyncMock(return_value=[[0.1] * 1536, [0.2] * 1536])
    gateway.embed_batch = AsyncMock(return_value=[[0.1] * 1536, [0.2] * 1536])
    gateway.estimate_cost = MagicMock(return_value=0.001)
    return gateway


@pytest.fixture
def mock_cognito_auth():
    """Mock Cognito auth."""
    auth = MagicMock()
    auth.verify_access_token = AsyncMock(
        return_value={
            "sub": "test-user-id",
            "email": "test@example.com",
            "token_use": "access",
            "exp": int(datetime.utcnow().timestamp()) + 3600,
        }
    )
    auth.verify_id_token = AsyncMock(
        return_value={
            "sub": "test-user-id",
            "email": "test@example.com",
        }
    )
    auth.refresh_access_token = AsyncMock(
        return_value={
            "access_token": "new-access-token",
            "id_token": "new-id-token",
            "expires_in": 3600,
        }
    )
    auth.get_user_info = AsyncMock(
        return_value={
            "sub": "test-user-id",
            "email": "test@example.com",
        }
    )
    return auth


@pytest.fixture
def mock_s3_client_full():
    """Mock S3 client (full, with presigned URLs)."""
    client = MagicMock()
    client.upload_file = AsyncMock()
    client.download_file = AsyncMock(return_value=b"test content")
    client.delete_file = AsyncMock(return_value=True)
    client.generate_presigned_upload_url = AsyncMock(
        return_value="https://s3.example.com/presigned"
    )
    client.generate_presigned_download_url = AsyncMock(
        return_value="https://s3.example.com/download"
    )
    return client


@pytest.fixture
def mock_sqs_client_full():
    """Mock SQS client."""
    client = MagicMock()
    client.send_job = AsyncMock(return_value="message-id-123")
    client.send_batch_jobs = AsyncMock(return_value=["msg-1", "msg-2"])
    client.receive_messages = AsyncMock(return_value=[])
    client.delete_message = AsyncMock(return_value=True)
    client.change_message_visibility = AsyncMock(return_value=True)
    client.get_queue_depth = AsyncMock(return_value=0)
    client.get_dlq_depth = AsyncMock(return_value=0)
    return client


# Test data factories


class TestDataFactory:
    """Factory for creating test data."""

    @staticmethod
    def create_source_dict(
        user_id: UUID, source_type: str = "text", title: str = "Test Source", **kwargs
    ) -> dict:
        """Create a source dictionary for testing."""
        from uuid import uuid4

        return {
            "id": uuid4(),
            "user_id": user_id,
            "type": source_type,
            "title": title,
            "original_url": kwargs.get("original_url"),
            "status": "ready",
            "language": "en",
            "metadata": kwargs.get("metadata", {}),
            "chunk_count": 0,
            "embedding_model_version": 1,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }

    @staticmethod
    def create_chunk_dict(
        source_id: UUID,
        user_id: UUID,
        chunk_index: int = 0,
        content: str = "Test chunk content",
        **kwargs,
    ) -> dict:
        from uuid import uuid4

        return {
            "id": uuid4(),
            "source_id": source_id,
            "user_id": user_id,
            "chunk_index": chunk_index,
            "content": content,
            "token_count": len(content.split()) * 1.3,
            "metadata": kwargs.get("metadata", {}),
            "created_at": datetime.utcnow(),
        }

    @staticmethod
    def create_concept_dict(user_id: UUID, name: str = "Test Concept", **kwargs) -> dict:
        from uuid import uuid4

        return {
            "id": uuid4(),
            "user_id": user_id,
            "name": name,
            "definition": kwargs.get("definition", "Test definition"),
            "description": kwargs.get("description", "Test description"),
            "aliases": kwargs.get("aliases", []),
            "relationships": kwargs.get("relationships", {}),
            "mastery_score": kwargs.get("mastery_score", 0.0),
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }


# Test utilities


async def create_test_source(
    db_session: AsyncSession,
    user_id: UUID,
    source_type: str = "text",
    title: str = "Test Source",
    status: str = "ready",
    **kwargs,
) -> Source:
    """Create a test source in the database."""
    source = Source(
        user_id=user_id,
        type=source_type,
        title=title,
        status=status,
        language="en",
        metadata=kwargs.get("metadata", {}),
    )
    db_session.add(source)
    await db_session.flush()
    return source


async def create_test_chunk(
    db_session: AsyncSession,
    source_id: UUID,
    user_id: UUID,
    chunk_index: int = 0,
    content: str = "Test chunk content",
) -> SourceChunk:
    """Create a test chunk in the database."""
    chunk = SourceChunk(
        source_id=source_id,
        user_id=user_id,
        chunk_index=0,
        content="Test chunk content",
        token_count=10,
        metadata={},
    )
    db_session.add(chunk)
    await db_session.flush()
    return chunk


async def create_test_concept(
    db_session: AsyncSession, user_id: UUID, name: str = "Test Concept", **kwargs
) -> Concept:
    """Create a test concept in the database."""
    concept = Concept(
        user_id=user_id,
        name=name,
        definition=kwargs.get("definition", "Test definition"),
        description=kwargs.get("description", "Test description"),
        aliases=kwargs.get("aliases", []),
        relationships=kwargs.get("relationships", {}),
        mastery_score=kwargs.get("mastery_score", 0.0),
    )
    db_session.add(concept)
    await db_session.flush()
    return concept


# Mock data for golden evaluations

RETRIEVAL_GOLDEN_QUERIES = [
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
]

FSRS_GOLDEN_CASES = [
    {
        "id": "fsrs-001",
        "initial_card": {"stability": 0, "difficulty": 0, "due_days": 0},
        "rating": 3,
        "expected_stability": 1.3,
        "expected_difficulty": 4.2,
        "expected_interval_days": 1,
    },
    {
        "id": "fsrs-002",
        "initial_card": {"stability": 0, "difficulty": 0, "due_days": 0},
        "rating": 1,
        "expected_stability": 0.4,
        "expected_difficulty": 6.8,
        "expected_interval_days": 0,
    },
]

SCHEDULING_GOLDEN_CASES = [
    {
        "id": "sched-001",
        "plan_params": {
            "weekly_time_budget_minutes": 300,
            "session_duration_minutes": 60,
            "concepts": 5,
            "weekly_availability": {
                "mon": [{"start": "19:00", "end": "21:00"}],
                "wed": [{"start": "19:00", "end": "21:00"}],
                "fri": [{"start": "19:00", "end": "21:00"}],
            },
        },
        "expected": {
            "total_sessions": 3,
            "no_overlaps": True,
            "respects_budget": True,
            "total_minutes": 300,
        },
    },
]


# Pytest configuration
def pytest_configure(config):
    config.addinivalue_line("markers", "unit: Unit tests")
    config.addinivalue_line("markers", "integration: Integration tests")
    config.addinivalue_line("markers", "golden: Golden evaluation tests")
    config.addinivalue_line("markers", "cross_tenant: Cross-tenant isolation tests")
    config.addinivalue_line("markers", "p1: P1 feature tests")
    config.addinivalue_line("markers", "load: Load tests")
    config.addinivalue_line("markers", "e2e: End-to-end tests")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
