# LearnFlow AI - Concepts resource endpoints
# GET /concepts, GET /concepts/{id}, GET /concepts/{id}/mastery,
# GET /concepts/{id}/sources

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.infrastructure.auth.cognito import get_current_user_id
from src.infrastructure.repositories.concept_repository import ConceptRepository
from src.shared import get_logger
from src.shared.database import get_db_session
from src.shared.exceptions import AuthenticationError

router = APIRouter(prefix="/concepts", tags=["Concepts"])
logger = get_logger("concepts")

security = HTTPBearer(auto_error=False)


async def get_current_user_id_dependency(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> str:
    """FastAPI dependency to get current user ID from JWT."""
    if not credentials:
        raise AuthenticationError("Missing authorization header")
    return await get_current_user_id(credentials.credentials)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_SORT_VALUES = {
    "created_at",
    "-created_at",
    "updated_at",
    "-updated_at",
    "name",
    "-name",
    "mastery_score",
    "-mastery_score",
}


def _concept_to_dict(concept) -> dict:
    return {
        "id": str(concept.id),
        "source_id": str(concept.source_id) if concept.source_id else None,
        "name": concept.name,
        "definition": concept.definition,
        "description": concept.description,
        "aliases": concept.aliases or [],
        "relationships": concept.relationships or {},
        "mastery_score": float(concept.mastery_score) if concept.mastery_score is not None else 0.0,
        "created_at": concept.created_at.isoformat() if concept.created_at else None,
        "updated_at": concept.updated_at.isoformat() if concept.updated_at else None,
    }


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.get("", summary="List all concepts for the authenticated user")
async def list_concepts(
    cursor: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    source_id: UUID | None = Query(None),
    sort: str = Query("-created_at"),
    current_user_id: str = Depends(get_current_user_id_dependency),
) -> dict:
    """List concepts with cursor pagination and sort."""
    if sort not in _SORT_VALUES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid sort value. Allowed: {sorted(_SORT_VALUES)}",
        )

    async with get_db_session() as session:
        repo = ConceptRepository(session)
        concepts, pagination = await repo.list_paginated(
            user_id=UUID(current_user_id),
            cursor=cursor,
            limit=limit,
            source_id=source_id,
            sort=sort,
        )

    return {
        "items": [_concept_to_dict(c) for c in concepts],
        "pagination": pagination,
    }


@router.get("/{concept_id}", summary="Get a single concept by ID")
async def get_concept(
    concept_id: UUID,
    current_user_id: str = Depends(get_current_user_id_dependency),
) -> dict:
    """Return a single concept owned by the authenticated user."""
    async with get_db_session() as session:
        repo = ConceptRepository(session)
        concept = await repo.get_by_id(concept_id, UUID(current_user_id))

    if concept is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "type": "https://api.learnflow.ai/errors/resource-not-found",
                "title": "Not Found",
                "status": 404,
                "detail": "Concept not found.",
                "error_code": "RESOURCE_NOT_FOUND",
            },
        )
    return _concept_to_dict(concept)


@router.get("/{concept_id}/mastery", summary="Get mastery detail for a concept")
async def get_concept_mastery(
    concept_id: UUID,
    current_user_id: str = Depends(get_current_user_id_dependency),
) -> dict:
    """Return mastery details from concept_mastery_snapshots.

    Returns 404 if no snapshot exists (OD-2: 404 is correct for MVP; a default-zero
    response is not returned to avoid misleading data).

    TODO OD-4: trend field is not yet computed (no DB column). Returns null for MVP.
    When P1 analytics pipeline is built, compute trend from two most recent snapshots
    or add a trend column updated by the worker.
    """
    async with get_db_session() as session:
        concept_repo = ConceptRepository(session)
        concept = await concept_repo.get_by_id(concept_id, UUID(current_user_id))
        if concept is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "type": "https://api.learnflow.ai/errors/resource-not-found",
                    "title": "Not Found",
                    "status": 404,
                    "detail": "Concept not found.",
                    "error_code": "RESOURCE_NOT_FOUND",
                },
            )

        snapshot = await concept_repo.get_mastery(concept_id, UUID(current_user_id))

    if snapshot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "type": "https://api.learnflow.ai/errors/resource-not-found",
                "title": "Not Found",
                "status": 404,
                "detail": "No mastery data found for this concept.",
                "error_code": "RESOURCE_NOT_FOUND",
            },
        )

    return {
        "concept_id": str(concept_id),
        "concept_name": concept.name,
        "mastery_score": float(snapshot.mastery_score),
        "total_reviews": snapshot.total_reviews,
        "successful_reviews": snapshot.successful_reviews,
        "last_reviewed": snapshot.snapshot_at.isoformat() if snapshot.snapshot_at else None,
        "trend": None,  # TODO OD-4: add P1 analytics trend computation
    }


@router.get("/{concept_id}/sources", summary="Get source citations for a concept")
async def get_concept_sources(
    concept_id: UUID,
    cursor: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    current_user_id: str = Depends(get_current_user_id_dependency),
) -> dict:
    """Return paginated concept_source_links with chunk content preview and source title."""
    async with get_db_session() as session:
        repo = ConceptRepository(session)
        concept = await repo.get_by_id(concept_id, UUID(current_user_id))
        if concept is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "type": "https://api.learnflow.ai/errors/resource-not-found",
                    "title": "Not Found",
                    "status": 404,
                    "detail": "Concept not found.",
                    "error_code": "RESOURCE_NOT_FOUND",
                },
            )

        citations, pagination = await repo.get_source_citations(
            concept_id=concept_id,
            user_id=UUID(current_user_id),
            cursor=cursor,
            limit=limit,
        )

    return {
        "concept_id": str(concept_id),
        "concept_name": concept.name,
        "source_citations": [
            {
                "chunk_id": str(c["chunk_id"]),
                "source_id": str(c["source_id"]),
                "source_title": c["source_title"],
                "relevance": c["relevance"],
                "content_preview": c["content_preview"],
            }
            for c in citations
        ],
        "pagination": pagination,
    }
