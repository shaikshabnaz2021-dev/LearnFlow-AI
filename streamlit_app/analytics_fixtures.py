"""Sample topic counts and concept IDs shared with the Vault demo."""

from uuid import UUID

from streamlit_app.analytics import Analytics, AnalyticsAPI, Stats, Topic
from streamlit_app.vault import Mastery


class FixtureAPI(AnalyticsAPI):
    development = True

    def __init__(self, mode: str) -> None:
        self.empty = mode == "empty"

    def load(self) -> Analytics:
        if self.empty:
            return Analytics(Stats(total=0, new=0, learning=0, review=0, suspended=0), [], [])
        topics = [
            Topic(
                topic=name,
                mastery_pct=score,
                total_cards=mature + young + new,
                mature_cards=mature,
                young_cards=young,
                new_cards=new,
            )
            for name, score, mature, young, new in [
                ("Machine learning", 38, 8, 14, 8),
                ("Neural networks", 46, 10, 12, 8),
                ("Probability", 72, 18, 6, 4),
                ("Linear algebra", 85, 24, 6, 2),
            ]
        ]
        weak = [
            Mastery(concept_id=UUID(int=i), concept_name=name, mastery_score=score)
            for i, name, score in [
                (2, "Overfitting", 0),
                (1, "Gradient descent", 0.28),
                (4, "Regularization", 0.44),
            ]
        ]
        return Analytics(
            Stats(total=120, new=22, learning=30, review=64, suspended=4), topics, weak
        )
