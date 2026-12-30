"""Fictional development account. Changes never leave the browser session."""

from datetime import date
from uuid import UUID

from streamlit_app.profile import Preferences, Profile, ProfileAPI


class FixtureAPI(ProfileAPI):
    development = True

    def __init__(self, mode: str) -> None:
        self.base = f"fixture:{mode}"

    def load(self) -> Profile | None:
        if self.base == "fixture:empty":
            return None
        return Profile(
            id=UUID(int=1),
            email="maya@example.com",
            display_name="Maya Rao",
            subscription_tier="free",
            daily_new_cards=10,
            daily_review_target=40,
            timezone="Asia/Kolkata",
            created_at=date(2026, 9, 12),
        )

    def save(self, changes: Preferences) -> Profile:
        profile = self.load()
        if profile is None:
            raise ValueError("No development profile")
        return profile.model_copy(update=changes.model_dump())
