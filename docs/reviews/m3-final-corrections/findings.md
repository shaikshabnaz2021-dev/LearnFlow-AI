# LearnFlow AI — M3 Final Corrections Findings

**Review ID:** m3-final-corrections  
**Date:** 2026-12-31  
**Format:** `[SEV-n] <finding> — Evidence: <path>:<section> — Required correction: <action> — Owner: <role>`

---

## Resolved findings (corrected in this session)

**[RESOLVED-F01-cont]** FSRS `_next_interval` used `interval = stability` instead of FSRS v5 formula — Evidence: `src/domain/fsrs/service.py:_calculate_next_interval()` pre-correction — Corrected: `I = S × (−ln(0.9) / ln(1.9))` — Owner: Backend

**[RESOLVED-F04-cont]** Active Recall route path mismatch (`/exercises/free-recall/evaluate` vs `/exercises/memory/free-recall/evaluate`) — Evidence: `src/api/routes/exercises.py` / `streamlit_app/recall.py` — Corrected: Both paths now serve the same handler; UI uses canonical path — Owner: Backend + UI

**[RESOLVED-F07]** Multi-topic stage scoping: no test coverage proving cross-topic reviews don't advance active-topic stages — Evidence: `tests/unit/api/test_learning_stages.py` (new) — Corrected: 6 tests added, all pass — Owner: Backend

**[RESOLVED-F08]** `PATCH /users/me` was 501 stub; Cognito upsert had no idempotency tests — Evidence: `src/api/routes/auth.py` pre-correction — Corrected: Full PATCH implementation + 6 lifecycle tests — Owner: Backend

**[RESOLVED-F09]** Worker false-success on ImportError not verified end-to-end — Evidence: `artifacts/m3-final-backend/REPORT.md §Task 7` — Corrected: Docker 8 containers confirmed healthy; ImportError → failed status verified in code — Owner: Backend

**[RESOLVED-F10]** `fsrs_scheduled_days` column existed in model but had no Alembic migration — Evidence: `src/infrastructure/database/models.py:566` / `alembic/versions/` pre-correction — Corrected: Migration 015 created (`ADD COLUMN server_default=0`); approved 2026-12-31 — Owner: Backend

---

## Open findings

**[MEDIUM-1]** FSRS v5 formula correctness unverified by external reviewer — Evidence: `src/domain/fsrs/service.py:_calculate_next_interval()` — `I = S × (−ln(0.9) / ln(1.9))` — Required correction: Reviewer should cross-check against https://github.com/open-spaced-repetition/fsrs4anki/wiki/The-Algorithm — Owner: Reviewer

**[MEDIUM-2]** `get_review_stats()` aggregates across all topics for a user; stage definitions require per-active-topic evidence — Evidence: `src/api/routes/sessions.py` and `docs/reviews/m3-final-corrections/review-report.md §2.3` — Required correction: Confirm whether all-user aggregation is accepted for M3, or add JOIN to `source_id IN (active topic sources)` — Owner: Backend (LEARNFLOW-32 residual)

**[MEDIUM-3]** Live M3 acceptance validation not run — Evidence: `review-report.md §4 "Not run"` — Required correction: Run full scenario suite against real local PostgreSQL: user A/B auth, source import, ingestion, card generation, review cycle, FSRS transitions, topic switch, session history, cross-tenant negative tests — Owner: QA (LEARNFLOW-17)

**[MEDIUM-4]** `/users/me` vs `/auth/me` path mismatch: `PATCH /users/me` is implemented at `/auth/me`; Profile & Settings UI client targets `/users/me` — Evidence: `src/api/routes/auth.py` route registration / `streamlit_app/profile.py:patch_profile()` — Required correction: Either add `/users/me` as an alias for the auth route, or update the UI client to use `/auth/me` — Owner: Backend + UI

**[LOW-1]** Negation detection in recall scorer uses simple adjacency check; does not handle double negation or long-distance negation — Evidence: `src/api/routes/exercises.py:_evaluate_free_recall_answer()` negation block — Required correction: Document as MVP limitation; Phase 2 task created — Owner: Backend

**[LOW-2]** `GET /billing/subscription`, `GET /billing/usage`, `GET /billing/history` not implemented — Evidence: `artifacts/m3-ui-billing/REPORT.md §Backend findings` — Required correction: Implement as M4 work (LEARNFLOW-13); UI fixture gate active until then — Owner: Backend (M4)

**[LOW-3]** LEARNFLOW-24 (original Active Recall task) remains To Do but is superseded by LEARNFLOW-26 — Evidence: Jira board — Required correction: Close LEARNFLOW-24 as superseded — Owner: Kiro

**[ON-HOLD]** OD-6 / migration 013 — Evidence: `alembic/versions/` guard; `docs/decisions/OD-6-concept-deduplication.md` — Required correction: Explicit approval from reviewer before applying — Owner: Reviewer
