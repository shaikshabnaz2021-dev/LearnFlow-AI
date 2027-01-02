# Traceability Matrix — LearnFlow AI

Chain: `PRD FR-ID → Jira Epic/Story → Stitch export → Figma screen → API endpoint → DB table → Test case → Release`

**Wave 0.2 addition: FR-ID → ADR mapping** (architecture decisions each requirement depends on). **Wave 0.6 addition: API endpoints, DB tables, test cases populated. Wave 0.7 addition: Figma screens populated. Wave 0.8 addition: Business/Compliance traceability. Parallel-dev addition: Stitch export path column added per ADR-011 four-track model.**

| FR group | Lifecycle stage | Governing ADRs (decision IDs) | Jira story | Stitch export path | Figma screen | API endpoint(s) | DB table(s) | Test case(s) |
|----------|-----------------|-------------------------------|------------|-------------------|--------------|-----------------|-------------|--------------|
| FR-KB-1..11 (Discover; 9-11 are P2) | Discover | ADR-001 (D-017), ADR-002 (D-018), ADR-003 (D-019), ADR-006 (D-022), ADR-007 (D-023); ingest flow per 03-SYSTEM-ARCHITECTURE §5.1, D-031 | (Wave 0.8) | *(pending)* | KB-01..05, AUTH-06 | POST/GET /sources, GET /sources/{id}, PATCH/DELETE /sources/{id}, GET /sources/{id}/chunks, GET /sources/{id}/status, POST /sources/{id}/retry, GET /sources/search | sources, source_chunks, embeddings, embedding_versions, jobs, outbox_events | Unit: source validation, ingestion pipeline; Integration: CRUD, RLS, cross-tenant; Golden: retrieval eval; Load: import throughput |
| FR-KE-1..7 (Understand; 7 is P2) | Understand | ADR-004 (D-020), ADR-005 (D-021), ADR-012 (D-028), ADR-003 (D-019); RAG pipeline + agent graphs per 04-AI-RAG-ARCHITECTURE §C/§A, skills S1–S5 (14-AGENT-SKILLS-CATALOG), D-033 | | *(pending)* | KE-01..05 | GET /concepts, GET /concepts/{id}, GET /concepts/{id}/mastery, GET /concepts/{id}/sources, GET /notes, GET /notes/{id}, PATCH /notes/{id}, GET /notes/{id}/versions, POST /notes/{id}/restore, GET and POST /sources/{id}/notes, GET /sources/{id}/concepts, POST /ask | concepts, concept_source_links, notes, source_chunks, embeddings | Unit: concept extraction, note generation; Integration: RAG pipeline, citation tracking; Golden: retrieval recall@10; Contract: OpenAPI |
| FR-VS-1..5 (Visualize — **P1**) | Visualize | ADR-004, ADR-005, ADR-011 (D-027); skills S11–S12 (14-AGENT-SKILLS-CATALOG), 04-AI-RAG-ARCHITECTURE §A (Visual Agent, P1 activation per D-034) | | *(pending)* | VS-01..02 | POST /exercises (mindmap, infographic types), GET /exercises, GET /exercises/{id}, POST /exercises/{id}/attempt | application_exercises (exercise_type=mindmap,infographic), exercise_attempts | Unit: mindmap/infographic skills; Integration: P1 feature flag; E2E: visualization flow |
| FR-SC-1..7 (Plan) | Plan | ADR-001 (determinism), ADR-004, ADR-006; scheduling flow per 03-SYSTEM-ARCHITECTURE §5.4, D-032 | | *(pending)* | SC-01..05 | POST/GET /plans, GET /plans/{id}, PATCH/DELETE /plans/{id}, POST/GET /plans/{id}/items, PATCH/DELETE /plans/items/{id}, POST /plans/{id}/reschedule, POST /plans/{id}/apply-reschedule, GET /plans/today, GET /plans/{id}/export, POST/GET /plans/sessions, GET/PATCH /plans/sessions/{id}, GET /sessions/active-topic, POST /sessions/start-topic, GET /recommendations | study_plans, plan_items, focus_sessions, jobs | Unit: deterministic scheduler (100% coverage), constraint satisfaction; Golden: timetable constraints; Integration: reschedule proposals; Cross-tenant: plan isolation |
| FR-MC-1..6 (Remember) | Remember | ADR-001 (FSRS domain), ADR-012 (skills), ADR-003; memory pipeline per 04-AI-RAG-ARCHITECTURE §F, skills S6–S8 (14-AGENT-SKILLS-CATALOG), D-034 | | *(pending)* | MC-01..05 | POST/GET /memory/cards, GET /memory/cards/{id}, PATCH/DELETE /memory/cards/{id}, GET /memory/cards/due, POST /memory/cards/{id}/review, GET /memory/reviews, GET /memory/reviews/stats, GET /memory/mastery, GET /memory/mastery/weak | memory_cards, review_logs, concept_mastery_snapshots, concepts | Unit: FSRS algorithm (golden tests vs reference), card generation; Integration: review flow, due queue; Golden: FSRS reference match; Cross-tenant: card isolation |
| FR-AC-1..5 (Apply — **P1**) | Apply | ADR-004, ADR-005, ADR-012; skills S13–S14 (14-AGENT-SKILLS-CATALOG), 04-AI-RAG-ARCHITECTURE §A/§F (P1 activation per D-034) | | *(pending)* | AC-01..02 | POST /exercises (scenario, coding, essay, mcq, project), GET /exercises, GET /exercises/{id}, POST /exercises/{id}/attempt, GET /exercises/{id}/attempts, GET /exercises/{id}/attempts/{aid} | application_exercises, exercise_attempts, concepts | Unit: exercise generation skills, rubric evaluation; Integration: attempt flow, mastery_delta; P1 feature flag; Cross-tenant: exercise isolation |
| FR-LA-1..6 (Improve) | Improve | ADR-010 (D-026), ADR-003 | | `docs/ui-reference/stitch-dashboard/` *(exploration; promotion pending)* | LA-01..04, LA-05 (P1) | GET /analytics/dashboard, GET /analytics/dashboard/expanded, GET /analytics/streak, GET /analytics/concepts/mastery, GET /analytics/reviews/history, GET /analytics/plans/adherence, POST /analytics/export, GET /analytics/streaks, GET /analytics/sessions/history, GET /analytics/recall-trends, GET /analytics/mastery-summary, GET /analytics/memory/cards/stats | analytics_events, concept_mastery_snapshots, usage_meters, review_logs, plan_items, focus_sessions | Unit: analytics aggregations; Integration: dashboard data accuracy; Contract: response schema; E2E: analytics views |
| FR-PL-1..9 (Cross-cutting) | All | ADR-007, ADR-008 (D-024), ADR-009 (D-025), ADR-013 (D-029, incl. token store; 05-MCP-INTEGRATION-SPEC §3), ADR-003 (RLS), ADR-014 (D-030) | | *(pending)* | AUTH-01..06, PL-01..06 | POST /auth/login, POST /auth/refresh, GET /auth/me, GET/PATCH /users/me, GET /users/me/subscription, POST /users/me/subscription, GET /users/me/usage, DELETE /users/me, GET/POST /integrations, GET/POST /integrations/{provider}/connect, DELETE /integrations/{provider}, GET /jobs, GET /jobs/{id}, POST /jobs/{id}/retry, POST /jobs/{id}/cancel, POST /webhooks/*, GET /admin/* | users, subscriptions, usage_meters, integration_tokens, consent_records, jobs, outbox_events, processed_events, audit_logs, deletion_certificates | Unit: auth, metering, billing rules; Integration: subscription flow, webhook processing, token store; Cross-tenant: all user-data endpoints; Load: rate limiting accuracy; Contract: error codes |

**MVP/P1 separation check (Wave 0.2):** FR-VS-* and FR-AC-1..3 are P1; FR-LA-2/3/4 core items are MVP; expanded analytics items are P1. Matches PRD v0.4 §4.3, §4.6, §6.1, §3.1, §14.

**Wave 0.6 Deliverables Traceability:**

| Deliverable | Path | Populates Columns |
|-------------|------|-------------------|
| Database ERD | `docs/spec/06-DATABASE-ERD.md` | DB table(s) — all entities |
| Database Schema (DDL) | `docs/spec/06-DATABASE-SCHEMA.md` | DB table(s) — detailed schema |
| pgvector Design | `docs/spec/06-PGVECTOR-DESIGN.md` | DB table(s) — embeddings, embedding_versions |
| RLS Design | `docs/spec/06-RLS-DESIGN.md` | Test case(s) — cross-tenant matrix |
| API Resource Design | `docs/spec/06-API-RESOURCE-DESIGN.md` | API endpoint(s) — complete resource hierarchy |
| Pagination & Filtering | `docs/spec/06-PAGINATION-FILTERING.md` | API endpoint(s) — query parameters |
| Rate Limiting | `docs/spec/06-RATE-LIMITING.md` | Test case(s) — rate limit tests |
| API Error Contracts | `docs/spec/06-API-ERROR-CONTRACTS.md` | Test case(s) — contract tests |
| Testing Strategy | `docs/spec/06-TESTING-STRATEGY.md` | Test case(s) — full test matrix |
| Alembic Migrations | `alembic/versions/` | DB table(s) — migration scripts |

**Wave 0.7 Deliverables Traceability:**

| Deliverable | Path | Populates Columns |
|-------------|------|-------------------|
| UI/UX Design Spec | `docs/spec/07-UI-UX-DESIGN.md` | Figma screen — all 30 screens (25 MVP + 5 P1) |
| Design System Tokens | Figma Dev Mode export | Figma screen — color, typography, spacing, radius, shadows |
| Component Library | Figma | Figma screen — all core + learning-specific components |
| User Flow Diagrams | Figma | Figma screen — 4 journeys (A-D) |
| Responsive Designs | Figma | Figma screen — 4 breakpoints per screen |
| Accessibility Annotations | Figma | Figma screen — focus order, ARIA, contrast |
| Jira Story Links | Figma Dev Mode + Jira | Jira story — per ADR-011 requirement |
| **Stitch Dashboard export** | `docs/ui-reference/stitch-dashboard/` | Stitch export path — exploration; promotion pending |

**Wave 0.8 Deliverables Traceability:**

| Deliverable | Path | Populates Columns |
|-------------|------|-------------------|
| Business Planning & Compliance Spec | `docs/spec/08-BUSINESS-PLANNING-COMPLIANCE.md` | Jira story — pricing, legal, infra, security |
| Pricing Validation Plan | §1.1 | Jira story — WTP survey, price decision |
| Payment Provider Decision | §2 | API endpoint(s) — Razorpay webhooks, PaymentPort |
| DPDP/GDPR Compliance Matrix | §3.2 | DB table(s) — consent_records, audit_logs, deletion_certificates |
| AWS Region & Sizing | §4 | Jira story — Terraform workspaces, cost model |
| Security & Compliance Posture | §5 | Test case(s) — vulnerability scanning, incident response |
| Legal Checklist | §6 | Jira story — ToS, Privacy Policy, DPA, CERT-In |
| Data Subject Rights API | §3.4 | API endpoint(s) — export, delete, grievance |

**Wave 0.9 Deliverables Traceability:**

| Deliverable | Path | Populates Columns |
|-------------|------|-------------------|
| Test Strategy & Launch Readiness Spec | `docs/spec/09-TEST-STRATEGY-LAUNCH-READINESS.md` | Test case(s) — full test pyramid, golden evals, runbooks |
| Golden Retrieval Evaluation | §2.1 | Test case(s) — recall@10 baseline, regression gate |
| Golden FSRS Evaluation | §2.2 | Test case(s) — reference implementation match |
| Golden Scheduling Evaluation | §2.3 | Test case(s) — constraint satisfaction baseline |
| Load Test Scenarios | §3 | Test case(s) — k6 baseline/stress/spike, DB concurrency |
| Runbooks | §4 | Test case(s) — deployment, 5 incident types, 3 DB ops |
| Deployment Checklists | §5 | Test case(s) — pre-launch, launch day, post-launch |
| CI/CD Pipeline Validation | §6 | Test case(s) — quality gates, pipeline stages |
| Observability Dashboards | §7 | Test case(s) — 9 dashboards, alerting rules |
| Launch Readiness Sign-Off | §8 | Jira story — sign-off matrix, go/no-go criteria |

**Wave 0.10 Deliverables Traceability:**

| Deliverable | Path | Populates Columns |
|-------------|------|-------------------|
| Phase 0 Exit Review Spec | `docs/spec/10-PHASE0-EXIT-REVIEW.md` | Jira story — architecture sign-off, Phase 1 plan, team, budget |
| Architecture Sign-Off | §2 | Jira story — ADR compliance, decision log, invariants |
| Phase 1 Sprint Plan | §3 | Jira story — S1–S5 stories, capacity, dependencies |
| Team Assignments | §4 | Jira story — roles, hiring timeline, allocations |
| Budget Approval | §5 | Jira story — personnel, infrastructure, contingency |
| Exit Criteria | §6 | Jira story — Definition of Done for Phase 0 |
| Success Metrics | §7 | Test case(s) — KPIs, velocity, quality, performance |
| Sign-Off Matrix | §9 | Jira story — 8-role sign-off, Phase 1 charter |

## Four-track UI design traceability · LEARNFLOW-17 Phase 1

These eight rows supersede the older M3 screen snapshots below. [PRD §4](../spec/01-LEARNFLOW-PRD.md) IDs describe related requirements, not full acceptance. P2 web import and free recall references identify existing behavior only. All routes use `/api/v1` and GET unless stated. All views share POST `/auth/login` and GET `/auth/me`. The sidebar may also read `/memory/cards/due`.

[ADR-011 promotion evidence](../ui-reference/stitch-dashboard/figma-promotion-evidence.md) records the Dashboard HTML at `451cd84:docs/ui-reference/stitch-dashboard/learnflow_ai_main_dashboard/code.html`. The current directory supplies the design system. Reuse means there is no independent Stitch export. All Figma IDs await user approval. [Contract audit](../reviews/m3-ollama-provider-package/10-UI-SCREEN-STATUS.md) records the optional unmounted recall and history probes. Only the mounted paths appear below. Scenario names refer to [tests/e2e/m3-live](../../tests/e2e/m3-live/README.md).

| Screen ID or story | Screen | PRD FR-IDs | Stitch export path | Stitch status | Figma frame ID | API endpoints | UI status | Playwright scenario |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| DASH-01..10 | Dashboard | FR-LA-1, FR-LA-4, FR-SC-5, FR-MC-4 | `docs/ui-reference/stitch-dashboard/` | Exploration | PENDING | /auth/me, /sources?limit=5, /plans/today, /analytics/dashboard, /memory/cards/due, /memory/reviews/stats, /memory/mastery/weak?limit=5 | API-wired | `dashboard.cjs` |
| TL-01..03 | Today's Learning | FR-SC-4, FR-SC-5, FR-MC-4 | `docs/ui-reference/stitch-dashboard/` | Pattern reuse | PENDING | /sessions/active-topic, /sources, POST /sessions/start-topic, /plans/today, /recommendations, /memory/cards/due, POST /plans/sessions, PATCH /plans/items/{id} | API-wired | `todays-learning.cjs` |
| KB-01..05 | Knowledge Bank | FR-KB-1, FR-KB-4, FR-KB-5, FR-KB-9 (existing web form), FR-KE-1..2 | `docs/ui-reference/stitch-dashboard/` | Pattern reuse | PENDING | GET and POST /sources, POST /sources/{id}/retry, /sources/{id}/status, /sources/{id}/notes, /sources/{id}/concepts | API-wired | `knowledge-bank.cjs` |
| KE-01..05 | Notes / Concepts | FR-KE-1..4 | `docs/ui-reference/stitch-dashboard/` | Pattern reuse | PENDING | /notes, /sources/{id}/notes, PATCH /notes/{id}, /notes/{id}/versions, POST /notes/{id}/restore, /concepts, /sources/{id}/concepts, /concepts/{id}/mastery, /concepts/{id}/sources | API-wired | `notes-concepts.cjs` |
| MC-01..05 | Memory Vault | FR-MC-1, FR-MC-4..5, FR-LA-2 | `docs/ui-reference/stitch-dashboard/` | Pattern reuse | PENDING | /memory/cards, /concepts, /memory/mastery/weak, /concepts/{id}/mastery, /memory/reviews | API-wired | `memory-vault.cjs` |
| LEARNFLOW-26 | Active Recall Coach | FR-MC-2, FR-MC-5, FR-MC-6 (deterministic subset) | `docs/ui-reference/stitch-dashboard/` | Pattern reuse | PENDING | /memory/cards/due, POST /exercises/free-recall/evaluate | API-wired | `active-recall.cjs` |
| SR-01..04 | Smart Revision | FR-MC-2..4 | `docs/ui-reference/stitch-dashboard/` | Pattern reuse | PENDING | /memory/cards/due, POST /memory/cards/{id}/review | API-wired | `smart-revision.cjs` |
| LA-01..04 | Analytics / History | FR-LA-1..2, FR-LA-4, FR-MC-5 | `docs/ui-reference/stitch-dashboard/` | Pattern reuse | PENDING | /analytics/memory/cards/stats, /analytics/mastery-summary, /memory/mastery/weak, /analytics/recall-trends, /analytics/sessions/history, /analytics/streaks | API-wired | `analytics-history.cjs` |

### Other design planning rows

| Screen ID | Screen name | FR-IDs | Stitch export | Stitch status | Figma Frame ID | Figma status | Jira design ticket | Jira impl ticket | Codex status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SC-01..05 | Study Planner | FR-SC-1..7 | *(pending)* | Not started | *(pending)* | — | *(pending)* | *(pending)* | Not started |
| AUTH-01..06 | Auth & Onboarding | FR-PL-1..3 | *(pending)* | Not started | *(pending)* | — | *(pending)* | *(pending)* | Not started |
| PL-01..06 | Settings & Profile | FR-PL-4..9 | *(pending)* | Not started | *(pending)* | — | *(pending)* | *(pending)* | Not started |

Stitch status values: `Not started` → `Exploration` → `Review` → `Figma-promoted` → `Figma-approved`
Codex status values: `Not started` → `Mock-build` → `API-wired` → `Screenshot-verified` → `Complete`

## M3 Live Acceptance — screen & API traceability additions (2026-12-31)

| Chain item | Value |
| --- | --- |
| Milestone ticket | LEARNFLOW-17 (In Progress) — parent LEARNFLOW-3 |
| Supersession | LEARNFLOW-24 → Done, superseded by LEARNFLOW-26 (Done) |
| Backend PR | #30 fix/m3-functional-blockers @ d4ec6a5 |
| UI PR | #31 fix/m3-ui-api-integration @ 973dc95 |
| Evidence PR | #32 test/m3-live-acceptance @ 2189794 |
| Dashboard screen | Stitch export: docs/ui-reference/stitch-dashboard/learnflow_ai_main_dashboard · Figma frame: pending promotion (ADR-011) · UI: streamlit_app dashboard components (PR #31 hardening) |
| Active Recall Coach | Stitch export: pending (reuses Today's Learning pattern per ADR-011 exception) · Figma: pending · UI: streamlit_app/app_pages/active_recall*.py · API: POST /api/v1/exercises/free-recall/evaluate · DB: exercise_attempts, review_logs, concept_mastery_snapshots · Tests: tests/unit/api/test_recall_scoring.py, tests/unit/streamlit_app/test_recall.py |
| Learning History | UI: streamlit_app/app_pages/learning_history.py · API: GET /api/v1/analytics/sessions/history · DB: focus_sessions, review_logs · Tests: tests/unit/streamlit_app/test_history.py |
| Memory Analytics | UI: streamlit_app/app_pages/memory_analytics.py · API: GET /api/v1/analytics/recall-trends · DB: memory_cards, concept_mastery_snapshots · Tests: tests/unit/streamlit_app/test_analytics.py |
| Profile & Settings | UI: streamlit_app/app_pages/profile_settings.py · API: GET/PATCH /api/v1/auth/me · DB: users (full_name, timezone, locale, weekly_time_budget_minutes, learning_goals, interests, preferred_depth) · Tests: tests/unit/m3/test_auth_fixes.py, tests/unit/streamlit_app/test_profile.py |
| Subscription & Billing (dev mode) | UI: streamlit_app/app_pages/subscription_billing.py · API: GET /api/v1/auth/me/limits (501 path recorded) · Tests: tests/unit/streamlit_app/test_billing.py |
| FSRS scheduling | API: POST /api/v1/memory/cards/{id}/review · DB: memory_cards.fsrs_* + fsrs_scheduled_days (migration 015) · Tests: tests/unit/m3/test_m3_acceptance.py (rating/lapse/null-vs-zero/cross-topic) |
| RLS tenant isolation | DB: migration 010 (inline rls_safe_user_id() policies; users keyed on id) · Tests: cross-tenant 404 cases in tests/unit/m3 and live evidence |

## M3 Final Unblock Pass � traceability additions (2027-01-01)
| Item | Value |
| --- | --- |
| Milestone ticket | LEARNFLOW-17 (In Progress until integrated live acceptance passes) |
| Backend branch/PR | `feat/m3-final-unblock-backend` � PR #34 � worker dependency pins + both worker image rebuilds, exact-JSON source-status matching with tenant filtering, `/users/me` alias (MEDIUM-4), due-queue future-card filter fix, retry idempotency + LearnFlowError fix, live retry/dead-letter evidence, Alembic graph proof with OD-6 migration 013 left unapplied by this pass |
| UI branch/PR | `feat/m3-final-unblock-ui` � PR #35 � Smart Revision registration restore (f4faf7e), live API connectivity fixes, fixture-free authenticated Playwright (9/9 checks), 24 populated screenshots at 1440/768/375 |
| UI evidence | `.agents/tasks/m3-final-unblock-ui/{report.md, playwright.log, requests.log, persistence.log, verification.log, screenshots/}` |
| Backend evidence | `acceptance-evidence/m3-final-unblock/` (this pass) and `acceptance-evidence/prior-wave/` (provenance-labeled prior-wave outputs) |
| Consolidated report | `docs/reports/m3-final-unblock-evidence.md` |
| Design review (Track B) | `docs/reviews/m3-final-unblock/stitch-consistency-review.md` � Figma promotion remains pending per ADR-011 gate; no new design features introduced |
| Prior merged PRs | #30 (backend closure), #31 (UI/API integration), #32 (acceptance evidence package) |
| Merge gates | PRs #34/#35 open; merging, OD-6 shared-DB application, and deployment require explicit user approval |

## M3 Ollama/Gemini Provider Acceptance Pass — traceability additions (2027-01-01/02)

| Item | Value |
| --- | --- |
| Milestone ticket | LEARNFLOW-17 (In Progress; live-generation acceptance skipped by user decision, HIGH-U8 open) |
| Scoping ticket | LEARNFLOW-32 (In Progress; implementation + regression coverage landed, live re-verification pending) |
| Branch / PR | `feat/m3-ollama-gemini-provider` — PR #36 — tip `103b312` (base develop `ebd8fa5` incl. merged PRs #34/#35) |
| Provider strategy | `LLM_PROVIDER`/`EMBEDDING_PROVIDER` independent selectors; Ollama default generation (`qwen2.5:3b`) + embeddings (`nomic-embed-text`, 768-dim); optional Gemini behind `GEMINI_ENABLED` with `ConfigurationError` no-fallback path; OpenAI optional/preserved — `src/shared/config.py`, `src/infrastructure/ai/model_gateway.py`, skills `generate_notes`/`generate_concepts`/`embed_text`, workers `ai_worker.py`/`ingest_worker.py`, `.env.example` |
| Embedding compatibility | Additive migration `20270101_017_add_ollama_embedding_version` (embedding-version identity); verified on disposable DB only (single head, `alembic_version`=head, 768/1536 rows present); dev DB confirmed untouched at `016`; live `ingest_embed` dead-lettered on `expected 1536 dimensions, not 768` — dimension/re-embedding decision is an explicit approval gate |
| LEARNFLOW-32 scoping | `ReviewLogRepository.get_review_stats(user_id, topic_id=None)` + `GET /memory/reviews/stats?topic_id=` — global aggregation preserved; tests: `tests/unit/api/test_memory_card_stats.py`, `tests/unit/test_today_routes.py` |
| Worker reconciliation | Tenant-scoped `get_db_session_for_user` per-job sessions in ingest/AI workers (job claiming kept on global session) — commits `9f76d98`, `2232735`, `a8ca6c3` |
| Validation evidence | Backend unit 428 / cross-tenant 45 / Streamlit 246 / FSRS 19 all exit 0; ruff check+format clean — `acceptance-evidence/m3-ollama-provider/` mirrors and `.agents/tasks/m3-ollama-backend/{05b-alembic-017.txt, 06-validation.log, 07-startup-nokeys.log}` |
| Startup-without-cloud-keys | PASS: empty OpenAI/Gemini keys under Ollama; provider resolution incl. live 768-dim embedding + generation smoke; Gemini disabled; unconfigured provider fails loudly with no fallback — `07-startup-nokeys.log` |
| Live E2E | PARTIAL/BLOCKED: authenticated upload + source persistence + embedding-version stamping PASS; `ingest_extract` completed once post-rebuild (1 chunk row); `ingest_embed` BLOCKED (dimension conflict); `generate_notes` BLOCKED (tenant-scoped source lookup defect in AI worker — follow-up fix); remaining generation stages NOT RUN (user skip) — `08-live-e2e-partial.txt` |
| Poison / dead-letter rerun | BLOCKED (no fresh authenticated upload in skip window; worker idled with no queued jobs); historical attempt=3 dead_letter + source→failed rows re-cited; idempotency PASS (no duplicate chunk/embed rows) — `09-poison-dlq.txt`, commit `103b312` |
| Live-stack reproducibility | `docker-compose.ollama.yml` + `env.ollama.example` (sanitized, empty cloud keys) committed as evidence (`a31acc7`) |
| Design/Track B | Unchanged this pass: screens ship under the recorded ADR-011 pattern-reuse exception; Figma promotion gate remains pending (MEDIUM-B2) |
| Merge gates | PR #36 open (user approval required); OD-6/shared-DB migration acknowledgement (LEARNFLOW-31); embedding dimension/re-embedding decision; Figma promotion approval; optional Gemini key authorization; M3/LEARNFLOW-17 closure after live chain passes |
