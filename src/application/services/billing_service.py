# LearnFlow AI - Billing Service
# Application service for subscription management and billing (Sprint 5)

from typing import Any
from uuid import UUID

from src.infrastructure.billing.razorpay import (
    RazorpayWebhookHandler,
    get_razorpay_service,
)
from src.shared import get_logger
from src.shared.exceptions import (
    ProviderError,
)

logger = get_logger("billing_service")


class BillingService:
    """
    High-level billing service with provider-neutral interface.
    Implements the PaymentPort interface from 05-MCP-INTEGRATION-SPEC §3.1.
    """

    def __init__(self):
        self.provider = get_razorpay_service()
        self.webhook_handler = RazorpayWebhookHandler(self.provider)

    # Subscription Management
    async def create_checkout_session(
        self,
        user_id: UUID,
        plan: str,
        success_url: str,
        cancel_url: str,
    ) -> dict[str, Any]:
        """Create checkout session for subscription."""
        try:
            session = await self.provider.create_checkout_session(
                user_id=user_id,
                plan=plan,
                success_url=success_url,
                cancel_url=cancel_url,
            )
            return {
                "session_id": session.session_id,
                "url": session.url,
                "expires_at": session.expires_at.isoformat(),
            }
        except Exception as e:
            logger.error("Checkout session creation failed", user_id=str(user_id), error=str(e))
            raise ProviderError(f"Checkout creation failed: {e!s}")

    async def create_portal_session(
        self,
        user_id: UUID,
        return_url: str,
    ) -> dict[str, str]:
        """Create billing portal session."""
        try:
            portal = await self.provider.create_portal_session(
                user_id=user_id,
                return_url=return_url,
            )
            return {
                "url": portal.url,
                "expires_at": portal.expires_at.isoformat(),
            }
        except Exception as e:
            logger.error("Portal session creation failed", user_id=str(user_id), error=str(e))
            raise ProviderError(f"Portal creation failed: {e!s}")

    async def handle_webhook(self, payload: bytes, signature: str) -> dict[str, Any]:
        """Process billing webhook."""
        return await self.provider.handle_webhook(payload, signature)

    async def get_subscription_status(self, user_id: UUID) -> dict | None:
        """Get user's subscription status."""
        return await self.provider.get_subscription_status(user_id)

    async def cancel_subscription(
        self,
        user_id: UUID,
        cancel_at_period_end: bool = True,
    ) -> bool:
        """Cancel user's subscription."""
        return await self.provider.cancel_subscription(user_id, cancel_at_period_end)

    async def get_subscription_status(self, user_id: UUID) -> dict | None:
        """Get user's subscription status."""
        return await self.provider.get_subscription_status(user_id)

    # Usage Metering (deterministic, provider-neutral)
    async def check_ai_generation_limit(
        self,
        user_id: UUID,
        generation_type: str,
    ) -> bool:
        """Check if user can perform AI generation."""
        # This is implemented in domain metering service
        # Billing service just provides plan info
        return True

    async def record_ai_generation(
        self,
        user_id: UUID,
        generation_type: str,
        count: int = 1,
    ) -> None:
        """Record AI generation usage."""
        # Implemented in domain metering service

    async def check_storage_limit(
        self,
        user_id: UUID,
        additional_bytes: int,
    ) -> bool:
        """Check if user has storage quota."""
        # Implemented in domain metering service
        return True


# Webhook Event Processor
class WebhookEventProcessor:
    """Process billing webhook events and emit domain events."""

    def __init__(self):
        pass

    async def process(self, event: dict[str, Any]) -> list[dict]:
        """
        Process webhook event and return domain events to emit.
        """
        event_type = event.get("event_type")
        payload = event.get("payload", {})

        events = []

        if event_type == "subscription_renewed":
            events.append(
                {
                    "type": "subscription.renewed",
                    "user_id": payload.get("customer_id"),
                    "subscription_id": payload.get("subscription_id"),
                    "period_end": payload.get("current_period_end"),
                }
            )

        elif event_type == "subscription_cancelled":
            events.append(
                {
                    "type": "subscription.cancelled",
                    "user_id": payload.get("customer_id"),
                    "subscription_id": payload.get("subscription_id"),
                    "cancelled_at": payload.get("cancelled_at"),
                }
            )

        elif event_type == "payment_succeeded":
            events.append(
                {
                    "type": "payment.succeeded",
                    "user_id": payload.get("customer_id"),
                    "amount": payload.get("amount"),
                    "payment_id": payload.get("payment_id"),
                }
            )

        elif event_type == "payment_failed":
            events.append(
                {
                    "type": "payment.failed",
                    "user_id": payload.get("customer_id"),
                    "amount": payload.get("amount"),
                    "error": payload.get("error_description"),
                }
            )

        elif event_type == "subscription_cancelled":
            events.append(
                {
                    "type": "subscription.cancelled",
                    "user_id": payload.get("customer_id"),
                    "subscription_id": payload.get("subscription_id"),
                }
            )

        return events


# Billing Plans Configuration
BILLING_PLANS = {
    "free": {
        "name": "Free",
        "price_inr": 0,
        "limits": {
            "sources": 10,
            "storage_bytes": 500 * 1024 * 1024,  # 500 MB
            "ai_note_generations": 20,
            "mind_maps_generated": 5,
            "infographics_generated": 5,
            "memory_cards_created": 500,
            "active_recall_sessions": 1000,
            "application_exercises": 5,
        },
    },
    "pro": {
        "name": "Pro",
        "price_inr": 149,
        "limits": {
            "sources": -1,  # unlimited
            "storage_bytes": 10 * 1024 * 1024 * 1024,  # 10 GB
            "ai_note_generations": 300,
            "mind_maps_generated": 100,
            "infographics_generated": 100,
            "memory_cards_created": -1,  # unlimited
            "active_recall_sessions": -1,  # unlimited
            "application_exercises": 100,
        },
    },
}


def get_plan_limits(plan: str) -> dict[str, int]:
    """Get limits for a plan."""
    return BILLING_PLANS.get(plan, BILLING_PLANS["free"])["limits"]


def get_plan_price(plan: str) -> int:
    """Get plan price in INR."""
    return BILLING_PLANS.get(plan, BILLING_PLANS["free"])["price_inr"]


# Global instance
_billing_service = None


def get_billing_service():
    """Get or create BillingService singleton."""
    global _billing_service
    if _billing_service is None:
        _billing_service = BillingService()
    return _billing_service
