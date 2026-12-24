# LearnFlow AI - Sources Routes
# Knowledge Bank API endpoints

from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)

from src.api.schemas.sources import (
    SearchResponse,
    SourceChunkListResponse,
    SourceDetailResponse,
    SourceImportResponse,
    SourceListResponse,
    SourceResponse,
    SourceRetryRequest,
    SourceStatusResponse,
    SourceUpdate,
)
from src.application.services.source_service import SourceSearchService, SourceService
from src.infrastructure.queue.sqs_client import SQSClient
from src.infrastructure.repositories.job_repository import JobRepository
from src.infrastructure.repositories.source_repository import SourceRepository
from src.infrastructure.storage.s3_client import S3Client
from src.shared import get_logger
from src.shared.database import get_db_session

router = APIRouter(prefix="/sources", tags=["Sources"])
logger = get_logger("sources")


# Auth dependency - uses JWT validation
async def get_current_user_id(request: Request) -> str:
    """Get current user ID from request state (set by auth middleware)."""
    return getattr(request.state, "user_id", "00000000-0000-0000-0000-000000000001")


async def get_source_service() -> SourceService:
    """Get source service instance with dependencies."""
    async with get_db_session() as session:
        source_repo = SourceRepository(session)
        job_repo = JobRepository(session)
        s3_client = S3Client()
        sqs_client = SQSClient()
        yield SourceService(session, source_repo, job_repo, s3_client, sqs_client)


async def get_search_service() -> SourceSearchService:
    """Get search service instance."""
    async with get_db_session() as session:
        yield SourceSearchService(session)


async def get_db():
    """Get database session."""
    async with get_db_session() as session:
        yield session


@router.post(
    "",
    response_model=SourceImportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Import a new source",
)
async def create_source(
    request: Request,
    source_type: str = Form(
        ..., pattern="^(youtube|pdf|text|markdown|audio|video|web|gdrive|notion|epub|docx|pptx)$"
    ),
    title: str = Form(..., min_length=1, max_length=500),
    original_url: str | None = Form(None),
    file: UploadFile | None = File(None),
    metadata: str | None = Form(None),
    language: str = Form("en"),
    current_user_id: str = Depends(get_current_user_id),
) -> SourceImportResponse:
    """
    Import a new learning source.

    Supports multiple input types:
    - **YouTube**: Provide `original_url` with YouTube URL
    - **PDF**: Upload file via `file` parameter
    - **Text/Markdown**: Provide `title` and content via `file` or `metadata`
    - **Audio/Video**: Upload file via `file` parameter
    - **Web/Article**: Provide `original_url` with article URL
    - **Google Drive**: Provide `original_url` with Drive file URL or `file_id` in metadata
    - **Notion**: Provide `page_id` or `database_id` in metadata
    - **EPUB/DOCX/PPTX**: Upload file via `file` parameter

    Returns a job ID for tracking the async import process.
    """
    logger.info(
        "Source import requested",
        user_id=current_user_id,
        type=source_type,
        title=title,
    )

    # Validate input based on type
    if source_type == "youtube":
        if not original_url:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="YouTube sources require original_url",
            )
        # Validate YouTube URL format
        if "youtube.com" not in original_url and "youtu.be" not in original_url:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid YouTube URL",
            )

    elif source_type in ["pdf", "audio", "video", "epub", "docx", "pptx"]:
        if not file:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"{source_type.upper()} sources require file upload",
            )
        # Validate file type
        allowed_types = {
            "pdf": ["application/pdf"],
            "audio": ["audio/mpeg", "audio/wav", "audio/mp4", "audio/m4a"],
            "video": ["video/mp4", "video/webm", "video/quicktime"],
            "epub": ["application/epub+zip"],
            "docx": ["application/vnd.openxmlformats-officedocument.wordprocessingml.document"],
            "pptx": ["application/vnd.openxmlformats-officedocument.presentationml.presentation"],
        }
        if file.content_type not in allowed_types.get(source_type, []):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid file type for {source_type}: {file.content_type}",
            )

    elif source_type in ["text", "markdown"]:
        if not file and not metadata:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Text/Markdown sources require content via file or metadata",
            )

    elif source_type == "web":
        if not original_url:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Web sources require original_url",
            )
        # Validate URL format
        if not (original_url.startswith(("http://", "https://"))):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid URL format",
            )

    elif source_type == "gdrive":
        if not original_url:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Google Drive sources require original_url",
            )
        # Validate Google Drive URL
        if "drive.google.com" not in original_url:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid Google Drive URL",
            )

    elif source_type == "notion":
        if not metadata:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Notion sources require metadata with page_id or database_id",
            )
        # Parse metadata for page_id or database_id
        try:
            import json

            meta = json.loads(metadata)
            if not meta.get("page_id") and not meta.get("database_id"):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Notion sources require page_id or database_id in metadata",
                )
        except json.JSONDecodeError:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid metadata JSON",
            )

    # Parse metadata if provided
    if metadata:
        try:
            json.loads(metadata)
        except json.JSONDecodeError:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid metadata JSON",
            )

    # Create source and enqueue import job
    parsed_metadata = json.loads(metadata) if metadata else {}
    file_content = None
    file_name = None
    if file:
        file_content = await file.read()
        file_name = file.filename

    async with get_db_session() as session:
        source_repo = SourceRepository(session)
        job_repo = JobRepository(session)
        s3_client = S3Client()
        sqs_client = SQSClient()
        source_service = SourceService(session, source_repo, job_repo, s3_client, sqs_client)

        source, job = await source_service.create_source(
            user_id=UUID(current_user_id),
            source_type=source_type,
            title=title,
            original_url=original_url,
            file_content=file_content,
            file_name=file_name,
            metadata=parsed_metadata,
            language=language,
        )

    logger.info(
        "Source import job created",
        user_id=current_user_id,
        source_id=str(source.id),
        job_id=str(job.id),
    )

    return SourceImportResponse(
        id=source.id,
        job_id=job.id,
        status="queued",
        message="Source import job created successfully",
    )


@router.get(
    "",
    response_model=SourceListResponse,
    summary="List sources with pagination and filtering",
)
async def list_sources(
    request: Request,
    cursor: str | None = Query(None, description="Pagination cursor"),
    limit: int = Query(20, ge=1, le=100),
    sort: str = Query("-created_at", description="Sort field (prefix - for desc)"),
    type: str | None = Query(
        None, pattern="^(youtube|pdf|text|markdown|audio|video|web|gdrive|notion|epub|docx|pptx)$"
    ),
    status: str | None = Query(None, pattern="^(queued|extracting|embedding|ready|failed)$"),
    current_user_id: str = Depends(get_current_user_id),
) -> SourceListResponse:
    """List user's sources with pagination, filtering, and sorting.

    **Filters:**
    - `type`: Filter by source type
    - `status`: Filter by processing status
    - `cursor`: Opaque cursor for pagination
    - `limit`: Page size (max 100)
    - `sort`: Sort field with optional `-` prefix for descending
    """
    logger.debug(
        "Sources list requested",
        user_id=current_user_id,
        cursor=cursor,
        limit=limit,
        sort=sort,
        type=type,
        status=status,
    )

    filters = {}
    if type:
        filters["type"] = type
    if status:
        filters["status"] = status

    async with get_db_session() as session:
        source_repo = SourceRepository(session)
        sources, pagination = await source_repo.list_paginated(
            user_id=UUID(current_user_id),
            cursor=cursor,
            limit=limit,
            sort=sort,
            filters=filters or None,
        )

    return SourceListResponse(
        items=sources,
        pagination=pagination,
    )


@router.get(
    "/search",
    response_model=SearchResponse,
    summary="Search sources (hybrid vector + FTS)",
)
async def search_sources(
    request: Request,
    q: str = Query(..., min_length=1, max_length=1000, alias="query", description="Search query"),
    mode: str = Query("hybrid", pattern="^(hybrid|vector|fts)$"),
    type: str | None = Query(
        None, pattern="^(youtube|pdf|text|markdown|audio|video|web|gdrive|notion|epub|docx|pptx)$"
    ),
    status: str | None = Query(None, pattern="^(queued|extracting|embedding|ready|failed)$"),
    limit: int = Query(10, ge=1, le=100),
    cursor: str | None = Query(None),
    current_user_id: str = Depends(get_current_user_id),
) -> SearchResponse:
    """
    Search user's sources using hybrid retrieval (vector + FTS via RRF).

    **Modes:**
    - `hybrid`: Vector similarity + FTS fused by RRF (default)
    - `vector`: Pure vector similarity search
    - `fts`: Pure full-text search
    """
    logger.debug(
        "Source search requested",
        user_id=current_user_id,
        query=q,
        mode=mode,
        limit=limit,
    )

    # Implement actual search service
    filters = {}
    if type:
        filters["type"] = type
    if status:
        filters["status"] = status

    search_service = SourceSearchService(request.state.db_session)
    if mode == "hybrid":
        results = await search_service.hybrid_search(q, UUID(current_user_id), limit, filters)
    elif mode == "vector":
        # Would need query embedding first
        raise HTTPException(status_code=400, detail="Vector search requires query embedding")
    else:
        results = await search_service.fts_search(q, UUID(current_user_id), limit, filters)

    return SearchResponse(
        items=results,
        pagination={
            "next_cursor": None,
            "prev_cursor": None,
            "limit": limit,
            "has_more": False,
        },
    )


@router.get(
    "/{source_id}",
    response_model=SourceDetailResponse,
    summary="Get source details",
)
async def get_source(
    request: Request,
    source_id: UUID,
    current_user_id: str = Depends(get_current_user_id),
) -> SourceDetailResponse:
    """Get detailed source information."""
    logger.debug("Source detail requested", user_id=current_user_id, source_id=str(source_id))

    async with get_db_session() as session:
        source_repo = SourceRepository(session)
        source = await source_repo.get_by_id(source_id, UUID(current_user_id))
        if not source:
            raise HTTPException(status_code=404, detail="Source not found")

    return SourceDetailResponse(
        id=source.id,
        type=source.type,
        title=source.title,
        original_url=source.original_url,
        status=source.status,
        error_message=source.error_message,
        language=source.language,
        duration_seconds=source.duration_seconds,
        metadata=source.metadata,
        chunk_count=source.chunk_count,
        embedding_model_version=source.embedding_model_version,
        created_at=source.created_at,
        updated_at=source.updated_at,
        completed_at=source.completed_at,
        s3_key=source.s3_key,
        s3_bucket=source.s3_bucket,
        file_size_bytes=source.file_size_bytes,
    )


@router.patch(
    "/{source_id}",
    response_model=SourceResponse,
    summary="Update source metadata",
)
async def update_source(
    request: Request,
    source_id: UUID,
    update_data: SourceUpdate,
    current_user_id: str = Depends(get_current_user_id),
) -> SourceResponse:
    """Update source metadata (title, metadata, language)."""
    logger.info("Source update requested", user_id=current_user_id, source_id=str(source_id))

    async with get_db_session() as session:
        source_repo = SourceRepository(session)
        job_repo = JobRepository(session)
        s3_client = S3Client()
        sqs_client = SQSClient()
        source_service = SourceService(session, source_repo, job_repo, s3_client, sqs_client)

        updated = await source_service.update_source(
            source_id=source_id,
            user_id=UUID(current_user_id),
            update_data=update_data.model_dump(exclude_unset=True),
        )
        if not updated:
            raise HTTPException(status_code=404, detail="Source not found")

    return SourceResponse.model_validate(updated)


@router.delete(
    "/{source_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete source and all derived data",
)
async def delete_source(
    request: Request,
    source_id: UUID,
    current_user_id: str = Depends(get_current_user_id),
) -> None:
    """Delete source and all derived data (chunks, embeddings, notes, concepts, cards).
    Cascading delete with confirmation.
    """
    logger.warning("Source deletion requested", user_id=current_user_id, source_id=str(source_id))

    async with get_db_session() as session:
        source_repo = SourceRepository(session)
        job_repo = JobRepository(session)
        s3_client = S3Client()
        sqs_client = SQSClient()
        source_service = SourceService(session, source_repo, job_repo, s3_client, sqs_client)

        await source_service.delete_source(source_id, UUID(current_user_id))


@router.get(
    "/{source_id}/status",
    response_model=SourceStatusResponse,
    summary="Get source import status",
)
async def get_source_status(
    request: Request,
    source_id: UUID,
    current_user_id: str = Depends(get_current_user_id),
) -> SourceStatusResponse:
    """Get source import job status."""
    logger.debug("Source status requested", user_id=current_user_id, source_id=str(source_id))

    async with get_db_session() as session:
        source_repo = SourceRepository(session)
        job_repo = JobRepository(session)
        s3_client = S3Client()
        sqs_client = SQSClient()
        source_service = SourceService(session, source_repo, job_repo, s3_client, sqs_client)

        status_info = await source_service.get_source_status(source_id, UUID(current_user_id))

    return SourceStatusResponse(
        id=UUID(status_info["id"]),
        status=status_info["status"],
        error_message=status_info.get("error_message"),
        progress=status_info.get("progress"),
        completed_at=status_info.get("completed_at"),
    )


@router.get(
    "/{source_id}/chunks",
    response_model=SourceChunkListResponse,
    summary="List source chunks with pagination",
)
async def list_source_chunks(
    request: Request,
    source_id: UUID,
    cursor: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    current_user_id: str = Depends(get_current_user_id),
) -> SourceChunkListResponse:
    """List chunks for a source with pagination."""
    logger.debug("Source chunks requested", user_id=current_user_id, source_id=str(source_id))

    async with get_db_session() as session:
        source_repo = SourceRepository(session)
        chunks, pagination = await source_repo.list_chunks_paginated(
            source_id=source_id,
            cursor=cursor,
            limit=limit,
        )

    return SourceChunkListResponse(
        items=chunks,
        pagination=pagination,
    )


@router.get(
    "/{source_id}/notes",
    response_model=dict,
    summary="Get generated notes for source",
)
async def get_source_notes(
    request: Request,
    source_id: UUID,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    """Get AI-generated notes for a source (highest version).

    Returns 404 if source not found, not owned, or no note exists yet.
    """
    logger.debug("Source notes requested", user_id=current_user_id, source_id=str(source_id))

    from src.infrastructure.repositories.note_repository import NoteRepository
    from src.infrastructure.repositories.source_repository import SourceRepository

    async with get_db_session() as session:
        source_repo = SourceRepository(session)
        source = await source_repo.get_by_id(source_id, UUID(current_user_id))
        if source is None or source.user_id != UUID(current_user_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "type": "https://api.learnflow.ai/errors/resource-not-found",
                    "title": "Not Found",
                    "status": 404,
                    "detail": "Source not found.",
                    "error_code": "RESOURCE_NOT_FOUND",
                },
            )

        note_repo = NoteRepository(session)
        note = await note_repo.get_current_for_source(source_id, UUID(current_user_id))

    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "type": "https://api.learnflow.ai/errors/resource-not-found",
                "title": "Not Found",
                "status": 404,
                "detail": "No notes found for this source. "
                "Use POST /sources/{id}/notes to trigger generation.",
                "error_code": "RESOURCE_NOT_FOUND",
            },
        )

    return {
        "id": str(note.id),
        "source_id": str(note.source_id),
        "title": note.title,
        "content_md": note.content_md,
        "version": note.version,
        "citations": note.citations or {},
        "created_at": note.created_at.isoformat() if note.created_at else None,
        "updated_at": note.updated_at.isoformat() if note.updated_at else None,
    }


@router.post(
    "/{source_id}/notes",
    response_model=dict,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Enqueue notes generation for source",
)
async def regenerate_source_notes(
    request: Request,
    source_id: UUID,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    """Enqueue a generate_notes job for the source.

    Returns 202 on success. 409 if a job is already queued/processing.
    422 if source is not in 'ready' status.
    """
    logger.info("Notes generation requested", user_id=current_user_id, source_id=str(source_id))

    from src.application.services.knowledge_service import KnowledgeService
    from src.infrastructure.queue.sqs_client import SQSClient
    from src.infrastructure.repositories.job_repository import JobRepository
    from src.infrastructure.repositories.source_repository import SourceRepository

    async with get_db_session() as session:
        svc = KnowledgeService(
            session=session,
            source_repo=SourceRepository(session),
            job_repo=JobRepository(session),
            sqs_client=SQSClient(),
        )
        return await svc.enqueue_notes_generation(
            source_id=source_id,
            user_id=UUID(current_user_id),
        )


@router.get(
    "/{source_id}/concepts",
    response_model=dict,
    summary="Get extracted concepts for source",
)
async def get_source_concepts(
    request: Request,
    source_id: UUID,
    cursor: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    """Get paginated concepts extracted from a source."""
    logger.debug("Source concepts requested", user_id=current_user_id, source_id=str(source_id))

    from src.infrastructure.repositories.concept_repository import ConceptRepository
    from src.infrastructure.repositories.source_repository import SourceRepository

    async with get_db_session() as session:
        source_repo = SourceRepository(session)
        source = await source_repo.get_by_id(source_id, UUID(current_user_id))
        if source is None or source.user_id != UUID(current_user_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "type": "https://api.learnflow.ai/errors/resource-not-found",
                    "title": "Not Found",
                    "status": 404,
                    "detail": "Source not found.",
                    "error_code": "RESOURCE_NOT_FOUND",
                },
            )

        concept_repo = ConceptRepository(session)
        concepts, pagination = await concept_repo.list_paginated(
            user_id=UUID(current_user_id),
            cursor=cursor,
            limit=limit,
            source_id=source_id,
        )

    items = [
        {
            "id": str(c.id),
            "source_id": str(c.source_id) if c.source_id else None,
            "name": c.name,
            "definition": c.definition,
            "description": c.description,
            "aliases": c.aliases or [],
            "relationships": c.relationships or {},
            "mastery_score": float(c.mastery_score) if c.mastery_score is not None else 0.0,
            "created_at": c.created_at.isoformat() if c.created_at else None,
            "updated_at": c.updated_at.isoformat() if c.updated_at else None,
        }
        for c in concepts
    ]
    return {"items": items, "pagination": pagination}


@router.post(
    "/{source_id}/retry",
    response_model=dict,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Retry failed source import",
)
async def retry_source_import(
    request: Request,
    source_id: UUID,
    retry_data: SourceRetryRequest,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    """Retry a failed source import job.

    State machine per contract §4. 409 for wrong states.
    """
    logger.info("Source import retry requested", user_id=current_user_id, source_id=str(source_id))

    from src.application.services.knowledge_service import KnowledgeService
    from src.infrastructure.queue.sqs_client import SQSClient
    from src.infrastructure.repositories.job_repository import JobRepository
    from src.infrastructure.repositories.source_repository import SourceRepository

    async with get_db_session() as session:
        svc = KnowledgeService(
            session=session,
            source_repo=SourceRepository(session),
            job_repo=JobRepository(session),
            sqs_client=SQSClient(),
        )
        return await svc.retry_source_import(
            source_id=source_id,
            user_id=UUID(current_user_id),
            force=retry_data.force if retry_data else False,
        )
