"""Private billing reads and usage against the learner's plan limits."""

import os
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from streamlit_app import api
from streamlit_app.learning import LearningError, parse

Tier = Literal["free", "pro"]
Count = Annotated[int, Field(ge=0, strict=True)]
Limit = Annotated[int, Field(gt=0, strict=True)]


class Account(BaseModel):
    subscription_tier: Tier
    daily_new_cards: Count
    daily_review_target: Count


class PlanLimits(BaseModel):
    daily_new_cards: Count
    daily_review_target: Limit
    sources_per_month: Limit


class Subscription(BaseModel):
    tier: Tier
    renews_at: date | None
    features: list[str]
    limits: PlanLimits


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


class History(BaseModel):
    items: list[Payment]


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
    usage: Usage
    history: list[Payment]

    def meters(self) -> tuple[Meter, Meter]:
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
        account = parse(api.get_learner_endpoint(self.base, "/users/me"), Account)
        plan = parse(api.get_learner_endpoint(self.base, "/billing/subscription"), Subscription)
        if account.subscription_tier != plan.tier:
            raise LearningError("Inconsistent subscription tier")
        usage = parse(api.get_learner_endpoint(self.base, "/billing/usage"), Usage)
        history = parse(api.get_learner_endpoint(self.base, "/billing/history"), History)
        return Billing(plan, usage, history.items)


def billing_api() -> BillingAPI:
    mode = os.getenv("LEARNFLOW_BILLING_DEV_FIXTURES")
    if mode in ("sample", "empty"):
        from streamlit_app.billing_fixtures import FixtureAPI

        return FixtureAPI(mode)
    return BillingAPI()
