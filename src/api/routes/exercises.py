# LearnFlow AI - Exercises Routes (P1 + P2)
# Application Coach API endpoints behind feature flags
from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from src.api.routes.auth import get_current_user_id_dependency as get_current_user_id
from src.api.schemas.exercises import (
    ExerciseAttemptCreate,
    ExerciseAttemptListResponse,
    ExerciseAttemptResponse,
    ExerciseCreate,
    ExerciseDifficultyLevelsResponse,
    ExerciseListResponse,
    ExerciseResponse,
    FreeRecallEvaluateRequest,
    FreeRecallEvaluateResponse,
)
from src.application.services.exercise_service import ExerciseService
from src.domain.fsrs.service import get_fsrs_service
from src.infrastructure.database.models import ExerciseAttempt, MemoryCard, ReviewLog
from src.infrastructure.feature_flags.service import get_feature_flag_service
from src.infrastructure.repositories.memory_repository import (
    ConceptMasteryRepository,
    MemoryCardRepository,
    ReviewLogRepository,
)
from src.shared import get_logger
from src.shared.database import get_db_session_for_user

router = APIRouter(prefix="/exercises", tags=["Application Coach (P1+P2)"])
logger = get_logger("exercises")


async def check_visual_studio_feature(request: Request) -> bool:
    """Check if visual_studio feature flag is enabled for user."""
    service = get_feature_flag_service()
    await service.initialize()
    user_id = getattr(request.state, "user_id", None)
    return service.is_enabled("visual_studio", user_id)


async def check_application_coach_feature(request: Request) -> bool:
    """Check if application_coach feature flag is enabled for user."""
    service = get_feature_flag_service()
    await service.initialize()
    user_id = getattr(request.state, "user_id", None)
    return service.is_enabled("application_coach", user_id)


# Dependency for exercise service
async def get_exercise_service() -> ExerciseService:
    """Get exercise service instance."""
    # This would be properly injected in production
    return ExerciseService()


@router.post(
    "",
    response_model=ExerciseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate exercise (P1 - Application Coach)",
    dependencies=[Depends(check_application_coach_feature)],
)
async def create_exercise(
    request: Request,
    exercise_data: ExerciseCreate,
    current_user_id: str = Depends(get_current_user_id),
    exercise_service: ExerciseService = Depends(get_exercise_service),
) -> ExerciseResponse:
    """Generate an applied exercise with rubric (Application Coach P1+P2).

    Supports difficulty levels: beginner, applied, interview
    Exercise types: scenario, coding, essay, mcq, project
    """
    logger.info(
        "Exercise generation requested", user_id=current_user_id, type=exercise_data.exercise_type
    )

    try:
        result = await exercise_service.generate_exercise(
            user_id=current_user_id,
            concept_id=exercise_data.concept_id,
            exercise_type=exercise_data.exercise_type,
            difficulty=exercise_data.difficulty,
            context=exercise_data.context,
        )
        return ExerciseResponse(**result)
    except Exception as e:
        logger.error("Exercise generation failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Exercise generation failed: {e!s}",
        )


@router.get(
    "",
    response_model=ExerciseListResponse,
    summary="List exercises (P1 - Application Coach)",
    dependencies=[Depends(check_application_coach_feature)],
)
async def list_exercises(
    request: Request,
    cursor: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    exercise_type: str | None = Query(None, pattern="^(scenario|coding|essay|mcq|project)$"),
    difficulty: str | None = Query(None, pattern="^(beginner|applied|interview)$"),
    current_user_id: str = Depends(get_current_user_id),
) -> ExerciseListResponse:
    """List user's exercises with pagination and filtering."""
    logger.debug("Exercises list requested", user_id=current_user_id)

    # TODO: Implement actual service call
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Exercise listing not implemented yet",
    )


@router.get(
    "/{exercise_id}",
    response_model=ExerciseResponse,
    summary="Get exercise (P1 - Application Coach)",
    dependencies=[Depends(check_application_coach_feature)],
)
async def get_exercise(
    request: Request,
    exercise_id: str,
    current_user_id: str = Depends(get_current_user_id),
) -> ExerciseResponse:
    """Get exercise by ID."""
    logger.debug("Exercise requested", exercise_id=exercise_id)

    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Exercise retrieval not implemented yet",
    )


@router.post(
    "/{exercise_id}/attempt",
    response_model=ExerciseAttemptResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit exercise attempt (P1 - Application Coach)",
    dependencies=[Depends(check_application_coach_feature)],
)
async def submit_exercise_attempt(
    request: Request,
    exercise_id: str,
    attempt_data: ExerciseAttemptCreate,
    current_user_id: str = Depends(get_current_user_id),
) -> ExerciseAttemptResponse:
    """Submit an exercise attempt for evaluation."""
    logger.info("Exercise attempt submitted", user_id=current_user_id, exercise_id=exercise_id)

    # TODO: Implement actual service call
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Exercise attempt submission not implemented yet",
    )


@router.get(
    "/{exercise_id}/attempts",
    response_model=ExerciseAttemptListResponse,
    summary="List exercise attempts (P1 - Application Coach)",
    dependencies=[Depends(check_application_coach_feature)],
)
async def list_exercise_attempts(
    request: Request,
    exercise_id: str,
    cursor: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    current_user_id: str = Depends(get_current_user_id),
) -> ExerciseAttemptListResponse:
    """List attempts for an exercise."""
    logger.debug("Exercise attempts list requested", exercise_id=exercise_id)

    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Exercise attempts listing not implemented yet",
    )


@router.get(
    "/{exercise_id}/attempts/{attempt_id}",
    response_model=ExerciseAttemptResponse,
    summary="Get exercise attempt (P1 - Application Coach)",
    dependencies=[Depends(check_application_coach_feature)],
)
async def get_exercise_attempt(
    request: Request,
    exercise_id: str,
    attempt_id: str,
    current_user_id: str = Depends(get_current_user_id),
) -> ExerciseAttemptResponse:
    """Get exercise attempt details."""
    logger.debug("Exercise attempt requested", exercise_id=exercise_id, attempt_id=attempt_id)

    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Exercise attempt retrieval not implemented yet",
    )


# ============================================================
# P2: Exercise Difficulty Levels
# ============================================================


@router.get(
    "/difficulty-levels",
    response_model=ExerciseDifficultyLevelsResponse,
    summary="Get available exercise difficulty levels (P2)",
    dependencies=[Depends(check_application_coach_feature)],
)
async def get_difficulty_levels(
    request: Request,
    current_user_id: str = Depends(get_current_user_id),
) -> ExerciseDifficultyLevelsResponse:
    """Get available exercise difficulty levels and their descriptions."""
    logger.debug("Difficulty levels requested", user_id=current_user_id)

    return ExerciseDifficultyLevelsResponse(
        levels=[
            {
                "id": "beginner",
                "name": "Beginner",
                "description": "Basic recall and understanding of concepts",
                "typical_duration_minutes": 10,
                "exercise_types": ["scenario", "mcq", "essay"],
            },
            {
                "id": "applied",
                "name": "Applied",
                "description": "Apply concept to realistic scenarios and problems",
                "typical_duration_minutes": 20,
                "exercise_types": ["scenario", "coding", "essay", "project"],
            },
            {
                "id": "interview",
                "name": "Interview",
                "description": "Interview-style questions requiring deep understanding and explanation",
                "typical_duration_minutes": 30,
                "exercise_types": ["scenario", "coding", "essay", "project"],
            },
        ]
    )


# ============================================================
# P2: Exercise Generation with Difficulty
# ============================================================


@router.post(
    "/generate",
    response_model=ExerciseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate exercise with difficulty level (P2)",
    dependencies=[Depends(check_application_coach_feature)],
)
async def generate_exercise_with_difficulty(
    request: Request,
    exercise_data: dict,  # Using dict for flexibility with P2 fields
    current_user_id: str = Depends(get_current_user_id),
    exercise_service: ExerciseService = Depends(get_exercise_service),
) -> ExerciseResponse:
    """Generate an applied exercise with specified difficulty level (P2).

    Supports difficulty levels: beginner, applied, interview
    Exercise types: scenario, coding, essay, mcq, project
    """
    logger.info("Exercise generation with difficulty requested", user_id=current_user_id)

    try:
        result = await exercise_service.generate_exercise(
            user_id=current_user_id,
            concept_id=exercise_data.get("concept_id"),
            exercise_type=exercise_data.get("exercise_type", "scenario"),
            difficulty=exercise_data.get("difficulty", "beginner"),
            context=exercise_data.get("context", ""),
        )
        return ExerciseResponse(**result)
    except Exception as e:
        logger.error("Exercise generation failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Exercise generation failed: {e!s}",
        )


# ============================================================
# P2: Free-Recall Endpoints
# ============================================================


@router.post(
    "/free-recall/generate",
    summary="Generate free-recall prompt (P2 - Memory Coach)",
    dependencies=[Depends(check_application_coach_feature)],
)
async def generate_free_recall(
    request: Request,
    request_data: dict,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    """Generate a free-recall prompt for a concept (P2).

    Prompt types: broad, specific, application, teaching
    """
    logger.info("Free-recall generation requested", user_id=current_user_id)
    # TODO: Implement actual service call
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Free-recall generation not implemented yet",
    )


# ============================================================
# P2: Calendar Sync Endpoints
# ============================================================


@router.post(
    "/calendar/sync",
    summary="Sync calendar with Google Calendar (P2)",
    dependencies=[Depends(check_visual_studio_feature)],
)
async def sync_calendar(
    request: Request,
    request_data: dict,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    """Sync study plans with Google Calendar (P2)."""
    logger.info("Calendar sync requested", user_id=current_user_id)
    # TODO: Implement actual service call
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Calendar sync not implemented yet",
    )


@router.get(
    "/calendar/export",
    summary="Export plan as ICS file (P2)",
    dependencies=[Depends(check_visual_studio_feature)],
)
async def export_calendar(
    request: Request,
    plan_id: str = Query(...),
    include_reviews: bool = Query(True),
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    """Export study plan as ICS file (P2)."""
    logger.info("ICS export requested", user_id=current_user_id, plan_id=plan_id)
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="ICS export not implemented yet",
    )


# ============================================================
# P2: Cross-Source Synthesis Endpoints
# ============================================================


@router.post(
    "/synthesis/generate",
    summary="Generate cross-source synthesis (P2)",
    dependencies=[Depends(check_application_coach_feature)],
)
async def generate_synthesis(
    request: Request,
    request_data: dict,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    """Generate cross-source synthesis report (P2).

    Types: compare, contrast, integrate, gap_analysis
    """
    logger.info("Synthesis generation requested", user_id=current_user_id)
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Synthesis generation not implemented yet",
    )


@router.get(
    "/synthesis/history",
    summary="List synthesis history (P2)",
    dependencies=[Depends(check_application_coach_feature)],
)
async def list_synthesis_history(
    request: Request,
    cursor: str = Query(None),
    limit: int = Query(20, ge=1, le=100),
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    """List user's synthesis reports (P2)."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Synthesis history not implemented yet",
    )


# ============================================================
# P2: Deadline Mode Endpoints
# ============================================================


@router.post(
    "/plans/deadline-mode",
    summary="Generate deadline-aware plan (P2)",
    dependencies=[Depends(check_application_coach_feature)],
)
async def generate_deadline_plan(
    request: Request,
    request_data: dict,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    """Generate deadline-aware study plan (P2)."""
    logger.info("Deadline mode plan requested", user_id=current_user_id)
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Deadline mode not implemented yet",
    )


@router.get(
    "/plans/{plan_id}/deadline-status",
    summary="Get deadline mode status (P2)",
    dependencies=[Depends(check_application_coach_feature)],
)
async def get_deadline_status(
    request: Request,
    plan_id: str,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    """Get deadline mode status for a plan (P2)."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Deadline status not implemented yet",
    )


# ============================================================
# P2: Visual Learning Studio Endpoints (Mindmaps/Infographics)
# ============================================================


@router.post(
    "/visual/mindmaps",
    summary="Generate mind map (P2 - Visual Learning Studio)",
    dependencies=[Depends(check_visual_studio_feature)],
)
async def create_mindmap(
    request: Request,
    request_data: dict,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    """Generate mind map from concepts (P2)."""
    logger.info("Mind map generation requested", user_id=current_user_id)
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Mind map generation not implemented yet",
    )


@router.get(
    "/visual/mindmaps",
    summary="List mind maps (P2)",
    dependencies=[Depends(check_visual_studio_feature)],
)
async def list_mindmaps(
    request: Request,
    cursor: str = Query(None),
    limit: int = Query(20, ge=1, le=100),
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Mind map listing not implemented yet",
    )


@router.get(
    "/visual/mindmaps/{mindmap_id}",
    summary="Get mind map (P2)",
    dependencies=[Depends(check_visual_studio_feature)],
)
async def get_mindmap(
    request: Request,
    mindmap_id: str,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Mind map retrieval not implemented yet",
    )


@router.post(
    "/visual/infographics",
    summary="Generate infographic (P2 - Visual Learning Studio)",
    dependencies=[Depends(check_visual_studio_feature)],
)
async def create_infographic(
    request: Request,
    request_data: dict,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    logger.info("Infographic generation requested", user_id=current_user_id)
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Infographic generation not implemented yet",
    )


@router.get(
    "/visual/infographics",
    summary="List infographics (P2)",
    dependencies=[Depends(check_visual_studio_feature)],
)
async def list_infographics(
    request: Request,
    cursor: str = Query(None),
    limit: int = Query(20, ge=1, le=100),
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Infographic listing not implemented yet",
    )


@router.get(
    "/visual/infographics/{infographic_id}",
    summary="Get infographic (P2)",
    dependencies=[Depends(check_visual_studio_feature)],
)
async def get_infographic(
    request: Request,
    infographic_id: str,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Infographic retrieval not implemented yet",
    )


@router.post(
    "/visual/export",
    summary="Export visual content (P2)",
    dependencies=[Depends(check_visual_studio_feature)],
)
async def export_visual(
    request: Request,
    export_data: dict,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    logger.info("Visual export requested", user_id=current_user_id)
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Visual export not implemented yet",
    )


# ============================================================
# P2: Cross-Source Synthesis Endpoints
# ============================================================


@router.post(
    "/synthesis/generate",
    summary="Generate cross-source synthesis (P2)",
    dependencies=[Depends(check_application_coach_feature)],
)
async def generate_synthesis(
    request: Request,
    request_data: dict,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    """Generate cross-source synthesis report (P2).

    Types: compare, contrast, integrate, gap_analysis
    """
    logger.info("Synthesis generation requested", user_id=current_user_id)
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Synthesis generation not implemented yet",
    )


@router.get(
    "/synthesis/history",
    summary="List synthesis history (P2)",
    dependencies=[Depends(check_application_coach_feature)],
)
async def list_synthesis_history(
    request: Request,
    cursor: str = Query(None),
    limit: int = Query(20, ge=1, le=100),
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Synthesis history not implemented yet",
    )


# ============================================================
# P2: Deadline Mode Endpoints
# ============================================================


@router.post(
    "/plans/deadline-mode",
    summary="Generate deadline-aware plan (P2)",
    dependencies=[Depends(check_application_coach_feature)],
)
async def generate_deadline_plan(
    request: Request,
    request_data: dict,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    """Generate deadline-aware study plan (P2)."""
    logger.info("Deadline mode plan requested", user_id=current_user_id)
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Deadline mode not implemented yet",
    )


@router.get(
    "/plans/{plan_id}/deadline-status",
    summary="Get deadline mode status (P2)",
    dependencies=[Depends(check_application_coach_feature)],
)
async def get_deadline_status(
    request: Request,
    plan_id: str,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Deadline status not implemented yet",
    )


# ============================================================
# P2: Free-Recall Endpoints
# ============================================================


@router.post(
    "/free-recall/evaluate",
    summary="Evaluate free-recall response (P2 - Memory Coach)",
    response_model=FreeRecallEvaluateResponse,
    dependencies=[Depends(check_application_coach_feature)],
)
async def evaluate_free_recall_canonical(
    request_data: FreeRecallEvaluateRequest,
    current_user_id: str = Depends(get_current_user_id),
) -> FreeRecallEvaluateResponse:
    """Evaluate a free-recall response against a card's content (canonical path).

    M3-F04: MVP implementation using deterministic keyword matching.
    No LLM calls required at MVP level.

    Rating derived from score:
    - score >= 0.9 → Easy (4)
    - score >= 0.7 → Good (3)
    - score >= 0.4 → Hard (2)
    - score < 0.4 → Again (1)
    """
    return await evaluate_free_recall(request_data, current_user_id)


@router.post(
    "/memory/free-recall/evaluate",
    summary="Evaluate free-recall response (P2 - Memory Coach) - legacy alias",
    response_model=FreeRecallEvaluateResponse,
    dependencies=[Depends(check_application_coach_feature)],
    include_in_schema=False,
)
async def evaluate_free_recall_alias(
    request_data: FreeRecallEvaluateRequest,
    current_user_id: str = Depends(get_current_user_id),
) -> FreeRecallEvaluateResponse:
    """Evaluate a free-recall response against a card's content (legacy alias path).

    This endpoint is an alias for /exercises/free-recall/evaluate for backward compatibility.
    """
    return await evaluate_free_recall(request_data, current_user_id)


async def evaluate_free_recall(
    request_data: FreeRecallEvaluateRequest,
    current_user_id: str,
) -> FreeRecallEvaluateResponse:
    """Evaluate a free-recall response against a card's content (shared implementation).

    M3-F04: MVP implementation using deterministic keyword matching.
    No LLM calls required at MVP level.

    Rating derived from score:
    - score >= 0.9 → Easy (4)
    - score >= 0.7 → Good (3)
    - score >= 0.4 → Hard (2)
    - score < 0.4 → Again (1)
    """
    logger.info(
        "Free-recall evaluation requested", user_id=current_user_id, card_id=request_data.card_id
    )

    uid = UUID(current_user_id)

    # Get the card
    async with get_db_session_for_user(current_user_id) as session:
        card_repo = MemoryCardRepository(session)
        card = await card_repo.get_by_id(request_data.card_id, uid)
        if not card:
            raise HTTPException(status_code=404, detail="Memory card not found")

        # Evaluate the answer
        evaluation = _evaluate_free_recall_answer(
            card.front_md, card.back_md, request_data.user_answer
        )

        if evaluation.get("evaluation_status") == "unevaluable":
            return FreeRecallEvaluateResponse(**evaluation)

        # --- MASTERY GUARD (P0) ---
        # An unevaluable, empty, or contradictory answer must NOT update FSRS state
        # or mastery. Only answers that are substantive AND score > 0.5 count.
        is_evaluable = (
            evaluation.get("score") is not None
            and evaluation.get("evaluation_status") != "unevaluable"
            and len((request_data.user_answer or "").strip()) >= 10
        )
        evaluation_score = evaluation.get("score") or 0.0

        if not is_evaluable:
            # Record the attempt as unevaluable but skip FSRS + mastery update
            evaluation["evaluation_status"] = "unevaluable"
            attempt = ExerciseAttempt(
                user_id=uid,
                exercise_id=None,
                answer_md=request_data.user_answer,
                evaluation=evaluation,
                mastery_delta=0.0,
                attempted_at=datetime.utcnow(),
            )
            session.add(attempt)
            await session.commit()
            return FreeRecallEvaluateResponse(**evaluation)

        # --- MASTERY GUARD (P0) ---
        # An unevaluable, empty, or contradictory answer must NOT update FSRS state
        # or mastery. Only answers that are substantive AND score > 0.5 count.
        is_evaluable = (
            evaluation.get("score") is not None
            and evaluation.get("evaluation_status") != "unevaluable"
            and len((request_data.user_answer or "").strip()) >= 10
        )
        evaluation_score = evaluation.get("score") or 0.0

        if not is_evaluable:
            # Record the attempt as unevaluable but skip FSRS + mastery update
            evaluation["evaluation_status"] = "unevaluable"
            attempt = ExerciseAttempt(
                user_id=uid,
                exercise_id=None,
                answer_md=request_data.user_answer,
                evaluation=evaluation,
                mastery_delta=0.0,
                attempted_at=datetime.utcnow(),
            )
            session.add(attempt)
            await session.commit()
            return FreeRecallEvaluateResponse(**evaluation)

        # Determine rating based on score
        if evaluation_score >= 0.9:
            rating = 4  # Easy
        elif evaluation_score >= 0.7:
            rating = 3  # Good
        elif evaluation_score >= 0.4:
            rating = 2  # Hard
        else:
            rating = 1  # Again

        # Process via FSRS
        fsrs_service = get_fsrs_service()
        card_state = fsrs_service.get_state_from_card(card)
        last_review = card.fsrs_last_review or card.fsrs_due
        now = datetime.now(tz=last_review.tzinfo)
        fsrs_review = fsrs_service.review_card(
            card_state, rating, now=now, last_review_date=last_review
        )

        # Update card state
        new_status = "review" if fsrs_review.scheduled_days >= 1 else "learning"

        from sqlalchemy import update

        update_stmt = (
            update(MemoryCard)
            .where(MemoryCard.id == request_data.card_id, MemoryCard.user_id == uid)
            .values(
                fsrs_stability=int(fsrs_review.stability * 1000),
                fsrs_difficulty=max(0, min(10, round(fsrs_review.difficulty))),
                fsrs_due=fsrs_review.due,
                fsrs_last_review=now,
                fsrs_reps=fsrs_review.reps,
                fsrs_lapses=fsrs_review.lapses,
                fsrs_scheduled_days=fsrs_review.scheduled_days,
                status=new_status,
                updated_at=now,
            )
        )

        # Capture the original values before the ORM synchronizes the card update.
        review_log = ReviewLog(
            user_id=uid,
            card_id=request_data.card_id,
            rating=rating,
            elapsed_ms=0,
            fsrs_stability_before=card.fsrs_stability,
            fsrs_difficulty_before=card.fsrs_difficulty,
            fsrs_stability_after=int(fsrs_review.stability * 1000),
            fsrs_difficulty_after=max(0, min(10, round(fsrs_review.difficulty))),
            fsrs_due_before=card.fsrs_due,
            fsrs_due_after=fsrs_review.due,
        )
        await session.execute(update_stmt)
        session.add(review_log)
        await session.flush()

        # Update concept mastery snapshot
        if card.concept_id:
            review_repo = ReviewLogRepository(session)
            total, successful = await review_repo.count_reviews_for_concept(uid, card.concept_id)
            mastery_score = max(0.0, min(1.0, successful / max(total, 1)))
            mastery_repo = ConceptMasteryRepository(session)
            await mastery_repo.create_snapshot(
                user_id=uid,
                concept_id=card.concept_id,
                mastery_score=mastery_score,
                total_reviews=total,
                successful_reviews=successful,
            )

            evaluation["mastery_score"] = mastery_score

        # Free recall has no application exercise FK. The review log records this attempt.

        await session.commit()

    return FreeRecallEvaluateResponse(**evaluation)


@router.post(
    "/memory/free-recall/generate",
    summary="Generate free-recall prompt (P2 - Memory Coach)",
    dependencies=[Depends(check_application_coach_feature)],
)
async def generate_free_recall(
    request: Request,
    request_data: dict,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    logger.info("Free-recall generation requested", user_id=current_user_id)
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Free-recall generation not implemented yet",
    )


def _evaluate_free_recall_answer(front: str, back: str, user_answer: str) -> dict[str, Any]:
    """Evaluate free-recall answer using keyword matching.

    Returns score, correct, feedback, key_points_hit, key_points_missed.
    """
    # Abbreviation expansion map
    ABBREVIATION_MAP = {
        "bp": "backpropagation",
        "nlp": "natural language processing",
        "ml": "machine learning",
        "dl": "deep learning",
        "nn": "neural network",
        "fsrs": "free spaced repetition scheduler",
        "api": "application programming interface",
    }

    # Static synonym dictionary
    SYNONYM_DICT = {
        "compute": "calculate",
        "calculated": "calculate",
        "algorithm": "method",
        "method": "algorithm",
        "gradient": "derivative",
        "derivative": "gradient",
        "network": "model",
        "model": "network",
    }

    def expand_abbreviations(text: str) -> str:
        """Expand technical abbreviations in text."""
        words = text.lower().split()
        expanded = []
        for word in words:
            expanded.append(ABBREVIATION_MAP.get(word, word))
        return " ".join(expanded)

    def has_synonym(user_word: str, ref_word: str) -> bool:
        """Check if user_word is a synonym of ref_word using static dictionary."""
        # Check both directions
        if user_word in SYNONYM_DICT and SYNONYM_DICT[user_word] == ref_word:
            return True
        return ref_word in SYNONYM_DICT and SYNONYM_DICT[ref_word] == user_word

    def detect_negation(answer: str, key_terms: list[str]) -> bool:
        """Detect if any key term is negated in the answer.

        Returns True if a negation word (not, isn't, doesn't, never, no)
        appears adjacent to a key term that the reference has positively.
        """
        negation_words = {"not", "isn't", "doesn't", "never", "no"}
        answer_lower = answer.lower()

        for term in key_terms:
            # Find the term in the answer
            term_lower = term.lower()
            if term_lower in answer_lower:
                # Get the position of the term
                pos = answer_lower.find(term_lower)
                if pos >= 0:
                    # Check surrounding words for negation
                    start = max(0, pos - 20)  # Look back 20 chars
                    end = min(len(answer_lower), pos + len(term_lower) + 20)  # Look ahead 20 chars
                    context = answer_lower[start:end]

                    # Check if any negation word is near the term
                    for neg in negation_words:
                        # Simple check: negation word appears before the term in the context
                        neg_pos = context.find(neg)
                        if neg_pos >= 0:
                            # Make sure it's not part of another word
                            before_text = context[:neg_pos]
                            if before_text and not before_text[-1].isalnum():
                                return True
                            # Also check if there's a space before the negation
                            if " " in before_text:
                                last_space = before_text.rfind(" ")
                                word_before = (
                                    before_text[last_space + 1 :]
                                    if last_space >= 0
                                    else before_text
                                )
                                if word_before in negation_words or word_before == "n't":
                                    return True

        return False

    # Pre-process: expand abbreviations in both answer and reference
    back_expanded = expand_abbreviations(back)
    front_expanded = expand_abbreviations(front)
    answer_expanded = expand_abbreviations(user_answer)

    # Extract keywords from the back (correct answer)
    back_lower = back_expanded.lower()
    front_lower = front_expanded.lower()
    answer_lower = answer_expanded.lower()

    # Simple keyword extraction: split on whitespace and punctuation, filter short words
    import re

    back_words = set(re.findall(r"\b[a-zA-Z]{3,}\b", back_lower))
    front_words = set(re.findall(r"\b[a-zA-Z]{3,}\b", front_lower))

    # Key points are words in back but not in front (unique key facts)
    key_points = list(back_words - front_words)
    # Fallback: use all words if no unique points
    if not key_points:
        key_points = list(back_words)

    # Extract user keywords
    user_words = set(re.findall(r"\b[a-zA-Z]{3,}\b", answer_lower))

    # Calculate overlap
    hit_points = []
    missed_points = []
    for point in key_points:
        if point in user_words or len(point) <= 3:  # Short words always match partially
            hit_points.append(point)
        else:
            # Check for partial matches (substrings)
            partial_match = False
            for user_word in user_words:
                if point in user_word or user_word in point:
                    partial_match = True
                    break
            if partial_match:
                hit_points.append(point)
            else:
                missed_points.append(point)

    # Calculate score as ratio of hits to total
    total_points = len(key_points) if key_points else 1
    score = len(hit_points) / total_points

    # Boost score for any user answer
    if user_answer.strip():
        user_token_count = len(user_words)
        if user_token_count > 0:
            # Partial credit for any meaningful answer
            score = max(score, 0.5 * min(user_token_count / max(total_points, 1), 1.0))

    # Negation detection: if answer negates a key term that reference has positively,
    # reduce score by 0.3 per negated term (floor 0.0)
    if detect_negation(user_answer, key_points):
        negated_count = sum(1 for kp in key_points if kp.lower() in user_answer.lower())
        score = max(0.0, score - 0.3 * negated_count)

    # Empty / whitespace answers score 0.0, correct=False, all key points missed
    if not user_answer.strip():
        return {
            "score": 0.0,
            "correct": False,
            "feedback": "No answer provided",
            "key_points_hit": [],
            "key_points_missed": key_points[:5],
        }

    # Low-score guard: score < 0.3 AND answer length < 10 chars → treat as "unable to evaluate"
    if score < 0.3 and len(user_answer.strip()) < 10:
        return {
            "score": 0.0,
            "correct": False,
            "evaluation_status": "unevaluable",
            "feedback": "Unable to evaluate answer - too short or unclear",
            "key_points_hit": [],
            "key_points_missed": key_points[:5],
        }

    correct = score >= 0.7

    # Generate feedback
    if correct:
        feedback = f"Good recall! You covered key points: {', '.join(hit_points[:3])}{'...' if len(hit_points) > 3 else ''}"
    else:
        feedback = f"Review these points: {', '.join(missed_points[:3])}{'...' if len(missed_points) > 3 else ''}"

    return {
        "score": round(score, 3),
        "correct": correct,
        "feedback": feedback,
        "key_points_hit": hit_points[:5],  # Limit to 5
        "key_points_missed": missed_points[:5],
    }


# ============================================================
# P2: Calendar & ICS Endpoints
# ============================================================


@router.post(
    "/calendar/sync",
    summary="Sync calendar with Google Calendar (P2)",
    dependencies=[Depends(check_visual_studio_feature)],
)
async def sync_calendar(
    request: Request,
    request_data: dict,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    logger.info("Calendar sync requested", user_id=current_user_id)
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Calendar sync not implemented yet",
    )


@router.get(
    "/calendar/export",
    summary="Export plan as ICS file (P2)",
    dependencies=[Depends(check_visual_studio_feature)],
)
async def export_calendar(
    request: Request,
    plan_id: str = Query(...),
    include_reviews: bool = Query(True),
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    logger.info("ICS export requested", user_id=current_user_id, plan_id=plan_id)
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="ICS export not implemented yet",
    )


@router.get(
    "/calendar/events",
    summary="List calendar events (P2)",
    dependencies=[Depends(check_visual_studio_feature)],
)
async def list_calendar_events(
    request: Request,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Calendar events listing not implemented yet",
    )
