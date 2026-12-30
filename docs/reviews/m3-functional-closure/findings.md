# LearnFlow AI — M3 Functional Closure Findings

**Review ID:** m3-functional-closure  
**Date:** 2026-12-30  
**Format:** `[SEV-n] <finding> — Evidence: <path>:<section> — Required correction: <action> — Owner: <role>`

---

## Resolved findings (corrected in this session)

**[RESOLVED-F01]** FSRS `elapsed_days` derived from `fsrs_due` instead of `fsrs_last_review` — Evidence: `src/domain/fsrs/service.py` pre-correction — Corrected: `isinstance` guard + `last_review_date` parameter — Owner: Backend

**[RESOLVED-F02]** Card-state persistence incomplete; non-atomic review transaction — Evidence: `src/infrastructure/repositories/memory_repository.py` pre-correction — Corrected: single `UPDATE … RETURNING` with all FSRS fields; `fsrs_scheduled_days` added to model/schema — Owner: Backend

**[RESOLVED-F03]** Due-review queue excluded `status='new'` cards — Evidence: `list_due_cards` filter in `memory_repository.py` pre-correction — Corrected: new cards appended after overdue cards, capped at 20/day — Owner: Backend

**[RESOLVED-F04]** `POST /exercises/free-recall/evaluate` returned 501 — Evidence: `src/api/routes/exercises.py` pre-correction — Corrected: keyword-overlap evaluation, ReviewLog persistence, FSRS rating derivation — Owner: Backend

**[RESOLVED-F06]** Migration revision 013 had no runtime guard; could apply to shared DBs via `alembic upgrade head` — Evidence: migration file pre-correction — Corrected: `LEARNFLOW_ALLOW_DEDUP_MIGRATION=true` guard added; OD-6 rollback limitations documented — Owner: Backend

---

## Open findings

**[HIGH-1]** Active Recall endpoint path mismatch: UI targets `/exercises/free-recall/evaluate`; backend implements `/exercises/memory/free-recall/evaluate` — Evidence: `streamlit_app/recall.py:recall_api()` vs `src/api/routes/exercises.py:router.post("/memory/free-recall/evaluate")` — Required correction: Reconcile to a single canonical path and update either the UI client or the route registration — Owner: Backend + UI

**[MEDIUM-1]** M3-F07 learning-stage scoping has no multi-topic test coverage — Evidence: `src/api/routes/sessions.py` stage logic; `docs/reviews/m3-functional-closure/review-report.md` §2.6 — Required correction: Add tests verifying cross-topic reviews do not advance active-topic stages; verify JSONB atomic update under concurrent writes — Owner: Backend (LEARNFLOW-32)

**[MEDIUM-2]** `PATCH /users/me` lacks full field validation and idempotency tests — Evidence: `src/api/routes/auth.py` PATCH handler; `docs/reviews/m3-functional-closure/review-report.md` §2.7 — Required correction: Validate all patchable fields; add test for double-upsert by `cognito_sub` — Owner: Backend (LEARNFLOW-33)

**[MEDIUM-3]** Worker false-success fix not verified end-to-end via Docker — Evidence: `artifacts/m3-backend-corrections/REPORT.md` §M3-F09; Docker commands listed but not executed — Required correction: Run `docker compose up ai-worker`, confirm `ImportError` path produces `failed` job status in the job table — Owner: Backend (LEARNFLOW-34)

**[MEDIUM-4]** M3 live acceptance validation not run — Evidence: `docs/reviews/m3-functional-closure/review-report.md` §4 "Not run" — Required correction: Run full test matrix against a real local PostgreSQL stack per Section 4 of the M3 Functional Closure brief; never report fixture validation as live integration — Owner: QA / Backend

**[LOW-1]** FSRS `_next_interval` uses simplified formula (`interval = stability`) rather than the FSRS v5 optimal retention formula `I = S × ln(R_target) / ln(0.9)` — Evidence: `src/domain/fsrs/service.py:_next_interval()` — Required correction: Adopt `py-fsrs` or implement the correct formula in a future correction — Owner: Backend

**[LOW-2]** Three Analytics and History endpoints (`GET /analytics/streaks`, `GET /analytics/recall-trends`, `GET /sessions/history`) not yet implemented in backend — Evidence: `streamlit_app/history.py` and `streamlit_app/analytics.py` fixture gates — Required correction: Implement endpoints; create pending API integration subtasks — Owner: Backend

**[LOW-3]** `.worktrees/m3-ui-next/.m3-tmp/tmpuannkkx8` directory not deleted due to OS-level Chromium sandbox lock — Evidence: `git worktree list` output; `rd /s /q` failure — Required correction: Delete after system restart; no functional impact — Owner: Ops
