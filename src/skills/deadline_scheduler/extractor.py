# LearnFlow AI - Deadline Scheduler Skill
# Exam countdown scheduling with front-loaded sessions and buffer time

import asyncio
from collections import defaultdict
from datetime import datetime, time, timedelta

from src.skills.deadline_scheduler.models import (
    GenerateDeadlinePlanInput,
    ScheduledItem,
    TimeSlot,
    WeeklyAvailability,
)

from src.shared import get_logger
from src.shared.exceptions import SkillExecutionError

logger = get_logger("deadline_scheduler")


class SchedulingError(SkillExecutionError):
    """Scheduling specific error."""


class DeadlineScheduler:
    """Deterministic study timetable generator with deadline awareness."""

    def __init__(self):
        pass

    async def generate(self, input_data: dict) -> dict:
        """Generate a deadline-aware study plan."""
        from src.skills.deadline_scheduler.models import GenerateDeadlinePlanInput

        input_model = GenerateDeadlinePlanInput(**input_data)

        logger.info(
            "Generating deadline-aware study plan",
            concepts=len(input_model.concepts),
            deadline=input_model.deadline,
        )

        try:
            # Validate inputs
            self._validate_input(input_model)

            # Build weekly availability slots
            available_slots = self._build_availability_slots(input_model.weekly_availability)

            # Calculate time needed
            concepts_time = len(input_model.concepts) * input_model.session_duration_minutes
            total_needed = concepts_time

            available_minutes = sum(
                slot.duration_minutes()
                for day_slots in input_model.weekly_availability.slots.values()
                for slot in day_slots
            )

            if total_needed > available_minutes:
                raise SchedulingError(
                    f"Insufficient time: need {total_needed} min, have {available_minutes} min"
                )

            # Generate schedule
            all_items = []
            conflicts = []
            warnings = []

            # Schedule concepts (front-loaded: harder concepts first)
            concept_items = self._schedule_concepts(
                input_model.concepts,
                available_slots,
                input_model,
            )
            all_items.extend(concept_items)

            # Merge with existing items (placeholder)
            existing_items = []

            all_items.extend(existing_items)

            # Detect conflicts
            conflicts = self._detect_conflicts(all_items)

            # Generate warnings
            if total_needed > available_minutes * 0.9:
                warnings.append("Schedule is >90% full - consider increasing availability")

            return {
                "items": [
                    item.model_dump() for item in sorted(all_items, key=lambda x: x.scheduled_start)
                ],
                "total_sessions": len(all_items),
                "total_minutes": sum(
                    (item.scheduled_end - item.scheduled_start).total_seconds() / 60
                    for item in all_items
                ),
                "conflicts": conflicts,
                "warnings": warnings,
            }

        except SchedulingError:
            raise
        except Exception as e:
            logger.error("Deadline scheduling failed", error=str(e))
            raise SchedulingError(f"Deadline scheduling failed: {e!s}")

    def _validate_input(self, config) -> None:
        if config.weekly_time_budget_minutes <= 0:
            raise SchedulingError("Weekly time budget must be positive")
        if config.session_duration_minutes <= 0:
            raise SchedulingError("Session duration must be positive")
        if not config.weekly_availability.slots:
            raise SchedulingError("Weekly availability cannot be empty")
        if config.deadline <= datetime.utcnow():
            raise SchedulingError("Deadline must be in the future")

    def _build_availability_slots(
        self, availability: WeeklyAvailability
    ) -> dict[int, list[TimeSlot]]:
        """Build available time slots for the planning period."""
        # For simplicity, return the weekly slots repeated for each week until deadline
        # In production, this would generate actual calendar dates
        return availability.slots

    def _schedule_concepts(
        self,
        concepts: list[dict],
        available_slots: dict[int, list[TimeSlot]],
        config,
    ) -> list[ScheduledItem]:
        """Schedule study sessions for concepts."""
        items = []
        occupied = self._get_occupied_slots([])

        # Sort concepts by priority (weakest first for deadline mode)
        sorted_concepts = sorted(concepts, key=lambda c: c.get("priority", 3))

        for concept in concepts:
            scheduled = self._find_slot_for_item(
                duration=config.session_duration_minutes,
                available_slots=available_slots,
                occupied=occupied,
                priority=concept.get("priority", 3),
            )
            if scheduled:
                start, end = scheduled
                items.append(
                    ScheduledItem(
                        id=concept.get("concept_id"),
                        item_type="study",
                        title=f"Study: {concept.get('name', 'Concept')}",
                        scheduled_start=start,
                        scheduled_end=end,
                        priority=concept.get("priority", 3),
                        status="planned",
                        concept_id=concept.get("concept_id"),
                    )
                )
                occupied.append(
                    TimeSlot(
                        day_of_week=start.weekday(),
                        start_time=start.time(),
                        end_time=end.time(),
                    )
                )
            else:
                logger.warning("Could not schedule concept", concept=concept.get("name"))

        return items

    def _find_slot_for_item(
        self,
        duration: int,
        available_slots: dict[int, list[TimeSlot]],
        occupied: list[TimeSlot],
        priority: int,
    ) -> tuple[datetime, datetime] | None:
        """Find available slot for an item."""
        # Build set of occupied minutes per day
        occupied_minutes = defaultdict(set)
        for slot in occupied:
            day = slot.day_of_week
            start_min = slot.start_time.hour * 60 + slot.start_time.minute
            end_min = slot.end_time.hour * 60 + slot.end_time.minute
            for m in range(start_min, end_min):
                occupied_minutes[day].add(m)

        # Check each day
        for day in range(7):
            available = available_slots.get(day, [])
            for slot in available:
                slot_start = slot.start_time.hour * 60 + slot.start_time.minute
                slot_end = slot.end_time.hour * 60 + slot.end_time.minute

                for start_min in range(slot_start, slot_end - duration + 1):
                    window_free = True
                    for m in range(start_min, start_min + duration):
                        if m in occupied_minutes[day]:
                            window_free = False
                            break

                    if window_free:
                        # Found slot
                        start_dt = datetime.now().replace(
                            hour=start_min // 60,
                            minute=start_min % 60,
                            second=0,
                            microsecond=0,
                        )
                        start_dt = start_dt + timedelta(days=(day - datetime.now().weekday()) % 7)
                        end_dt = start_dt + timedelta(minutes=duration)
                        return (start_dt, end_dt)

                        # Mark as occupied
                        for m in range(start_min, start_min + duration):
                            occupied_minutes[day].add(m)

        return None

    def _get_occupied_slots(self, existing_items: list[ScheduledItem]) -> list[TimeSlot]:
        occupied = []
        for item in existing_items:
            occupied.append(
                TimeSlot(
                    day_of_week=item.scheduled_start.weekday(),
                    start_time=item.scheduled_start.time(),
                    end_time=item.scheduled_end.time(),
                )
            )
        return occupied

    def _detect_conflicts(self, items: list[ScheduledItem]) -> list[str]:
        conflicts = []
        by_day = defaultdict(list)
        for item in items:
            by_day[item.scheduled_start.weekday()].append(item)

        for day, items_on_day in by_day.items():
            for i, item1 in enumerate(items_on_day):
                for item2 in items_on_day[i + 1 :]:
                    if self._items_overlap(item1, item2):
                        conflicts.append(
                            f"Conflict on day {day}: '{item1.title}' ({item1.scheduled_start.time()}-{item1.scheduled_end.time()}) "
                            f"overlaps with '{item2.title}' ({item2.scheduled_start.time()}-{item2.scheduled_end.time()})"
                        )
        return conflicts

    def _items_overlap(self, item1: ScheduledItem, item2: ScheduledItem) -> bool:
        return not (
            item1.scheduled_end <= item2.scheduled_start
            or item2.scheduled_end <= item1.scheduled_start
        )


# Skill entry point
async def execute(input_data: dict) -> dict:
    """Skill entry point for LangGraph invocation."""
    scheduler = DeadlineScheduler()
    result = await scheduler.generate(input_data)
    return result


# For testing
if __name__ == "__main__":
    import asyncio

    def test():
        scheduler = DeadlineScheduler()

        config = GenerateDeadlinePlanInput(
            concepts=[
                {
                    "concept_id": "1",
                    "name": "Gradient Descent",
                    "mastery_score": 0.2,
                    "priority": 1,
                },
                {"concept_id": "2", "name": "Loss Functions", "mastery_score": 0.5, "priority": 2},
                {"concept_id": "3", "name": "Regularization", "mastery_score": 0.8, "priority": 3},
            ],
            deadline=datetime.now() + timedelta(days=14),
            weekly_time_budget_minutes=300,
            session_duration_minutes=60,
            weekly_availability=WeeklyAvailability(
                slots={
                    0: [TimeSlot(0, time(19, 0), time(21, 0))],
                    2: [TimeSlot(2, time(19, 0), time(21, 0))],
                    4: [TimeSlot(4, time(19, 0), time(21, 0))],
                }
            ),
        )

        result = asyncio.run(scheduler.schedule(config))
        print(f"Generated {result['total_sessions']} sessions")
        print(f"Total minutes: {result['total_minutes']}")
        print(f"Conflicts: {result['conflicts']}")
        print(f"Warnings: {result['warnings']}")

    asyncio.run(test())
