"""Private billing reads and usage against the learner's plan limits."""

import os
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AliasChoices, BaseModel, Field

from streamlit_app import api
from streamlit_app.learning import parse

Tier = Literal["free", "pro"]
Count = Annotated[int, Field(ge=0, strict=True)]
Limit = Annotated[int, Field(gt=0, strict=True)]


class PlanLimits(BaseModel):
    daily_new_cards: Count
    daily_review_target: Limit
    sources_per_month: Limit


class Subscription(BaseModel):
    tier: Tier
    renews_at: date | datetime | None
    cancel_at_period_end: bool = False
    features: list[str] = Field(default_factory=list)
    limits: PlanLimits | None = None


class UsageLimits(BaseModel):
    cards_reviewed: Limit | None = None
    sources_ingested: Limit | None = None
    daily_review_target: Limit | None = None
    sources_per_month: Limit | None = None


class Usage(BaseModel):
    period_start: date
    cards_reviewed: Count
    sources_ingested: Count
    api_calls: Count
    limits: UsageLimits


class Payment(BaseModel):
    date: date
    description: str
    amount: Decimal = Field(allow_inf_nan=False)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    status: Literal["paid", "pending", "failed"]

    def row(self) -> dict[str, str]:
        return {
            "Date": self.date.isoformat(),
            "Description": self.description,
            "Amount": f"{self.amount:.2f} {self.currency}",
            "Status": self.status.title(),
        }


class CurrentSubscription(BaseModel):
    plan: Tier = Field(validation_alias=AliasChoices("plan", "tier"))
    current_period_end: datetime | date | None = Field(
        default=None, validation_alias=AliasChoices("current_period_end", "renews_at")
    )
    cancel_at_period_end: bool = False
    features: list[str] = Field(default_factory=list)
    limits: dict[str, int] = Field(default_factory=dict)
    current_usage: dict[str, Count] = Field(default_factory=dict)


@dataclass(frozen=True)
class Meter:
    label: str
    used: int
    limit: int

    @property
    def percent(self) -> float:
        return 100 * self.used / self.limit

    @property
    def color(self) -> str:
        if self.percent < 70:
            return "green"
        return "amber" if self.percent <= 90 else "red"


@dataclass(frozen=True)
class Billing:
    plan: Subscription
    usage: Usage | None
    history: list[Payment]
    plan_meters: tuple[Meter, ...] = ()

    def meters(self) -> tuple[Meter, ...]:
        if not self.usage or not self.plan.limits:
            return self.plan_meters
        # Prefer period-specific quotas over the corresponding plan defaults.
        limits = self.usage.limits
        reviews = (
            limits.cards_reviewed
            or limits.daily_review_target
            or self.plan.limits.daily_review_target
        )
        sources = (
            limits.sources_ingested
            or limits.sources_per_month
            or self.plan.limits.sources_per_month
        )
        return (
            Meter("Cards reviewed", self.usage.cards_reviewed, reviews),
            Meter("Sources ingested", self.usage.sources_ingested, sources),
        )


class BillingAPI:
    development = False

    def __init__(self) -> None:
        self.base = api.api_base_url()

    def load(self) -> Billing:
        response = api.get_learner_endpoint(self.base, "/subscriptions/current")
        if api.missing_route(response):
            # The local subscription detail handler is a 501 stub. Limits includes the plan.
            response = api.get_learner_endpoint(self.base, "/auth/me/limits")
        current = parse(response, CurrentSubscription)
        plan = Subscription(
            tier=current.plan,
            renews_at=current.current_period_end,
            cancel_at_period_end=current.cancel_at_period_end,
            features=current.features,
        )
        meters = []
        for key, limit in current.limits.items():
            usage_key = "sources_imported" if key == "sources" else key
            used = current.current_usage.get(usage_key)
            if limit > 0 and used is not None:
                meters.append(Meter(usage_key.replace("_", " ").capitalize(), used, limit))
        return Billing(plan, None, [], tuple(meters))


def billing_api() -> BillingAPI:
    mode = os.getenv("LEARNFLOW_BILLING_DEV_FIXTURES")
    if mode in ("sample", "empty"):
        from streamlit_app.billing_fixtures import FixtureAPI

        return FixtureAPI(mode)
    return BillingAPI()
