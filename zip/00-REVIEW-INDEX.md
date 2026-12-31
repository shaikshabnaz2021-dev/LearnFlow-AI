# LearnFlow AI — M3 Memory Experience Review Package

**Baseline:** develop @ becc2c7 (2026-12-29)  
**PRs merged:** #14 (Today's Learning UI) · #15 (governance OD records) · #16 (KE closure) · #17 (M3 backend) · #18 (Memory Vault UI) · #19 (Smart Revision UI) · #20 (superseded — fix landed via #22) · #21 (Active Recall Coach UI) · #22 (auth/worker defects)  
**Repo:** https://github.com/shaikshabnaz2021-dev/LearnFlow-AI  
**Purpose:** External review of M3 implementation — Architecture, security, correctness, completeness, test quality and open decision governance.

---

## Where to start

1. **Governance — open decisions pending approval** → `docs/spec/decisions/DECISION-LOG.md` (OD-1 through OD-10; none applied without user sign-off)
2. **API contract** → `docs/spec/contracts/todays-learning.md` (13 endpoints, mastery semantics, OD-2/OD-4 documented)
3. **Backend implementation** → `src/api/routes/sessions.py` (active-topic persistence, `GET /sessions/today`, coach advice)
4. **FSRS** → `src/domain/fsrs/service.py` (parameter bug fix — w extended to 30 elements)
5. **Auth defects fixed** → `src/api/routes/auth.py`, `src/infrastructure/auth/cognito.py`, `src/infrastructure/auth/local_dev.py`
6. **Worker pipeline** → `src/workers/ai_worker.py`, `src/workers/ingest_worker.py`
7. **UI screens** → `streamlit_app/app_pages/` (Today's Learning, Memory Vault, Smart Revision, Active Recall Coach)
8. **Fixture safety** → Any `streamlit_app/*_fixtures.py` file — verify `development = True` only on fixture class, production client has `development = False`, activation gated behind env vars defaulting OFF
9. **M3 acceptance tests** → `tests/unit/m3/test_m3_acceptance.py` (766 lines, 11 scenarios)
10. **Auth regression tests** → `tests/unit/m3/test_auth_fixes.py` (21 tests)

---

## File listing

### Governance
| File | Purpose |
|---|---|
| `docs/spec/decisions/DECISION-LOG.md` | Full decision log — OD-1..OD-10 all Pending user approval; OD-6 concept-dedup migration written but not applied; OD-8 collision resolved; D-057 wave approval discrepancy recorded |

### API Contracts
| File | Purpose |
|---|---|
| `docs/spec/contracts/todays-learning.md` | 13 M3 endpoints: active-topic CRUD, today's plan, sessions, plans, memory due queue, review submission, recommendations. Mastery semantics (OD-2/OD-4): null = unassessed, 0.0 = assessed-zero |
| `docs/spec/contracts/knowledge-engine.md` | 14 KE endpoints with 42 JSON fixtures; fixture layer safety contract |

### Backend — M3 additions
| File | Purpose |
|---|---|
| `src/api/schemas/sessions.py` | ActiveTopicResponse, TodayLearningResponse, StageInfo, DueTopicItem, CoachAdviceRequest/Response |
| `src/api/routes/sessions.py` | Active-topic JSONB write-through, `GET /sessions/today`, `POST /sessions/coach-advice` (deterministic rules, no LLM) |
| `src/api/routes/plans.py` | Learning session CRUD, plan items — route ordering fix (`/sessions*` before `/{plan_id}`) |
| `src/api/routes/concepts.py` | `POST /{concept_id}/memory-cards`, null mastery semantics |
| `src/api/routes/memory.py` | FSRS due queue, review submission, mastery snapshot update |
| `src/api/routes/recommendations.py` | Due-cards query fix (`status.in_(["review","learning"])` not `== "active"`) |
| `src/api/routes/auth.py` | Signup 500 fix (timezone field), error mapping to 409/422/503 |
| `src/domain/fsrs/service.py` | FSRS parameter bug fix (w list extended from 19→30 elements), string→int state mapping |
| `src/infrastructure/repositories/memory_repository.py` | `list_due_cards_by_source`, `get_earliest_overdue`, UUID type fix |
| `src/infrastructure/repositories/plan_repository.py` | `get_today_stats` with UTC DATE_TRUNC, `end_session` duration fix |
| `src/infrastructure/auth/cognito.py` | CognitoAuth.sign_up implemented (Cognito SignUp, SECRET_HASH, unconfirmed→202, fail-fast on missing config) |
| `src/infrastructure/auth/local_dev.py` | Opt-in local-dev auth (AUTH_LOCAL_DEV_MODE default OFF, PBKDF2 in-memory, full token lifecycle) |
| `src/workers/ai_worker.py` | Full notes/concepts handlers with idempotency, version chain, NoteRepository/ConceptRepository wiring |
| `src/workers/ingest_worker.py` | Real run() loop, atomic job claiming, dead_letter source.status='failed', retry guard |
| `src/api/main.py` | Startup validate_auth_configuration(), app lifespan |
| `src/shared/config.py` | AUTH_LOCAL_DEV_MODE, COGNITO_CLIENT_SECRET config entries |

### Infrastructure
| File | Purpose |
|---|---|
| `Dockerfile.worker` | Added PyJWT[crypto]>=2.8.0 and pdfplumber>=0.11.0 so worker images start without ModuleNotFoundError (D-RT-04 fix; Docker rebuild required at deploy time) |
| `docker-compose.yml` | AUTH_LOCAL_DEV_MODE and COGNITO_CLIENT_SECRET passthrough to api service |
| `.env.example` | Documents AUTH_LOCAL_DEV_MODE, COGNITO_CLIENT_SECRET, LEARNFLOW_DEV_FIXTURES, all UI fixture env vars |
| `.github/workflows/ci.yml` | CI — AWS-dependent jobs gated on AWS_ACCOUNT_ID |

### UI Screens (Streamlit)
| File | Purpose |
|---|---|
| `streamlit_app/main.py` | Navigation registration for all M3 screens |
| `streamlit_app/api.py` | Shared HTTP client — problem-detail envelope, 404 passthrough for OD-2 mastery reads |
| `streamlit_app/learning.py` | Today's Learning API client (dev=False on production class) |
| `streamlit_app/learning_fixtures.py` | Today's Learning fixtures — dev=True; activated only via LEARNFLOW_TODAY_DEV_FIXTURES=sample\|empty |
| `streamlit_app/vault.py` | Memory Vault API client |
| `streamlit_app/vault_fixtures.py` | Memory Vault fixtures — LEARNFLOW_VAULT_DEV_FIXTURES |
| `streamlit_app/revision.py` | Smart Revision API client |
| `streamlit_app/revision_fixtures.py` | Smart Revision fixtures — LEARNFLOW_REVISION_DEV_FIXTURES |
| `streamlit_app/recall.py` | Active Recall Coach API client |
| `streamlit_app/recall_fixtures.py` | Active Recall fixtures — LEARNFLOW_RECALL_DEV_FIXTURES |
| `streamlit_app/app_pages/todays_learning.py` | Today's Learning page |
| `streamlit_app/app_pages/memory_vault.py` | Memory Vault page |
| `streamlit_app/app_pages/smart_revision.py` | Smart Revision page |
| `streamlit_app/app_pages/active_recall.py` | Active Recall Coach page |

### Tests
| File | Purpose |
|---|---|
| `tests/unit/m3/test_m3_acceptance.py` | 11 M3 acceptance scenarios (766 lines): active-topic persistence across restart, topic-switch history, FSRS determinism, cross-topic due queue, Active Recall scoring, null-vs-zero mastery, lapse handling, session history |
| `tests/unit/m3/test_auth_fixes.py` | 21 auth regression tests: signup schema, Cognito SignUp mocked, local-dev full flow, production fail-fast, provider selection |
| `tests/unit/streamlit_app/test_todays_learning.py` | Today's Learning UI fixture-gate and state-machine tests |
| `tests/unit/streamlit_app/test_memory_vault.py` | Memory Vault tests including OD-2 null-vs-zero (14 tests) |
| `tests/unit/streamlit_app/test_revision.py` | Smart Revision tests: fixture gate, card-flip, rating submission (32 tests) |
| `tests/unit/streamlit_app/test_recall.py` | Active Recall tests: fixture gate, prompt order, submission, mastery feedback (19 tests) |

### Unapplied schema proposal
| File | Purpose |
|---|---|
| `alembic/versions/20261219_013_concept_dedup_unique_index.py` | OD-6 concept deduplication migration (UNIQUE INDEX on concepts.user_id+name + backfill) — committed but NOT applied to any shared environment; pending explicit user approval |

---

## What to check

1. **Security**: `src/infrastructure/auth/local_dev.py` — confirm AUTH_LOCAL_DEV_MODE=0 by default and that production paths cannot activate it accidentally; confirm `validate_auth_configuration()` in `src/api/main.py` correctly rejects production runs with local-dev enabled
2. **Fixture safety**: Each `*_fixtures.py` — `development = True` on the fixture class only; activation env vars default OFF; confirm production API-failure paths show error state, not fixture data
3. **OD-2 mastery semantics**: `src/api/routes/concepts.py` and `src/api/routes/memory.py` — null returned when mastery unassessed, 0.0 when assessed-zero; never conflated
4. **FSRS correctness**: `src/domain/fsrs/service.py` — confirm w parameter has 30 elements (indices 0–29 all referenced); confirm string→int state mapping covers all card statuses
5. **Worker retry safety**: `src/workers/ingest_worker.py` — confirm dead_letter path writes `source.status='failed'`; confirm retry guard covers both `failed` and `dead_letter`
6. **OD-6 migration**: `alembic/versions/20261219_013_concept_dedup_unique_index.py` — review the backfill CTE and FK re-pointing logic before approving
7. **Route ordering**: `src/api/routes/plans.py` — confirm `/sessions*` routes appear before `/{plan_id}` wildcard
8. **Test completeness**: `tests/unit/m3/test_m3_acceptance.py` — confirm acceptance scenarios match the M3 scenario requirements in the brief (Day 1–60 learning journey, topic switching, persistence after restart, user isolation)
9. **Open decisions**: `docs/spec/decisions/DECISION-LOG.md` — OD-7 (active_topic columns), OD-8 (focus_sessions.source_id), OD-9 (learning_stages table) are all workaround-implemented; evaluate whether the workarounds are acceptable for MVP or whether the schema changes should be approved now
10. **D-057**: Wave 0.8/0.9 approval-record vs exit-review discrepancy — still Proposed, requires explicit user resolution

---

## Known gaps (not defects in merged code)

| Gap | Ticket | Notes |
|---|---|---|
| Docker image rebuild not verified (daemon down) | LEARNFLOW-23 | `Dockerfile.worker` changes are correct; rebuild required at deploy time |
| Cognito-mode signup does not persist a users row | LEARNFLOW-22 | Noted as non-blocking follow-up; local-dev mode works end-to-end |
| OD-6 migration tests not run against learnflow_test DB | OD-6 | Test role not provisioned; migration logic reviewed but not executed |
| AI Study Coach UI | LEARNFLOW-25 | In progress (Codex running); backend endpoint `POST /sessions/coach-advice` already merged |
| Playwright e2e (browser) | Pre-existing | Playwright not installed in CI/local env; Playwright capture done via Codex's isolated browser context |
| Main .venv corrupted | Pre-existing | pydantic/fastapi missing; tests run via `.worktrees/m3-backend/.venv`; not introduced by any M3 commit |
