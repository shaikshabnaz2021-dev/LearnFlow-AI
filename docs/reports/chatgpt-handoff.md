# ChatGPT Handoff Brief — LearnFlow AI Next-Step Guidance

## How to use this document

This brief is self-contained: it gives you the project context, the verified current state, the open decision points, and the specific guidance requested. Every status claim cites the repository file (and line where practical) that supports it; anything unverified is labeled as such. You are asked to recommend the next development steps phase by phase — you are not expected to approve architecture decisions (that remains the user's explicit action per the project's review policy) and none of the options below has been chosen by the project team.

## 1. Project context

LearnFlow AI is an India-first B2C learning companion: import sources (YouTube/PDF/text now; web/Drive/Notion/EPUB/DOCX/PPTX later), generate structured notes and concepts, remember via FSRS-scheduled cards and active recall, plan deterministic study schedules, and track analytics. Free tier keeps the full memory loop free; paid value is AI generation volume/depth at a ₹149/month hypothesis (`docs/spec/decisions/DECISION-LOG.md`, D-003/D-010; pricing marked a hypothesis pending validation).

Stack (verified from `pyproject.toml` and source trees): Python 3.12; FastAPI + Pydantic v2 backend in `src/` organized as modular monolith (`domain`, `application`, `infrastructure`, `api`, `workers`, `skills`); Streamlit thin-client frontend in `streamlit_app/`; PostgreSQL + SQLAlchemy 2 async + Alembic + pgvector (12 migrations in `alembic/versions/`); provider-neutral ModelGateway over OpenAI (`src/infrastructure/ai/model_gateway.py`); deterministic FSRS scheduler (`src/domain/fsrs/service.py`); Docker Compose for local stack; single GitHub Actions workflow (`.github/workflows/ci.yml`).

Process: a waved planning process governs the repo. Phase 0 = waves 0.1–0.10 (specs, 14 ADRs, decision log D-001…D-056, traceability matrix, deterministic review scripts in `tools/review/`). Phase 1 = MVP, 5 sprints S1–S5 (`docs/spec/10-PHASE0-EXIT-REVIEW.md` §3). Phase 2 = 2 sprints (`docs/spec/PHASE2-SPRINT1-PLAN.md`, `PHASE2-SPRINT2-PLAN.md`). Phase 3 = growth/efficacy (`docs/spec/PHASE3-GROWTH-EFFICACY-PLAN.md`). Visual Studio, Application Coach, and expanded analytics were re-scoped MVP → P1 (D-011/D-012/D-013) and ship behind feature flags `visual_studio` / `application_coach` (`src/api/routes/exercises.py:27-40`).

## 2. Current state summary (verified at `feature/phase1-mvp-completion` @ `e5f47a8`, 4 commits ahead of `origin/develop`)

- **Phase 0 — Complete (documentation), approval records partially out of sync.** All ten waves delivered (wave completion reports under `docs/reports/`; specs under `docs/spec/`; traceability `docs/planning/traceability-matrix.md`). Waves 0.6/0.7/0.10 approval records say Approved (`docs/reviews/wave-0.6|0.7|0.10/approval-record.md`), but the 0.8 and 0.9 records still say Pending while the decision log marks their decisions approved (D-050…D-056, 2026-12-18) — an unresolved governance discrepancy, reported not fixed. D-001…D-008 remain Proposed.
- **Phase 1 — In progress, most core loops functional in code:**
  - Working (per code inspection): Knowledge Bank CRUD for YouTube/PDF/text incl. ingestion worker pipeline extract → chunk → embed (`src/workers/ingest_worker.py`; skills in `src/skills/extract_*`, `chunk_text`, `embed_text`); Memory Coach with FSRS review, due queue, mastery/weak concepts (`src/api/routes/memory.py` — 10 routes, zero 501s); Study Coach plans (18 routes incl. reschedule, today, sessions, export — `src/api/routes/plans.py`, zero 501s); auth core incl. real `GET /auth/me` DB lookup and account-deletion job (`src/api/routes/auth.py:257-293, 498-539`); new dashboard-integration endpoints `POST /sessions/start-topic`, `GET /sessions/active-topic`, `GET /recommendations` (`src/api/routes/sessions.py`, `recommendations.py`); Streamlit dashboard with 10 components (`streamlit_app/components/`, `app_pages/dashboard.py`).
  - Gaps: Knowledge Engine user-facing endpoints are placeholders — `GET/POST /sources/{id}/notes`, `GET /sources/{id}/concepts`, `POST /sources/{id}/retry` raise 501 (`src/api/routes/sources.py:524-600`), and no `/notes`, `/concepts`, or `/qa` route modules exist even though `generate_notes`/`generate_concepts` skills are implemented; analytics streak/mastery-trend/weak-count endpoints return TODO placeholders (`src/api/routes/analytics.py:74, 108-114, ~124`); profile update and all subscription/billing endpoints raise 501 (`src/api/routes/auth.py:295-345`); all 32 exercise routes and 7 visual routes raise 501 behind P1 feature flags (`src/api/routes/exercises.py`, `visual.py`); webhooks module has only a Razorpay webhook + health route (`src/api/routes/webhooks.py:14, 67`).
  - Recorded validation (committed in `IMPLEMENTATION_STATUS.md`, not re-run since): ruff/mypy clean on `streamlit_app/`; 7/7 dashboard unit tests passing; backend startup fails without PostgreSQL; screenshots never captured; cross-tenant suite needs live PostgreSQL; e2e needs Playwright; merge blockers recorded: stubbed `TestCrossTenantIsolation` assertions and un-reviewed commit `6373fb3` backend changes.
- **Phase 2 — Not started beyond scaffolds.** All 11 Sprint 1/2 skills have `skill.yaml` + `extractor.py` scaffolds under `src/skills/`; Phase 2 dependencies exist only as the optional `phase2` extra in `pyproject.toml`; integration tests for Phase 2 features are skipped per class (`tests/integration/test_sprint2_features.py`).
- **Phase 3 — Not started beyond scaffolds.** Only plan doc plus three skill scaffolds (`src/skills/referral_program|seo_surface|efficacy_study/`).

Full evidence detail, discrepancy table, and next-step options: `docs/reports/project-status.md` (included in this package).

## 3. Open questions and decision points for you to weigh

1. Phase 1 closure vs scope cut: implement the missing notes/concepts/Q&A endpoints (S2) and auth/billing closure (S5), or formally re-scope them out of MVP and fix the traceability matrix accordingly?
2. Merge strategy for `feature/phase1-mvp-completion`: resolve recorded merge blockers first (cross-tenant assertions, independent review of commit `6373fb3`, a PostgreSQL-backed validation run, screenshots), merge behind flags, or keep extending the branch?
3. Priority order among remaining Phase 1 items: billing/Razorpay, analytics TODOs (streak, mastery trends, weak-concept count), notifications, P1 activation (exercises/visual routes behind flags), session/topic persistence (currently in-process only, `src/api/routes/sessions.py` header comment)?
4. Phase 2 start criteria: may Sprint 1 begin while Phase 1 gaps exist; should the `phase2` dependency extra be promoted into dev/CI installs now?
5. Governance corrections: reconcile wave 0.8/0.9 approval records with the decision log, refresh stale counts (exit review says 49 decisions; the log holds 56), and update `IMPLEMENTATION_STATUS.md` route tables that contradict current code (details in `docs/reports/project-status.md` §8).
6. Validation investment: is it worth standing up `docker-compose.yml` and re-running the full pytest/ruff/mypy matrix plus cross-tenant suite at the current commit before further feature work (no such post-`e5f47a8` run exists)?
7. Repo hygiene: remove/relocate committed ad-hoc probe scripts and outputs at the repo root (`api_check*.py`, `api_err*.txt`, `out.txt`, `err.txt`, `cr.py`, `test_fsrs_golden.py`, …) and write a real `README.md` (currently one line).
8. Deferred implementation-time decisions X1–X16 (LLM/embedding model IDs, extraction library, transcription provider, payment provider Razorpay/UPI vs Stripe, Cognito config, region/sizing, infographic rendering, React migration) remain open — `docs/spec/decisions/DECISION-LOG.md`.

## 4. Guidance requested from you (ChatGPT)

Please provide phase-by-phase direction:

1. **Phase 1:** an ordered, concrete completion list to reach MVP "done" (or an explicit scope-cut recommendation), including which endpoints/services to implement next and what validation must pass to call Phase 1 complete.
2. **Phase 1 → merge:** a recommended merge/branch strategy for `feature/phase1-mvp-completion` given the recorded blockers.
3. **Phase 2:** whether to start Sprint 1 now or after Phase 1 closure, plus any re-sequencing of the Sprint 1/2 items you would make (plans are in `docs/spec/PHASE2-SPRINT1-PLAN.md` / `PHASE2-SPRINT2-PLAN.md`).
4. **Phase 3:** keep deferred as planned or adjust given current velocity and gaps.
5. **Cross-cutting:** recommended cadence for re-running the deterministic review scripts and the test matrix, and the corrections needed to restore docs/code agreement.

Constraints to respect in your recommendations: determinism boundary (FSRS/scheduling/billing/authz stay deterministic, no AI — D-016/D-034); P1 features stay behind feature flags; no paid-resource provisioning, deployment, or external-account actions may be assumed; major decision approvals remain with the user, not with you.

## 5. Package contents (what else is in this zip)

See `00-REVIEW-INDEX.md` at the archive root. Start with `docs/reports/project-status.md` (evidence-cited status), then the decision log, the traceability matrix, the Phase 0 exit review, the Phase 2/3 plans, the wave approval records, and `IMPLEMENTATION_STATUS.md` for the recorded validation runs.

Open points recorded on the user's behalf (unresolved): whether P1/deferred scope should be included in your guidance, and which reviewer handoff format the user prefers beyond this zip package.
