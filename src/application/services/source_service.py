# LearnFlow AI - Source Service
# Knowledge Bank business logic

import json
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import select, func, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.shared import get_logger, settings
from src.shared.exceptions import (
    NotFoundError,
    ValidationError,
    BusinessRuleViolationError,
    DomainValidationError,
)
from src.infrastructure.database.models import (
    Source,
    SourceChunk,
    Embedding,
    EmbeddingVersion,
    Job,
    OutboxEvent,
)
from src.infrastructure.repositories.source_repository import SourceRepository
from src.infrastructure.repositories.job_repository import JobRepository
from src.infrastructure.storage.s3_client import S3Client
from src.infrastructure.queue.sqs_client import SQSClient


logger = get_logger("source_service")


class SourceService:
    """Service for Knowledge Bank source management."""

    def __init__(
        self,
        session: AsyncSession,
        source_repo: SourceRepository,
        job_repo: JobRepository,
        s3_client: S3Client,
        sqs_client: SQSClient,
    ):
        self.session = session
        self.source_repo = source_repo
        self.job_repo = job_repo
        self.s3_client = s3_client
        self.sqs_client = sqs_client

    async def create_source(
        self,
        user_id: UUID,
        source_type: str,
        title: str,
        original_url: Optional[str] = None,
        file_content: Optional[bytes] = None,
        file_name: Optional[str] = None,
        metadata: Optional[Dict] = None,
        language: str = "en",
    ) -> Tuple[Source, Job]:
        """
        Create a new source and enqueue import job.
        Returns the created source and the import job.
        """
        # Check user source limit
        count = await self.source_repo.count_by_user(user_id)
        limit = await self._get_user_source_limit(user_id)
        if count >= limit:
            raise BusinessRuleViolationError(
                code="SOURCE_LIMIT_EXCEEDED",
                message=f"Source limit reached ({count}/{limit}). Upgrade to Pro for unlimited sources.",
                resource_type="source",
            )

        # Validate source type
        valid_types = ["youtube", "pdf", "text", "markdown", "audio", "video"]
        if source_type not in valid_types:
            raise DomainValidationError(
                code="INVALID_SOURCE_TYPE",
                message=f"Invalid source type. Must be one of: {', '.join(valid_types)}",
                field="type",
            )

        # Validate YouTube URL if applicable
        if source_type == "youtube" and original_url:
            if not self._is_valid_youtube_url(original_url):
                raise DomainValidationError(
                    code="INVALID_YOUTUBE_URL",
                    message="Invalid YouTube URL format",
                    field="original_url",
                )

        # Get active embedding version
        embedding_version = await self._get_active_embedding_version()
        if not embedding_version:
            raise ConfigurationError("No active embedding version configured")

        # Create source record
        source = Source(
            user_id=user_id,
            type=source_type,
            title=title,
            original_url=original_url,
            language=language,
            metadata=metadata or {},
            embedding_model_version=embedding_version.version,
            status="queued",
        )

        # Handle file upload to S3
        s3_key = None
        s3_bucket = None
        file_size = None

        if file_content:
            s3_key = f"sources/{user_id}/{uuid.uuid4()}/{file_name or 'upload'}"
            s3_bucket = settings.S3_BUCKET_NAME
            file_size = len(file_content)
            await self.s3_client.upload_file(s3_bucket, s3_key, file_content)
            source.s3_key = s3_key
            source.s3_bucket = s3_bucket
            source.file_size_bytes = file_size

        # Save source
        await self.source_repo.create(source)
        await self.session.flush()

        # Create import job
        job = await self._create_import_job(source, source_type)

        # Publish outbox event
        await self._publish_outbox_event(job)

        logger.info(
            "Source created and import job queued",
            source_id=str(source.id),
            job_id=str(job.id),
            user_id=str(user_id),
        )

        return source, job

    async def get_source(self, source_id: UUID, user_id: UUID) -> Optional[Source]:
        """Get source by ID (RLS enforced)."""
        return await self.source_repo.get_by_id(source_id, user_id)

    async def list_sources(
        self,
        user_id: UUID,
        cursor: Optional[str] = None,
        limit: int = 20,
        sort: str = "-created_at",
        filters: Optional[Dict] = None,
    ) -> Tuple[List[Source], Dict]:
        """List sources with pagination and filtering."""
        return await self.source_repo.list_paginated(
            user_id=user_id,
            cursor=cursor,
            limit=limit,
            sort=sort,
            filters=filters,
        )

    async def update_source(
        self,
        source_id: UUID,
        user_id: UUID,
        update_data: Dict,
    ) -> Optional[Source]:
        """Update source metadata."""
        source = await self.source_repo.get_by_id(source_id, user_id)
        if not source:
            raise NotFoundError("Source", str(source_id))

        # Update allowed fields
        allowed_fields = ["title", "metadata", "language"]
        for field, value in update_data.items():
            if field in allowed_fields:
                setattr(source, field, value)

        source.updated_at = datetime.utcnow()
        await self.session.flush()
        return source

    async def delete_source(self, source_id: UUID, user_id: UUID) -> bool:
        """Delete source and all derived data (cascading)."""
        source = await self.source_repo.get_by_id(source_id, user_id)
        if not source:
            raise NotFoundError("Source", str(source_id))

        # Delete from S3 if file exists
        if source.s3_key and source.s3_bucket:
            try:
                await self.s3_client.delete_file(source.s3_bucket, source.s3_key)
            except Exception as e:
                logger.warning("Failed to delete S3 file", error=str(e))

        # Delete source (cascades to chunks, embeddings, concepts, notes, cards)
        await self.source_repo.delete(source)
        return True

    async def get_source_status(self, source_id: UUID, user_id: UUID) -> Dict:
        """Get source import job status."""
        source = await self.source_repo.get_by_id(source_id, user_id)
        if not source:
            raise NotFoundError("Source", str(source_id))

        # Get latest job for this source
        job = await self.job_repo.get_latest_for_source(source_id)
        if not job:
            return {
                "id": str(source.id),
                "status": source.status,
                "error_message": source.error_message,
                "progress": None,
                "completed_at": source.completed_at,
            }

        return {
            "id": str(source.id),
            "status": job.status,
            "error_message": job.error_message,
            "progress": job.result.get("progress") if job.result else None,
            "completed_at": job.completed_at,
        }

    async def retry_source_import(self, source_id: UUID, user_id: UUID, force: bool = False) -> Job:
        """Retry failed source import."""
        source = await self.source_repo.get_by_id(source_id, user_id)
        if not source:
            raise NotFoundError("Source", str(source_id))

        if source.status not in ["failed", "queued"] and not force:
            raise BusinessRuleViolationError(
                code="INVALID_SOURCE_STATUS",
                message=f"Cannot retry source in {source.status} status. Use force=true to override.",
                resource_type="source",
            )

        # Reset source status
        source.status = "queued"
        source.error_message = None

        # Create new import job
        job = await self._create_import_job(source, source.type)

        # Publish outbox event
        await self._publish_outbox_event(job)

        logger.info("Source import retry queued", source_id=str(source.id), job_id=str(job.id))
        return job

    async def list_source_chunks(
        self,
        source_id: UUID,
        user_id: UUID,
        cursor: Optional[str] = None,
        limit: int = 20,
    ) -> Tuple[List[SourceChunk], Dict]:
        """List chunks for a source with pagination."""
        # Verify source ownership
        source = await self.source_repo.get_by_id(source_id, user_id)
        if not source:
            raise NotFoundError("Source", str(source_id))

        return await self.source_repo.list_chunks_paginated(
            source_id=source_id,
            cursor=cursor,
            limit=limit,
        )

    # Private helper methods

    async def _create_import_job(self, source: Source, source_type: str) -> Job:
        """Create import job for source processing."""
        # Determine job type based on source type
        job_type_map = {
            "youtube": "ingest_extract",
            "pdf": "ingest_extract",
            "audio": "ingest_extract",
            "video": "ingest_extract",
            "text": "ingest_extract",
            "markdown": "ingest_extract",
        }

        job = Job(
            user_id=source.user_id,
            job_type=job_type_map.get(source_type, "ingest_extract"),
            status="queued",
            payload={
                "source_id": str(source.id),
                "source_type": source.type,
                "title": source.title,
                "original_url": source.original_url,
                "s3_key": source.s3_key,
                "s3_bucket": source.s3_bucket,
                "language": source.language,
                "metadata": source.metadata,
            },
            max_attempts=3,
        )

        await self.job_repo.create(job)
        await self.session.flush()
        return job

    async def _publish_outbox_event(self, job: Job) -> None:
        """Publish job creation to outbox for SQS."""
        outbox_event = OutboxEvent(
            job_id=job.id,
            event_type="job_created",
            payload={
                "job_id": str(job.id),
                "job_type": job.job_type,
                "user_id": str(job.user_id),
            },
        )
        self.session.add(outbox_event)
        await self.session.flush()

    async def _get_active_embedding_version(self) -> Optional[EmbeddingVersion]:
        """Get active embedding version."""
        result = await self.session.execute(
            select(EmbeddingVersion).where(EmbeddingVersion.is_active == True)
        )
        return result.scalar_one_or_none()

    async def _get_user_source_limit(self, user_id: UUID) -> int:
        """Get user's source limit based on plan."""
        # Placeholder - implement subscription check
        return 10  # Free tier default

    def _is_valid_youtube_url(self, url: str) -> bool:
        """Validate YouTube URL format."""
        return "youtube.com" in url or "youtu.be" in url


class SourceSearchService:
    """Service for hybrid search across sources."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def hybrid_search(
        self,
        query: str,
        user_id: UUID,
        k: int = 10,
        filters: Optional[Dict] = None,
    ) -> List[Dict]:
        """
        Hybrid search: vector similarity + FTS fused by RRF.
        """
        # Placeholder - implement actual hybrid search
        # This would use the RetrievalPort interface
        logger.info("Hybrid search requested", user_id=str(user_id), query=query)
        return []

    async def vector_search(
        self,
        query_embedding: List[float],
        user_id: UUID,
        k: int = 60,
    ) -> List[Dict]:
        """Pure vector similarity search."""
        logger.info("Vector search requested", user_id=str(user_id))
        return []

    async def fts_search(
        self,
        query: str,
        user_id: UUID,
        k: int = 60,
    ) -> List[Dict]:
        """Pure full-text search."""
        logger.info("FTS search requested", user_id=str(user_id), query=query)
        return []