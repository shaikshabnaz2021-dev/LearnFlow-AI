# LearnFlow AI - Razorpay Billing Integration
# Razorpay payment provider implementation with webhook handling

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

import httpx

from src.shared import get_logger, settings
from src.shared.exceptions import (
    ProviderAuthFailedError,
    ProviderError,
    ProviderQuotaExceededError,
)

logger = get_logger("razorpay")


@dataclass
class RazorpayConfig:
    """Razorpay configuration."""

    key_id: str
    key_secret: str
    webhook_secret: str
    base_url: str = "https://api.razorpay.com/v1"


@dataclass
class CheckoutSession:
    """Checkout session result."""

    session_id: str
    url: str
    expires_at: datetime


@dataclass
class PortalSession:
    """Customer portal session result."""

    url: str
    expires_at: datetime


@dataclass
class SubscriptionData:
    """Subscription data from Razorpay."""

    id: str
    status: str
    plan_id: str
    customer_id: str
    current_period_start: datetime
    current_period_end: datetime
    cancelled_at: datetime | None = None
    cancel_at_period_end: bool = False


@dataclass
class WebhookEvent:
    """Parsed webhook event."""

    event_id: str
    event_type: str
    payload: dict[str, Any]
    signature: str


class RazorpayError(ProviderError):
    """Razorpay specific error."""


class RazorpayClient:
    """Razorpay API client."""

    def __init__(self, config: RazorpayConfig):
        self.config = config
        self.client = httpx.AsyncClient(
            base_url=config.base_url,
            auth=(config.key_id, config.key_secret),
            timeout=httpx.Timeout(30.0, connect=10.0),
        )

    async def close(self):
        await self.client.aclose()

    async def _request(
        self,
        method: str,
        path: str,
        json_data: dict | None = None,
        params: dict | None = None,
    ) -> dict[str, Any]:
        """Make HTTP request to Razorpay API."""
        try:
            response = await self.client.request(
                method=method,
                url=path,
                json=json_data,
                params=params,
            )
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            logger.error(
                "Razorpay API error", status=e.response.status_code, response=e.response.text
            )
            if e.response.status_code == 401:
                raise ProviderAuthFailedError("Razorpay authentication failed")
            if e.response.status_code == 429:
                raise ProviderQuotaExceededError("Razorpay rate limit exceeded")
            raise ProviderError(f"Razorpay API error: {e.response.text}")
        except Exception as e:
            logger.error("Razorpay request failed", error=str(e))
            raise ProviderError(f"Razorpay request failed: {e!s}")

    # Subscription Management
    async def create_subscription(
        self,
        plan_id: str,
        customer_id: str,
        total_count: int = 0,
        quantity: int = 1,
        notes: dict | None = None,
    ) -> SubscriptionData:
        """Create a subscription."""
        data = {
            "plan_id": plan_id,
            "customer_id": customer_id,
            "total_count": total_count,
            "quantity": quantity,
            "notes": notes or {},
        }
        result = await self._request("POST", "/subscriptions", json_data=data)
        return self._parse_subscription(result)

    async def get_subscription(self, subscription_id: str) -> SubscriptionData:
        """Get subscription by ID."""
        result = await self._request("GET", f"/subscriptions/{subscription_id}")
        return self._parse_subscription(result)

    async def cancel_subscription(
        self,
        subscription_id: str,
        cancel_at_period_end: bool = True,
    ) -> SubscriptionData:
        """Cancel a subscription."""
        data = {"cancel_at_period_end": cancel_at_period_end}
        result = await self._request(
            "POST", f"/subscriptions/{subscription_id}/cancel", json_data=data
        )
        return self._parse_subscription(result)

    async def pause_subscription(self, subscription_id: str) -> SubscriptionData:
        """Pause a subscription."""
        result = await self._request("POST", f"/subscriptions/{subscription_id}/pause")
        return self._parse_subscription(result)

    async def resume_subscription(self, subscription_id: str) -> SubscriptionData:
        """Resume a paused subscription."""
        result = await self._request("POST", f"/subscriptions/{subscription_id}/resume")
        return self._parse_subscription(result)

    # Customer Management
    async def create_customer(
        self,
        email: str,
        name: str | None = None,
        contact: str | None = None,
        notes: dict | None = None,
    ) -> dict[str, Any]:
        """Create a customer."""
        data = {"email": email}
        if name:
            data["name"] = name
        if contact:
            data["contact"] = contact
        if notes:
            data["notes"] = notes
        return await self._request("POST", "/customers", json_data=data)

    async def get_customer(self, customer_id: str) -> dict[str, Any]:
        """Get customer by ID."""
        return await self._request("GET", f"/customers/{customer_id}")

    # Payment Links (for one-time payments)
    async def create_payment_link(
        self,
        amount: int,  # in paise
        currency: str = "INR",
        description: str = "",
        customer: dict | None = None,
        notify: dict | None = None,
        reminder_enable: bool = True,
        notes: dict | None = None,
    ) -> dict[str, Any]:
        """Create a payment link."""
        data = {
            "amount": amount,
            "currency": currency,
            "description": description,
            "reminder_enable": reminder_enable,
        }
        if customer:
            data["customer"] = customer
        if notify:
            data["notify"] = notify
        if notes:
            data["notes"] = notes
        return await self._request("POST", "/payment_links", json_data=data)

    # Plans
    async def create_plan(
        self,
        period: str,  # daily, weekly, monthly, yearly
        interval: int,
        amount: int,  # in paise
        currency: str = "INR",
        name: str = "",
        description: str = "",
    ) -> dict[str, Any]:
        """Create a subscription plan."""
        data = {
            "period": period,
            "interval": interval,
            "amount": amount,
            "currency": currency,
            "name": name,
            "description": description,
        }
        return await self._request("POST", "/plans", json_data=data)

    async def get_plan(self, plan_id: str) -> dict[str, Any]:
        """Get plan by ID."""
        return await self._request("GET", f"/plans/{plan_id}")

    # Webhook Verification
    def verify_webhook_signature(self, payload: bytes, signature: str) -> bool:
        """Verify webhook signature using HMAC."""
        expected_signature = hmac.new(
            self.config.webhook_secret.encode(),
            payload,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected_signature, signature)

    def parse_webhook(self, payload: bytes, signature: str) -> WebhookEvent:
        """Parse and verify webhook event."""
        if not self.verify_webhook_signature(payload, signature):
            raise RazorpayError("Invalid webhook signature")

        try:
            payload_data = json.loads(payload.decode())
        except json.JSONDecodeError as e:
            raise RazorpayError(f"Invalid webhook payload: {e!s}")

        return WebhookEvent(
            event_id=payload_data.get("event_id", ""),
            event_type=payload_data.get("event", ""),
            payload=payload_data.get("payload", {}),
            signature=signature,
        )

    def _parse_subscription(self, data: dict) -> SubscriptionData:
        """Parse subscription data from Razorpay response."""
        return SubscriptionData(
            id=data.get("id", ""),
            status=data.get("status", ""),
            plan_id=data.get("plan_id", ""),
            customer_id=data.get("customer_id", ""),
            current_period_start=datetime.fromtimestamp(data.get("current_start", 0)),
            current_period_end=datetime.fromtimestamp(data.get("current_end", 0)),
            cancelled_at=datetime.fromtimestamp(data.get("cancelled_at", 0))
            if data.get("cancelled_at")
            else None,
            cancel_at_period_end=data.get("cancel_at_period_end", False),
        )

    # Utility Methods
    async def get_subscription_status(self, subscription_id: str) -> dict[str, Any]:
        """Get subscription status for billing portal."""
        sub = await self.get_subscription(subscription_id)
        return {
            "id": sub.id,
            "status": sub.status,
            "plan_id": sub.plan_id,
            "current_period_start": sub.current_period_start.isoformat(),
            "current_period_end": sub.current_period_end.isoformat(),
            "cancelled_at": sub.cancelled_at.isoformat() if sub.cancelled_at else None,
            "cancel_at_period_end": sub.cancel_at_period_end,
        }


# Razorpay Service (higher-level business logic)
class RazorpayService:
    """High-level Razorpay service for billing operations."""

    def __init__(self):
        self.client = RazorpayClient(
            RazorpayConfig(
                key_id=settings.RAZORPAY_KEY_ID,
                key_secret=settings.RAZORPAY_KEY_SECRET,
                webhook_secret=settings.RAZORPAY_WEBHOOK_SECRET,
            )
        )

    async def close(self):
        await self.client.close()

    # Checkout Flow
    async def create_checkout_session(
        self,
        user_id: UUID,
        plan: str,  # "pro"
        success_url: str,
        cancel_url: str,
    ) -> CheckoutSession:
        """Create checkout session for subscription."""
        # Get or create Razorpay customer
        customer_id = await self._get_or_create_customer(user_id)

        # Get plan ID
        plan_id = await self._get_plan_id(plan)

        # Create subscription
        subscription = await self.client.create_subscription(
            plan_id=plan_id,
            customer_id=customer_id,
            total_count=0,  # Infinite
            notes={"user_id": str(user_id)},
        )

        # For Razorpay, we redirect to their hosted checkout
        # The subscription creation returns a short_url for checkout
        checkout_url = f"https://checkout.razorpay.com/v1/checkout/subscriptions/{subscription.id}"

        return CheckoutSession(
            session_id=subscription.id,
            url=checkout_url,
            expires_at=datetime.utcnow() + timedelta(minutes=30),
        )

    async def create_portal_session(
        self,
        user_id: UUID,
        return_url: str,
    ) -> PortalSession:
        """Create billing portal session."""
        customer_id = await self._get_customer_id(user_id)
        if not customer_id:
            raise ValueError("Customer not found")

        # Razorpay doesn't have a built-in portal session like Stripe
        # We redirect to their customer portal
        portal_url = f"https://dashboard.razorpay.com/app/customers/{customer_id}"

        return PortalSession(
            url=portal_url,
            expires_at=datetime.utcnow() + timedelta(hours=1),
        )

    async def handle_webhook(self, payload: bytes, signature: str) -> dict[str, Any]:
        """Process incoming webhook."""
        event = self.client.parse_webhook(payload, signature)

        logger.info(
            "Processing Razorpay webhook", event_type=event.event_type, event_id=event.event_id
        )

        # Map Razorpay events to internal events
        event_mapping = {
            "subscription.charged": "subscription_renewed",
            "subscription.cancelled": "subscription_cancelled",
            "subscription.paused": "subscription_paused",
            "subscription.resumed": "subscription_resumed",
            "subscription.created": "subscription_created",
            "payment.captured": "payment_succeeded",
            "payment.failed": "payment_failed",
            "refund.created": "refund_created",
        }

        internal_event_type = event_mapping.get(event.event_type, event.event_type)

        return {
            "event_type": internal_event_type,
            "event_id": event.event_id,
            "provider_event_id": event.event_id,
            "payload": event.payload,
            "processed_at": datetime.utcnow().isoformat(),
        }

    # Subscription Management
    async def cancel_subscription(
        self,
        user_id: UUID,
        cancel_at_period_end: bool = True,
    ) -> bool:
        """Cancel user's subscription."""
        subscription_id = await self._get_user_subscription_id(user_id)
        if not subscription_id:
            return False

        await self.client.cancel_subscription(subscription_id, cancel_at_period_end)
        return True

    async def get_subscription_status(self, user_id: UUID) -> dict | None:
        """Get user's subscription status."""
        subscription_id = await self._get_user_subscription_id(user_id)
        if not subscription_id:
            return None
        return await self.client.get_subscription_status(subscription_id)

    # Private Helpers
    async def _get_or_create_customer(self, user_id: UUID) -> str:
        """Get or create Razorpay customer for user."""
        # Check if user already has customer_id
        customer_id = await self._get_customer_id(user_id)
        if customer_id:
            return customer_id

        # Get user details from database
        # This would be implemented with actual user lookup
        # For now, create new customer
        # In production, fetch user email/name from DB
        email = f"user_{user_id}@learnflow.ai"  # Placeholder
        name = "LearnFlow User"  # Placeholder

        customer = await self.client.create_customer(email=email, name=name)

        # Store customer_id mapping in database
        await self._store_customer_id(user_id, customer["id"])

        return customer["id"]

    async def _get_customer_id(self, user_id: UUID) -> str | None:
        """Get Razorpay customer ID for user."""
        # Placeholder - implement database lookup
        return None

    async def _store_customer_id(self, user_id: UUID, customer_id: str):
        """Store customer_id mapping in database."""
        # Placeholder - implement database storage

    async def _get_plan_id(self, plan: str) -> str:
        """Get Razorpay plan ID for plan name."""
        plan_mapping = {
            "pro": settings.RAZORPAY_PRO_PLAN_ID,
        }
        plan_id = plan_mapping.get(plan)
        if not plan_id:
            raise ValueError(f"Unknown plan: {plan}")
        return plan_id

    async def _get_user_subscription_id(self, user_id: UUID) -> str | None:
        """Get user's active subscription ID."""
        # Placeholder - implement database lookup
        return None


# Webhook Handler
class RazorpayWebhookHandler:
    """Handle incoming Razorpay webhooks."""

    def __init__(self, service: RazorpayService):
        self.service = service

    async def handle(self, payload: bytes, signature: str) -> dict[str, Any]:
        """Process webhook and return internal event."""
        event = self.service.client.parse_webhook(payload, signature)

        # Map event types
        event_mapping = {
            "subscription.charged": "subscription_renewed",
            "subscription.cancelled": "subscription_cancelled",
            "subscription.paused": "subscription_paused",
            "subscription.resumed": "subscription_resumed",
            "subscription.created": "subscription_created",
            "payment.captured": "payment_succeeded",
            "payment.failed": "payment_failed",
            "refund.created": "refund_created",
        }

        internal_type = event_mapping.get(event.event_type, event.event_type)

        return {
            "event_type": internal_type,
            "event_id": event.event_id,
            "provider_event_id": event.event_id,
            "payload": event.payload,
            "processed_at": datetime.utcnow().isoformat(),
        }


# Global instance
_razorpay_service: RazorpayService | None = None


def get_razorpay_service() -> RazorpayService:
    """Get or create RazorpayService singleton."""
    global _razorpay_service
    if _razorpay_service is None:
        _razorpay_service = RazorpayService()
    return _razorpay_service


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        # Test webhook signature verification
        config = RazorpayConfig(
            key_id="test_key",
            key_secret="test_secret",
            webhook_secret="test_webhook_secret",
        )
        client = RazorpayClient(config)

        payload = b'{"event":"subscription.charged","payload":{"subscription":{"entity":{"id":"sub_123"}}}}'
        secret = "test_webhook_secret"
        signature = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()

        assert client.verify_webhook_signature(payload, signature)
        print("Webhook signature verification passed!")

    asyncio.run(test())
