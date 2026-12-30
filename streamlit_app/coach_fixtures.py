"""Synthetic Study Coach examples, selected only by LEARNFLOW_COACH_DEV_FIXTURES."""

from uuid import UUID

from streamlit_app.coach import (
    ActiveTopic,
    Advice,
    CoachAPI,
    Progression,
    Sessions,
    StageInfo,
    Today,
)
from streamlit_app.learning import Due


class FixtureAPI(CoachAPI):
    development = True

    def __init__(self, mode: str) -> None:
        self.mode = mode

    def today(self) -> Today | None:
        if self.mode == "empty":
            return None
        return Today(
            active_topic=ActiveTopic(
                source_id=UUID(int=1, version=4), topic_name="Neural networks"
            ),
            stage_progression=Progression(
                current_stage="Remember",
                stages=[
                    StageInfo(name="Learn", status="completed", score=0.60),
                    StageInfo(name="Understand", status="completed", score=0.60),
                    StageInfo(name="Remember", status="in_progress", score=None),
                    StageInfo(name="Revise", status="locked", score=None),
                    StageInfo(name="Apply", status="locked", score=None),
                ],
            ),
            session_progress=Sessions(
                sessions_today=1, minutes_today=25, sessions_this_week=4, minutes_this_week=110
            ),
            due_reviews=Due(total_due=3),
            total_estimated_minutes=45,
        )

    def advice(self, topic: ActiveTopic) -> Advice:
        return Advice(
            advice="You have 3 cards due — begin with Active Recall to strengthen retention.",
            stage="Remember",
            due_count=3,
            recommended_method="active_recall",
        )
