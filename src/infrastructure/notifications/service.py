# LearnFlow AI - Notification Service
# In-app notification system with delivery tracking

from datetime import datetime, timedelta
from enum import Enum
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.models import Notification
from src.shared import get_logger

logger = get_logger("notifications")


class NotificationType(str, Enum):
    """Notification types."""

    DUE_REVIEWS = "due_reviews"
    PLAN_CHANGED = "plan_changed"
    IMPORT_COMPLETED = "import_completed"
    JOB_COMPLETED = "job_completed"
    BILLING_EVENT = "billing_event"
    EXERCISE_READY = "exercise_ready"
    SYSTEM_ANNOUNCEMENT = "system_announcement"
    WEEKLY_DIGEST = "weekly_digest"


class NotificationPriority(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class NotificationService:
    """In-app notification service with delivery tracking."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_notification(
        self,
        user_id: UUID,
        notification_type: NotificationType,
        title: str,
        message: str,
        priority: NotificationPriority = NotificationPriority.NORMAL,
        action_url: str | None = None,
        metadata: dict | None = None,
        expires_at: datetime | None = None,
    ) -> UUID:
        """Create a new notification."""
        notification = Notification(
            user_id=user_id,
            type=notification_type.value,
            title=title,
            message=message,
            priority=priority.value,
            action_url=action_url,
            metadata=metadata or {},
            expires_at=expires_at,
        )
        self.session.add(notification)
        await self.session.flush()
        return notification.id

    async def create_bulk_notifications(
        self,
        user_ids: list[UUID],
        notification_type: NotificationType,
        title: str,
        message: str,
        priority: NotificationPriority = NotificationPriority.NORMAL,
        action_url: str | None = None,
        metadata: dict | None = None,
    ) -> list[UUID]:
        """Create notifications for multiple users."""
        notifications = []
        for user_id in user_ids:
            notification = Notification(
                user_id=user_id,
                type=notification_type.value,
                title=title,
                message=message,
                priority=priority.value,
                action_url=action_url,
                metadata=metadata or {},
            )
            notifications.append(notification)

        self.session.add_all(notifications)
        await self.session.flush()
        return [n.id for n in notifications]

    async def get_notifications(
        self,
        user_id: UUID,
        unread_only: bool = False,
        limit: int = 50,
        cursor: str | None = None,
    ) -> tuple[list, dict]:
        """Get user notifications with pagination."""
        from src.infrastructure.database.models import Notification

        stmt = select(Notification).where(Notification.user_id == user_id)

        if unread_only:
            stmt = stmt.where(Notification.read_at.is_(None))

        # Apply cursor pagination
        if cursor:
            import base64
            import json

            cursor_data = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
            cursor_id = cursor_data["values"][0]
            stmt = stmt.where(Notification.id < cursor_id)

        stmt = stmt.order_by(Notification.created_at.desc()).limit(limit + 1)
        result = await self.session.execute(stmt)
        items = list(result.scalars().all())

        has_more = len(items) > limit
        if has_more:
            items = items[:limit]

        next_cursor = None
        if has_more and items:
            last = items[-1]
            import base64
            import json

            cursor_data = {"values": [str(last.id)], "direction": "next"}
            next_cursor = base64.urlsafe_b64encode(json.dumps(cursor_data).encode()).decode()

        pagination = {
            "next_cursor": next_cursor,
            "prev_cursor": None,
            "limit": limit,
            "has_more": has_more,
        }

        return items, pagination

    async def mark_as_read(
        self,
        user_id: UUID,
        notification_ids: list[UUID],
    ) -> int:
        """Mark notifications as read."""
        stmt = (
            update(Notification)
            .where(
                Notification.user_id == user_id,
                Notification.id.in_(notification_ids),
                Notification.read_at.is_(None),
            )
            .values(read_at=datetime.utcnow())
        )
        result = await self.session.execute(stmt)
        return result.rowcount

    async def mark_all_as_read(self, user_id: UUID) -> int:
        """Mark all unread notifications as read."""
        stmt = (
            update(Notification)
            .where(
                Notification.user_id == user_id,
                Notification.read_at.is_(None),
            )
            .values(read_at=datetime.utcnow())
        )
        result = await self.session.execute(stmt)
        return result.rowcount

    async def delete_notification(self, user_id: UUID, notification_id: UUID) -> bool:
        """Delete a notification."""
        stmt = delete(Notification).where(
            Notification.user_id == user_id,
            Notification.id == notification_id,
        )
        result = await self.session.execute(stmt)
        return result.rowcount > 0

    async def get_unread_count(self, user_id: UUID) -> int:
        """Get count of unread notifications."""
        stmt = (
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.user_id == user_id,
                Notification.read_at.is_(None),
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar() or 0

    async def cleanup_expired(self, days: int = 30) -> int:
        """Delete expired notifications older than specified days."""
        cutoff = datetime.utcnow() - timedelta(days=days)
        stmt = delete(Notification).where(
            Notification.expires_at.isnot(None),
            Notification.expires_at < cutoff,
        )
        result = await self.session.execute(stmt)
        return result.rowcount

    async def get_stats(self, user_id: UUID) -> dict:
        """Get notification statistics for user."""
        total = await self.session.execute(
            select(func.count()).select_from(Notification).where(Notification.user_id == user_id)
        )
        unread = await self.session.execute(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.user_id == user_id,
                Notification.read_at.is_(None),
            )
        )
        by_type = await self.session.execute(
            select(Notification.type, func.count())
            .where(Notification.user_id == user_id)
            .group_by(Notification.type)
        )
        by_priority = await self.session.execute(
            select(Notification.priority, func.count())
            .where(Notification.user_id == user_id)
            .group_by(Notification.priority)
        )

        return {
            "total": total.scalar() or 0,
            "unread": unread.scalar() or 0,
            "by_type": {row[0]: row[1] for row in by_type.all()},
            "by_priority": {row[0]: row[1] for row in by_priority.all()},
        }


class NotificationTemplates:
    """Pre-defined notification templates."""

    @staticmethod
    def due_reviews(count: int, due_date: str = "today") -> tuple[str, str]:
        """Template for due reviews notification."""
        if count == 1:
            return "Review due", f"You have 1 card due for review {due_date}."
        return f"Reviews due ({count})", f"You have {count} cards due for review {due_date}."

    @staticmethod
    def import_completed(
        source_title: str, concepts_count: int, cards_count: int
    ) -> tuple[str, str]:
        """Template for import completion."""
        return (
            "Import complete",
            f"'{source_title}' processed successfully. Generated {concepts_count} concepts and {cards_count} memory cards.",
        )

    @staticmethod
    def plan_changed(plan_name: str, change_type: str) -> tuple[str, str]:
        """Template for plan change notification."""
        return (
            "Study plan updated",
            f"Your study plan '{plan_name}' was {change_type}.",
        )

    @staticmethod
    def job_completed(job_type: str, status: str, details: str = "") -> tuple[str, str]:
        """Template for job completion."""
        status_text = "completed successfully" if status == "completed" else f"failed: {details}"
        return (
            f"Job {status}",
            f"Your {job_type} job {status_text}.",
        )

    @staticmethod
    def billing_event(event_type: str, plan: str = "") -> tuple[str, str]:
        """Template for billing events."""
        templates = {
            "subscription_created": (
                "Subscription activated",
                f"Your {plan} subscription is now active.",
            ),
            "subscription_renewed": (
                "Subscription renewed",
                f"Your {plan} subscription has been renewed.",
            ),
            "subscription_cancelled": (
                "Subscription cancelled",
                f"Your {plan} subscription has been cancelled.",
            ),
            "payment_failed": (
                "Payment failed",
                "We couldn't process your payment. Please update your payment method.",
            ),
            "payment_succeeded": ("Payment successful", "Your payment was processed successfully."),
            "trial_ending": (
                "Trial ending soon",
                "Your free trial ends in 3 days. Subscribe to continue.",
            ),
        }
        return templates.get(event_type, ("Billing update", f"Billing event: {event_type}"))

    @staticmethod
    def exercise_ready(exercise_type: str, concept_name: str) -> tuple[str, str]:
        """Template for exercise ready notification."""
        return (
            "New exercise ready",
            f"A new {exercise_type} exercise for '{concept_name}' is ready for you.",
        )


# Notification Scheduler (for scheduled/digest notifications)
class NotificationScheduler:
    """Schedule and send periodic notifications."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.notification_service = NotificationService(session)

    async def send_due_reviews_reminder(self, user_id: UUID) -> bool:
        """Send reminder for due reviews."""
        # This would query the memory service for due cards
        # For now, return False as placeholder
        return False

    async def send_weekly_digest(self, user_id: UUID) -> bool:
        """Send weekly learning digest."""
        # Placeholder for weekly digest implementation
        return False

    async def send_plan_reminder(self, user_id: UUID) -> bool:
        """Send plan reminder for today."""
        # Placeholder
        return False


# Global instance getter
_notification_service = None


def get_notification_service(session: AsyncSession) -> "NotificationService":
    """Get notification service for session."""
    return NotificationService(session)
