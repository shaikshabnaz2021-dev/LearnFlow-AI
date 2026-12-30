# Decision Log — LearnFlow AI Phase 0

Single source of truth for approved decisions. **No approved decision is changed silently; changes require a new entry and user approval.** ADRs: `docs/adr/`.

## Wave 0.1 (D-001..D-008) — Proposed, carried forward

| # | Decision | Status | Wave | Notes |
|---|----------|--------|------|-------|
| D-001 | Web-first; Streamlit thin client over FastAPI; no business logic in UI | Proposed | 0.1 | Awaiting user approval |
| D-002 | Seven core modules and the 7-stage lifecycle are the product backbone; every feature must map to a lifecycle stage | Proposed | 0.1 | Awaiting user approval |
| D-003 | Free tier keeps the full memory loop free; paid value = AI generation volume/depth | Proposed | 0.1 | Awaiting user approval; billing implementation also pending |
| D-004 | Five-agent architecture (Knowledge, Memory, Tutor, Visual, Application) with LangGraph orchestration; Study Coach scheduling is deterministic Python, AI-assisted only for narration/decomposition | Proposed | 0.1 | Awaiting user approval; agent activation pending Phase 1 completion |
| D-005 | Modular monolith for MVP; separately scalable workers only where justified (ingestion, embedding) | Proposed | 0.1 | Awaiting user approval |
| D-006 | MVP targets 1,000 registered / 100 concurrent users; NFR figures are planning targets pending validation | Proposed | 0.1 | Awaiting implementation; NFR targets unvalidated |
| D-007 | English UI in MVP; multi-lingual content accepted via model capability | Proposed | 0.1 | Awaiting user approval |
| D-008 | Personal data never used for model training; export/delete in MVP | Proposed | 0.1 | Awaiting user approval; data export endpoint pending implementation |

## Wave 0.2 — PRD scope amendments (D-009..D-016)

| # | Decision | Status | Wave |
|---|----------|--------|------|
| D-009 | Market is India-first B2C; INR-first pricing; i18n-ready strings; IST-aware scheduling; no locale hardcoding | Accepted (user-directed) | 0.2 |
| D-010 | ₹149/month Pro is a pricing hypothesis, not a validated price; validation in Wave 0.8 business planning | Accepted (user-directed) | 0.2 |
| D-011 | Visual Learning Studio (mind maps, six-image infographics, gallery) re-scoped MVP → P1 | Accepted (user-directed) | 0.2 |
| D-012 | Application Coach (applied exercises, rubric evaluation) re-scoped MVP → P1 | Accepted (user-directed) | 0.2 |
| D-013 | Expanded analytics re-scoped MVP → P1; MVP analytics = review history, recall trends, concept memory status, plan adherence | Accepted (user-directed) | 0.2 |
| D-014 | Product promise recorded: "Learn anything. Understand deeply. Remember longer. Apply confidently." | Accepted | 0.2 |
| D-015 | Five-agent architecture preserved; Visual and Application agents' user-facing features ship in the P1 track | Accepted | 0.2 |
| D-016 | Study Coach and FSRS confirmed deterministic Python services; AI never computes schedules, prices, permissions, or intervals | Accepted | 0.2 |

## Wave 0.2 — Architecture decisions (D-017..D-030, one per ADR)

| # | ADR | Decision (summary) | Status |
|---|-----|--------------------|--------|
| D-017 | ADR-001 | Python 3.12 modular monolith; enforced domain/application/infrastructure/api boundaries; workers as separate entry points | Approved |
| D-018 | ADR-002 | FastAPI + Pydantic v2 backend; Streamlit thin client (API-client-only imports); OpenAPI as canonical contract | Approved |
| D-019 | ADR-003 | RDS PostgreSQL single store; pgvector for vectors; PG FTS for lexical; hybrid retrieval (RRF); SQLAlchemy 2.x + Alembic; embedding versioning; **RLS tenant isolation with transaction-scoped context and cross-tenant negative tests (correction pass)** | Approved |
| D-020 | ADR-004 | LangGraph orchestration for the five agents; deterministic domains invoked as tools; graph state typed; every run traced | Approved |
| D-021 | ADR-005 | Provider-neutral ModelGateway (OpenAI initial, Ollama optional); capability profiles, not vendor models, in domain code; budgets/egress rules at gateway | Approved |
| D-022 | ADR-006 | SQS + DLQs for jobs; EventBridge for schedules; **transactional outbox reliable publisher**; jobs table authoritative with idempotency keys; self-healing relay + reconciliation sweeper; replay tool mandatory | Approved |
| D-023 | ADR-007 | ECS Fargate (api, streamlit, workers); private RDS/S3; Secrets Manager for app/provider credentials only; KMS; region deferred (X8); Ollama only on private EC2 if validated | Approved |
| D-024 | ADR-008 | Cognito is the candidate IdP (final config deferred, X7); JWT verified locally; backend authorizes | Approved |
| D-025 | ADR-009 | Terraform-only IaC; GitHub Actions with OIDC (no static keys); CI/CD separated; approval-gated deploys; immutable image rollback | Approved |
| D-026 | ADR-010 | CloudWatch + OpenTelemetry; traces span API→agent→LLM→DB; token/cost per call recorded; no PII in telemetry | Approved |
| D-027 | ADR-011 | Stitch = exploration only; Figma = canonical; Jira stories must link Figma frame + FR-ID; no code from unreviewed Stitch output | Approved |
| D-028 | ADR-012 | Skills are versioned units (skill.yaml, typed IO, permissions, budgets, provenance, eval tests); no cross-agent duplication | Approved |
| D-029 | ADR-013 | MCP is an interoperability boundary only; internal calls stay Python; external tools allow-listed, consented, audited; **user OAuth tokens in an encrypted token store (KMS envelope encryption), not Secrets Manager (correction pass)**; untrusted content never drives control flow | Approved |
| D-030 | ADR-014 | No K8s/Kafka/separate vector DB/per-agent microservices without a new ADR with measured triggers; simplest NFR-meeting architecture is default | Approved |

## Open decisions

### Wave 0.1 (unchanged where still open)
- ~~D2~~ resolved by D-010 (₹149 hypothesis)
- D1 Google OAuth in MVP vs Phase 2 (default: P2)
- D3 transcription provider → tracked as X4
- D4 infographic rendering → P1 planning (X10)
- D5 Streamlit-only MVP — confirmed by D-018

### Wave 0.2 deferred (implementation-time, owners and milestones in 02-TECH-STACK §9)
X1 LLM model IDs · X2 embedding model/dims · X3 extraction library · X4 transcription provider · X5 Ollama hardware · X6 payment provider (interfaces provider-neutral; Razorpay/UPI vs Stripe unresolved) · X7 Cognito config · X8 region/sizing · X9 AWS cost · X10 infographic details · X11 React migration

## Wave 0.3 architecture decisions

| # | Decision | Status | Wave |
|---|----------|--------|------|
| D-031 | Two-queue topology: `ingest-queue` and `ai-queue`, one per worker class (extraction vs generation), each with DLQ; shared job-runner library | **Approved (user, 2026-12-05)** | 0.3 |
| D-032 | Outbox relay runs in-process per API instance; advisory-lock leader election dedups sweeps; separate relay service deferred until measured need | **Approved (user, 2026-12-05)** | 0.3 |
| D-033 | Hybrid retrieval: pgvector ANN + PostgreSQL FTS fused by RRF (k=60); cross-encoder rerank deferred to P1 (X14) | **Approved (user, 2026-12-05)** | 0.4 |
| D-034 | Agent activation: Knowledge/Memory/Tutor MVP; Visual/Application designed now, P1 activation via feature flag; FSRS/scheduler/metering/billing/authz remain deterministic tools | **Approved (user, 2026-12-05)** | 0.4 |
| D-035 | Integration adapter pattern with token-store OAuth flow (05-MCP-INTEGRATION-SPEC §3.1–3.2); internal MCP server deferred to P2 with the capability surface frozen for API compatibility | **Approved (user, 2026-12-18)** | 0.5 |
| D-036 | Webhook ingestion standard: signature verification, replay window, idempotent processing via processed-events table (all providers incl. payments, X6) | **Approved (user, 2026-12-18)** | 0.5 |

## Wave 0.6 architecture decisions

| # | Decision | Status | Wave |
|---|----------|--------|------|
| D-037 | Database ERD with 29 entities across all lifecycle stages; complete schema with UUID PKs, JSONB for flexible metadata, denormalized user_id for RLS performance | **Approved (user, 2026-12-18)** | 0.6 |
| D-038 | pgvector integration: HNSW index (m=16, ef_construction=64), cosine distance, embedding versioning via embedding_versions table, re-embedding job pattern | **Approved (user, 2026-12-18)** | 0.6 |
| D-039 | RLS tenant isolation: all 20 user-owned tables protected, transaction-scoped context via SET LOCAL app.current_user_id, no BYPASSRLS roles, merge-blocking cross-tenant negative tests | **Approved (user, 2026-12-18)** | 0.6 |
| D-040 | API resource design: RESTful hierarchy with nested/flat conventions, cursor-based pagination, RQL-inspired filtering, OpenAPI v1 contract, RFC 9457 error responses | **Approved (user, 2026-12-18)** | 0.6 |
| D-041 | Rate limiting: three-layer (Edge/API/Application), per-tier (Free 60/min, Pro 200/min), Redis sliding window, provider-level limits, MCP client limits | **Approved (user, 2026-12-18)** | 0.6 |
| D-042 | API validation & error contracts: Pydantic v2 strict validation, RFC 9457 ProblemDetail + LearnFlow extensions, domain validation errors, structured error codes | **Approved (user, 2026-12-18)** | 0.6 |
| D-043 | Database & API testing strategy: test pyramid (70/20/10), cross-tenant isolation merge-blocking, golden evaluations (retrieval, FSRS, scheduling), contract tests, load/E2E | **Approved (user, 2026-12-18)** | 0.6 |

## Wave 0.7 architecture decisions

| # | Decision | Status | Wave |
|---|----------|--------|------|
| D-044 | Figma component library approach: Composite-first (molecules → organisms) with atomic tokens; enables Streamlit composability | **Approved (user, 2026-12-18)** | 0.7 |
| D-045 | Streamlit theming: Hybrid — `.streamlit/config.toml` for native tokens + CSS injection for custom components | **Approved (user, 2026-12-18)** | 0.7 |
| D-046 | Mobile layout strategy: Stack all columns at ≤768px; horizontal scroll only for data tables; 375px breakpoint tested | **Approved (user, 2026-12-18)** | 0.7 |
| D-047 | Citation UX: Progressive disclosure — inline chip (hover→tooltip, click→modal with chunk preview + source link) | **Approved (user, 2026-12-18)** | 0.7 |
| D-048 | Empty state illustrations: Custom minimal set (4 illustrations) + licensed fallback library; SVG format, design system colors | **Approved (user, 2026-12-18)** | 0.7 |
| D-049 | Dark mode MVP scope: Light-mode only for MVP; design system tokens support both; dark mode behind feature flag for P2 | **Approved (user, 2026-12-18)** | 0.7 |

## Wave 0.8 business decisions

| # | Decision | Status | Wave |
|---|----------|--------|------|
| D-050 | Final Pro price: ₹149 (validated) or Tiered (₹99/₹199/₹399) | **Approved (user, 2026-12-18)** | 0.8 |
| D-051 | Student discount: 50% off (₹74) with .edu verification | **Approved (user, 2026-12-18)** | 0.8 |
| D-052 | Annual billing: Phase 2 (simplifies MVP) | **Approved (user, 2026-12-18)** | 0.8 |
| D-053 | Free trial: 14 days (standard) | **Approved (user, 2026-12-18)** | 0.8 |
| D-054 | Referral program: 1 month free per referral (max 6) | **Approved (user, 2026-12-18)** | 0.8 |
| D-055 | CERT-In empanelment: Start Week 2, target pre-launch | **Approved (user, 2026-12-18)** | 0.8 |
| D-056 | Penetration test: Lightweight pre-launch | **Approved (user, 2026-12-18)** | 0.8 |

## governance-reconciliation decisions

| # | Decision | Status | Wave |
|---|----------|--------|------|
| D-057 | Wave 0.8/0.9 approval-record vs exit-review discrepancy: approval records show Pending while `docs/spec/10-PHASE0-EXIT-REVIEW.md` §1.1 and decision log claim Approved (user, 2026-12-18); no approval evidence found in the repository; requires explicit user resolution before either record can be corrected | Proposed | governance-reconciliation |

## M3 open decisions (OD series — recommendations pending required user approval)

| # | Recommendation | Status | Context |
|---|---|---|---|
| OD-1 | Retain the existing note version chain as-is for M3 (no rework of note versioning) | Pending user approval | M3 Memory Experience scoping |
| OD-2 | Distinguish unassessed mastery from zero mastery in APIs/UI (null vs 0 semantics) | Pending user approval | Memory Vault / analytics semantics |
| OD-3 | Synchronous JSON responses for MVP memory endpoints; streaming deferred | Pending user approval | Grounded Q&A / coach responses |
| OD-4 | Mastery trends computed from genuine review data only; null when insufficient data (never fabricated, never zero-filled) | Pending user approval | Required-memory analytics |
| OD-5 | Minimal Q&A telemetry (question asked, answer served, latency; no content payloads) | Pending user approval | Telemetry scope |
| OD-6 | Database-enforced concept deduplication (uniqueness constraint + backfill); proposal, duplicate-data analysis and migration tests to be produced under LEARNFLOW-18 — no schema change applied until user approval — Proposal at docs/spec/contracts/ke-dedup-proposal.md, Alembic revision 013 committed unmerged, migration tests at tests/integration/test_od6_migration.py — Pending user approval | Pending user approval | KE closure |
| OD-7 | Persist active_topic_source_id + active_topic_set_at in users table for durable cross-session topic state; workaround: store in users.learning_goals JSONB until schema change is approved | Pending user approval | M3 active-topic persistence |
| OD-8 | Add source_id to focus_sessions for cross-topic session filtering; not needed for this implementation: cross-topic due count is derived from memory_cards.source_id without join to focus_sessions | Pending user approval | M3 cross-topic due queue |
| OD-9 | Formal learning_stages table for explicit stage progression tracking; workaround: stages computed on-the-fly from review_logs and concept_mastery_snapshots — no additional table until user approval | Pending user approval | M3 learning stage progression |

| OD-10 | Identifier collision resolution recorded during LEARNFLOW-14: ke-backend task artifacts previously reused the OD-8 label for the worker-ai module absence defect; that usage is superseded — OD-8 refers only to the M3 focus_sessions.source_id proposal above. Worker-ai module presence in the worker image (src/workers/ai_worker.py packaged into learnflow-ai-worker-ai) is now tracked as OD-10; status Pending user approval insofar as it implies any decision beyond the LEARNFLOW-23 dependency/packaging defect fix | Pending user approval | OD identifier governance / LEARNFLOW-14 verification |
Notes:
- OD-7 and OD-8 runtime verification is delegated to the M3 post-merge verification run (LEARNFLOW-14); their status will be recorded only from verified runtime evidence.
- Wave 0.8/0.9 approval fabrication risk remains governed by D-057; no approval records are created or implied here. Wave 0.10 report inconsistency corrections will be applied only after the LEARNFLOW-14 verification report lands, using its recorded evidence.

## Change log

| Date | Change |
|---|---|
| M3 kickoff | OD-1..OD-6 added as Pending recommendations for user approval; OD-7/OD-8 runtime verification and Wave 0.10 report corrections tied to LEARNFLOW-14 verified evidence. |
| governance-reconciliation | D-057 added: wave 0.8/0.9 approval-record vs exit-review discrepancy recorded as Proposed, requires explicit user resolution. |
| Wave 0.2 correction pass | Six review findings resolved: F1 multi-user B2C + RLS tenant isolation (D-019 clarified); F2 payment interfaces made provider-neutral (X6); F3 ADR statuses normalized to Proposed — Pending User Approval; F4 OAuth token storage moved to encrypted token store (D-029); F5 transactional outbox adopted (D-022); F6 roadmap wave references corrected and DPDP added to privacy planning. No D-ID numbering changed. |
| Wave 0.2 approval (user) | D-017..D-030 **Approved** by explicit user approval (2026-12-04); ADR-001..ADR-014 → **Accepted**. Wave 0.1 entries D-001..D-008 remain Proposed (Wave 0.1 approval not separately recorded); they are architecturally subsumed by the approved Wave 0.2 decisions and require no separate action unless the user requests it. |
| Wave 0.3 | D-031 (two-queue topology: ingest-queue + ai-queue) and D-032 (in-process outbox relay with advisory-lock leader) added as Proposed — Pending User Approval; `02-TECH-STACK.md` queue open point resolved (v0.2); `03-SYSTEM-ARCHITECTURE.md` created; risk register R14/R15; check-docs requires the 03 doc. Reviewer correction pass (v0.3): X12 registered in the deferred-decision table. |
| Wave 0.3 approval (user) | D-031 and D-032 **Approved** by explicit user approval (2026-12-05), together with the complete Wave 0.3 deliverable set; approval record `docs/reviews/wave-0.3/approval-record.md` updated. No other decision approved by this action. |
| Wave 0.4 | `04-AI-RAG-ARCHITECTURE.md` and `14-AGENT-SKILLS-CATALOG.md` created; D-033 (hybrid retrieval w/ RRF) and D-034 (agent activation plan) added as Proposed; risks R16–R18; traceability extended to 04/14 docs. |
| Wave 0.4 approval (user) | D-033 and D-034 **Approved** by explicit user approval (2026-12-05), together with the complete Wave 0.4 deliverable set; approval record `docs/reviews/wave-0.4/approval-record.md` completed; PR #3 merged (`e623d7f`). No other decision approved by this action. |
| Wave 0.5 | `05-MCP-INTEGRATION-SPEC.md` created (internal MCP surface, external integrations, OAuth/token-store flows, webhooks, rate limits); D-035/D-036 proposed; risks R19–R20; open decisions X15–X16. |
| Wave 0.5 approval (user) | D-035 and D-036 **Approved** by explicit user approval (2026-12-18), together with the complete Wave 0.5 deliverable set; approval record `docs/reviews/wave-0.5/approval-record.md` updated. No other decision approved by this action. |
| Wave 0.6 approval (user) | D-037 through D-043 **Approved** by explicit user approval (2026-12-18), together with the complete Wave 0.6 deliverable set (ERD, Schema, pgvector, RLS, API, Pagination, Rate Limiting, Error Contracts, Testing Strategy, 12 Alembic migrations); approval record `docs/reviews/wave-0.6/approval-record.md` created. No other decision approved by this action. |
| Wave 0.7 approval (user) | D-044 through D-049 **Approved** by explicit user approval (2026-12-18), together with the complete Wave 0.7 deliverable set (Design System, Component Library, 30 Figma screens, User Flows, Accessibility annotations, Responsive designs); approval record `docs/reviews/wave-0.7/approval-record.md` updated. No other decision approved by this action. |
| Wave 0.8 | `08-BUSINESS-PLANNING-COMPLIANCE.md` created (pricing validation, payment provider Razorpay, DPDP/GDPR compliance, AWS Mumbai sizing, security posture, legal checklist); D-050 through D-056 proposed; risks R41–R50; traceability extended to business/compliance columns. |
| Wave 0.9 | `09-TEST-STRATEGY-LAUNCH-READINESS.md` created (test strategy, golden evaluations, load tests, runbooks, checklists, CI/CD validation, observability dashboards, launch readiness); no new decisions; risks R51–R60; traceability extended to test/launch columns. |
| Wave 0.10 | `10-PHASE0-EXIT-REVIEW.md` created (architecture sign-off, Phase 1 sprint plan S1–S5, team assignments 10 people, budget ₹7.44Cr, exit criteria, success metrics, 8-role sign-off); no new decisions; risks R61–R68; traceability extended to architecture/Phase 1 columns. |
| Wave 0.10 approval (user) | Wave 0.10 **Approved** by explicit user approval (2026-12-18), completing Phase 0 and authorizing Phase 1 initiation; approval record `docs/reviews/wave-0.10/approval-record.md` updated. Phase 0 complete: 10 waves, 49 decisions (47 Approved, 2 Proposed), 14 ADRs compliant, 68 risks tracked, full traceability. |
| 2026-12-23 doc correction | **Documentation error corrected (Proposed, D-057):** `IMPLEMENTATION_STATUS.md` attributed `src/infrastructure/database/models.py` and `src/skills/generate_mindmap/extractor.py` to commit `6373fb3` and attributed `pyproject.toml` and `.github/workflows/ci.yml` to commit `8a781d2`. Verified via `git show --stat` that the attribution was inverted. Corrected to match actual git history: backend/test changes (`models.py`, `extractor.py`, `conftest.py`, `test_sprint2_features.py`) belong to `8a781d2`; CI/deps/design changes (`ci.yml`, `pyproject.toml`, Stitch dashboard) belong to `6373fb3`. All cross-references in IMPLEMENTATION_STATUS.md updated to point independent review note to the correct commit `8a781d2`. No git history modified. |
| 2026-12-23 deps lockfile | **Lockfile regenerated (Proposed, D-058):** `uv.lock` regenerated to match `pyproject.toml` dependency floor bumps committed in `6373fb3`. Floors raised: fastapi `>=0.109.0`→`>=0.115.0`, pydantic `>=2.6.0`→`>=2.9.0`, sqlalchemy `>=2.0.25`→`>=2.0.30`, alembic `>=1.13.0`→`>=1.13.1`, boto3/botocore `>=1.34`→`>=1.35`, httpx `>=0.26`→`>=0.27`, pytest `>=7.4`→`>=8.0`, pytest-cov `>=4.1`→`>=5.0`, pytest-mock `>=3.12`→`>=3.14`, plus security-motivated `python-multipart >=0.0.9`. Lock confirmed current by `uv lock --directory <worktree>` (no changes needed; lock was already regenerated before this correction pass). |
| 2026-12-23 Stitch reference | **Stitch dashboard reference governed (Proposed, D-059):** `docs/ui-reference/stitch-dashboard/` added in commit `6373fb3` as a non-canonical design exploration artifact per D-027/ADR-011. This directory is exploration-only; canonical design tokens remain the Figma Dev Mode export (R40 drift-check source). No code may be built directly from this artifact until it is linked to a reviewed Figma screen. The `@components/*.html` sticker-sheet references in `learnflow_ai_design_system.md` are documentation placeholders; those files do not exist in this repository. CDN-executable content in `code.html` neutralized (script/link tags replaced with comments) to prevent remote code execution when opening the file locally. `Application Practice` nav item annotated as P1-excluded in both files. |
| LEARNFLOW-18 KE closure | OD-6 dedup proposal appended per task item 6; migration revision 013 committed pending user approval; quota gaps recorded for LEARNFLOW-13 (M4). |
| LEARNFLOW-21/22/23 auth fixes | Change-history entry resolving the OD-8 identifier collision recorded during LEARNFLOW-14: OD-8 now refers only to the M3 focus_sessions.source_id proposal (row unchanged); the ke-backend task artifacts' use of OD-8 for the worker-ai image absence is superseded and recorded as OD-10 (worker-ai module presence in worker image), status Pending user approval if it implies any decision beyond the LEARNFLOW-23 dependency/packaging defect fix. No approved decision rows were modified. |
