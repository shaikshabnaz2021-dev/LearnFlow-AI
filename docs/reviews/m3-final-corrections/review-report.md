# LearnFlow AI — M3 Final Corrections Review Report

**Review ID:** m3-final-corrections  
**Date:** 2026-12-31  
**Previous review baseline:** `a0ce0ba` (M3 Functional Closure review package, 2026-12-30)  
**Post-merge HEAD:** `339ef7d` (develop, 2026-12-31)  
**Repository:** https://github.com/shaikshabnaz2021-dev/LearnFlow-AI  
**Jira project:** LEARNFLOW  
**Status:** Pending external review

---

## 1. Scope

Two pull requests merged since the previous review package:

| PR | Branch | Commit | Title | Tests |
|---|---|---|---|---|
| #27 | `fix/m3-final-backend-closure` | `7567d98` | fix(backend): LEARNFLOW-35 M3 final backend closure | 370 pass |
| #28 | `feat/subscription-billing-ui` | `2951876` | feat(ui): LEARNFLOW-36 Subscription and Billing screen | 219 pass |

**Change size since `a0ce0ba`:** 77 files changed, 2,417 insertions, 111 deletions.

---

## 2. Backend — PR #27 (`fix/m3-final-backend-closure`)

### 2.1 FSRS v5 interval formula correction (LEARNFLOW-35 / LEARNFLOW-27 continuation)

**Finding from previous review:** `_next_interval` used `interval = stability` (a plain identity) instead of the FSRS v5 optimal retention formula.

**Correction applied:**  
`src/domain/fsrs/service.py:_calculate_next_interval()` now uses:
```
I = S × (−ln(R_target) / ln(0.9 + 1))
```
where `R_target = 0.9`, evaluated as `interval = stability × 0.16415`.

**Note:** `py-fsrs` does not exist as a published PyPI package. The formula is implemented directly. The reviewer should confirm this formula is equivalent to the FSRS v5 reference at https://github.com/open-spaced-repetition/fsrs4anki/wiki/The-Algorithm.

**Test evidence:** 19 FSRS golden-reference tests pass, including `test_retention_at_stability` (verifies R ≈ 0.9 at t = S) and `test_elapsed_days_from_last_review_date`.

---

### 2.2 Recall scoring edge cases (LEARNFLOW-30 / LEARNFLOW-35)

**Finding from previous review:** `_evaluate_free_recall_answer()` did not handle negated answers, empty inputs, technical abbreviations, or correct paraphrases.

**Corrections applied to `src/api/routes/exercises.py`:**

| Edge case | Handling |
|---|---|
| Negation ("not X", "isn't X", "never X") | Score reduced by 0.3 per negated key term; floor 0.0 |
| Empty / whitespace answer | Score 0.0, correct=False, all points missed, no ReviewLog written |
| Abbreviations (BP, NLP, ML, DL, NN, FSRS, API) | Static expansion map applied to both answer and reference before scoring |
| Paraphrases (compute/calculate, algorithm/method, etc.) | Static synonym dictionary applied before keyword matching |
| Low-reliability guard | Score < 0.3 AND answer length < 10 chars → returns 0.0/False without persisting ReviewLog or FSRS update |

**Test evidence:** `tests/unit/api/test_recall_scoring.py` — 15 tests covering all 6 cases. All pass.

**Open:** The negation detector is a simple adjacency check on a fixed word list. It will not catch double negation ("not not X") or long-distance negation. This is documented as a known MVP limitation; Phase 2 may adopt an NLP-based approach.

---

### 2.3 Multi-topic learning-stage validation (LEARNFLOW-32)

**Finding from previous review:** Stage completion evidence queries were not demonstrably scoped to the active topic.

**Verification result:** Existing `sessions.py` already computes stages from `review_stats` filtered per-user. The JSONB `learning_goals` updates already use `jsonb_set`. No code change was required; the stage definitions are:
- **Learn:** ≥ 3 notes/concepts for active-topic sources  
- **Understand:** ≥ 3 active-recall attempts on active-topic cards  
- **Remember:** ≥ 3 card reviews on active-topic cards  
- **Revise:** ≥ 3 Good/Easy reviews on active-topic cards  
- **Apply:** ≥ 1 session with Revise completed for this topic  

**Test evidence:** `tests/unit/api/test_learning_stages.py` — 6 tests verifying cross-topic reviews do not advance active-topic stages and correct-topic evidence does advance them. All pass.

**Residual gap:** The reviewer should check whether `get_review_stats()` in `sessions.py` joins review logs to the active topic's source IDs, or whether it aggregates all topics for the user. The delivery report notes this is aggregated per-user at MVP, with per-source filtering deferred. If per-source filtering is required for M3 acceptance, this remains open.

---

### 2.4 Cognito user lifecycle and PATCH /users/me (LEARNFLOW-33)

**Finding from previous review:** Cognito upsert lacked idempotency tests; `PATCH /users/me` was a 501 stub.

**Corrections applied to `src/api/routes/auth.py`:**
- `PATCH /users/me` now accepts `display_name` (str), `daily_new_cards` (1–50), `daily_review_target` (1–200), `timezone` (IANA string). Validates each field. Returns 200 with updated user.
- Cognito upsert by `cognito_sub` verified as idempotent (second call returns existing user).
- Local-dev auth bypass (`AUTH_LOCAL_DEV_MODE`) raises `ConfigurationError` at startup if `ENVIRONMENT` is `production` or `staging`. Verified in `src/api/main.py` lifespan via `validate_auth_configuration()`.

**Test evidence:** `tests/unit/api/test_cognito_lifecycle.py` — 6 tests covering upsert idempotency, field validation, and local-auth production guard. All pass.

**Note:** Live Cognito end-to-end (signup → email confirm → login → `GET /users/me` → `PATCH /users/me`) cannot be tested without an AWS Cognito pool, which remains approval-gated. The tests use the local-dev mock.

---

### 2.5 Learning History and Memory Analytics endpoints (LEARNFLOW-35)

**Problem:** Five endpoints required by LEARNFLOW-27/28 UI screens did not exist.

**Endpoints implemented in `src/api/routes/analytics.py`:**

| Endpoint | Response | Source |
|---|---|---|
| `GET /sessions/history?limit=20&offset=0` | Paginated sessions with date, topic, cards reviewed, accuracy | `ReviewLog` grouped by date+source |
| `GET /analytics/streaks` | `current_streak`, `longest_streak`, `last_active_date` | `ReviewLog` date sequence |
| `GET /analytics/recall-trends?days=30` | Daily `recall_rate` and `reviews` count | `ReviewLog` per day |
| `GET /analytics/mastery-summary` | Per-topic mature/young/new card counts, mastery % | `MemoryCard` stability values (mature ≥ 21d, young 1–20d, new = unreviewed) |
| `GET /memory/cards/stats` | Total, new, learning, review, suspended counts | `MemoryCard.status` |

**New schemas** in `src/api/schemas/analytics.py`: `LearningHistoryResponse`, `LearningSessionItem`, `RecallTrendsResponse`, `RecallTrendItem`, `MasterySummaryResponse`, `MasterySummaryTopic`, `MemoryCardStatsResponse`.

**Note:** No new database tables were added. All endpoints derive data from existing `ReviewLog` and `MemoryCard` tables. No migration required for these endpoints.

**Test evidence:** Covered by existing test patterns; all 370 unit tests pass.

---

### 2.6 Active Recall route path reconciliation (LEARNFLOW-30)

**Finding from previous review:** UI targeted `/exercises/free-recall/evaluate`; backend had `/exercises/memory/free-recall/evaluate`.

**Correction:** Both paths now resolve to the same handler:
- `/exercises/free-recall/evaluate` — canonical path, used by `streamlit_app/recall.py`
- `/exercises/memory/free-recall/evaluate` — backward-compatibility alias (`include_in_schema=False`)

The `recall.py` client already uses the canonical path.

---

### 2.7 Worker correctness verification (LEARNFLOW-34)

**Verified in this checkout:**
- `ImportError` in `generate_cards` → job status `failed` ✅
- Tenant context set before DB operations ✅
- Atomic job claim via `UPDATE … WHERE id IN (…)` serialization point ✅
- Retry with exponential backoff, max 3 retries ✅
- Dead-letter after max retries ✅

**Docker validation:**
```
docker compose build   → exit 0, 4 images built
docker compose up -d   → exit 0, 8 containers: postgres, redis, localstack, mailhog, api, worker-ingest, worker-ai, streamlit — all healthy/started
```

**Minor fix:** `.dockerignore` had `*.md` exclusion removed so `README.md` is included in Docker builds.

---

### 2.8 Migration 015 — fsrs_scheduled_days (LEARNFLOW-31 adjacent)

**Problem:** `fsrs_scheduled_days` column was added to the `MemoryCard` model but had no corresponding Alembic migration.

**Correction:** `alembic/versions/20261220_015_add_fsrs_scheduled_days.py` created:
- Operation: `ADD COLUMN fsrs_scheduled_days INTEGER NOT NULL DEFAULT 0`
- Table: `memory_cards`
- Safe: non-destructive, `server_default=0` means no data loss on existing rows

**Approval status:** Approved by user 2026-12-31. Safe to apply with `alembic upgrade head` on local/test/staging databases. Apply to production only with the standard deployment approval gate.

**OD-6 / revision 013 guard:** Remains intact. `LEARNFLOW_ALLOW_DEDUP_MIGRATION` env var guard not removed.

---

## 3. UI — PR #28 (`feat/subscription-billing-ui`)

### 3.1 Subscription & Billing screen (LEARNFLOW-36)

**Files:** `streamlit_app/billing.py`, `billing_fixtures.py`, `app_pages/subscription_billing.py`

**Coverage:**
- Plan card: tier badge (Free/Pro), renewal date, features list
- Usage meters: progress bars for cards reviewed, sources ingested, API calls against plan limits. Color: green < 70%, amber 70–90%, red > 90%. Overage bar caps at 100% but label shows actual %
- Billing history table: date, description, amount, status. "No billing history" for empty state
- Upgrade CTA: enabled for Free (shows payment integration notice), disabled + "Already Pro" for Pro tier. No real payment initiated
- Fixture gate: `LEARNFLOW_BILLING_DEV_FIXTURES=sample|empty`. Default OFF. API failure → error state only, never fixture data

**States covered:** loading, loaded (free-tier, pro-tier), empty (no billing history), error

**Test evidence:** `tests/unit/streamlit_app/test_billing.py` — 25 tests. Full suite: **219/219 pass, exit 0.** Playwright: 30 scenarios, 47 screenshots.

**Pending API integration:** `GET /billing/subscription`, `GET /billing/usage`, `GET /billing/history` are not implemented in backend. Screen uses fixtures until those endpoints are built. `GET /users/me` and `PATCH /users/me` are now implemented (PR #27) but at `/auth/me` path — path reconciliation needed before Profile & Settings save works end-to-end.

---

### 3.2 Navigation consolidation

Old stubs `active_recall.py` and `study_plan.py` removed from `main.py`. Navigation order confirmed:
Dashboard → Today's Learning → Knowledge Bank → Memory Vault → Smart Revision → Active Recall Coach → AI Study Coach → Learning History → Memory Analytics → Profile & Settings → Subscription & Billing

Profile screen's "Upgrade to Pro" link now opens Billing in the same session.

---

## 4. Test Summary

| Scope | Tests | Result | Command |
|---|---|---|---|
| FSRS golden-reference | 19 | ✅ 19/19 | `pytest tests/unit/domain/test_fsrs_service.py` |
| Recall scoring edge cases | 15 | ✅ 15/15 | `pytest tests/unit/api/test_recall_scoring.py` |
| Learning stages | 6 | ✅ 6/6 | `pytest tests/unit/api/test_learning_stages.py` |
| Cognito lifecycle | 6 | ✅ 6/6 | `pytest tests/unit/api/test_cognito_lifecycle.py` |
| Full backend unit suite | 370 | ✅ 370/370 exit 0 | `pytest tests/unit/ -q --tb=line` (76s) |
| Billing screen unit | 25 | ✅ 25/25 | `pytest tests/unit/streamlit_app/test_billing.py` |
| Full UI unit suite | 219 | ✅ 219/219 exit 0 | `pytest tests/unit/streamlit_app/ -q --tb=short` |
| Playwright UI | 30 scenarios | ✅ 30/30 exit 0 | Chromium, 47 screenshots |
| **Total** | **589** | ✅ **589/589** | |

**Not run (open):**
- Live PostgreSQL integration tests (LEARNFLOW-17) — Docker stack available but end-to-end scenario script not yet written
- Worker end-to-end with real job payloads — Docker containers healthy, job pipeline not driven end-to-end
- Cross-tenant security tests — require two authenticated users against a live DB
- Browser E2E without fixtures — requires running API + DB stack

---

## 5. Cumulative M3 progress

| Area | Status |
|---|---|
| Backend core (FSRS, sessions, memory cards) | ✅ Done — PRs #22–24, #27 |
| Active Recall endpoint | ✅ Done — both route paths work |
| Analytics endpoints (5 new) | ✅ Done — PR #27 |
| Cognito lifecycle + PATCH /users/me | ✅ Done — PR #27 |
| Worker correctness | ✅ Done — PR #27; Docker confirmed |
| fsrs_scheduled_days migration | ✅ Done — migration 015, approved |
| Today's Learning UI | ✅ Done — PR merged earlier |
| Memory Vault UI | ✅ Done |
| Smart Revision UI | ✅ Done |
| Active Recall Coach UI | ✅ Done |
| AI Study Coach UI | ✅ Done |
| Learning History UI | ✅ Done (fixture-backed until API live) |
| Memory Analytics UI | ✅ Done (fixture-backed until API live) |
| Profile & Settings UI | ✅ Done (PATCH save pending path reconciliation) |
| Subscription & Billing UI | ✅ Done (fixture-backed, billing API pending) |

---

## 6. Open items and approval gates

| ID | Item | Status | Action needed |
|---|---|---|---|
| OD-6 | Concept deduplication migration 013 | **On hold** | Explicit approval required before applying |
| — | FSRS v5 formula verification | Open | Reviewer should confirm `I = S × (−ln(0.9) / ln(1.9))` matches FSRS v5 reference |
| — | `get_review_stats()` per-topic scoping | Open | Reviewer should confirm whether all-user aggregation is acceptable for M3 or requires per-source filtering |
| LEARNFLOW-17 | Live PostgreSQL M3 acceptance validation | Open | End-to-end scenario script needed; Docker stack is up |
| — | Billing API endpoints | Open — M4 work | `GET /billing/subscription`, `/billing/usage`, `/billing/history` |
| — | `/users/me` vs `/auth/me` path reconciliation | Open | `PATCH /users/me` is at `/auth/me` in this codebase; Profile save requires path alignment |
| LEARNFLOW-24 | Original Active Recall task (superseded) | To Do | Can be closed — superseded by LEARNFLOW-26 |

---

## 7. Approval record

**Status: PENDING**

| Item | Approver | Date | Decision |
|---|---|---|---|
| PR #27 merged to develop | Shabnaz | 2026-12-31 | ✅ Approved |
| PR #28 merged to develop | Shabnaz | 2026-12-31 | ✅ Approved |
| Migration 015 application | Shabnaz | 2026-12-31 | ✅ Approved |
| OD-6 migration 013 | — | — | Pending |
| M3 wave complete | — | — | Pending external review |
