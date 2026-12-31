"""Fictional billing data selected only by the billing development gate."""

from datetime import date
from decimal import Decimal

from streamlit_app.billing import (
    Billing,
    BillingAPI,
    Payment,
    PlanLimits,
    Subscription,
    Usage,
    UsageLimits,
)


class FixtureAPI(BillingAPI):
    development = True

    def __init__(self, mode: str) -> None:
        self.base = f"fixture:{mode}"

    def load(self) -> Billing:
        free = self.base == "fixture:empty"
        plan = Subscription(
            tier="free" if free else "pro",
            renews_at=None if free else date(2027, 1, 1),
            features=["Smart revision", "Memory Vault"]
            if free
            else ["Smart revision", "AI study coaching", "Advanced memory analytics"],
            limits=PlanLimits(
                daily_new_cards=10 if free else 50,
                daily_review_target=40 if free else 200,
                sources_per_month=5 if free else 50,
            ),
        )
        usage = Usage(
            period_start=date(2026, 12, 1),
            cards_reviewed=0 if free else 720,
            sources_ingested=0 if free else 38,
            api_calls=0 if free else 1540,
            limits=UsageLimits(cards_reviewed=1200 if free else 6000),
        )
        payments = [
            Payment(
                date=date(2026, month, 1),
                description="Pro Plan — Monthly",
                amount=Decimal("9.99"),
                currency="USD",
                status="paid",
            )
            for month in (12, 11, 10)
        ]
        return Billing(plan, usage, [] if free else payments)
