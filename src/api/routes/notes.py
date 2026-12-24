# LearnFlow AI - Notes resource endpoints
# GET /notes, GET /notes/{id}, PATCH /notes/{id},
# GET /notes/{id}/versions, POST /notes/{id}/restore

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from src.infrastructure.auth.cognito import get_current_user_id
from src.infrastructure.repositories.note_repository import NoteRepository
from src.shared import get_logger
from src.shared.database import get_db_session
from src.shared.exceptions import AuthenticationError

router = APIRouter(prefix="/notes", tags=["Notes"])
logger = get_logger("notes")

security = HTTPBearer(auto_error=False)


async def get_current_user_id_dependency(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> str:
    """FastAPI dependency to get current user ID from JWT."""
    if not credentials:
        raise AuthenticationError("Missing authorization header")
    return await get_current_user_id(credentials.credentials)


# ---------------------------------------------------------------------------
# Request / response schemas (inline — no shared schemas module for KE yet)
# ---------------------------------------------------------------------------


class NoteItem(BaseModel):
    id: UUID
    source_id: UUID
    title: str
    content_md: str
    version: int
    citations: dict
    created_at: str
    updated_at: str

    class Config:
        """Pydantic model config."""

        from_attributes = True


class NotePatchRequest(BaseModel):
    title: str | None = None
    content_md: str | None = None
    citations: dict | None = None


class RestoreRequest(BaseModel):
    version: int


def _note_to_dict(note) -> dict:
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


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

_SORT_VALUES = {"updated_at", "-updated_at", "created_at", "-created_at", "title", "-title"}


@router.get("", summary="List all notes for the authenticated user")
async def list_notes(
    cursor: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    source_id: UUID | None = Query(None),
    sort: str = Query("-updated_at"),
    current_user_id: str = Depends(get_current_user_id_dependency),
) -> dict:
    """List notes with cursor pagination and sort."""
    if sort not in _SORT_VALUES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid sort value. Allowed: {sorted(_SORT_VALUES)}",
        )

    async with get_db_session() as session:
        repo = NoteRepository(session)
        notes, pagination = await repo.list_paginated(
            user_id=UUID(current_user_id),
            cursor=cursor,
            limit=limit,
            source_id=source_id,
            sort=sort,
        )

    return {
        "items": [_note_to_dict(n) for n in notes],
        "pagination": pagination,
    }


@router.get("/{note_id}", summary="Get a single note by ID")
async def get_note(
    note_id: UUID,
    current_user_id: str = Depends(get_current_user_id_dependency),
) -> dict:
    """Return a single note owned by the authenticated user."""
    async with get_db_session() as session:
        repo = NoteRepository(session)
        note = await repo.get_by_id(note_id, UUID(current_user_id))

    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "type": "https://api.learnflow.ai/errors/resource-not-found",
                "title": "Not Found",
                "status": 404,
                "detail": "Note not found.",
                "error_code": "RESOURCE_NOT_FOUND",
            },
        )
    return _note_to_dict(note)


@router.patch("/{note_id}", summary="Update a note (creates a new version)")
async def patch_note(
    note_id: UUID,
    body: NotePatchRequest,
    current_user_id: str = Depends(get_current_user_id_dependency),
) -> dict:
    """Update note content. Creates a new version row; prior content is preserved
    via parent_note_id chain (OD-1 linked-list strategy).
    """
    if body.title is None and body.content_md is None and body.citations is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "type": "https://api.learnflow.ai/errors/validation-error",
                "title": "Unprocessable Entity",
                "status": 422,
                "detail": "At least one field (title, content_md, or citations) must be provided.",
                "error_code": "VALIDATION_ERROR",
            },
        )

    # Validate field constraints
    if body.title is not None:
        stripped = body.title.strip()
        if len(stripped) == 0 or len(stripped) > 500:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="title must be 1-500 non-whitespace characters",
            )

    if body.content_md is not None and (len(body.content_md) == 0 or len(body.content_md) > 50000):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="content_md must be 1-50000 characters",
        )

    async with get_db_session() as session:
        repo = NoteRepository(session)
        existing = await repo.get_by_id(note_id, UUID(current_user_id))
        if existing is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "type": "https://api.learnflow.ai/errors/resource-not-found",
                    "title": "Not Found",
                    "status": 404,
                    "detail": "Note not found.",
                    "error_code": "RESOURCE_NOT_FOUND",
                },
            )

        # Create a new version row that points to the current row as parent
        new_note_data = {
            "source_id": existing.source_id,
            "title": body.title.strip() if body.title is not None else existing.title,
            "content_md": body.content_md if body.content_md is not None else existing.content_md,
            "citations": body.citations if body.citations is not None else existing.citations,
            "version": existing.version + 1,
            "parent_note_id": existing.id,
        }
        new_note = await repo.create(new_note_data, UUID(current_user_id))
        await session.commit()
        await session.refresh(new_note)
        return _note_to_dict(new_note)


@router.get("/{note_id}/versions", summary="List version history of a note")
async def list_note_versions(
    note_id: UUID,
    cursor: str | None = Query(None),
    limit: int = Query(20, ge=1, le=50),
    current_user_id: str = Depends(get_current_user_id_dependency),
) -> dict:
    """List the version history by traversing the parent_note_id chain."""
    async with get_db_session() as session:
        repo = NoteRepository(session)
        versions, pagination = await repo.get_version_chain(
            note_id=note_id,
            user_id=UUID(current_user_id),
            cursor=cursor,
            limit=limit,
        )

    if not versions and cursor is None:
        # Note not found or no versions
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "type": "https://api.learnflow.ai/errors/resource-not-found",
                "title": "Not Found",
                "status": 404,
                "detail": "Note not found.",
                "error_code": "RESOURCE_NOT_FOUND",
            },
        )

    items = [
        {
            "id": str(n.id),
            "version": n.version,
            "title": n.title,
            "content_md": n.content_md,
            "created_at": n.created_at.isoformat() if n.created_at else None,
        }
        for n in versions
    ]
    return {"items": items, "pagination": pagination}


@router.post("/{note_id}/restore", summary="Restore a prior version of a note")
async def restore_note_version(
    note_id: UUID,
    body: RestoreRequest,
    current_user_id: str = Depends(get_current_user_id_dependency),
) -> dict:
    """Restore a prior version by creating a new version whose content matches
    the target version. Does not delete any existing version rows.
    """
    if body.version < 1:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="version must be >= 1",
        )

    async with get_db_session() as session:
        repo = NoteRepository(session)
        # Get the full version chain starting from note_id
        all_versions, _ = await repo.get_version_chain(
            note_id=note_id,
            user_id=UUID(current_user_id),
            cursor=None,
            limit=1000,  # Retrieve all versions for this op
        )

    if not all_versions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "type": "https://api.learnflow.ai/errors/resource-not-found",
                "title": "Not Found",
                "status": 404,
                "detail": "Note not found.",
                "error_code": "RESOURCE_NOT_FOUND",
            },
        )

    # Find the target version
    target = next((v for v in all_versions if v.version == body.version), None)
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "type": "https://api.learnflow.ai/errors/resource-not-found",
                "title": "Not Found",
                "status": 404,
                "detail": f"Version {body.version} does not exist in this note's history.",
                "error_code": "RESOURCE_NOT_FOUND",
            },
        )

    # The current note is the one with the highest version
    current_note = max(all_versions, key=lambda n: n.version)

    async with get_db_session() as session:
        repo = NoteRepository(session)
        new_note_data = {
            "source_id": current_note.source_id,
            "title": target.title,
            "content_md": target.content_md,
            "citations": target.citations,
            "version": current_note.version + 1,
            "parent_note_id": current_note.id,
        }
        restored = await repo.create(new_note_data, UUID(current_user_id))
        await session.commit()
        await session.refresh(restored)
        return _note_to_dict(restored)
