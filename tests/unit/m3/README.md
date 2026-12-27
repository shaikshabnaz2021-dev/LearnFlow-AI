# M3 Acceptance Tests — feat-003

**Branch:** `feat/m3-backend`  
**Wave:** LEARNFLOW-15 M3 Backend  
**Purpose:** 7 acceptance scenarios from plan.md item 10. All tests are unit tests (no live DB) using FastAPI TestClient with mocked dependencies.

---

## Test scenarios

| Test class | Scenario |
|---|---|
| `TestPersistenceAcrossRestart` | (a) Active topic persists across restart via DB-backed `learning_goals` JSONB |
| `TestTopicSwitchHistoryRetention` | (b) Cards for `source_A` remain accessible after switching topic to `source_B` |
| `TestFSRSDeterminism` | (c) 100 identical `FSRSService.review_card()` calls produce identical outputs |
| `TestCrossTopicDueQueue` | (d) `GET /sessions/today` reports `cross_topic_due > 0` and lists non-active source |
| `TestNullVsZeroMastery` | (e) 404 for zero reviews (null = unassessed); 0.0 for 2 reviews, 0 successful; 1.0 for 2 reviews, 2 successful |
| `TestFSRSLapseHandling` | (f) Rating=1 (Again) on review card: `fsrs_lapses` incremented, `status=learning`, `next_due` ≤ today |
| `TestSessionHistoryEndpoints` | (g) `GET /plans/sessions` paginated; `GET /plans/sessions/{id}` returns 404 for wrong user |

---

## Implementation fixes applied for feat-003

Three implementation bugs were fixed to make tests pass (not test assertions):

1. **`src/domain/fsrs/service.py`** — Extended `FSRSParameters.w` tuple from 19 to 30 elements. The methods `_review_stability`, `_review_difficulty`, `_relearning_stability`, and `_relearning_difficulty` referenced indices `w[19]` through `w[29]` but only 19 values were provided, causing `IndexError`.

2. **`src/api/routes/plans.py`** — Moved Focus Sessions routes (`/sessions`, `/sessions/stats`, `/sessions/{session_id}`) to before the `/{plan_id}` wildcard route. FastAPI matches routes in registration order; the original ordering caused `GET /plans/sessions` to match `/{plan_id}` with `plan_id="sessions"`, which then failed `UUID("sessions")`.

3. **`src/api/routes/sessions.py` (via test)** — Confirmed repositories are imported inside function bodies (local imports), requiring tests to patch at the source module path rather than via `sessions.MemoryCardRepository`.

---

## M3 acceptance suite run — `tests/unit/m3/`

```
platform win32 -- Python 3.12.16, pytest-8.4.2
configfile: pyproject.toml

tests/unit/m3/test_m3_acceptance.py::TestPersistenceAcrossRestart::test_returns_stored_topic_after_simulated_restart PASSED
tests/unit/m3/test_m3_acceptance.py::TestTopicSwitchHistoryRetention::test_source_a_cards_still_accessible_after_topic_switch_to_b PASSED
tests/unit/m3/test_m3_acceptance.py::TestTopicSwitchHistoryRetention::test_active_topic_returns_source_b_after_switch PASSED
tests/unit/m3/test_m3_acceptance.py::TestFSRSDeterminism::test_100_identical_calls_produce_identical_outputs PASSED
tests/unit/m3/test_m3_acceptance.py::TestCrossTopicDueQueue::test_cross_topic_due_gt_zero_and_non_active_topic_in_list PASSED
tests/unit/m3/test_m3_acceptance.py::TestNullVsZeroMastery::test_zero_reviews_returns_404 PASSED
tests/unit/m3/test_m3_acceptance.py::TestNullVsZeroMastery::test_two_reviews_zero_successful_returns_zero_mastery PASSED
tests/unit/m3/test_m3_acceptance.py::TestNullVsZeroMastery::test_two_reviews_two_successful_returns_full_mastery PASSED
tests/unit/m3/test_m3_acceptance.py::TestFSRSLapseHandling::test_rating_1_increments_lapses_and_sets_status_learning_and_due_today PASSED
tests/unit/m3/test_m3_acceptance.py::TestSessionHistoryEndpoints::test_list_sessions_returns_paginated_response PASSED
tests/unit/m3/test_m3_acceptance.py::TestSessionHistoryEndpoints::test_get_session_wrong_user_returns_404 PASSED

===================== 11 passed, 7 warnings in 7.88s =====================
Exit code: 0
```

**Result: 11 passed, 0 failed, 0 skipped — exit code 0**

---

## Full suite run — `tests/unit/ tests/cross_tenant/`

```
platform win32 -- Python 3.12.16, pytest-8.4.2
configfile: pyproject.toml
collected 125 items

[114 pre-existing tests + 11 new M3 tests = 125 total]

=================== 125 passed, 41 warnings in 21.49s ====================
Exit code: 0
```

**Result: 125 passed, 0 failed, 0 skipped — exit code 0**
