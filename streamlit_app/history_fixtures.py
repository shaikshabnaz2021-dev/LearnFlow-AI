"""Synthetic activity for the development history screen."""

from datetime import date, timedelta

from streamlit_app.history import History, HistoryAPI, Session, Streaks, Trend


class FixtureAPI(HistoryAPI):
    development = True

    def __init__(self, mode: str) -> None:
        self.empty = mode == "empty"

    def load(self) -> History:
        if self.empty:
            return History(
                [], Streaks(current_streak=0, longest_streak=0, last_active_date=None), []
            )
        last = date(2026, 12, 29)
        topics = ["Machine learning", "Linear algebra", "Probability", "Neural networks"]
        rates = [
            88,
            79,
            84,
            76,
            90,
            82,
            77,
            74,
            81,
            75,
            70,
            78,
            72,
            68,
            76,
            65,
            59,
            71,
            69,
            64,
            60,
            66,
            58,
            63,
            55,
            61,
        ]
        sessions = [
            Session(
                date=last - timedelta(days=i + i // 7),
                topic=topics[i % len(topics)],
                cards_reviewed=12 + (i * 7) % 19,
                accuracy=rate / 100,
            )
            for i, rate in enumerate(rates)
        ]
        return History(
            sessions,
            Streaks(current_streak=7, longest_streak=12, last_active_date=last),
            [Trend(date=s.date, recall_rate=s.accuracy) for s in sessions],
        )
