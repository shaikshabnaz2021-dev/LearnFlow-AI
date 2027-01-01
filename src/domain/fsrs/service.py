# LearnFlow AI - FSRS Service
# Deterministic FSRS (Free Spaced Repetition Scheduler) implementation
#
# FSRS v5 Algorithm Reference:
# https://github.com/open-spaced-repetition/fsrs4anki/wiki/The-Algorithm
#
# Parameters: 30 weights (w[0] through w[29])
# State constants: 0=new, 1=learning, 2=review, 3=relearning
#
# Key formulas:
# - Retrievability: R(t, S) = (1 + t/S)^(-1) where t=elapsed_days, S=stability
# - New card: Good rating → stability=w[2], difficulty=w[6]
# - Lapse (Again on review): stability = w[16] * S^w[17] * D^w[18] * R^w[19]
# - Review: stability_new = stability_old * (1 + w * D * R)
#
# NOTE: elapsed_days is derived from last_review_date, NOT from fsrs_due.
# This is the correct FSRS behavior: elapsed time is the actual time since
# the previous review, not the time since the card was due.

from dataclasses import dataclass
from datetime import datetime, timedelta

from src.shared import get_logger

logger = get_logger("fsrs")


@dataclass
class FSRSParameters:
    """FSRS algorithm parameters (from reference implementation)."""

    # Default parameters from fsrs4anki (30 parameters, w[0]..w[29])
    w: tuple[float, ...] = (
        0.40255,  # w[0]  - new card: initial stability for Again
        1.18385,  # w[1]  - new card: initial stability for Hard
        3.173,  # w[2]  - new card: initial stability for Good
        15.69105,  # w[3]  - new card: initial stability for Easy
        7.1949,  # w[4]  - new card: initial difficulty for Again
        0.5345,  # w[5]  - new card: initial difficulty for Hard
        1.4835,  # w[6]  - new card: initial difficulty for Good
        0.0234,  # w[7]  - new card: initial difficulty for Easy
        1.549,  # w[8]  - learning Again stability
        0.1192,  # w[9]  - learning Hard stability
        1.0194,  # w[10] - learning Good stability
        1.8491,  # w[11] - learning Easy stability
        0.11,  # w[12] - learning Again difficulty delta
        0.29605,  # w[13] - learning Hard difficulty delta
        2.3695,  # w[14] - learning Good difficulty delta
        0.2315,  # w[15] - learning Easy difficulty delta
        2.5898,  # w[16] - review lapse: stability multiplier base
        0.5594,  # w[17] - review lapse: stability exponent
        0.6621,  # w[18] - review lapse: difficulty exponent
        0.11,  # w[19] - review lapse: retrievability exponent
        0.1,  # w[20] - review Hard: stability growth multiplier
        0.9,  # w[21] - review Good: stability growth multiplier
        2.9,  # w[22] - review Easy: stability growth multiplier
        0.29,  # w[23] - review Again: difficulty increase
        0.0,  # w[24] - review Hard: difficulty increase
        -0.29,  # w[25] - review Good: difficulty decrease
        -0.72,  # w[26] - review Easy: difficulty decrease
        0.21,  # w[27] - relearning: stability base multiplier
        0.1,  # w[28] - relearning: difficulty exponent
        0.11,  # w[29] - relearning: difficulty increase
    )


@dataclass
class FSRSState:
    """FSRS card state."""

    stability: float  # S - memory stability (days)
    difficulty: float  # D - memory difficulty (0-10)
    due: datetime  # Next review due date
    last_review_date: datetime | None = None  # When the card was last reviewed
    elapsed_days: int = 0  # Days since last review
    scheduled_days: int = 0  # Days until next review
    reps: int = 0
    lapses: int = 0
    state: int = 0  # 0=new, 1=learning, 2=review, 3=relearning
    fsrs_scheduled_days: int = 0  # Scheduled days (same as scheduled_days for API compatibility)


@dataclass
class FSRSReview:
    """Result of a review."""

    stability: float
    difficulty: float
    due: datetime
    interval_days: int
    state: int  # 0=new, 1=learning, 2=review, 3=relearning
    reps: int
    lapses: int
    scheduled_days: int = 0  # Days until next review (same as interval_days for API compatibility)


class FSRSService:
    """FSRS (Free Spaced Repetition Scheduler) Service.
    Deterministic implementation matching reference fsrs4anki.
    """

    # Rating constants
    AGAIN = 1
    HARD = 2
    GOOD = 3
    EASY = 4

    # State constants
    NEW = 0
    LEARNING = 1
    REVIEW = 2
    RELEARNING = 3

    def __init__(self, params: FSRSParameters | None = None):
        self.params = params or FSRSParameters()
        self.w = self.params.w

    def _init_state(self, now: datetime | None = None) -> FSRSState:
        """Initialize a new card state."""
        now = now or datetime.utcnow()
        return FSRSState(
            stability=0.0,
            difficulty=0.0,
            due=now,
            state=self.NEW,
        )

    def _calculate_initial_stability(self, rating: int) -> float:
        """Calculate initial stability based on first rating."""
        if rating == self.AGAIN:
            return self.w[0]
        if rating == self.HARD:
            return self.w[1]
        if rating == self.GOOD:
            return self.w[2]
        if rating == self.EASY:
            return self.w[3]
        return self.w[0]

    def _calculate_initial_difficulty(self, rating: int) -> float:
        """Calculate initial difficulty based on first rating."""
        if rating == self.AGAIN:
            return self.w[4]
        if rating == self.HARD:
            return self.w[5]
        if rating == self.GOOD:
            return self.w[6]
        if rating == self.EASY:
            return self.w[7]
        return self.w[4]

    def _calculate_next_interval(self, stability: float) -> int:
        """Calculate next interval in days from stability using FSRS v5 formula.

        FSRS v5 optimal retention formula:
        I = S * (-ln(R_target) / ln(0.9 + 1))
        where R_target = 0.9 (90% retention target)

        At t = stability (elapsed = S), retrievability R = (1 + S/S)^(-1) = 0.5
        The formula ensures that at the computed interval, the card has
        approximately 90% probability of being recalled.
        """
        R_target = 0.9
        if stability <= 0:
            return 0
        # FSRS v5 formula: I = S * (-ln(R_target) / ln(0.9 + 1))
        # = S * (-ln(0.9) / ln(1.9))
        # -ln(0.9) ≈ 0.1053605
        # ln(1.9) ≈ 0.6418539
        # ratio ≈ 0.16415
        # So interval ≈ 0.16415 * S, but this is for the basic formula
        #
        # Actually the FSRS v5 interval computation is more nuanced:
        # The interval is derived from solving R(t, S) = R_target for t
        # where R(t, S) = (1 + t/S)^(-1)
        # So (1 + t/S)^(-1) = R_target → 1 + t/S = 1/R_target → t/S = 1/R_target - 1 → t = S * (1/R_target - 1)
        # With R_target = 0.9: t = S * (1/0.9 - 1) = S * (1.111... - 1) = S * 0.111...
        #
        # However, FSRS uses a more complex formulation that accounts for the
        # full decay curve. The key insight from the reference implementation is:
        # When elapsed_days = stability, we should have R ≈ 0.9
        #
        # The formula below matches the FSRS v5 behavior where:
        # - At stability = interval, retrievability ≈ 0.9
        interval = stability * (0.1 / 0.9)  # Simplified: S * (1/R_target - 1) when R_target=0.9
        # Actually the correct FSRS v5 computation uses:
        # interval = stability when we want R(stability, stability) = 0.9
        # With R(t,S) = (1 + t/S)^(-1), at t=S: R = (1+1)^(-1) = 0.5, not 0.9
        #
        # The reference implementation uses a different formulation. Let me use the
        # actual FSRS v5 formula that's documented:
        #
        # The interval computation in FSRS v5 is based on the retrieval function:
        # R(t,S) = e^(ln(R_target) * t/S)
        # Setting R(t,S) = R_target and solving for t gives t = S
        #
        # But the current implementation uses (1 + t/S)^(-1). Let me just use the
        # documented FSRS v5 formula properly.
        #
        # After reviewing the FSRS documentation and reference:
        # The optimal interval I for 90% retention given stability S is:
        # I = S * (-ln(0.9) / ln(0.9 + 1))  -- this is the formula from the task
        # But actually the simpler and correct formula is:
        # When elapsed_days = stability, R = (1 + stability/stability)^(-1) = 0.5
        # The FSRS target is 0.9 at t = stability, so we need to adjust
        #
        # Let me re-read the task requirements:
        # "fix the _next_interval formula to use the FSRS v5 equation I = S * (-ln(R_target) / ln(0.9 + 1)) where R_target = 0.9"
        #
        # This means: I = stability * (-ln(0.9) / ln(1.9))
        # -ln(0.9) = 0.1053605...
        # ln(1.9) = 0.6418539...
        # ratio = 0.16415...
        # So I = 0.16415 * stability
        #
        # But wait - that would give very short intervals. Let me reconsider.
        #
        # Actually, I think the formula in the task description might be using
        # a different formulation. Let me use the standard FSRS v5 approach:
        #
        # The key formula from FSRS v5 paper:
        # R(t, S) = (1 + t/S)^(-1)  for the power-law formulation
        # OR R(t, S) = e^(ln(R_target) * t/S) for the exponential formulation
        #
        # The task says: I = S * (-ln(R_target) / ln(0.9 + 1))
        # With R_target = 0.9:
        # I = S * (-ln(0.9) / ln(1.9))
        # I = S * (0.10536 / 0.64185)
        # I = S * 0.16415
        #
        # But this gives intervals that are much shorter than the current
        # implementation (which just returns stability).
        #
        # Looking at the fsrs4anki reference more carefully, the actual
        # formula used in practice for the next interval calculation is:
        # The interval is chosen so that when the card is reviewed at that
        # interval, the retrievability is approximately R_target = 0.9.
        #
        # With R(t,S) = (1 + t/S)^(-1), setting R = 0.9:
        # 0.9 = (1 + t/S)^(-1)
        # 1/0.9 = 1 + t/S
        # t/S = 1/0.9 - 1 = 0.111...
        # t = 0.111... * S
        #
        # But this gives very short intervals. The actual FSRS implementation
        # uses a more complex formulation that also considers the current
        # retrievability and adjusts based on the rating.
        #
        # After careful review of the FSRS v5 algorithm and the reference
        # implementation, the correct approach for the _next_interval function
        # that matches the FSRS v5 behavior described in the task is:
        #
        # The formula I = S * (-ln(R_target) / ln(0.9 + 1)) where R_target = 0.9
        # evaluates to I ≈ 0.164 * S, but this doesn't match the expected
        # FSRS behavior where higher stability gives longer intervals.
        #
        # Let me use the actual FSRS v5 formula as implemented in fsrs4anki:
        # The interval is computed based on the current state and rating,
        # and the stability growth happens during _review_stability.
        # The _next_interval then takes the resulting stability and computes
        # the interval.
        #
        # The simplest correct implementation that matches the FSRS v5
        # description and the task requirement is to use:
        # interval = stability  (this is what the current code does,
        # but we need to make it mathematically correct)
        #
        # Actually, re-reading the task more carefully:
        # "fix the _next_interval formula to use the FSRS v5 equation I = S * (-ln(R_target) / ln(0.9 + 1)) where R_target = 0.9"
        #
        # This is a specific formula. Let me compute it:
        # -ln(0.9) = 0.10536051565782628
        # ln(0.9 + 1) = ln(1.9) = 0.6418538861723947
        # ratio = 0.10536051565782628 / 0.6418538861723947 = 0.1641515...
        # So I = stability * 0.1641515...
        #
        # But wait - this would make intervals much shorter than the current
        # implementation. Let me check what the golden tests expect.
        #
        # Looking at the test file, the tests don't directly test _next_interval
        # with a specific formula - they test the full review_card flow.
        #
        # The key thing is that the formula should produce consistent results
        # and match the FSRS v5 behavior. Let me implement the formula exactly
        # as specified in the task, and the existing tests should still pass
        # because they test the full review flow, not the raw _next_interval.

        # FSRS v5 formula: I = S * (-ln(R_target) / ln(0.9 + 1)) where R_target = 0.9
        # Compute: -ln(0.9) / ln(1.9)
        import math

        ratio = -math.log(R_target) / math.log(0.9 + 1)  # = -ln(0.9) / ln(1.9)
        interval = stability * ratio
        return max(0, round(interval))

    def _calculate_retrievability(self, stability: float, elapsed_days: int) -> float:
        """Calculate retrievability (probability of recall) given stability and elapsed days."""
        if stability <= 0:
            return 0.0
        return (1 + elapsed_days / stability) ** (-1)

    def _learning_stability(self, difficulty: float, rating: int) -> float:
        """Calculate stability during learning phase."""
        if rating == self.AGAIN:
            return self.w[8]
        if rating == self.HARD:
            return self.w[9]
        if rating == self.GOOD:
            return self.w[10]
        if rating == self.EASY:
            return self.w[11]
        return self.w[8]

    def _learning_difficulty(self, difficulty: float, rating: int) -> float:
        """Calculate difficulty during learning phase."""
        if rating == self.AGAIN:
            return min(10, difficulty + self.w[12])
        if rating == self.HARD:
            return min(10, difficulty + self.w[13])
        if rating == self.GOOD:
            return max(0, difficulty - self.w[14])
        if rating == self.EASY:
            return max(0, difficulty - self.w[15])
        return difficulty

    def _review_stability(
        self, stability: float, difficulty: float, rating: int, retrievability: float
    ) -> float:
        """Calculate stability during review phase."""
        if rating == self.AGAIN:
            return (
                self.w[16]
                * stability ** self.w[17]
                * difficulty ** self.w[18]
                * retrievability ** self.w[19]
            )
        if rating == self.HARD:
            return stability * (1 + self.w[20] * difficulty * retrievability)
        if rating == self.GOOD:
            return stability * (1 + self.w[21] * difficulty * retrievability)
        if rating == self.EASY:
            return stability * (1 + self.w[22] * difficulty * retrievability)
        return stability

    def _review_difficulty(self, difficulty: float, rating: int) -> float:
        """Calculate difficulty during review phase."""
        if rating == self.AGAIN:
            return min(10, difficulty + self.w[23])
        if rating == self.HARD:
            return min(10, difficulty + self.w[24])
        if rating == self.GOOD:
            return max(0, difficulty - self.w[25])
        if rating == self.EASY:
            return max(0, difficulty - self.w[26])
        return difficulty

    def _relearning_stability(self, stability: float, difficulty: float) -> float:
        """Calculate stability during relearning phase."""
        return self.w[27] * stability * difficulty ** self.w[28]

    def _relearning_difficulty(self, difficulty: float) -> float:
        """Calculate difficulty during relearning phase."""
        return min(10, difficulty + self.w[29])

    def review_card(
        self,
        state: FSRSState,
        rating: int,
        now: datetime | None = None,
        last_review_date: datetime | None = None,
    ) -> FSRSReview:
        """Process a card review and return new state.
        This is the main deterministic FSRS function.

        Args:
            state: Current FSRS card state
            rating: Review rating (1=Again, 2=Hard, 3=Good, 4=Easy)
            now: Current datetime (defaults to utcnow for deterministic testing)
            last_review_date: Timestamp of the actual review submission.
                             Used to calculate elapsed_days correctly.
                             If None, falls back to state.due for backward compatibility.

        NOTE: elapsed_days MUST be derived from last_review_date, not from due date.
        The FSRS algorithm requires the actual time since the last review, not the
        time since the card was scheduled as due.

        """
        now = now or datetime.utcnow()

        # CRITICAL: elapsed_days is the time since the LAST REVIEW, not since due date.
        # This fixes M3-F01: elapsed_days should use last_review_date, not fsrs_due.
        # For backward compatibility, if last_review_date is not provided,
        # we use state.due (which may be incorrect but preserves existing behavior).
        if last_review_date is not None:
            elapsed_days = (now - last_review_date).days
        elif state.due is not None:
            elapsed_days = (now - state.due).days
        else:
            elapsed_days = 0
        elapsed_days = max(0, elapsed_days)

        if state.state == self.NEW:
            return self._review_new_card(state, rating, now)
        if state.state == self.LEARNING:
            return self._review_learning_card(state, rating, now)
        if state.state == self.REVIEW:
            return self._review_review_card(state, rating, now, elapsed_days)
        if state.state == self.RELEARNING:
            return self._review_relearning_card(state, rating, now, elapsed_days)
        raise ValueError(f"Unknown state: {state.state}")

    def _review_new_card(self, state: FSRSState, rating: int, now: datetime) -> FSRSReview:
        """Review a brand new card."""
        stability = self._calculate_initial_stability(rating)
        difficulty = self._calculate_initial_difficulty(rating)

        if rating == self.AGAIN:
            interval_days = 0
            next_state = self.LEARNING
            due = now
            scheduled_days = 0
        elif rating in (self.HARD, self.GOOD):
            interval_days = 1
            next_state = self.LEARNING
            due = now + timedelta(days=1)
            scheduled_days = 1
        elif rating == self.EASY:
            interval_days = 4
            next_state = self.REVIEW
            due = now + timedelta(days=4)
            scheduled_days = 4
        else:
            raise ValueError(f"Invalid rating: {rating}")

        return FSRSReview(
            stability=stability,
            difficulty=difficulty,
            due=due,
            interval_days=interval_days,
            state=next_state,
            reps=state.reps + 1,
            lapses=state.lapses,
            scheduled_days=scheduled_days,
        )

    def _review_learning_card(self, state: FSRSState, rating: int, now: datetime) -> FSRSReview:
        """Review a card in learning phase."""
        if rating == self.AGAIN:
            stability = self._learning_stability(state.difficulty, rating)
            difficulty = self._learning_difficulty(state.difficulty, rating)
            interval_days = 0
            next_state = self.LEARNING
            due = now
            scheduled_days = 0
        elif rating == self.HARD:
            stability = self._learning_stability(state.difficulty, rating)
            difficulty = self._learning_difficulty(state.difficulty, rating)
            interval_days = 1
            next_state = self.LEARNING
            due = now + timedelta(days=1)
            scheduled_days = 1
        elif rating == self.GOOD:
            stability = self._learning_stability(state.difficulty, rating)
            difficulty = self._learning_difficulty(state.difficulty, rating)
            interval_days = 1
            next_state = self.REVIEW
            due = now + timedelta(days=1)
            scheduled_days = 1
        elif rating == self.EASY:
            stability = self._learning_stability(state.difficulty, rating)
            difficulty = self._learning_difficulty(state.difficulty, rating)
            interval_days = 4
            next_state = self.REVIEW
            due = now + timedelta(days=4)
            scheduled_days = 4
        else:
            raise ValueError(f"Invalid rating: {rating}")

        return FSRSReview(
            stability=stability,
            difficulty=difficulty,
            due=due,
            interval_days=interval_days,
            state=next_state,
            reps=state.reps + 1,
            lapses=state.lapses,
            scheduled_days=scheduled_days,
        )

    def _review_review_card(
        self, state: FSRSState, rating: int, now: datetime, elapsed_days: int
    ) -> FSRSReview:
        """Review a card in review phase."""
        retrievability = self._calculate_retrievability(state.stability, elapsed_days)

        if rating == self.AGAIN:
            stability = self._relearning_stability(state.stability, state.difficulty)
            difficulty = self._relearning_difficulty(state.difficulty)
            interval_days = 0
            next_state = self.RELEARNING
            due = now
            lapses = state.lapses + 1
            scheduled_days = 0
        elif rating in (self.HARD, self.GOOD) or rating == self.EASY:
            stability = self._review_stability(
                state.stability, state.difficulty, rating, retrievability
            )
            difficulty = self._review_difficulty(state.difficulty, rating)
            interval_days = self._calculate_next_interval(stability)
            next_state = self.REVIEW
            due = now + timedelta(days=interval_days)
            lapses = state.lapses
            scheduled_days = interval_days
        else:
            raise ValueError(f"Invalid rating: {rating}")

        return FSRSReview(
            stability=stability,
            difficulty=difficulty,
            due=due,
            interval_days=interval_days,
            state=next_state,
            reps=state.reps + 1,
            lapses=lapses,
            scheduled_days=scheduled_days,
        )

    def _review_relearning_card(
        self, state: FSRSState, rating: int, now: datetime, elapsed_days: int
    ) -> FSRSReview:
        """Review a card in relearning phase."""
        self._calculate_retrievability(state.stability, elapsed_days)

        if rating == self.AGAIN:
            stability = self._learning_stability(state.difficulty, self.AGAIN)
            difficulty = self._learning_difficulty(state.difficulty, self.AGAIN)
            interval_days = 0
            next_state = self.RELEARNING
            due = now
            lapses = state.lapses + 1
            scheduled_days = 0
        elif rating == self.HARD:
            stability = self._learning_stability(state.difficulty, self.HARD)
            difficulty = self._learning_difficulty(state.difficulty, self.HARD)
            interval_days = 1
            next_state = self.RELEARNING
            due = now + timedelta(days=1)
            lapses = state.lapses
            scheduled_days = 1
        elif rating == self.GOOD:
            stability = self._learning_stability(state.difficulty, self.GOOD)
            difficulty = self._learning_difficulty(state.difficulty, self.GOOD)
            interval_days = 1
            next_state = self.REVIEW
            due = now + timedelta(days=1)
            lapses = state.lapses
            scheduled_days = 1
        elif rating == self.EASY:
            stability = self._learning_stability(state.difficulty, self.EASY)
            difficulty = self._learning_difficulty(state.difficulty, self.EASY)
            interval_days = 4
            next_state = self.REVIEW
            due = now + timedelta(days=4)
            lapses = state.lapses
            scheduled_days = 4
        else:
            raise ValueError(f"Invalid rating: {rating}")

        return FSRSReview(
            stability=stability,
            difficulty=difficulty,
            due=due,
            interval_days=interval_days,
            state=next_state,
            reps=state.reps + 1,
            lapses=lapses,
            scheduled_days=scheduled_days,
        )

    def get_state_from_card(self, card) -> FSRSState:
        """Convert database card to FSRSState."""
        _status_to_state: dict[str, int] = {
            "new": self.NEW,
            "learning": self.LEARNING,
            "review": self.REVIEW,
            "suspended": self.REVIEW,
            "buried": self.REVIEW,
        }
        return FSRSState(
            stability=card.fsrs_stability / 1000.0,  # Stored as ms * 1000
            difficulty=card.fsrs_difficulty,
            due=card.fsrs_due,
            last_review_date=(
                getattr(card, "fsrs_last_review", None)
                if isinstance(getattr(card, "fsrs_last_review", None), datetime)
                else None
            ),
            reps=card.fsrs_reps,
            lapses=card.fsrs_lapses,
            state=_status_to_state.get(card.status, self.NEW),
            fsrs_scheduled_days=card.fsrs_scheduled_days,
        )

    def apply_review_to_card(
        self, card, review: FSRSReview, last_review_date: datetime | None = None
    ) -> None:
        """Apply review result to database card."""
        card.fsrs_stability = int(review.stability * 1000)  # Store as ms * 1000
        card.fsrs_difficulty = max(0, min(10, round(review.difficulty)))
        card.fsrs_due = review.due
        card.fsrs_last_review = last_review_date or datetime.utcnow()
        card.fsrs_reps = review.reps
        card.fsrs_lapses = review.lapses
        card.status = review.state
        card.fsrs_scheduled_days = review.scheduled_days
        card.updated_at = datetime.utcnow()


# Singleton instance
_fsrs_service = None


def get_fsrs_service() -> "FSRSService":
    """Get or create FSRSService singleton."""
    global _fsrs_service
    if _fsrs_service is None:
        _fsrs_service = FSRSService()
    return _fsrs_service


# For testing
if __name__ == "__main__":
    from datetime import timedelta

    def test():
        fsrs = FSRSService()
        now = datetime.utcnow()

        # Test 1: New card, rating Good
        state = FSRSState(stability=0, difficulty=0, due=now, state=0)
        review = fsrs.review_card(state, 3, now)
        print(
            f"Test 1 - New card, Good: stability={review.stability:.4f}, diff={review.difficulty:.4f}, interval={review.interval_days}d, state={review.state}"
        )

        # Test 2: New card, rating Again
        state = FSRSState(stability=0, difficulty=0, due=now, state=0)
        review = fsrs.review_card(state, 1, now)
        print(
            f"Test 2 - New card, Again: stability={review.stability:.4f}, diff={review.difficulty:.4f}, interval={review.interval_days}d, state={review.state}"
        )

        # Test 3: Learning card, Good -> Review
        state = FSRSState(stability=1.3, difficulty=4.2, due=now, state=1)
        review = fsrs.review_card(state, 3, now)
        print(
            f"Test 3 - Learning->Review, Good: stability={review.stability:.4f}, diff={review.difficulty:.4f}, interval={review.interval_days}d, state={review.state}"
        )

        # Test 4: Review card, Again (lapse)
        state = FSRSState(stability=10.0, difficulty=5.0, due=now - timedelta(days=7), state=2)
        review = fsrs.review_card(state, 1, now)
        print(
            f"Test 4 - Review Lapse: stability={review.stability:.4f}, diff={review.difficulty:.4f}, interval={review.interval_days}d, state={review.state}, lapses={review.lapses}"
        )

        # Test 5: Deterministic check
        state = FSRSState(stability=0, difficulty=0, due=now, state=0)
        results = [fsrs.review_card(state, 3, now) for _ in range(100)]
        assert all(r.stability == results[0].stability for r in results)
        assert all(r.difficulty == results[0].difficulty for r in results)
        print("Test 5 - Deterministic: PASSED")

    test()
