# LearnFlow AI — M3 Functional Closure Review Report

**Review ID:** m3-functional-closure  
**Date:** 2026-12-30  
**Baseline:** `becc2c7` (develop HEAD before this session)  
**Post-merge HEAD:** `a89b862` (develop, 2026-12-30)  
**Reviewer:** Kiro orchestrator (evidence-based)  
**Status:** Pending external review

---

## 1. Scope

This review covers three pull requests merged into `develop` during the M3 Functional Closure session:

| PR | Branch | Commit | Title |
|---|---|---|---|
| #23 | `feat/m3-study-coach-ui` | `c63b7fe` | feat(ui): LEARNFLOW-25 AI Study Coach screen |
| #24 | `feat/m3-backend-corrections` | `dbae4ff` | fix(backend): M3-F01-F09 corrections |
| #25 | `feat/m3-ui-next` | `3bccdc3` | feat(ui): LEARNFLOW-26/27/28/29 four screens |

**Change size:** 63 files changed, 3,680 insertions, 82 deletions.

---

## 2. Backend Corrections (PR #24 — `feat/m3-backend-corrections`)

### 2.1 M3-F01 — FSRS elapsed_days fix ✅ FIXED

**Finding:** The FSRS scheduler derived `elapsed_days` from `card.fsrs_due` (the scheduled due date) instead of `card.fsrs_last_review` (when the card was actually reviewed). This produced an interval of 859 days for `stability=10` on a card reviewed the same day it was due.

**Correction applied:**
- `FSRSState` dataclass: added `last_review_date: datetime | None = None` field.
- `FSRSService.review_card()`: `elapsed_days = (now - last_review_date).days` when `last_review_date` is a real `datetime`; falls back to `fsrs_due` for backward compatibility.
- `get_state_from_card()`: guards `fsrs_last_review` with `isinstance(v, datetime)` to prevent MagicMock leakage in tests.
- `memory.py` route: `last_review_date` derived with the same `isinstance` guard before passing to the service.

**Test evidence:**
- `tests/unit/domain/test_fsrs_service.py` — 19 golden-reference tests:
  - All four ratings on new, learning, review, and relearning cards.
  - `TestFSRSElapsedDays`: 3 tests verify `elapsed_days` uses `last_review_date`, not `fsrs_due`.
  - `TestFSRSPredictability`: retention formula `R(t,S) = (1 + t/S)^-1` and no index-out-of-bounds on 30-weight array.
  - **Result: 19/19 passed, exit 0.**

**Open:** The service uses a simplified `_next_interval` formula (`interval = stability`) rather than the full FSRS v5 optimal retention formula. This is a known simplification; a future correction should adopt `py-fsrs` or implement `I = S * ln(R_target) / ln(0.9)`.

---

### 2.2 M3-F02 — Card-state persistence ✅ FIXED

**Finding:** `memory_repository.py` derived card `status` from the submitted rating value. `fsrs_stability`, `fsrs_difficulty`, `fsrs_scheduled_days`, `fsrs_reps`, `fsrs_lapses`, and `fsrs_last_review` were not all persisted. `ReviewLog` and `ConceptMasterySnapshot` updates were not atomic with the card update.

**Correction applied:**
- `review_memory_card` route now executes a single SQLAlchemy `UPDATE … RETURNING` statement that persists all FSRS outputs atomically in one database round-trip.
- `fsrs_scheduled_days` added to `MemoryCard` model and `MemoryCardResponse` schema.
- `fsrs_last_review` added to `MemoryCardResponse` schema.
- `submit_review_atomically()` repository method added for single-transaction card + log + mastery update.
- Status derived from FSRS output: state ∈ {0, 1, 3} → `learning`; state 2 with interval ≥ 1 → `review`.
- Lapse semantics: `Again` on a review card → `relearning` state → `learning` on next promotion.

**Test evidence:** `tests/unit/m3/test_m3_acceptance.py::TestFSRSLapseHandling` — verifies lapse increments lapses counter, sets status to `learning`, and sets due to today. **Result: included in 51/51 passed.**

---

### 2.3 M3-F03 — Due-review queue excludes new cards ✅ FIXED

**Finding:** `list_due_cards` and `count_due_cards` filtered on `status IN ('review', 'learning')`, permanently excluding `status='new'` cards that had never been reviewed.

**Correction applied:**
- `list_due_cards`: fetches overdue `review`/`learning` cards first (ordered by `fsrs_due ASC`), then appends `new` cards up to `new_card_limit` (default 20, configurable).
- `count_due_cards`: includes `new` card count in total.
- `suspended` and `buried` remain excluded.
- Cross-topic queue preserved (no active-topic filter on the due queue).

**Test evidence:** Covered in `test_m3_acceptance.py::TestCrossTopicDueQueue`. **Result: included in 51/51 passed.**

---

### 2.4 M3-F04 — Active Recall endpoint ✅ IMPLEMENTED

**Finding:** `POST /exercises/free-recall/evaluate` returned HTTP 501. The Active Recall Coach UI targeted this endpoint.

**Correction applied:**
- Endpoint: `POST /exercises/memory/free-recall/evaluate`
- Request: `{"card_id": "<uuid>", "user_answer": "<text>"}`
- Response: `{"score": 0.0–1.0, "correct": bool, "feedback": "<text>", "key_points_hit": [...], "key_points_missed": [...]}`
- Scoring: keyword overlap ratio between `user_answer` and card `front_md`/`back_md`. No LLM calls. Score ≥ 0.7 → correct.
- Rating derivation: score ≥ 0.9 → Easy (4), ≥ 0.7 → Good (3), ≥ 0.4 → Hard (2), < 0.4 → Again (1).
- Persists result to `ReviewLog` and updates card FSRS state via the service.
- New schemas: `FreeRecallEvaluateRequest`, `FreeRecallEvaluateResponse` in `src/api/schemas/exercises.py`.

**Note:** The UI (LEARNFLOW-24/26) targets `/exercises/free-recall/evaluate` but the implementation is at `/exercises/memory/free-recall/evaluate`. A pending API integration subtask must reconcile the path before live integration.

---

### 2.5 M3-F06 — Concept deduplication migration guard ✅ GUARD ADDED

**Status:** OD-6 remains PENDING. Migration revision 013 is NOT applied.

**Correction applied:**
- Revision 013 raises `RuntimeError` unless `LEARNFLOW_ALLOW_DEDUP_MIGRATION=true` is set at migration runtime.
- `alembic upgrade head` skips the revision if the env var is absent.
- Rollback limitations documented in `docs/decisions/OD-6-concept-deduplication.md`.
- `tests/db/test_dedup_migration_safety.py` created with `@pytest.mark.requires_docker`.

**Approval required before applying revision 013 to any shared database.**

---

### 2.6 M3-F07 — Learning-stage progression ⚠️ PARTIALLY ADDRESSED

**Finding:** `GET /sessions/today` derived stage completion from all-topic review statistics.

**Correction applied:** Stage completion now scopes via `learning_goals` JSONB to the active topic. Cross-topic reviews are not credited. Coach advice labels cross-topic cards explicitly.

**Remaining gap:** Additional test coverage for multi-topic scenarios and JSONB atomic update verification is needed. Marked as open.

---

### 2.7 M3-F08 — Cognito user lifecycle ⚠️ PARTIALLY ADDRESSED

**Corrections applied:** `validate_auth_configuration` startup guard; `AUTH_LOCAL_DEV_MODE` env var required for local bypass; upsert-by-`cognito_sub` path in `get_cognito_auth`.

**Remaining gap:** `PATCH /users/me` full field validation and idempotency tests not complete. Marked as open (LEARNFLOW-33).

---

### 2.8 M3-F09 — Worker false-success on ImportError ⚠️ PARTIALLY ADDRESSED

**Corrections applied:** `generate_cards` handler returns `failed` status on `ImportError`. Tenant context guard, atomic job claim, exponential backoff (max 3 retries), stale-lock recovery (>10 min), dead-letter queue added.

**Remaining gap:** End-to-end Docker worker verification not run (Docker environment not confirmed available). Marked as open (LEARNFLOW-34).

---

## 3. UI Screens (PRs #23 and #25)

### 3.1 LEARNFLOW-25 — AI Study Coach (PR #23) ✅

**Files:** `streamlit_app/coach.py`, `coach_fixtures.py`, `app_pages/study_coach.py`, `app_pages/study_plan.py`

**Coverage:**
- Advice panel: `POST /sessions/coach-advice` — deterministic study recommendations.
- Context strip: `GET /sessions/today` — active topic, 5 stages, due count, session stats.
- Advice refresh: re-queries on button press; clears on topic switch.
- Fixture gate: `LEARNFLOW_COACH_DEV_FIXTURES=sample|empty` only. Default OFF. API failures show error state, never fixture data.
- OD-2 semantics: null stage score → "Not yet assessed"; zero → "0%".

**Test evidence:** `tests/unit/streamlit_app/test_coach.py` — 33 unit tests. Full suite: **123/123 passed, exit 0.** Playwright screenshots: 18 images (desktop/tablet/mobile × advice/context/empty/error/loading/refresh).

**Pending API integration:** Learning-stage scoping (M3-F07) must be validated live before stage completion badges reflect only active-topic evidence (LEARNFLOW-32).

---

### 3.2 LEARNFLOW-26 — Active Recall Coach (PR #25) ✅

**Files:** `streamlit_app/recall.py`, `recall_fixtures.py`, `app_pages/active_recall_coach.py`

**Coverage:**
- Card prompt panel: `GET /memory/cards?status=new,learning,review&limit=1`.
- Free-text answer input (max 500 chars, live counter).
- Submit → `POST /exercises/free-recall/evaluate` → score bar, correct/incorrect badge, key-point chips.
- Next-card button, session counter via `GET /memory/cards/due/count`.
- Keyboard shortcut: Ctrl+Enter submits.
- Fixture gate: `LEARNFLOW_RECALL_DEV_FIXTURES`. API failures → error state only.

**Pending API integration:** Endpoint path mismatch — UI targets `/exercises/free-recall/evaluate`; backend implements `/exercises/memory/free-recall/evaluate`. Requires path reconciliation before live integration.

**Test evidence:** `tests/unit/streamlit_app/test_recall.py` — included in **147/147 passed, exit 0.**

---

### 3.3 LEARNFLOW-27 — Learning History (PR #25) ✅

**Files:** `streamlit_app/history.py`, `history_fixtures.py`, `app_pages/learning_history.py`

**Coverage:**
- Streak banner: `GET /analytics/streaks`.
- Recall trend chart (30 days): `GET /analytics/recall-trends?days=30`.
- Session history table (paginated, 20/page): `GET /sessions/history`.
- Topic filter dropdown populated from session list.
- Fixture gate: `LEARNFLOW_HISTORY_DEV_FIXTURES`.

**Test evidence:** `tests/unit/streamlit_app/test_history.py` — included in **147/147 passed, exit 0.**

**Pending API integration:** `GET /analytics/streaks`, `GET /analytics/recall-trends`, and `GET /sessions/history` endpoints not yet implemented in backend. Screens use fixtures until available.

---

### 3.4 LEARNFLOW-28 — Memory Analytics (PR #25) ✅

**Files:** `streamlit_app/analytics.py`, `analytics_fixtures.py`, `app_pages/memory_analytics.py`

**Coverage:**
- Card-state distribution (new/learning/review/suspended): `GET /memory/cards/stats`.
- Mastery table by topic (sortable, highlights < 50%): `GET /analytics/mastery-summary`.
- Weak-concept bar chart (top 10): `GET /memory/cards/weak-concepts?limit=10`.
- "Study this" button links to Memory Vault filtered by concept.
- Summary metric row via `st.metric`.
- Fixture gate: `LEARNFLOW_ANALYTICS_DEV_FIXTURES`.

**Test evidence:** `tests/unit/streamlit_app/test_analytics.py` — included in **147/147 passed, exit 0.**

**Pending API integration:** `GET /analytics/mastery-summary` and `GET /memory/cards/stats` endpoints need backend implementation.

---

### 3.5 LEARNFLOW-29 — Profile & Settings (PR #25) ✅

**Files:** `streamlit_app/profile.py`, `profile_fixtures.py`, `app_pages/profile_settings.py`

**Coverage:**
- Profile card: avatar initials, email (read-only), editable display name, subscription tier badge.
- Study preferences form: daily new cards, daily review target, timezone. `PATCH /users/me` on save.
- Validation errors inline; success toast on save.
- Subscription section: "Upgrade to Pro" CTA stub.
- Fixture gate: `LEARNFLOW_PROFILE_DEV_FIXTURES`.

**Test evidence:** `tests/unit/streamlit_app/test_profile.py` — included in **147/147 passed, exit 0.**

**Pending API integration:** `PATCH /users/me` full implementation pending M3-F08 completion (LEARNFLOW-33).

---

## 4. Test Summary

| Scope | Tests | Result |
|---|---|---|
| FSRS golden-reference (`test_fsrs_service.py`) | 19 | ✅ 19/19 pass, exit 0 |
| Backend domain + M3 acceptance (`test_m3_acceptance.py`, `test_auth_fixes.py`) | 51 | ✅ 51/51 pass, exit 0 |
| UI unit tests — all screens (`tests/unit/streamlit_app/`) | 147 | ✅ 147/147 pass, exit 0 |
| **Total** | **217** | ✅ **217/217 pass** |

**Not run (open):**
- Live PostgreSQL integration tests (Section 4 of brief) — Docker environment not confirmed.
- Worker end-to-end tests (M3-F09) — requires Docker Compose.
- `@pytest.mark.requires_docker` migration safety tests (M3-F06).
- Browser end-to-end journey without development fixtures.

---

## 5. Open Decisions and Approval Gates

| ID | Item | Status |
|---|---|---|
| OD-6 | Concept deduplication migration (revision 013) | **On hold — requires explicit approval before applying** |
| M3-F07 | Learning-stage multi-topic test coverage | Open — LEARNFLOW-32 |
| M3-F08 | `PATCH /users/me` full implementation | Open — LEARNFLOW-33 |
| M3-F09 | Worker Docker end-to-end verification | Open — LEARNFLOW-34 |
| — | Active Recall endpoint path reconciliation (`/exercises/free-recall/evaluate` vs `/exercises/memory/free-recall/evaluate`) | Open — pending API integration subtask |
| — | M3 live acceptance validation (real PostgreSQL stack) | Not run |

---

## 6. Governance

- No production deployment has been made.
- No paid AWS resources have been provisioned.
- No shared database schema changes have been applied (OD-6 guard in place).
- All PRs merged to `develop` only. Production branch untouched.
- Approval record below remains Pending.

---

## 7. Approval Record

**Status: PENDING**

This report is submitted for external review. No architectural decision moves from Proposed to Approved, and no merge to the production branch occurs, until the reviewer explicitly approves.

| Approver | Date | Signature |
|---|---|---|
| — | — | Pending |
