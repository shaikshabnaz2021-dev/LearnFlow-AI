# LearnFlow AI - Study Coach Scheduling Service
# Deterministic study timetable generation with constraint satisfaction

import logging
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from enum import StrEnum
from uuid import UUID

from src.shared import get_logger

logger = get_logger("scheduling")


class ItemType(StrEnum):
    STUDY = "study"
    REVIEW = "review"
    FOCUS = "focus"
    BREAK = "break"


class PlanStatus(StrEnum):
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class ItemStatus(StrEnum):
    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    RESCHEDULED = "rescheduled"


@dataclass
class TimeSlot:
    """Represents a time slot in the schedule."""

    day_of_week: int  # 0=Monday, 6=Sunday
    start_time: time
    end_time: time

    def duration_minutes(self) -> int:
        start_min = self.start_time.hour * 60 + self.start_time.minute
        end_min = self.end_time.hour * 60 + self.end_time.minute
        return end_min - start_min

    def overlaps(self, other: "TimeSlot") -> bool:
        """Check if this slot overlaps with another."""
        if self.day_of_week != other.day_of_week:
            return False
        return not (self.end_time <= other.start_time or other.end_time <= self.start_time)


@dataclass
class ScheduledItem:
    """A scheduled study item."""

    id: UUID
    item_type: ItemType
    title: str
    concept_id: UUID | None
    source_id: UUID | None
    scheduled_start: datetime
    scheduled_end: datetime
    priority: int
    status: ItemStatus
    concept_name: str | None = None
    source_title: str | None = None


@dataclass
class WeeklyAvailability:
    """User's weekly availability schedule."""

    slots: dict[int, list[TimeSlot]]  # day_of_week -> List[TimeSlot]

    def get_total_minutes(self) -> int:
        total = 0
        for slots in self.slots.values():
            for slot in slots:
                total += slot.duration_minutes()
        return total


@dataclass
class StudyPlanConfig:
    """Configuration for study plan generation."""

    weekly_time_budget_minutes: int
    session_duration_minutes: int
    weekly_availability: WeeklyAvailability
    start_date: datetime
    end_date: datetime | None = None


@dataclass
class PlanGenerationResult:
    """Result of plan generation."""

    items: list[ScheduledItem]
    total_sessions: int
    total_minutes: int
    conflicts: list[str]
    warnings: list[str]


class SchedulingError(Exception):
    """Scheduling error."""


class StudyCoachScheduler:
    """Deterministic study timetable generator.
    Generates conflict-free schedules respecting user constraints.
    """

    def __init__(self):
        self.logger = logging.getLogger("scheduling")

    def generate_plan(
        self,
        concepts: list[dict],
        config: StudyPlanConfig,
        existing_items: list[ScheduledItem] | None = None,
        due_reviews: list[dict] | None = None,
    ) -> PlanGenerationResult:
        """Generate a study plan from concepts and user constraints."""
        self.logger.info(
            "Generating study plan",
            concepts=len(concepts),
            budget=config.weekly_time_budget_minutes,
        )

        # Validate config
        self._validate_config(config)

        # Build available time slots
        available_slots = self._build_available_slots(config)

        # Calculate time needed
        concepts_time = len(concepts) * config.session_duration_minutes
        reviews_time = len(due_reviews) * config.session_duration_minutes if due_reviews else 0
        total_needed = concepts_time + reviews_time

        available_minutes = sum(
            slot.duration_minutes()
            for day_slots in available_slots.values()
            for slot in available_slots[day_slots]
        )

        if total_needed > available_minutes:
            raise SchedulingError(
                f"Insufficient time: need {total_needed} min, have {available_minutes} min"
            )

        # Generate schedule
        all_items = []
        conflicts = []
        warnings = []

        # Schedule due reviews first (highest priority)
        if due_reviews:
            review_items = self._schedule_reviews(
                due_reviews,
                available_slots,
                config,
                existing_items,
            )
            all_items.extend(review_items)

        # Schedule study sessions for concepts
        concept_items = self._schedule_concepts(
            concepts,
            available_slots,
            config,
            existing_items,
        )
        all_items.extend(concept_items)

        # Merge with existing items
        if existing_items:
            all_items.extend(existing_items)

        # Check for conflicts
        conflicts = self._detect_conflicts(all_items)

        # Generate warnings
        if total_needed > available_minutes * 0.9:
            warnings.append("Schedule is >90% full - consider increasing availability")

        return PlanGenerationResult(
            items=sorted(all_items, key=lambda x: x.scheduled_start),
            total_sessions=len(all_items),
            total_minutes=sum(
                (item.scheduled_end - item.scheduled_start).total_seconds() / 60
                for item in all_items
            ),
            conflicts=conflicts,
            warnings=warnings,
        )

    def _validate_config(self, config: StudyPlanConfig) -> None:
        if config.weekly_time_budget_minutes <= 0:
            raise SchedulingError("Weekly time budget must be positive")
        if config.session_duration_minutes <= 0:
            raise SchedulingError("Session duration must be positive")
        if not config.weekly_availability.slots:
            raise SchedulingError("Weekly availability cannot be empty")

    def _build_available_slots(self, config: StudyPlanConfig) -> dict[int, list]:
        """Build available time slots for the planning period."""
        # For simplicity, return weekly slots repeated for each week
        return config.weekly_availability.slots

    def _schedule_reviews(
        self,
        due_reviews: list[dict],
        available_slots: dict,
        config: StudyPlanConfig,
        existing_items: list | None = None,
    ) -> list[ScheduledItem]:
        """Schedule due review sessions."""
        items = []
        occupied = self._get_occupied_slots(existing_items or [])

        for review in due_reviews:
            scheduled = self._find_slot_for_item(
                duration=config.session_duration_minutes,
                available_slots=available_slots,
                occupied=occupied,
                priority=1,  # Highest priority
            )
            if scheduled:
                start, end = scheduled
                items.append(
                    ScheduledItem(
                        id=review.get("card_id"),
                        item_type=ItemType.REVIEW,
                        title=f"Review: {review.get('concept_name', 'Concept')}",
                        concept_id=review.get("concept_id"),
                        source_id=review.get("source_id"),
                        scheduled_start=start,
                        scheduled_end=end,
                        priority=1,
                        status=ItemStatus.PLANNED,
                        concept_name=review.get("concept_name"),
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
                self.logger.warning("Could not schedule review", review=review)

        return items

    def _schedule_concepts(
        self,
        concepts: list[dict],
        available_slots: dict,
        config: StudyPlanConfig,
        existing_items: list | None = None,
    ) -> list[ScheduledItem]:
        """Schedule study sessions for concepts."""
        items = []
        occupied = self._get_occupied_slots(existing_items or [])

        # Sort concepts by priority (mastery score ascending = weakest first)
        sorted_concepts = sorted(concepts, key=lambda c: c.get("mastery_score", 1.0))

        for concept in sorted_concepts:
            scheduled = self._find_slot_for_item(
                duration=config.session_duration_minutes,
                available_slots=available_slots,
                occupied=occupied,
                priority=2,
            )
            if scheduled:
                start, end = scheduled
                items.append(
                    ScheduledItem(
                        id=concept.get("id"),
                        item_type=ItemType.STUDY,
                        title=f"Study: {concept.get('name', 'Concept')}",
                        concept_id=concept.get("id"),
                        source_id=concept.get("source_id"),
                        scheduled_start=start,
                        scheduled_end=end,
                        priority=2,
                        status=ItemStatus.PLANNED,
                        concept_name=concept.get("name"),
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
                self.logger.warning("Could not schedule concept", concept=concept.get("name"))

        return items

    def _find_slot_for_item(
        self,
        duration: int,
        available_slots: dict,
        occupied: list[TimeSlot],
        priority: int,
    ) -> tuple[datetime, datetime] | None:
        """Find available slot for an item."""
        # For simplicity, find first available slot in the next week
        # In production, this would be more sophisticated

        # Build set of occupied minutes per day
        occupied_minutes = defaultdict(set)
        for slot in occupied:
            day = slot.day_of_week
            start_min = slot.start_time.hour * 60 + slot.start_time.minute
            end_min = slot.end_time.hour * 60 + slot.end_time.minute
            for m in range(start_min, end_min):
                occupied_minutes[day].add(m)

        # Check each day
        for day in range(7):  # Monday=0 to Sunday=6
            available = available_slots.get(day, [])
            for slot in available:
                slot_start = slot.start_time.hour * 60 + slot.start_time.minute
                slot_end = slot.end_time.hour * 60 + slot.end_time.minute

                # Find first available window of duration minutes
                for start_min in range(slot_start, slot_end - duration + 1):
                    # Check if window is free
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
        """Get occupied time slots from existing items."""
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
        """Detect scheduling conflicts."""
        conflicts = []
        by_day = defaultdict(list)

        for item in items:
            day = item.scheduled_start.weekday()
            by_day[day].append(item)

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


class RescheduleService:
    """Service for proposing and applying schedule rescheduling."""

    def __init__(self, scheduler: StudyCoachScheduler):
        self.scheduler = scheduler

    def propose_reschedule(
        self,
        user_id: UUID,
        missed_items: list[ScheduledItem],
        config: StudyPlanConfig,
        existing_items: list[ScheduledItem] | None = None,
    ) -> PlanGenerationResult:
        """Propose reschedule for missed items."""
        # Create new concepts list from missed items
        concepts = [
            {
                "id": item.id,
                "name": item.title.replace("Study: ", ""),
                "mastery_score": 0.5,  # Default
            }
            for item in missed_items
        ]

        return self.scheduler.generate_plan(
            concepts=concepts,
            config=config,
            existing_items=[i for i in (existing_items or []) if i not in missed_items],
        )

    def apply_reschedule(
        self,
        user_id: UUID,
        reschedule_items: list[ScheduledItem],
    ) -> bool:
        """Apply approved reschedule."""
        # Update items in database with new times
        # This would be implemented with repository updates
        return True


def get_scheduler() -> StudyCoachScheduler:
    """Factory function returning a StudyCoachScheduler instance."""
    return StudyCoachScheduler()


# For testing
if __name__ == "__main__":
    from datetime import time

    def test():
        scheduler = StudyCoachScheduler()

        # Test basic scheduling
        config = StudyPlanConfig(
            weekly_time_budget_minutes=300,
            session_duration_minutes=60,
            weekly_availability=WeeklyAvailability(
                slots={
                    0: [TimeSlot(0, time(19, 0), time(21, 0))],  # Mon
                    2: [TimeSlot(2, time(19, 0), time(21, 0))],  # Wed
                    4: [TimeSlot(4, time(19, 0), time(21, 0))],  # Fri
                }
            ),
            start_date=datetime.now(),
        )

        concepts = [
            {"id": "1", "name": "Gradient Descent", "mastery_score": 0.2},
            {"id": "2", "name": "Loss Functions", "mastery_score": 0.5},
            {"id": "3", "name": "Regularization", "mastery_score": 0.8},
        ]

        result = scheduler.generate_plan(concepts, config)
        print(f"Generated {result.total_sessions} sessions")
        print(f"Total minutes: {result.total_minutes}")
        print(f"Conflicts: {result.conflicts}")
        print(f"Warnings: {result.warnings}")
        for item in result.items:
            print(f"  {item.scheduled_start.strftime('%a %H:%M')} - {item.title}")

    test()
