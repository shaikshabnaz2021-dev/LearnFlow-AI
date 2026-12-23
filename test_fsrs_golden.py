#!/usr/bin/env python
"""Test FSRS implementation against golden test cases."""

import json
from datetime import datetime, timedelta

from src.domain.fsrs.service import FSRSService, FSRSState


def test_fsrs_golden():
    """Run golden test cases against FSRS implementation."""
    with open("tests/fixtures/golden_sets/fsrs_golden.json", "r") as f:
        golden_data = json.load(f)

    fsrs = FSRSService()
    passed = 0
    failed = 0

    for case in golden_data["cases"]:
        case_id = case["id"]
        description = case["description"]
        initial = case["initial"]
        rating = case["rating"]
        expected = case["expected"]

        # Create state
        now = datetime.utcnow()
        if initial["due_days"] > 0:
            due = now - timedelta(days=initial["due_days"])
        else:
            due = now

        state = FSRSState(
            stability=initial["stability"],
            difficulty=initial["difficulty"],
            due=due,
            state=0 if initial["stability"] == 0 else 2,  # NEW or REVIEW
            reps=0 if initial["stability"] == 0 else 1,
        )

        # Run review
        result = fsrs.review_card(state, rating, now)

        # Check results
        stability_ok = abs(result.stability - expected["stability"]) < 0.2
        difficulty_ok = abs(result.difficulty - expected["difficulty"]) < 0.5
        interval_ok = result.interval_days == expected["interval_days"]

        if stability_ok and difficulty_ok and interval_ok:
            print(f"✓ {case_id}: {description}")
            passed += 1
        else:
            print(f"✗ {case_id}: {description}")
            print(f"  Expected: stability={expected['stability']}, difficulty={expected['difficulty']}, interval={expected['interval_days']}")
            print(f"  Got:      stability={result.stability:.2f}, difficulty={result.difficulty:.2f}, interval={result.interval_days}")
            failed += 1

    print(f"\nResults: {passed} passed, {failed} failed")
    return failed == 0


if __name__ == "__main__":
    import sys
    success = test_fsrs_golden()
    sys.exit(0 if success else 1)