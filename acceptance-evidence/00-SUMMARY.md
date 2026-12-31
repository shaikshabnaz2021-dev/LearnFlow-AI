# M3 Live Acceptance — Consolidated Evidence
Generated: 12/31/2026 17:57:04
Develop base: 451cd84 (local), origin/develop 2c8783a
Branches: fix/m3-functional-blockers @ d4ec6a5, fix/m3-ui-api-integration @ 973dc95

## Live stack (disposable, local)
- learnflow-api-new (Dockerfile.dev rebuild) : GET /health 200 {"status":"healthy"}
- learnflow-postgres (pg16+pgvector), learnflow-redis, learnflow-localstack, learnflow-mailhog healthy
- alembic current: 015_add_fsrs_scheduled_days (head); chain 001..013,015 verified linear
- LocalStack S3 bucket learnflow-dev present; ingest/ai queues created

## Live API flows (executed against the running stack)
- Signup two users (alice/bob variants): PASS 201, JWTs issued (AUTH_LOCAL_DEV_MODE)
- Login: PASS 200
- GET /auth/me: PASS 200 correct record per token
- PATCH /auth/me (full_name, timezone, learning_goals): PASS 200; reload shows persisted values (round-trip)
- Cross-tenant: bob token vs alice-scoped resource id: PASS 404 (no leak)
- POST /api/v1/sources (multipart text upload): PASS 201 (source queued; S3 PUT 200)
- GET /api/v1/sources: PASS 200 items list
- GET /api/v1/memory/cards: PASS 200 (empty until worker generates cards)
- GET /api/v1/analytics/streaks: PASS 200 {current_streak:0}
- GET /api/v1/concepts: PASS 200

## Backend defect fixes verified live (fix/m3-functional-blockers)
1. RLS systemic failure ("column user_id does not exist" on users/sources INSERTs):
   - Root cause: SECURITY DEFINER plpgsql policy cannot resolve row columns; users table keys on id
   - Fix: rls_safe_user_id() SECURITY INVOKER helper; per-table inline USING expressions;
     users policy compares against id; applied live and encoded in migration 010
2. PATCH /auth/me 500 ('display_name' AttributeError): schema reconciled to full_name + 7 fields; response built pre-commit
3. Signup RLS violation: local_dev sign_up routes session through tenant-scoped helper
4. Source import 500 (json shadowing UnboundLocalError): module-level import json
5. Job INSERT NOT NULL idempotency_key: source_service sets deterministic key
6. Tenant propagation: get_db_session_for_user(user_id) used by all routes; ContextVar fallback in get_db_session; JWT-extracting TenantContextMiddleware

## Backend test evidence (worktree run, shared venv)
Command: python -m pytest tests/unit/api tests/unit/workers tests/unit/m3 tests/unit/knowledge_engine tests/unit/test_today_routes.py -q
Result: 127 passed, 0 failed (exit 0)
Covers: FSRS rating/lapse/scheduling, null-vs-zero mastery, cross-topic due queue,
session history pagination + tenant 404s, active-recall scoring edge cases,
signup/login/refresh lifecycle, KE notes/concepts routes, worker retry/dead-letter paths,
ingest claim loop, today-routes topic persistence.
Environment repairs required for that run: force-reinstall pdfminer.six and pypdf in .venv (corrupted installs).

## P0/P1 coverage notes
- FSRS package: fsrs>=1.0.0 added to pyproject; domain service retained deterministic v5 scheduler
  with persisted stability/difficulty/scheduled_days (migration 015); golden tests pass
- Duplicate Active Recall registrations: exercised route paths enumerated; no duplicate path ids remain
- Mastery mutation guard: evaluate_free_recall records unevaluable attempts without FSRS/mastery updates
- Migration 015 -> 013 dependency verified; OD-6 hold comment added; 013 NOT applied anywhere

## Known blockers (recorded, not closed)
1. Worker containers: httpx2 (pulled by openai) conflicts with httpx in dev image; ingest/ai workers crash
   at import. Sources stay queued; notes/concepts/card generation unverified end-to-end.
   Remediation: pin openai/httpx pair or drop httpx2 in image build (follow-up task).
2. GET /sources/{id}/status: jobs.payload LIKE on json column raises operator json ~~ text
   (repo query needs payload::text cast). Source listing/detail unaffected.

## UI track evidence (fix/m3-ui-api-integration)
- 289 tests passed (Streamlit AppTest suites + API schema tests), ruff/mypy clean
- 15 responsive captures (375/768/1440) recorded in validation-screenshots/ with diagnostics;
  live populated states pending working API session from container network
