# LearnFlow AI — Project Status Report (for external review)

- **Prepared for:** external reviewer (ChatGPT) — phase-by-phase next-step guidance requested
- **Branch / commit:** `feature/phase1-mvp-completion` @ `e5f47a8` (4 commits ahead of `origin/develop`)
- **Evidence basis:** repository files and git history only, per the workspace review policy (`.kiro/steering/review-policy.md`). Claims cite file paths and, where practical, line numbers. Checks not run in this documentation task are labeled **not run**; recorded prior runs are cited to their committed artifacts.
- **Scope limits:** this report adds files only. No decision (D-0xx) status was changed, and no approved planning/review content was edited.

---

## 1. What the app is

LearnFlow AI is an India-first B2C personal learning and memory companion: a learner imports sources (YouTube, PDF, text, later web/Drive/Notion/EPUB/DOCX/PPTX), the system generates structured notes and concepts, builds FSRS-scheduled memory cards with active recall, plans deterministic study schedules, and shows analytics. Product promise: "Learn anything. Understand deeply. Remember longer. Apply confidently." (`docs/spec/decisions/DECISION-LOG.md`, D-014). Free tier keeps the full memory loop free; paid value is AI generation volume/depth at an INR price hypothesis of ₹149/month (D-003, D-010).

## 2. Architecture and stack (verified from build files and source tree)

| Layer | Choice | Evidence |
|---|---|---|
| Language | Python ≥3.12 | `pyproject.toml` `requires-python = ">=3.12"` |
| Backend | FastAPI + Pydantic v2, uvicorn | `pyproject.toml` dependencies; `src/api/main.py`; route modules `src/api/routes/*.py` |
| Architecture style | Modular monolith: `src/domain`, `src/application`, `src/infrastructure`, `src/api`, `src/workers`, `src/skills` | `src/` tree; ADR `docs/adr/ADR-001-python-modular-monolith.md`; decision D-017 (Approved) |
| Frontend | Streamlit thin client, 6 pages + 11 dashboard/UI components | `streamlit_app/main.py` (navigation with Dashboard/Home/Knowledge bank/Memory coach/Study coach/System status pages); `streamlit_app/app_pages/`, `streamlit_app/components/` trees; D-018 |
| Database | PostgreSQL via SQLAlchemy 2 async + asyncpg, Alembic, pgvector | `pyproject.toml`; `src/infrastructure/database/models.py`; `alembic/versions/` (12 migrations, `20261218_001` … `20261218_012_pgvector_setup.py`) |
| AI access | Provider-neutral ModelGateway (OpenAI initial) | `src/infrastructure/ai/model_gateway.py`; D-021 |
| Skills | Versioned units under `src/skills/<name>/` (`skill.yaml` + `extractor.py`) | `src/skills/` tree (24 skills); D-028 |
| Deterministic core | FSRS scheduling (`src/domain/fsrs/service.py`), study scheduling (`src/domain/scheduling/service.py`) — AI never computes schedules/intervals | D-016, D-034 |
| Infra (planned) | SQS + outbox, ECS Fargate, Cognito (candidate), Terraform + GitHub OIDC | ADR-006/007/008/009; local run path is `docker-compose.yml` |
| CI | Single workflow `lint-and-typecheck` / test jobs | `.github/workflows/ci.yml` (only workflow present) |
| Tooling | pytest (+asyncio, timeout), ruff, mypy, bandit | `pyproject.toml` `[project.optional-dependencies]` and `[tool.*]` sections |

Note: `README.md` contains only the title line (`README.md`, 1 line) — the repo has no runnable README instructions; this status report and `IMPLEMENTATION_STATUS.md` are the de facto orientation docs.

## 3. Phase/wave structure the project actually uses

Four phases, with Phase 0 subdivided into waves 0.1–0.10:

- **Phase 0 — Architecture & Planning, waves 0.1–0.10** (`docs/spec/10-PHASE0-EXIT-REVIEW.md` §1.1 wave table).
- **Phase 1 — MVP Build, 5 sprints S1–S5** (`docs/spec/10-PHASE0-EXIT-REVIEW.md` §3 sprint table: Foundation, RAG Pipeline, Memory + Planning, P1 Track, Launch Readiness).
- **Phase 2 — Depth & Integrations, 2 sprints** (`docs/spec/PHASE2-SPRINT1-PLAN.md`, `docs/spec/PHASE2-SPRINT2-PLAN.md`).
- **Phase 3 — Growth & Efficacy, ~8 weeks** (`docs/spec/PHASE3-GROWTH-EFFICACY-PLAN.md` §Timeline).

MVP/P1 split is explicit in planning: Visual Studio, Application Coach, and expanded analytics were re-scoped from MVP to P1 (D-011, D-012, D-013, D-015, D-034); P1 ships behind feature flags `visual_studio` / `application_coach` (`src/api/routes/exercises.py:27-40`, `src/infrastructure/feature_flags/service.py`).

## 4. Phase-by-phase status

### Phase 0 — Architecture & Planning: **Complete (docs), with approval-record discrepancies**

All ten waves have deliverables committed: wave completion reports `docs/reports/wave-0.2-completion-report.md` through `docs/reports/wave-0.10-completion-report.md`; specs `docs/spec/01-…` through `10-PHASE0-EXIT-REVIEW.md`; 14 ADRs `docs/adr/ADR-001…ADR-014`; decision log with 56 tracked decisions D-001…D-056 (`docs/spec/decisions/DECISION-LOG.md`); traceability matrix mapping all FR groups to ADRs, endpoints, tables, and tests (`docs/planning/traceability-matrix.md`).

Approval state by artifact:

| Wave | Decision-log / exit-review says | Approval record says |
|---|---|---|
| 0.1–0.5 | Approved (exit-review §1.1 table) | 0.3/0.4/0.5 records completed (files exist; content consistent per `docs/reports/wave-0.10-completion-report.md` approval chain) |
| 0.6 | D-037…D-043 Approved (user, 2026-12-18) | `docs/reviews/wave-0.6/approval-record.md`: **Approved**, dated 2026-12-18 |
| 0.7 | D-044…D-049 Approved (2026-12-18) | `docs/reviews/wave-0.7/approval-record.md`: **Approved** |
| 0.8 | D-050…D-056 Approved (2026-12-18) in decision log | `docs/reviews/wave-0.8/approval-record.md`: **Pending**, "check-docs to be run", approver/date placeholders — **discrepancy** |
| 0.9 | "Wave 0.9 deliverable set Approved (user, 2026-12-18)" (`docs/reports/wave-0.10-completion-report.md`) | `docs/reviews/wave-0.9/approval-record.md`: **Pending**, placeholders — **discrepancy** |
| 0.10 | Completion report header says "Complete (Pending Approval)" | `docs/reviews/wave-0.10/approval-record.md`: **Approved**, dated 2026-12-18 — **discrepancy** (stale header) |

Additional Phase 0 facts to carry into review: D-001…D-008 remain **Proposed** by design (decision log Wave 0.1 section; exit-review §1.2 — now corrected to 57 decisions, 54 Approved, 3 Proposed per governance-reconciliation item 3). Deterministic review scripts exist (`tools/review/`, results committed in `docs/reviews/setup-validation/validation-results.md`, all PASS as of that run); they were **not run** in this documentation task.

### Phase 1 — MVP Build: **In Progress (majority functional, several MVP gaps remain)**

Branch `feature/phase1-mvp-completion` holds the implementation (4 commits ahead of `origin/develop`; `git rev-list --left-right --count origin/develop...HEAD` → `0 4`). Status by Phase 1 sprint:

| Sprint (per exit-review §3) | Status | Evidence |
|---|---|---|
| S1 Foundation (repo, CI, FastAPI, auth, DB, PDF/text import) | **Largely complete** | CI workflow `.github/workflows/ci.yml`; API app `src/api/main.py`; auth module `src/api/routes/auth.py` (16 routes); 12 Alembic migrations `alembic/versions/`; PDF/text/YouTube extractors `src/skills/extract_pdf|extract_text|extract_youtube/`; ingestion worker `src/workers/ingest_worker.py` (extract → chunk → embed pipeline) |
| S2 RAG Pipeline (embeddings, hybrid retrieval, Notes, grounded Q&A) | **Partial** | Embedding skill `src/skills/embed_text/` and ModelGateway embeddings exist; retrieval port `src/domain/ports/retrieval_port.py` and pgvector adapter `src/infrastructure/retrieval/pgvector_retrieval.py` exist; **but the user-facing notes/concepts/Q&A endpoints are still placeholders**: `GET /sources/{id}/notes`, `POST /sources/{id}/notes`, `GET /sources/{id}/concepts`, `POST /sources/{id}/retry` all raise 501 (`src/api/routes/sources.py:524-600`), and no `/qa`, `/notes`, or `/concepts` route modules exist (`src/api/routes/` contains analytics, auth, exercises, memory, plans, recommendations, sessions, sources, visual, webhooks only). The `generate_notes`/`generate_concepts` skills exist (`src/skills/generate_notes/`, `src/skills/generate_concepts/`) but are not exposed via any API route |
| S3 Memory + Planning (FSRS, Active Recall, Study Coach) | **Largely complete** | FSRS domain service `src/domain/fsrs/service.py`; memory routes incl. `POST /memory/cards/{id}/review`, due queue and weak-concepts endpoints (`src/api/routes/memory.py:50-439` route decorators; weak-concept query at lines 389-439); plans module with 18 routes incl. reschedule, apply-reschedule, today, export, sessions (`src/api/routes/plans.py:61-679` route decorators; no 501 occurrences in the file — confirmed by grep); scheduling service `src/domain/scheduling/service.py` |
| S4 P1 Track (Visual Studio, Application Coach, expanded analytics behind flags) | **Scaffolded, endpoints not implemented** | `src/api/routes/exercises.py`: 32 routes, every one raises 501 (grep hits at lines 108-752) and all are gated by `check_visual_studio_feature` / `check_application_coach_feature`; `src/api/routes/visual.py`: 7 routes, all 501 (lines 65-194); `GET /analytics/dashboard/expanded` raises 501 (`src/api/routes/analytics.py:91`). Skills `generate_mindmap`, `generate_infographic`, `generate_exercise`, `evaluate_exercise` exist under `src/skills/` |
| S5 Launch Readiness (billing, notifications, hardening, E2E) | **Not started** | Subscription endpoints `GET/POST /auth/me/subscription`, `POST /auth/me/subscription/portal`, `PATCH /auth/me` raise 501 (`src/api/routes/auth.py:295-345`); billing code is scaffold only (`src/infrastructure/billing/razorpay.py`, `service.py`, `webhook.py`); notifications scaffold `src/infrastructure/notifications/`; webhook module has only 2 routes (`src/api/routes/webhooks.py:14-68`: Razorpay webhook + health), all other webhook providers absent; E2E tests require Playwright (not installed — see test status below) |

Phase 1 module-level summary (code-inspection-based, at commit `e5f47a8`):

| Module | Status | Evidence |
|---|---|---|
| Sources / Knowledge Bank CRUD | Functional | `src/api/routes/sources.py` — 12 routes; only the 4 notes/concepts/retry routes raise 501 (lines 524-600) |
| Memory Coach (cards, reviews, mastery) | Functional | `src/api/routes/memory.py` — 10 routes, no 501 occurrences; repository `src/infrastructure/repositories/memory_repository.py` |
| Study Coach / plans | Functional (unverified at runtime) | `src/api/routes/plans.py` — 18 routes, zero 501 occurrences |
| Analytics | Partial | `src/api/routes/analytics.py` — dashboard, streak, concepts/mastery, reviews/history, plans/adherence, export routes exist, but streak returns hardcoded zeros (`analytics.py:108-114` TODO), concept-mastery trends return an empty list (TODO at ~line 124), `weak_concepts_count=0` TODO in dashboard (`analytics.py:74`), `/dashboard/expanded` 501 (P1) |
| Auth | Partial | Functional: login/refresh/revoke/signup/magic-link/password-reset/email-verify (`src/api/routes/auth.py:54-239`), real DB lookup for `GET /auth/me` (`auth.py:257-293`), usage endpoint (`auth.py:361`), account deletion creating a `delete_account` Job plus `DeletionCertificate` (`auth.py:498-539`). 501: profile update and subscription/portal (`auth.py:295-345`) |
| Sessions / recommendations (dashboard integration) | Functional (in-process state) | `src/api/routes/sessions.py` — `POST /sessions/start-topic` validates source ownership against the DB and stores the active topic in an in-process dict with a most-recent-source DB fallback (file header comment documents restart-loss limitation); `src/api/routes/recommendations.py` — deterministic ranking from FSRS due count + average mastery with real DB queries |
| Dashboard UI | Implemented; visually unvalidated | `streamlit_app/app_pages/dashboard.py` composing 10 components (`streamlit_app/components/`); design tokens `streamlit_app/theme/tokens.py`, CSS `theme/styles.py`; Stitch reference under `docs/ui-reference/stitch-dashboard/` |
| Ingestion worker | Implemented; requires live stack | `src/workers/ingest_worker.py` — extract/chunk/embed job pipeline over PDF/text/YouTube; full-stack run requires PostgreSQL etc. (`docker-compose.yml`) |

Recorded validation runs (committed artifacts; **not re-run** in this documentation task): `IMPLEMENTATION_STATUS.md` sections "Validation Run — 2026-12-22", "Dashboard Correction Wave — 2026-12-23", and "Final Dashboard Validation — 2026-12-23" record: ruff and mypy clean on `streamlit_app/` (24 files), Streamlit startup PASS, 7/7 unit tests passing for `tests/unit/streamlit_app/test_api_state.py`, backend startup FAILING without PostgreSQL, screenshots not captured, cross-tenant/integration/e2e suites blocked on infrastructure. Root-level ad-hoc API probe scripts and outputs are also committed (`api_check.py`, `api_check_results.txt`, `api_err*.txt`, `api_out*.txt`, `auth_result.txt`, `check_api.py`, `check_routes.py`, `cr.py`, `test_fsrs_golden.py`, `out.txt`, `err.txt` — all tracked per `git ls-files`) — repo hygiene finding.

### Phase 2 — Depth & Integrations: **Not started (scaffold only)**

- Sprint 1 (web/Drive/Notion import, EPUB/DOCX/PPTX) and Sprint 2 (calendar sync, synthesis, deadline mode, free recall, exercise difficulty) are planned day-by-day in `docs/spec/PHASE2-SPRINT1-PLAN.md` and `docs/spec/PHASE2-SPRINT2-PLAN.md` (all checklist items unchecked).
- Skill scaffolds exist: `src/skills/extract_web|extract_gdrive|extract_notion|extract_epub|extract_docx|extract_pptx|sync_calendar|export_ics|synthesize_sources|deadline_scheduler|generate_free_recall/` each contain `skill.yaml` + `extractor.py` (file presence verified in the `src/skills/` tree).
- Dependencies for Phase 2 are declared as an optional extra `phase2 = [trafilatura, readability-lxml, ebooklib, python-docx, python-pptx, google-api-python-client, google-auth-oauthlib, notion-client]` (`pyproject.toml` `[project.optional-dependencies] phase2`) but are **not** in the base dependency list — installing the extra is a prerequisite for implementing the skills.
- Phase 2 integration tests exist but are skipped per class (`tests/integration/test_sprint2_features.py`; the skip/xfail disposition per class is documented in `IMPLEMENTATION_STATUS.md` "Test Classes in test_sprint2_features.py").

### Phase 3 — Growth & Efficacy: **Not started (scaffold only)**

- Plan exists (`docs/spec/PHASE3-GROWTH-EFFICACY-PLAN.md`: referral program, SEO surface, RCT efficacy study, performance at scale, A/B testing).
- Skill scaffolds exist only: `src/skills/referral_program/`, `src/skills/seo_surface/`, `src/skills/efficacy_study/` (each with `skill.yaml` + `extractor.py`). No Phase 3 routes, services, or tests exist (`src/api/routes/` has no referral/SEO endpoints; `tests/` has no Phase 3 suites).

## 5. What is complete

- Full Phase 0 planning corpus: PRD, tech stack, system/AI-RAG/MCP specs, database/API specs, UI/UX spec, business/compliance spec, test-strategy spec, exit review (`docs/spec/01-…` … `10-…`), 14 ADRs, 56-entry decision log, risk register, traceability matrix, deterministic review tooling (`tools/review/`).
- Database layer: 29-entity model set (`src/infrastructure/database/models.py`) and 12 Alembic migrations including RLS policies and pgvector setup (`alembic/versions/`).
- Knowledge Bank import pipeline for YouTube/PDF/text/markdown incl. chunking and OpenAI embeddings (`src/workers/ingest_worker.py`; skills under `src/skills/extract_*`, `chunk_text`, `embed_text`).
- Memory Coach loop: cards CRUD, review with FSRS state update, due queue, mastery/weak concepts (`src/api/routes/memory.py`, `src/domain/fsrs/service.py`, repositories under `src/infrastructure/repositories/`).
- Study Coach: plans CRUD, items, reschedule/apply, today view, focus sessions, export (`src/api/routes/plans.py`).
- Auth core: signup/login/refresh/revoke/magic-link/password-reset/email-verify, real `GET /auth/me` DB lookup, usage meters, account deletion job (`src/api/routes/auth.py`).
- Streamlit dashboard: application shell, sidebar, header, and 10 dashboard components wired to the API where endpoints exist (`streamlit_app/`), plus knowledge-bank / memory-coach / study-coach / system-status pages (`streamlit_app/app_pages/`).
- Dashboard backend integration endpoints `POST /sessions/start-topic`, `GET /sessions/active-topic`, `GET /recommendations`, plus completed plans/sessions endpoints (`src/api/routes/sessions.py`, `recommendations.py`, `plans.py`; commit `06ed901` per `IMPLEMENTATION_STATUS.md` "Dashboard Backend Integration — 2026-12-23").

## 6. What is in progress / partially done

- Phase 1 MVP closure on branch `feature/phase1-mvp-completion` (unmerged; 4 commits ahead of `origin/develop`, which itself last merged wave/0.6 PR #6 per `git log`).
- Knowledge Engine exposure (S2): skills implemented but API endpoints 501/missing (see Phase 1 table). This contradicts the "Phase 1 MVP functional end-to-end … generate notes and concepts" claim in `IMPLEMENTATION_STATUS.md` §Summary — the code shows those endpoints are placeholders (`src/api/routes/sources.py:524-600`) and no `/notes`, `/concepts`, or `/qa` route modules exist.
- Analytics depth: streak, concept-mastery trends, weak-concept count are TODO placeholders (`src/api/routes/analytics.py:74, 108-114, ~124`).
- Auth/billing closure (S5): profile update, subscription, billing portal 501 (`src/api/routes/auth.py:295-345`); Razorpay integration scaffold only (`src/infrastructure/billing/`).

## 7. Blocked / pending decisions and known gaps

1. **Approval-record reconciliation (governance):** waves 0.8 and 0.9 approval records remain "Pending" while the decision log and exit review state those decision sets were approved by the user (see Phase 0 table). Per review policy §9 a silent change is a Critical finding; the records should be reconciled by an instructed correction, not by this report.
2. **Merge blockers recorded in `IMPLEMENTATION_STATUS.md`** ("Final Dashboard Validation — Remaining Issues"): no PostgreSQL-free backend startup path; no browser screenshots; `TestCrossTenantIsolation` test bodies are stubs (merge-blocking per D-039); commit `6373fb3` backend changes (`src/infrastructure/database/models.py`, `src/skills/generate_mindmap/extractor.py`) still need independent review before merge.
3. **Test suite health:** recorded prior runs show 2 pre-existing unit failures and 2 hanging async tests (`tests/unit/skills/test_skills.py`, `test_visual_skills.py`, `test_p1_skills.py`), cross-tenant suite requiring live PostgreSQL (`tests/cross_tenant/`), e2e requiring Playwright (`tests/e2e/test_journeys.py`), and collection issues for `tests/integration/test_sprint2_features.py` (documented in `IMPLEMENTATION_STATUS.md` validation sections). **No tests were run for this documentation task**; current pass/fail state at `e5f47a8` is unvalidated.
4. **Deferred implementation-time decisions X1–X16** (model IDs, embedding model, extraction library, transcription provider, payment provider Razorpay/UPI vs Stripe, Cognito config, AWS region/sizing, infographic rendering, React migration, etc.) remain open — `docs/spec/decisions/DECISION-LOG.md` "Open decisions" section and `docs/spec/02-TECH-STACK.md` §9.
5. **Repo hygiene:** committed ad-hoc scripts/output files at repo root (list in Phase 1 summary) and an essentially empty `README.md`; `zip/` and `.agents/tasks/` are gitignored (`.gitignore` tail).
6. **Session/topic persistence:** active-topic state is in-process only and lost on restart (`src/api/routes/sessions.py` header comment) — a durable design (table or cache) is an open implementation decision.

## 8. Docs-vs-code discrepancies (reported, not resolved)

| # | Claim | Reality in code/docs |
|---|---|---|
| D-1 | `IMPLEMENTATION_STATUS.md` route table: "Sources: 12/12 functional"; summary: notes/concepts generation complete end-to-end | `src/api/routes/sources.py:524-600` — notes GET/POST, concepts GET, retry POST raise 501; notes/concepts/Q&A have no other route module (`src/api/routes/` listing) |
| D-2 | `IMPLEMENTATION_STATUS.md` route table: "webhooks.py — 4 endpoints, all return 501" | `src/api/routes/webhooks.py` has 2 routes (Razorpay webhook at line 14, health at line 67); neither is a bare 501 |
| D-3 | `IMPLEMENTATION_STATUS.md` phase table: "Plans partial"; earlier dashboard section says `GET /plans` and `POST /plans/sessions` return 501 | `src/api/routes/plans.py` contains 18 routes with zero 501 occurrences (grep) — the backend-integration commits (`1194807`…`f2e4265`) appear to have closed this gap; the status doc's later section ("Dashboard Backend Integration") already records these endpoints as completed, so the earlier sections are stale |
| D-4 | `docs/reviews/wave-0.8/approval-record.md` and `wave-0.9/approval-record.md`: Status **Pending** | `docs/spec/decisions/DECISION-LOG.md` marks D-050…D-056 Approved (user, 2026-12-18); exit review §1.1 lists waves 0.8/0.9 as Approved 2026-12-18 |
| D-5 | `docs/reports/wave-0.10-completion-report.md` header: "Complete (Pending Approval)" | `docs/reviews/wave-0.10/approval-record.md`: Approved, dated 2026-12-18 |
| D-6 | Exit review §1.2 counts "49 decisions (47 Approved, 2 Proposed)" | Corrected to 57 decisions (54 Approved, 3 Proposed) per governance-reconciliation item 3; Decision log now contains D-001…D-057 (57 entries). |
| D-7 | Traceability matrix lists `GET /concepts`, `GET /notes`, `POST /sources/{id}/notes` under FR-KE (`docs/planning/traceability-matrix.md`, FR-KE row) | No such routes exist in `src/api/routes/` — required trace cell points at unimplemented endpoints |

## 9. Suggested next steps (options for the external reviewer — not decisions)

The reviewer is asked to choose/direct among these; nothing below is approved or scheduled by this report.

1. **Close Phase 1 MVP or cut scope?** Either finish the S2 Knowledge Engine exposure (implement the 501 notes/concepts endpoints in `src/api/routes/sources.py`, add `/notes`, `/concepts`, grounded-Q&A routes) before any Phase 2 work, or explicitly re-scope notes/Q&A out of the MVP in the PRD/traceability matrix.
2. **Merge strategy for `feature/phase1-mvp-completion`.** Options: (a) resolve the recorded merge blockers first (cross-tenant stub assertions, independent review of commit `6373fb3`, PostgreSQL-based validation run, screenshots), then merge to `develop`; (b) merge behind feature flags and track follow-ups; (c) keep the branch and continue Phase 1 closure on it.
3. **Sequence of remaining Phase 1 work.** Candidate order for the reviewer to confirm or reorder: auth/billing closure (S5) vs analytics TODOs (streak, mastery trends, weak-concept count) vs P1 track activation (implement exercises/visual routes behind flags) vs notifications foundation.
4. **Phase 2 start criteria.** Decide whether Phase 2 Sprint 1 may begin while Phase 1 gaps exist, and whether the `phase2` dependency extra should be promoted into CI/dev installs now (`pyproject.toml` optional-dependencies).
5. **Governance cleanup.** Instruct a correction pass to reconcile: wave 0.8/0.9 approval records vs decision log (discrepancies D-4/D-5/D-6 above), the stale `IMPLEMENTATION_STATUS.md` route tables (D-1/D-2/D-3), and the traceability FR-KE endpoint cells (D-7).
6. **Validation investment.** Decide whether to stand up the Docker Compose stack (`docker-compose.yml`) and re-run the full pytest/ruff/mypy matrix plus cross-tenant suite at the current commit, since no post-`e5f47a8` run is recorded.
7. **Repo hygiene.** Optionally remove or relocate the committed ad-hoc probe scripts/outputs and write a real `README.md`.
8. **Open points recorded for the user (not resolved here):** whether P1/deferred scope should be included in the external guidance at all, and what reviewer format is preferred beyond this zip package.

## 10. Verification performed for this report

- Read: git status/branch/log/rev-list; `pyproject.toml`; `.gitignore`; `README.md`; `IMPLEMENTATION_STATUS.md`; `docs/planning/traceability-matrix.md`; `docs/spec/decisions/DECISION-LOG.md`; `docs/spec/10-PHASE0-EXIT-REVIEW.md` (head); `docs/spec/PHASE2-SPRINT1/2-PLAN.md` (heads); `docs/spec/PHASE3-GROWTH-EFFICACY-PLAN.md` (head); `docs/reviews/wave-0.6…0.10/approval-record.md`; `docs/reviews/setup-validation/validation-results.md`; `docs/reports/wave-0.10-completion-report.md`, `wave-0.1-review.md`, `review-governance-setup.md` (heads); route sources `src/api/routes/{sources,memory,plans,analytics,auth,sessions,recommendations,webhooks,exercises,visual}.py` (grep of route decorators, 501 occurrences, and selected implementations); `src/workers/ingest_worker.py`, `src/infrastructure/ai/model_gateway.py`, `streamlit_app/main.py` (heads); file trees of `src/`, `streamlit_app/`, `tests/`, `alembic/versions/`, `docs/`.
- Not run (reported as not run): pytest suites, ruff/mypy, deterministic `tools/review/run-review.ps1`, Docker Compose stack, any live API probing.
