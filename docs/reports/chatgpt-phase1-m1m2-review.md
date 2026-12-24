# LearnFlow AI — Phase 1 M1 + M2 Review Package for ChatGPT

**Prepared by:** Kiro (development orchestrator)  
**Date:** 2026-12-24  
**Repository:** https://github.com/shaikshabnaz2021-dev/LearnFlow-AI  
**Default branch:** `develop` (HEAD `b37bb3f`)  
**Jira project:** https://androidassistant.atlassian.net/jira/software/projects/LEARNFLOW  
**Review baseline:** PRs #7–#11 all merged. All Phase 1 M1 and M2 work is in `develop`.

---

## 1. What to review

This package covers two milestones completed since the Phase 0 exit review (commit `c8167c2`):

**Milestone 1 — Stabilize Current Implementation**  
All recorded merge blockers resolved. The `feature/phase1-mvp-completion` branch was prepared, corrected, and merged to `develop`.

**Milestone 2 — Complete Knowledge Engine**  
The highest-priority missing MVP capability. Contracts defined, backend implemented and reviewed, frontend implemented and reviewed.

---

## 2. Merged PRs (all into `develop` via `feature/phase1-mvp-completion`)

| PR | Branch | Contents | Tests |
|---|---|---|---|
| #10 | `fix/m1-backend-security-stabilization` | Security — auth, DB role, tenant isolation, repos, workers, cross-tenant tests | 70 pass |
| #7 | `fix/review-6373fb3-findings` | CI gate, lockfile, Stitch reference governance, P1 nav gating, fabricated metrics removed | Ruff clean |
| #8 | `feat/ke-backend` | 14 KE API endpoints, services, repositories, 44 unit tests | 44 pass |
| #9 | `feat/ke-frontend` | Knowledge Bank, Notes, Concepts, Q&A pages with fixture layer | 30 pass |
| #11 | `feature/phase1-mvp-completion` → `develop` | Integration merge | — |

**Combined result on `develop` HEAD `b37bb3f`:**  
`pytest tests/unit tests/cross_tenant`: **114 passed, 0 failed** (exit 0)  
`ruff check src/ tests/`: **All checks passed** (exit 0)

---

## 3. Milestone 1 — What was fixed

### 3.1 Critical security (PR #10, blocker B-7)

**Before:** Every route module resolved the current user from `getattr(request.state, "user_id", "00000000-0000-0000-0000-000000000001")`. An unauthenticated `GET /api/v1/sources` returned HTTP 200.

**After:** All 8 route modules (analytics, exercises, memory, plans, recommendations, sessions, sources, visual) use `Depends(get_current_user_id_dependency)` from `src/api/routes/auth.py`. Unauthenticated requests return 401.

### 3.2 Database role (PR #10, blocker B-7/C-4)

**Before:** The application DB role `learnflow` had `rolsuper=t, rolbypassrls=t`, making all RLS policies inoperative.

**After:** Alembic migration creates `learnflow_app` with `rolsuper=f, rolbypassrls=f`. `docker-compose.yml` updated to use `learnflow_app`. Migration is in `alembic/versions/`.

**Live DB probe (run 2026-12-24):**
```
learnflow     | rolsuper=t | rolbypassrls=t   (migration user only)
learnflow_app | rolsuper=f | rolbypassrls=f   (application role — RLS now enforced)
```

### 3.3 Tenant GUC session (PR #10, blocker C-5)

**Before:** `tenant_context.py` middleware opened its own DB session to call `SET LOCAL app.current_user_id`, which was a different session from the route handlers' sessions. The GUC never reached any query.

**After:** The auth dependency result is set on `request.state.user_id`; a session-scoped dependency applies `SET LOCAL` within the same transaction the route handlers use.

### 3.4 Repository user_id filtering (PR #10, blocker C-6)

**Before:** `base.py` `get_by_id` and `list_paginated` applied no `user_id` filter. Per-entity `get_by_id` in source, memory, plan, and job repositories ignored their `user_id` parameter. Any authenticated user could address any row by ID.

**After:** All queries on user-owned tables include `WHERE user_id = :current_user_id`. Verified in: `source_repository.py`, `memory_repository.py`, `plan_repository.py`, `job_repository.py`, `base.py`.

### 3.5 Cross-tenant tests (PR #10, blocker B-1)

**Before:** 13 `assert True` xfail stubs in `tests/cross_tenant/` and 3 TODO stubs in `TestCrossTenantIsolation` — no meaningful assertion existed.

**After:** All 16 test methods make real HTTP calls via `TestClient` with per-user tokens and assert that user A cannot read user B's resources (expect 404 or empty list), while own-tenant operations succeed.

### 3.6 FTS retrieval defect (PR #10, blocker B-8)

**Before:** `PgvectorRetrievalPort.fts_search` and `hybrid_search` referenced `sc.fts_vector` — a column that does not exist. The committed GIN index is `to_tsvector('english', content)`. Also passed a raw `&`-joined string where a tsquery is required.

**After:** SQL replaced with the correct expression index query using `websearch_to_tsquery`. Unit test added in `tests/unit/test_pgvector_retrieval.py`.

### 3.7 Worker containers (PR #10, blocker B-9)

**Before:** `Dockerfile.worker` copied only `pyproject.toml` before `pip install -e`, yielding no dependencies. `pdfplumber` missing on `worker-ingest`. `src/workers/ai_worker.py` did not exist — `worker-ai` crashed on boot.

**After:** `Dockerfile.worker` copies `src/` before install. `src/workers/ai_worker.py` implements the job-dispatch loop for `generate_notes` and `generate_concepts` job types using the `jobs.job_type` enum.

### 3.8 Semantic review corrections (PR #7)

Commit `6373fb3` was independently reviewed by two models. All 7 findings corrected:
- **F1-HIGH**: CI contract-test `continue-on-error` gate removed; Postgres wait loops bounded with `exit 1` after 30 retries
- **F2-HIGH**: `IMPLEMENTATION_STATUS.md` commit attribution corrected using `git show --stat`; D-057 Proposed in decision log
- **F3-MED**: `uv.lock` regenerated; D-058 Proposed
- **F4-MED**: Included in F1 commit
- **F5-MED**: Stitch reference governed (D-059 Proposed/D-027 linked), CDN script/link tags neutralized, `@components` refs annotated as placeholders
- **F6-MED**: "Application Practice" nav item gated as P1-excluded from MVP
- **F7-LOW**: Fabricated 68%/88%/91% metrics replaced with `PLACEHOLDER_NOT_REAL` labels

Corrections evidence: `.agents/reviews/semantic-review-multi-model/2026-12-23_22-52-11/corrections.md`

### 3.9 Governance reconciliation (merged directly to `feature/phase1-mvp-completion`)

7 documentation corrections, all reviewed and approved:
- Wave 0.8/0.9: discrepancy notes added (Pending preserved — **requires your resolution**)
- Wave 0.10 completion report header: corrected to "Approved 2026-12-18"
- Decision count: corrected to 57 in exit review, project-status, and completion report
- `IMPLEMENTATION_STATUS.md`: webhooks row corrected (2 routes, neither 501); B-5 stale 501/missing labels removed
- FR-KE traceability: marked Planned/Contract-defined
- D-001..D-008: status notes added, all confirmed Proposed

### 3.10 Browser screenshots (Milestone 1 evidence)

18 screenshots captured of the running Streamlit dashboard using Node Playwright (chromium-1155, port 8501):
- 6 pages × 3 breakpoints (desktop 1920px, tablet 768px, mobile 375px)
- Pages: Dashboard, Home, Knowledge Bank, Memory Coach, Study Coach, System Status
- All screenshots at `.agents/tasks/m1-codex-ui-validation/screenshots/`

**D-001 false positive clarified:** `tools/review/import_results.txt` reported `'Page' object has no attribute '_title'` — this only occurs when importing outside the Streamlit runner. The app starts cleanly via `streamlit run`.

---

## 4. Milestone 2 — Knowledge Engine

### 4.1 API Contract (branch `spec/ke-contracts`, commit `63671aa`)

Contract at `docs/spec/contracts/knowledge-engine.md` (792 lines):

| Endpoint group | Count |
|---|---|
| Sources — previously 501 stubs | 4 |
| /notes resource | 5 |
| /concepts resource | 4 |
| POST /ask (grounded Q&A) | 1 |
| **Total API endpoints** | **14** |
| Worker contracts (generate_notes, generate_concepts) | 2 |

42 JSON fixture files under `docs/spec/contracts/fixtures/knowledge-engine/` covering success, empty, insufficient-evidence, and error states for every endpoint. Available for reviewer inspection at the spec branch.

**FR-KE traceability:** FR-KE-1 through FR-KE-6 fully covered. FR-KE-7 (cross-source synthesis) is P2.

**8 open decisions surfaced (all Proposed — none resolved silently):**

| ID | Decision | Current state |
|---|---|---|
| OD-1 | Note version storage mechanism | Proposed |
| OD-2 | Mastery endpoint when no snapshot: 404 vs 200-zeros | Proposed |
| **OD-3** | **POST /ask: synchronous JSON vs SSE streaming (S2-06 conflict)** | **Implemented sync (MVP default) — awaiting confirmation** |
| OD-4 | `trend` field in mastery response | Proposed (null for MVP) |
| OD-5 | Q&A interaction persistence | Proposed |
| **OD-6** | **Concept dedup unique index on (user_id, name)** | **App-level guard in place — migration pending approval** |
| OD-7 | FTS retrieval defect B-8 | Fixed in PR #10 |
| OD-8 | worker-ai module absence B-9 | Fixed in PR #10 |

### 4.2 Backend implementation (PR #8, commit `317ece9`)

**New files:**
- `src/api/routes/notes.py` — 5 endpoints: GET/list, GET/{id}, PATCH/{id}, GET/{id}/versions, POST/{id}/restore
- `src/api/routes/concepts.py` — 4 endpoints: GET/list, GET/{id}, GET/{id}/mastery, GET/{id}/sources
- `src/api/routes/qa.py` — POST /ask (synchronous grounded Q&A with citations and insufficient-evidence handling)
- `src/api/routes/sources.py` — 4 stubs replaced (GET/POST notes, GET concepts, POST retry)
- `src/application/services/knowledge_service.py` — job dispatch for generate_notes/generate_concepts, retry state machine
- `src/application/services/qa_service.py` — hybrid_search → RRF → ModelGateway → citation validation → insufficient-evidence outcome
- `src/infrastructure/repositories/note_repository.py` — version-chain traversal, tenant-scoped
- `src/infrastructure/repositories/concept_repository.py` — SELECT-then-INSERT dedup (OD-6 pending migration)

**Tests:** 44 unit tests, all pass. RFC 9457 error envelopes via `LearnFlowError` subclasses. Quota enforcement stubs documented as Milestone 4 work (TODO comments).

**Review findings resolved:**
- HIGH-1: `403 QUOTA_EXHAUSTED` / `429 QUOTA_EXHAUSTED` stubs wired via `QuotaExhaustedError`/`RateLimitQuotaExhaustedError`
- HIGH-2: All `HTTPException(detail={...})` raises replaced with `LearnFlowError` subclasses for full RFC 9457 envelope compliance

**SQLAlchemy LOW finding deferred:** `JSON.contains_op` deprecation in `knowledge_service.py:255` — no current impact, deferred to SA migration.

### 4.3 Frontend implementation (PR #9, commits `edcae31`, `5d15772`)

**New pages registered in `streamlit_app/main.py`:**
- `app_pages/knowledge_bank.py` — per-source expandable cards with status chips, notes/concepts count tabs, Retry button for failed sources
- `app_pages/notes.py` — paginated notes list, inline PATCH editor, version history with restore
- `app_pages/concepts.py` — concept list with mastery bar, detail expander, mastery card, source provenance
- `app_pages/qa.py` — POST /ask form, source multi-select filter, citation chips, insufficient-evidence friendly notice, 429/503 distinct messages

**New reusable components:**
- `streamlit_app/components/notes_viewer.py`
- `streamlit_app/components/concept_viewer.py`
- `streamlit_app/components/qa_interface.py`
- `streamlit_app/components/source_retry.py`

**Fixture layer:** `streamlit_app/api_fixture_layer.py` — transparent fallback to contract fixture JSON on 404/501/503; logs WARNING when active; DEV FIXTURE banner shown per page. Switches to real API responses automatically when backend is available.

**Import checks:** 5/5 pass (exit 0). pytest unit suite: 30 passed + 2 pre-existing failures unchanged.

---

## 5. What remains open (not blocking current PRs)

| Item | Priority | Notes |
|---|---|---|
| Wave 0.8/0.9 approval records | Medium | Both show Status: Pending. Discrepancy notes added. Needs ChatGPT/user to either confirm approval date or formally approve. |
| OD-3: POST /ask sync vs streaming | Medium | Implemented sync. Confirm this is MVP-acceptable or instruct streaming. |
| OD-6: Concept dedup migration | Medium | App-level SELECT-then-INSERT guard in place. Approve migration if strict dedup constraint is required. |
| LFAI → LEARNFLOW Jira key | Done | Project exists as LEARNFLOW. 14 issues created. |
| Post-merge verification | High | alembic upgrade head, docker compose up --build, 401 probe, worker log check needed after merge in production stack. |
| M3 Memory Experience | Medium | Not started. Depends on M2 merge. |
| M4 Platform/Launch Readiness | Low | Not started. Subscription, billing sandbox, notifications. |

---

## 6. Jira backlog created

Project: https://androidassistant.atlassian.net/jira/software/projects/LEARNFLOW

| Key | Type | Summary |
|---|---|---|
| LEARNFLOW-1 | Epic | M1 — Stabilize Current Implementation |
| LEARNFLOW-2 | Epic | M2 — Complete Knowledge Engine |
| LEARNFLOW-3 | Epic | M3 — Complete Memory Experience |
| LEARNFLOW-4 | Epic | M4 — Platform and Launch Readiness |
| LEARNFLOW-5 | Story | Backend security stabilization (PR #10) |
| LEARNFLOW-6 | Story | Semantic review findings (PR #7) |
| LEARNFLOW-7 | Story | Dashboard screenshots and defect identification |
| LEARNFLOW-8 | Story | Governance reconciliation |
| LEARNFLOW-9 | Story | KE backend — 14 endpoints (PR #8) |
| LEARNFLOW-10 | Story | KE frontend — Knowledge Bank, Notes, Concepts, Q&A (PR #9) |
| LEARNFLOW-11 | Story | KE API contracts |
| LEARNFLOW-12 | Story | M3 Memory Experience |
| LEARNFLOW-13 | Story | M4 Platform readiness |
| LEARNFLOW-14 | Story | Post-merge verification |

---

## 7. Test evidence summary

| Suite | Command | Result |
|---|---|---|
| Unit + cross-tenant (merged develop) | `pytest tests/unit tests/cross_tenant -q --timeout=90` | **114 passed, 0 failed** |
| Ruff lint | `ruff check src/ tests/` | **All checks passed** |
| KE unit tests (at PR #8 review) | `pytest tests/unit/knowledge_engine -q` | **44 passed, 0 failed** |
| Mypy (at stabilization) | `mypy src/` | **Success: no issues in 160 source files** |
| DB role probe | `SELECT rolname, rolsuper, rolbypassrls FROM pg_roles WHERE rolname = 'learnflow_app'` | **rolsuper=f, rolbypassrls=f** |

---

## 8. Key file paths for reviewer

| What | Path |
|---|---|
| KE API contract | `docs/spec/contracts/knowledge-engine.md` (branch `spec/ke-contracts`) |
| KE fixtures | `docs/spec/contracts/fixtures/knowledge-engine/*.json` (42 files) |
| Semantic review final report | `.agents/reviews/semantic-review-multi-model/2026-12-23_22-52-11/final-report.md` |
| Corrections summary | `.agents/reviews/semantic-review-multi-model/2026-12-23_22-52-11/corrections.md` |
| M1 reconciliation report | `.agents/tasks/m1-implementation-reconciliation/report.md` |
| Backend stabilization report | `.agents/tasks/m1-backend-stabilization/report.md` |
| KE backend review | `.agents/tasks/ke-backend-implementation/review.md` |
| KE frontend review | `.agents/tasks/ke-frontend-implementation/review.md` |
| Governance reconciliation report | `.agents/tasks/governance-reconciliation/report.md` |
| Screenshots (18 PNG) | `.agents/tasks/m1-codex-ui-validation/screenshots/` |
| Screenshot inventory | `.agents/tasks/m1-codex-ui-validation/screenshot-inventory.md` |

---

## 9. Questions for ChatGPT

1. **Wave 0.8 and 0.9 approval records**: both `docs/reviews/wave-0.8/approval-record.md` and `docs/reviews/wave-0.9/approval-record.md` show `Status: Pending`. The exit review and decision log claim they are Approved. Can you confirm the approval date, or should these waves be formally approved now?

2. **OD-3 (POST /ask)**: The grounded Q&A endpoint is implemented as synchronous JSON (contract default). The Phase 0 exit review item S2-06 mentions "streaming response with citations". Is synchronous JSON acceptable for MVP, or is SSE streaming required?

3. **OD-6 (concept dedup)**: The concept repository uses a SELECT-then-INSERT application-level guard. Should a unique index migration on `(user_id, name)` be applied now, or is the app-level guard sufficient for MVP?

4. **Frontend defects D-002–D-014**: 13 real defects remain in the dashboard (dead topic-switching, disabled session start, all-zero analytics, learning plan stages showing "—"). These are backend gaps, not UI rendering bugs. Is resolution of these defects required before M2 is considered complete, or are they tracked as M3/M4 work?

5. **M3 start**: Is the Memory Experience (persistent topic switching, Memory Cards, Active Recall, FSRS scheduling, genuine analytics) the correct next milestone, or should Milestone 4 platform work (subscription, billing sandbox, notifications) be prioritized?
