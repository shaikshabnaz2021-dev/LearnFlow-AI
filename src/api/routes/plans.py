# LearnFlow AI - Plans Routes
# Study Coach API endpoints

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi import status as http_status
from sqlalchemy import select

from src.api.routes.auth import get_current_user_id_dependency as get_current_user_id
from src.api.schemas.plans import (
    FocusSessionCreate,
    FocusSessionListResponse,
    FocusSessionResponse,
    FocusSessionUpdate,
    PlanItemCreate,
    PlanItemListResponse,
    PlanItemResponse,
    PlanItemUpdate,
    RescheduleApplyRequest,
    RescheduleProposalRequest,
    RescheduleProposalResponse,
    SessionStatsResponse,
    StudyPlanCreate,
    StudyPlanListResponse,
    StudyPlanResponse,
    StudyPlanUpdate,
    TodayPlanResponse,
)
from src.application.services.plan_service import FocusSessionService, PlanService
from src.domain.scheduling.service import get_scheduler
from src.infrastructure.database.models import PlanItem, StudyPlan
from src.infrastructure.repositories.memory_repository import MemoryCardRepository
from src.infrastructure.repositories.plan_repository import (
    FocusSessionRepository,
    PlanItemRepository,
    StudyPlanRepository,
)
from src.shared import get_logger
from src.shared.database import get_db_session_for_user

router = APIRouter(prefix="/plans", tags=["Study Coach"])
logger = get_logger("plans")


async def get_plan_service(current_user_id: str = Depends(get_current_user_id)) -> PlanService:
    """Get plan service instance with dependencies."""
    async with get_db_session_for_user(current_user_id) as session:
        yield PlanService(session)


async def get_focus_service(
    current_user_id: str = Depends(get_current_user_id),
) -> FocusSessionService:
    """Get focus session service instance."""
    async with get_db_session_for_user(current_user_id) as session:
        yield FocusSessionService()


@router.post(
    "",
    response_model=StudyPlanResponse,
    status_code=http_status.HTTP_201_CREATED,
    summary="Create study plan",
)
async def create_study_plan(
    request: Request,
    plan_data: StudyPlanCreate,
    current_user_id: str = Depends(get_current_user_id),
) -> StudyPlanResponse:
    logger.info("Study plan creation requested", user_id=current_user_id)

    async with get_db_session_for_user(current_user_id) as session:
        plan_repo = StudyPlanRepository(session)

        plan = StudyPlan(
            user_id=UUID(current_user_id),
            name=plan_data.name,
            description=plan_data.description,
            goals=plan_data.goals or [],
            start_date=plan_data.start_date,
            end_date=plan_data.end_date,
            weekly_availability=plan_data.weekly_availability.model_dump(mode="json"),
            session_duration_minutes=plan_data.session_duration_minutes or 30,
            status="active",
        )
        result = await plan_repo.create(plan)
        await session.commit()

    return StudyPlanResponse(
        id=result.id,
        user_id=str(result.user_id),
        name=result.name,
        description=result.description,
        goals=result.goals,
        start_date=result.start_date,
        end_date=result.end_date,
        weekly_availability=result.weekly_availability,
        session_duration_minutes=result.session_duration_minutes,
        status=result.status,
        created_at=result.created_at,
        updated_at=result.updated_at,
    )


@router.get(
    "",
    response_model=StudyPlanListResponse,
    summary="List study plans",
)
async def list_study_plans(
    request: Request,
    cursor: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    status: str | None = Query(None, pattern="^(active|paused|completed|archived)$"),
    current_user_id: str = Depends(get_current_user_id),
) -> StudyPlanListResponse:
    logger.debug("Study plans list requested", user_id=current_user_id)

    async with get_db_session_for_user(current_user_id) as session:
        plan_repo = StudyPlanRepository(session)
        plans, pagination = await plan_repo.list_paginated(
            user_id=UUID(current_user_id),
            cursor=cursor,
            limit=limit,
            sort="-created_at",
            filters={"status": status} if status else None,
        )

    return StudyPlanListResponse(
        items=[StudyPlanResponse.model_validate(p) for p in plans],
        pagination=pagination,
    )


@router.get(
    "/today",
    response_model=TodayPlanResponse,
    summary="Get today's merged plan",
)
async def get_today_plan(
    request: Request,
    current_user_id: str = Depends(get_current_user_id),
) -> TodayPlanResponse:
    logger.debug("Today's plan requested", user_id=current_user_id)

    async with get_db_session_for_user(current_user_id) as session:
        card_repo = MemoryCardRepository(session)

        due_cards = await card_repo.list_due_cards(UUID(current_user_id), limit=50)

        # Due card IDs are not plan item IDs and cannot be used to start a focus session.
        scheduled = await PlanItemRepository(session).list_due_today(UUID(current_user_id))
        plan_items = [PlanItemResponse.model_validate(item) for item in scheduled]
        total_minutes = sum(
            int((item.scheduled_end - item.scheduled_start).total_seconds() / 60)
            for item in plan_items
        )

    today = datetime.now(UTC).date()
    return TodayPlanResponse(
        date=today.isoformat(),
        plan_items=plan_items,
        due_reviews=[{"card_id": str(c.id), "concept_name": "Unknown"} for c in due_cards],
        total_estimated_minutes=total_minutes,
    )


# ---------------------------------------------------------------------------
# Focus Sessions — these MUST be registered before /{plan_id} routes so that
# GET /plans/sessions is not swallowed by GET /plans/{plan_id}.
# ---------------------------------------------------------------------------


@router.post(
    "/sessions",
    response_model=FocusSessionResponse,
    status_code=http_status.HTTP_201_CREATED,
    summary="Start focus session",
)
async def start_focus_session(
    request: Request,
    session_data: FocusSessionCreate,
    current_user_id: str = Depends(get_current_user_id),
) -> FocusSessionResponse:
    logger.info("Focus session start requested", user_id=current_user_id)

    async with get_db_session_for_user(current_user_id) as session:
        focus_repo = FocusSessionRepository(session)
        item = None
        if session_data.plan_item_id:
            item = await session.scalar(
                select(PlanItem)
                .where(
                    PlanItem.id == session_data.plan_item_id,
                    PlanItem.user_id == UUID(current_user_id),
                )
                .with_for_update()
            )
            if item is None:
                raise HTTPException(status_code=404, detail="Plan item not found")
            if item.status == "in_progress" and item.actual_session_id:
                active = await focus_repo.get_by_id(item.actual_session_id, UUID(current_user_id))
                if active and active.ended_at is None:
                    return FocusSessionResponse.model_validate(active)
            if item.status not in ("planned", "in_progress"):
                raise HTTPException(status_code=409, detail="Plan item is no longer available")

        focus_session = await focus_repo.create_session(
            user_id=UUID(current_user_id),
            plan_item_id=session_data.plan_item_id,
            concept_id=session_data.concept_id,
            planned_duration_minutes=session_data.planned_duration_minutes,
            session_type=session_data.session_type,
        )
        if item:
            item.status = "in_progress"
            item.actual_session_id = focus_session.id
        await session.commit()

    return FocusSessionResponse.model_validate(focus_session)


@router.get(
    "/sessions",
    response_model=FocusSessionListResponse,
    summary="List focus sessions",
)
async def list_focus_sessions(
    request: Request,
    cursor: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    current_user_id: str = Depends(get_current_user_id),
) -> FocusSessionListResponse:
    logger.debug("Focus sessions list requested", user_id=current_user_id)

    async with get_db_session_for_user(current_user_id) as session:
        focus_repo = FocusSessionRepository(session)
        sessions, pagination = await focus_repo.list_by_user(
            user_id=UUID(current_user_id),
            limit=limit,
            cursor=cursor,
        )

    return FocusSessionListResponse(
        items=[FocusSessionResponse.model_validate(s) for s in sessions],
        pagination=pagination,
    )


@router.get(
    "/sessions/stats",
    response_model=SessionStatsResponse,
    summary="Get session statistics",
)
async def get_session_stats(
    request: Request,
    current_user_id: str = Depends(get_current_user_id),
) -> SessionStatsResponse:
    logger.debug("Session stats requested", user_id=current_user_id)

    async with get_db_session_for_user(current_user_id) as session:
        focus_repo = FocusSessionRepository(session)
        stats = await focus_repo.get_session_stats(UUID(current_user_id))

    return SessionStatsResponse(
        total_sessions=stats["total_sessions"],
        total_minutes=stats["total_minutes"],
        avg_session_minutes=stats["avg_minutes"],
        sessions_this_week=stats.get("sessions_this_week", 0),
        minutes_this_week=stats.get("minutes_this_week", 0),
    )


@router.get(
    "/sessions/{session_id}",
    response_model=FocusSessionResponse,
    summary="Get focus session",
)
async def get_focus_session(
    request: Request,
    session_id: str,
    current_user_id: str = Depends(get_current_user_id),
) -> FocusSessionResponse:
    logger.debug("Focus session requested", session_id=session_id)

    async with get_db_session_for_user(current_user_id) as session:
        focus_repo = FocusSessionRepository(session)
        focus_session = await focus_repo.get_by_id(UUID(session_id), UUID(current_user_id))
        if not focus_session:
            raise HTTPException(status_code=404, detail="Focus session not found")

    return FocusSessionResponse.model_validate(focus_session)


@router.patch(
    "/sessions/{session_id}",
    response_model=FocusSessionResponse,
    summary="End focus session",
)
async def end_focus_session(
    request: Request,
    session_id: str,
    update_data: FocusSessionUpdate,
    current_user_id: str = Depends(get_current_user_id),
) -> FocusSessionResponse:
    logger.info("Focus session end requested", session_id=session_id)

    async with get_db_session_for_user(current_user_id) as session:
        focus_repo = FocusSessionRepository(session)
        metrics = update_data.metrics or {}
        actual_duration = update_data.actual_duration_minutes

        focus_session = await focus_repo.end_session(
            session_id=UUID(session_id),
            user_id=UUID(current_user_id),
            metrics=metrics,
        )
        if not focus_session:
            raise HTTPException(status_code=404, detail="Focus session not found")

        if actual_duration is not None:
            focus_session.actual_duration_minutes = actual_duration
            await session.commit()

    return FocusSessionResponse.model_validate(focus_session)


# ---------------------------------------------------------------------------
# Study Plans — /{plan_id} wildcard routes come AFTER all fixed-path routes
# ---------------------------------------------------------------------------


@router.get(
    "/{plan_id}",
    response_model=StudyPlanResponse,
    summary="Get study plan",
)
async def get_study_plan(
    request: Request,
    plan_id: str,
    current_user_id: str = Depends(get_current_user_id),
) -> StudyPlanResponse:
    logger.debug("Study plan requested", user_id=current_user_id, plan_id=plan_id)

    async with get_db_session_for_user(current_user_id) as session:
        plan_repo = StudyPlanRepository(session)
        plan = await plan_repo.get_with_items(UUID(plan_id), UUID(current_user_id))
        if not plan:
            raise HTTPException(status_code=404, detail="Study plan not found")

    return StudyPlanResponse.model_validate(plan)


@router.patch(
    "/{plan_id}",
    response_model=StudyPlanResponse,
    summary="Update study plan",
)
async def update_study_plan(
    request: Request,
    plan_id: str,
    update_data: StudyPlanUpdate,
    current_user_id: str = Depends(get_current_user_id),
) -> StudyPlanResponse:
    logger.info("Study plan update requested", user_id=current_user_id, plan_id=plan_id)

    async with get_db_session_for_user(current_user_id) as session:
        plan_repo = StudyPlanRepository(session)
        plan = await plan_repo.get_by_id(UUID(plan_id), UUID(current_user_id))
        if not plan:
            raise HTTPException(status_code=404, detail="Study plan not found")

        update_dict = update_data.model_dump(exclude_unset=True)
        for key, value in update_dict.items():
            setattr(plan, key, value)
        plan.updated_at = datetime.utcnow()
        await session.commit()
        await session.refresh(plan)

    return StudyPlanResponse.model_validate(plan)


@router.delete(
    "/{plan_id}",
    status_code=http_status.HTTP_204_NO_CONTENT,
    summary="Delete study plan",
)
async def delete_study_plan(
    request: Request,
    plan_id: str,
    current_user_id: str = Depends(get_current_user_id),
) -> None:
    logger.warning("Study plan deletion requested", user_id=current_user_id, plan_id=plan_id)

    async with get_db_session_for_user(current_user_id) as session:
        plan_repo = StudyPlanRepository(session)
        plan = await plan_repo.get_by_id(UUID(plan_id), UUID(current_user_id))
        if not plan:
            raise HTTPException(status_code=404, detail="Study plan not found")

        await plan_repo.delete(plan)
        await session.commit()


@router.post(
    "/{plan_id}/items",
    response_model=PlanItemResponse,
    status_code=http_status.HTTP_201_CREATED,
    summary="Add plan item",
)
async def add_plan_item(
    request: Request,
    plan_id: str,
    item_data: PlanItemCreate,
    current_user_id: str = Depends(get_current_user_id),
) -> PlanItemResponse:
    logger.info("Plan item creation requested", user_id=current_user_id, plan_id=plan_id)

    if str(item_data.plan_id) != plan_id:
        raise HTTPException(
            status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="plan_id in body must match URL",
        )

    async with get_db_session_for_user(current_user_id) as session:
        plan_repo = StudyPlanRepository(session)
        plan = await plan_repo.get_by_id(UUID(plan_id), UUID(current_user_id))
        if not plan:
            raise HTTPException(status_code=404, detail="Study plan not found")

        item_repo = PlanItemRepository(session)
        item = PlanItem(
            plan_id=UUID(plan_id),
            user_id=UUID(current_user_id),
            concept_id=item_data.concept_id,
            source_id=item_data.source_id,
            item_type=item_data.item_type,
            title=item_data.title,
            description=item_data.description,
            scheduled_start=item_data.scheduled_start,
            scheduled_end=item_data.scheduled_end,
            priority=item_data.priority or 3,
            status="planned",
        )
        result = await item_repo.create(item)
        await session.commit()

    return PlanItemResponse.model_validate(result)


@router.get(
    "/{plan_id}/items",
    response_model=PlanItemListResponse,
    summary="List plan items",
)
async def list_plan_items(
    request: Request,
    plan_id: str,
    cursor: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    current_user_id: str = Depends(get_current_user_id),
) -> PlanItemListResponse:
    logger.debug("Plan items list requested", user_id=current_user_id, plan_id=plan_id)

    async with get_db_session_for_user(current_user_id) as session:
        item_repo = PlanItemRepository(session)
        items = await item_repo.list_by_plan(UUID(plan_id), UUID(current_user_id))

    return PlanItemListResponse(
        items=[PlanItemResponse.model_validate(i) for i in items],
        pagination={"next_cursor": None, "prev_cursor": None, "limit": limit, "has_more": False},
    )


@router.patch(
    "/items/{item_id}",
    response_model=PlanItemResponse,
    summary="Update plan item",
)
async def update_plan_item(
    request: Request,
    item_id: str,
    update_data: PlanItemUpdate,
    current_user_id: str = Depends(get_current_user_id),
) -> PlanItemResponse:
    logger.info("Plan item update requested", user_id=current_user_id, item_id=item_id)

    async with get_db_session_for_user(current_user_id) as session:
        item_repo = PlanItemRepository(session)
        item = await item_repo.get_by_id(UUID(item_id), UUID(current_user_id))
        if not item:
            raise HTTPException(status_code=404, detail="Plan item not found")

        update_dict = update_data.model_dump(exclude_unset=True)
        if update_data.status == "completed" and item.actual_session_id:
            focus = await FocusSessionRepository(session).get_by_id(
                item.actual_session_id, UUID(current_user_id)
            )
            if focus and focus.plan_item_id == item.id and focus.ended_at is None:
                focus.ended_at = datetime.now(UTC)
                elapsed = focus.ended_at - focus.started_at
                focus.actual_duration_minutes = max(0, int(elapsed.total_seconds() / 60))
        for key, value in update_dict.items():
            setattr(item, key, value)
        item.updated_at = datetime.now(UTC)
        await session.commit()
        await session.refresh(item)

    return PlanItemResponse.model_validate(item)


@router.delete(
    "/items/{item_id}",
    status_code=http_status.HTTP_204_NO_CONTENT,
    summary="Delete plan item",
)
async def delete_plan_item(
    request: Request,
    item_id: str,
    current_user_id: str = Depends(get_current_user_id),
) -> None:
    logger.warning("Plan item deletion requested", item_id=item_id)

    async with get_db_session_for_user(current_user_id) as session:
        item_repo = PlanItemRepository(session)
        item = await item_repo.get_by_id(UUID(item_id), UUID(current_user_id))
        if not item:
            raise HTTPException(status_code=404, detail="Plan item not found")

        await item_repo.delete(item)
        await session.commit()


@router.post(
    "/{plan_id}/reschedule",
    response_model=RescheduleProposalResponse,
    summary="Propose reschedule",
)
async def propose_reschedule(
    request: Request,
    plan_id: str,
    reschedule_data: RescheduleProposalRequest,
    current_user_id: str = Depends(get_current_user_id),
) -> RescheduleProposalResponse:
    logger.info("Reschedule proposal requested", user_id=current_user_id, plan_id=plan_id)

    async with get_db_session_for_user(current_user_id) as session:
        plan_repo = StudyPlanRepository(session)
        plan = await plan_repo.get_with_items(UUID(plan_id), UUID(current_user_id))
        if not plan:
            raise HTTPException(status_code=404, detail="Study plan not found")

        item_repo = PlanItemRepository(session)
        card_repo = MemoryCardRepository(session)

        # Get missed items
        missed_items = []
        for item_id_str in reschedule_data.missed_item_ids:
            item = await item_repo.get_by_id(UUID(item_id_str), UUID(current_user_id))
            if item and item.status in ["planned", "in_progress"]:
                missed_items.append(item)

        # Get due reviews
        due_cards = await card_repo.list_due_cards(UUID(current_user_id), limit=50)
        due_reviews = [
            {
                "card_id": c.id,
                "concept_id": c.concept_id,
                "source_id": c.source_id,
                "concept_name": c.front_md[:50],
            }
            for c in due_cards
        ]

        # Generate reschedule proposal using scheduler
        scheduler = get_scheduler()
        from src.domain.scheduling.service import (
            StudyPlanConfig,
            TimeSlot,
            WeeklyAvailability,
        )

        # Build config from plan
        weekly_slots = {}
        for day, slots in plan.weekly_availability.items():
            weekly_slots[day] = [
                TimeSlot(
                    day_of_week=day,
                    start_time=datetime.strptime(s["start"], "%H:%M").time(),  # noqa: DTZ007
                    end_time=datetime.strptime(s["end"], "%H:%M").time(),  # noqa: DTZ007
                )
                for s in slots
            ]

        config = StudyPlanConfig(
            weekly_time_budget_minutes=plan.weekly_time_budget_minutes or 300,
            session_duration_minutes=plan.session_duration_minutes or 30,
            weekly_availability=WeeklyAvailability(slots=weekly_slots),
            start_date=datetime.utcnow(),
        )

        # Convert missed items to concepts format
        concepts = [
            {
                "id": str(item.id),
                "name": item.title.replace("Study: ", ""),
                "mastery_score": 0.5,
            }
            for item in missed_items
        ]

        # Get existing items (not missed)
        existing_items = [i for i in plan.items if i.id not in [m.id for m in missed_items]]

        # Generate proposal
        result = scheduler.generate_plan(
            concepts=concepts,
            config=config,
            existing_items=existing_items,
            due_reviews=due_reviews,
        )

        # Convert to response format
        proposed_items = []
        for item in result.items:
            proposed_items.append(
                {
                    "id": str(item.id),
                    "item_type": item.item_type.value,
                    "title": item.title,
                    "concept_id": str(item.concept_id) if item.concept_id else None,
                    "source_id": str(item.source_id) if item.source_id else None,
                    "scheduled_start": item.scheduled_start.isoformat(),
                    "scheduled_end": item.scheduled_end.isoformat(),
                    "priority": item.priority,
                    "status": item.status.value,
                    "concept_name": item.concept_name,
                }
            )

    return RescheduleProposalResponse(
        proposal_id="",  # TODO: persist proposal
        proposed_items=proposed_items,
        conflicts=result.conflicts,
        warnings=result.warnings,
    )


@router.post(
    "/{plan_id}/apply-reschedule",
    summary="Apply reschedule",
)
async def apply_reschedule(
    request: Request,
    plan_id: str,
    apply_data: RescheduleApplyRequest,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    logger.info("Reschedule application requested", user_id=current_user_id, plan_id=plan_id)

    async with get_db_session_for_user(current_user_id) as session:
        item_repo = PlanItemRepository(session)
        new_times = {
            UUID(item_id): datetime.fromisoformat(start_str)
            for item_id, start_str in apply_data.new_start_times.items()
        }
        count = await item_repo.reschedule_items(
            UUID(current_user_id), list(new_times.keys()), new_times
        )
        await session.commit()

    return {"message": f"Rescheduled {count} items successfully"}


@router.get(
    "/{plan_id}/export",
    summary="Export plan as ICS",
)
async def export_plan_ics(
    request: Request,
    plan_id: str,
    current_user_id: str = Depends(get_current_user_id),
) -> dict:
    logger.info("Plan export requested", user_id=current_user_id, plan_id=plan_id)

    async with get_db_session_for_user(current_user_id) as session:
        plan_repo = StudyPlanRepository(session)
        plan = await plan_repo.get_with_items(UUID(plan_id), UUID(current_user_id))
        if not plan:
            raise HTTPException(status_code=404, detail="Study plan not found")

        ics_content = _generate_ics(plan)

    return {
        "ics_content": ics_content,
        "filename": f"plan_{plan.name.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}.ics",
    }


def _generate_ics(plan) -> str:
    """Generate ICS calendar content for a study plan."""
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//LearnFlow AI//Study Plan//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
    ]

    for item in plan.items:
        if item.scheduled_start and item.scheduled_end:
            start_str = item.scheduled_start.strftime("%Y%m%dT%H%M%S")
            end_str = item.scheduled_end.strftime("%Y%m%dT%H%M%S")
            uid = f"{item.id}@learnflow.ai"

            lines.extend(
                [
                    "BEGIN:VEVENT",
                    f"UID:{uid}",
                    f"DTSTAMP:{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}",
                    f"DTSTART:{start_str}",
                    f"DTEND:{end_str}",
                    f"SUMMARY:{item.title}",
                    f"DESCRIPTION:{item.description or ''}",
                    f"STATUS:{'CONFIRMED' if item.status == 'completed' else 'TENTATIVE'}",
                    "END:VEVENT",
                ]
            )

    lines.append("END:VCALENDAR")
    return "\r\n".join(lines)
