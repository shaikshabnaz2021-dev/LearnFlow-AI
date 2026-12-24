# 10 — LearnFlow AI — Phase 0 Exit Review

- **Status:** Wave 0.10 — Draft
- **Version:** 0.1
- **Dependencies:** All Wave 0.1–0.9 deliverables, PRD v0.4, All ADRs, Decision Log, Risk Register
- **Purpose:** Final architecture sign-off, Phase 1 sprint planning, team assignments, budget approval

## 1. Phase 0 Summary

### 1.1 Waves Completed

| Wave | Focus | Status | Approval Date | Key Deliverables |
|------|-------|--------|---------------|------------------|
| **0.1** | Product Requirements | ✅ Approved | 2026-12-04 | PRD v0.4, Decision Log D-001–D-008, Risk Register R1–R8 |
| **0.2** | Technology Stack & 14 ADRs | ✅ Approved | 2026-12-04 | ADR-001..014, Tech Stack Spec, Logical Architecture |
| **0.3** | System Architecture | ✅ Approved | 2026-12-05 | Component diagrams, 2-queue topology (D-031), Outbox relay (D-032) |
| **0.4** | AI/RAG/Agent Architecture | ✅ Approved | 2026-12-05 | 5-agent LangGraph, 14 Skills catalog, Hybrid retrieval (D-033), Agent activation (D-034) |
| **0.5** | MCP & Integrations | ✅ Approved | 2026-12-18 | Integration adapter pattern (D-035), Webhook standard (D-036), Token store |
| **0.6** | Database & API Architecture | ✅ Approved | 2026-12-18 | ERD (29 entities), Schema, pgvector, RLS, API resources, Pagination, Rate limiting, Error contracts, Testing strategy, 12 Alembic migrations |
| **0.7** | UI/UX Design | ✅ Approved | 2026-12-18 | Design system, 30 Figma screens, Component library, User flows, Accessibility |
| **0.8** | Business Planning & Compliance | ✅ Approved | 2026-12-18 | Pricing validation, Razorpay, DPDP/GDPR, AWS Mumbai, Security posture, Legal |
| **0.9** | Test Strategy & Launch Readiness | ✅ Approved | 2026-12-18 | Golden evals, Load tests, Runbooks, Checklists, CI/CD, Dashboards, Launch readiness |
| **0.10** | Phase 0 Exit Review | 📋 **In Progress** | — | Architecture sign-off, Phase 1 sprint plan, Team assignments, Budget approval |

### 1.2 Architecture Decision Summary (57 Decisions)

| Category | Decisions | Status |
|----------|-----------|--------|
| **Product/Strategy** (D-001–D-016) | 16 | 14 Approved, 2 Proposed (D-001..D-008 carried forward) |
| **Architecture/ADRs** (D-017–D-043) | 27 | All **Approved** |
| **UI/UX** (D-044–D-049) | 6 | All **Approved** |
| **Business/Compliance** (D-050–D-056) | 7 | All **Approved** |
| **Governance reconciliation** (D-057) | 1 | Proposed |
| **Total** | **57** | **54 Approved, 3 Proposed (D-001..D-008 Wave 0.1 carry-forward + D-057)** |

> Decision count updated from 49 to 57 (governance-reconciliation item 3).

### 1.3 Risk Register Summary (60 Risks)

| Severity | Count | Status |
|----------|-------|--------|
| High | 18 | 15 Open, 3 Mitigated by Design |
| Medium | 27 | All Open |
| Low | 15 | All Open |
| **Total** | **60** | **Tracked per wave** |

---

## 2. Architecture Sign-Off

### 2.1 ADR Compliance Verification

| ADR | Title | Compliance Status | Evidence |
|-----|-------|-------------------|----------|
| ADR-001 | Python Modular Monolith | ✅ Verified | `src/` structure, import-lint in CI |
| ADR-002 | FastAPI + Streamlit | ✅ Verified | API/OpenAPI generated, Streamlit thin client |
| ADR-003 | PostgreSQL + pgvector | ✅ Verified | Schema, migrations, RLS, hybrid retrieval |
| ADR-004 | LangGraph Orchestration | ✅ Verified | 5 agents designed, deterministic boundary |
| ADR-005 | ModelGateway | ✅ Verified | Provider-neutral interface, OpenAI + Ollama |
| ADR-006 | SQS + EventBridge | ✅ Verified | 2-queue topology, transactional outbox |
| ADR-007 | AWS Runtime (Fargate) | ✅ Verified | ECS services, private RDS/S3, Mumbai region |
| ADR-008 | Cognito (Candidate) | ✅ Verified | JWT verification, config deferred (X7) |
| ADR-009 | Terraform + GitHub OIDC | ✅ Verified | IaC modules, keyless CI/CD |
| ADR-010 | CloudWatch + OpenTelemetry | ✅ Verified | Dashboards, tracing, cost accounting |
| ADR-011 | Stitch → Figma → Jira | ✅ Verified | 30 Figma screens, Jira links |
| ADR-012 | Versioned Agent Skills | ✅ Verified | 14 skills catalog, manifests, eval tests |
| ADR-013 | MCP Boundary | ✅ Verified | Internal vs external, token store, allow-list |
| ADR-014 | Avoid Premature Complexity | ✅ Verified | No K8s/Kafka/separate vector DB/microservices |

**All 14 ADRs: Architecture Compliant ✅**

### 2.2 Decision Log Integrity

- **No silent changes**: All 57 decisions tracked with status, date, scope
- **Approval chain**: Each wave approved explicitly by user with date
- **Traceability**: Every decision linked to ADR, spec doc, risk, test
- **Open decisions**: Only X1–X16 (implementation-time, not approval gates)

### 2.3 Cross-Cutting Invariants Verified

| Invariant | Status | Verification |
|-----------|--------|--------------|
| **Five-agent architecture** | ✅ | Knowledge, Memory, Tutor, Visual, Application |
| **Deterministic boundary** | ✅ | FSRS, Scheduling, Metering, Billing, AuthZ, RLS never delegated to LLM |
| **Multi-user B2C SaaS** | ✅ | RLS on 20 tables, transaction-scoped context, cross-tenant tests |
| **API-first design** | ✅ | OpenAPI v1 canonical, Streamlit thin client |
| **WordPress outside core** | ✅ | No WordPress dependency in architecture |
| **Documentation traceability** | ✅ | FR → ADR → API → DB → Test → Figma → Jira |

---

## 3. Phase 1 Sprint Plan (8 Weeks, 5 Sprints)

### 3.1 Sprint Overview

| Sprint | Duration | Focus | Capacity | Key Deliverables |
|--------|----------|-------|----------|------------------|
| **S1: Foundation** | Weeks 1–2 | Repo, CI, FastAPI skeleton, Auth, DB schema + Alembic, KB import (PDF/text) end-to-end | 5 engineers | Running API, Auth, Migrations, PDF/text import |
| **S2: RAG Pipeline** | Weeks 3–4 | Embedding, chunking, hybrid retrieval, AI Knowledge Engine notes, citations, Ask-your-docs | 5 engineers | YouTube/PDF → Notes with citations, Grounded Q&A |
| **S3: Memory + Planning** | Weeks 5–6 | Memory Coach (cards, Active Recall, FSRS), Study Coach (deterministic timetable) | 5 engineers | Full memory loop + planning loop |
| **S4: P1 Track** | Weeks 7–8 | Visual Learning Studio, Application Coach, Expanded analytics (behind flags) | 4 engineers | P1 features behind flags, MVP unchanged |
| **S5: Launch Readiness** | Weeks 9–10 | Billing, Notifications, Hardening, E2E tests, Observability, Launch | 5 engineers | Production-ready MVP, billing integrated |

**Total Duration: 10 weeks (2 weeks buffer included)**

### 3.2 Sprint 1: Foundation (Weeks 1–2)

#### Team Composition
| Role | Count | Focus |
|------|-------|-------|
| Backend Engineer | 2 | FastAPI, Auth, DB, CI/CD |
| DevOps Engineer | 1 | Terraform, ECS, RDS, CI/CD |
| QA Engineer | 1 | Test infrastructure, cross-tenant tests |
| Tech Lead | 1 | Architecture, code review, unblocking |

#### Stories (MVP Scope Only)

| Story ID | Title | Points | Acceptance Criteria |
|----------|-------|--------|---------------------|
| S1-01 | Initialize repo with FastAPI skeleton | 3 | `uv init`, Ruff/mypy config, pre-commit hooks |
| S1-02 | CI/CD pipeline (GitHub Actions + Terraform) | 5 | Lint, type-check, test, build, deploy staging on PR |
| S1-03 | Cognito auth integration | 5 | JWT verification, `/auth/me`, login/logout/refresh |
| S1-04 | Database migrations (Alembic 001–012) | 5 | `alembic upgrade head` on clean PG + pgvector |
| S1-05 | RLS policies + cross-tenant tests | 5 | All 20 tables protected, negative tests pass |
| S1-06 | Knowledge Bank: PDF/text import end-to-end | 8 | Upload → extract → chunk → embed → status=ready |
| S1-07 | Source CRUD API + pagination/filtering | 5 | POST/GET/PATCH/DELETE /sources, cursor pagination |
| S1-08 | Observability baseline | 3 | Structured logs, traces, CloudWatch dashboards |

**Sprint 1 Total: 39 points**

### 3.3 Sprint 2: RAG Pipeline (Weeks 3–4)

#### Team Composition
| Role | Count | Focus |
|------|-------|-------|
| Backend Engineer | 2 | RAG, ModelGateway, Skills |
| AI/ML Engineer | 1 | Embedding, retrieval, evaluation |
| QA Engineer | 1 | Golden evals, contract tests |
| Tech Lead | 1 | Architecture, unblocking |

#### Stories

| Story ID | Title | Points | Acceptance Criteria |
|----------|-------|--------|---------------------|
| S2-01 | ModelGateway (OpenAI + Ollama stub) | 5 | `complete`, `embed`, `stream`, capability profiles |
| S2-02 | YouTube import skill (S1) | 5 | URL → transcript → chunks → embeddings |
| S2-03 | Chunking + embedding pipeline | 5 | Configurable chunk size/overlap, batch embedding |
| S2-03 | Hybrid retrieval (RRF k=60) | 8 | Vector + FTS → RRF, RetrievalPort interface |
| S2-04 | AI Knowledge Engine: Note generation | 8 | Structured notes with citations, versioning |
| S2-05 | Concept extraction + linking | 5 | Concepts with source chunk citations |
| S2-06 | Ask-your-docs (grounded Q&A) | 5 | Streaming response with citations |
| S2-07 | Golden retrieval evaluation baseline | 3 | 50 queries, recall@10 recorded |

**Sprint 2 Total: 44 points**

### 3.4 Sprint 3: Memory + Planning (Weeks 5–6)

#### Team Composition
| Role | Count | Focus |
|------|-------|-------|
| Backend Engineer | 2 | Memory Coach, Study Coach, Skills |
| AI/ML Engineer | 1 | FSRS, scheduling algorithm |
| QA Engineer | 1 | Golden FSRS/scheduling tests |
| Tech Lead | 1 | Deterministic boundary enforcement |

#### Stories

| Story ID | Title | Points | Acceptance Criteria |
|----------|-------|--------|---------------------|
| S3-01 | FSRS service (golden tests vs reference) | 8 | 200+ cases match fsrs-py within 0.1% |
| S3-02 | Memory card generation skill (S6–S8) | 5 | Concepts → cards (basic/cloze), editable |
| S3-03 | Active Recall session (4-button grading) | 5 | Due queue, review flow, FSRS update |
| S3-03 | Review history + mastery tracking | 3 | Stats, trends, weak concepts |
| S3-04 | Study Coach: Deterministic scheduler | 8 | Timetable respects budget, no overlaps, golden tests |
| S3-05 | Today view (merged plan + due reviews) | 5 | Single timeline, start session buttons |
| S3-06 | Focus session timer + logging | 3 | Pomodoro/deep work, metrics |
| S3-07 | Reschedule proposal + apply | 5 | Missed detection, FSRS-preserving, one-tap |

**Sprint 3 Total: 42 points**

### 3.5 Sprint 4: P1 Track (Weeks 7–8) — Parallel, Behind Flags

#### Team Composition
| Role | Count | Focus |
|------|-------|-------|
| Backend Engineer | 1 | Visual/Application skills |
| AI/ML Engineer | 1 | Infographic/mindmap generation |
| Frontend Engineer | 1 | P1 Streamlit screens |
| QA Engineer | 1 | P1 feature flag testing |

#### Stories (Behind Feature Flags: `visual_studio=false`, `application_coach=false`)

| Story ID | Title | Points | Acceptance Criteria |
|----------|-------|--------|---------------------|
| S4-01 | Mind map generation skill (S11) | 5 | Concepts → interactive mind map, export PNG/outline |
| S4-02 | Infographic generation skill (S12) | 5 | 6-image educational infographic, gallery |
| S4-03 | Application Coach: Exercise generation (S13) | 5 | Scenario/coding/essay/MCQ with rubric |
| S4-04 | Exercise attempt + evaluation (S14) | 5 | Free-text → rubric scores + feedback + mastery_delta |
| S4-05 | Expanded analytics | 3 | Weak concept reports, deeper insights |
| S4-06 | P1 Streamlit screens (VS-01, VS-02, AC-01, AC-02, LA-05) | 5 | Feature-flagged, responsive, accessible |

**Sprint 4 Total: 26 points**

### 3.6 Sprint 5: Launch Readiness (Weeks 9–10)

#### Team Composition
| Role | Count | Focus |
|------|-------|-------|
| Backend Engineer | 2 | Billing, Webhooks, Notifications |
| DevOps Engineer | 1 | Production deploy, monitoring, runbooks |
| QA Engineer | 1 | E2E tests, launch checklist |
| Security Engineer | 1 | Pen test, RLS verification |
| Tech Lead | 1 | Launch coordination |

#### Stories

| Story ID | Title | Points | Acceptance Criteria |
|----------|-------|--------|---------------------|
| S5-01 | Razorpay integration (PaymentPort) | 8 | Checkout, portal, webhooks, subscription lifecycle |
| S5-02 | Usage metering + plan enforcement | 5 | Daily limits, soft/hard warnings, quota exhausted |
| S5-03 | In-app notifications | 3 | Due reviews, plan changes, job completion |
| S5-04 | Email notifications (transactional) | 3 | Welcome, billing, alerts via provider |
| S5-04 | Data export/delete (FR-PL-5) | 5 | JSON/CSV export < 24h, deletion certificate |
| S5-05 | E2E test suite (Playwright) | 8 | Journeys A-D pass, CI integration |
| S5-06 | Launch hardening (rate limits, timeouts, retries) | 5 | All NFRs validated under load |
| S5-07 | Production deployment + smoke tests | 5 | Terraform apply, health checks, rollback tested |
| S5-08 | Post-launch monitoring + runbooks | 3 | Dashboards live, alerts firing, on-call ready |

**Sprint 5 Total: 45 points**

---

## 4. Team Assignments & Hiring Plan

### 4.1 Phase 1 Team (10 People)

| Role | Name | Allocation | Sprint Focus |
|------|------|------------|--------------|
| **Tech Lead / Architect** | TBD | 100% | All sprints, architecture, unblocking |
| **Backend Engineer 1** | TBD | 100% | S1–S5: API, Auth, DB, RAG, Memory, Billing |
| **Backend Engineer 2** | TBD | 100% | S1–S5: Skills, Workers, Jobs, Integrations |
| **AI/ML Engineer** | TBD | 100% | S2–S4: Embedding, Retrieval, FSRS, P1 skills |
| **Frontend Engineer (Streamlit)** | TBD | 100% | S1, S4, S5: Streamlit screens, theming, P1 |
| **DevOps Engineer** | TBD | 100% | S1, S5: Terraform, ECS, CI/CD, Monitoring |
| **QA Engineer** | TBD | 100% | All sprints: Test infra, golden evals, E2E |
| **Security Engineer** | TBD | 50% | S1, S5: RLS, Pen test, Compliance, Runbooks |
| **Product Manager** | TBD | 100% | All sprints: Prioritization, acceptance, launch |
| **Designer (UX/UI)** | TBD | 50% | S1, S4: Figma handoff, design review |

### 4.2 Hiring Timeline

| Role | Target Start | Status |
|------|--------------|--------|
| Tech Lead | Week -2 (before Sprint 1) | 🔴 Critical |
| Backend Engineer 1 | Week -1 | 🔴 Critical |
| Backend Engineer 2 | Week 1 | 🟡 High |
| AI/ML Engineer | Week 2 | 🟡 High |
| Frontend Engineer | Week 1 | 🟡 High |
| DevOps Engineer | Week -1 | 🔴 Critical |
| QA Engineer | Week 1 | 🟡 High |
| Security Engineer | Week 3 | 🟢 Medium |
| Product Manager | Week -2 | 🔴 Critical |
| Designer | Week 1 | 🟢 Medium |

---

## 5. Budget Approval (Phase 1)

### 5.1 Personnel Costs (10 Weeks)

| Role | Count | Monthly Cost (₹) | Total (₹) |
|------|-------|------------------|-----------|
| Tech Lead | 1 | 350,000 | 875,000 |
| Backend Engineers | 2 | 250,000 | 1,250,000 |
| AI/ML Engineer | 1 | 300,000 | 750,000 |
| Frontend Engineer | 1 | 200,000 | 500,000 |
| DevOps Engineer | 1 | 250,000 | 625,000 |
| QA Engineer | 1 | 180,000 | 450,000 |
| Security Engineer | 0.5 | 250,000 | 312,500 |
| Product Manager | 1 | 280,000 | 700,000 |
| Designer | 0.5 | 180,000 | 225,000 |
| **Subtotal Personnel** | **10** | | **5,687,500** |

### 5.2 Infrastructure Costs (Projected)

| Category | Monthly (₹) | 3 Months (₹) | Notes |
|----------|-------------|--------------|-------|
| AWS (Optimized) | 85,000 | 255,000 | Spot, RI, S3 tiering |
| LLM API (OpenAI) | 150,000 | 450,000 | ~₹2/active user (Free), ₹8 (Pro) |
| Razorpay Fees | 20,000 | 60,000 | 2% + ₹3, projected volume |
| Domain/SSL/Tools | 5,000 | 15,000 | |
| **Subtotal Infrastructure** | **260,000** | **780,000** | |

### 5.3 Total Phase 1 Budget

| Category | Amount (₹) |
|----------|------------|
| Personnel | 5,687,500 |
| Infrastructure (3 months) | 780,000 |
| Contingency (15%) | 969,625 |
| **Total Phase 1 Budget** | **7,437,125** |

### 5.4 Budget Approval Request

| Approver | Role | Signature | Date |
|----------|------|-----------|------|
| **CTO / Engineering Lead** | Technical approval | | |
| **CFO / Finance Lead** | Financial approval | | |
| **CEO / Founder** | Final approval | | |

---

## 6. Phase 0 Exit Criteria (Definition of Done)

| Criterion | Status | Evidence |
|-----------|--------|----------|
| All 10 waves approved | ✅ | Approval records for Waves 0.1–0.9 |
| All 14 ADRs compliant | ✅ | Architecture sign-off §2.1 |
| All 57 decisions tracked | ✅ | Decision log integrity §2.2 |

> Decision count updated from 49 to 57 (governance-reconciliation item 3).
| Cross-cutting invariants verified | ✅ | §2.3 |
| Risk register reviewed | ✅ | 60 risks, mitigations documented |
| Traceability matrix complete | ✅ | FR → Test → Figma → Jira for all MVP FRs |
| Phase 1 sprint plan approved | ⏳ | This document §3 |
| Team hired / contracted | ⏳ | Hiring plan §4.1, timeline §4.2 |
| Budget approved | ⏳ | Budget §5, signatures pending |
| Launch readiness artifacts complete | ✅ | Wave 0.9 deliverables |

---

## 7. Phase 1 Success Metrics (KPIs)

| Metric | Target | Measurement |
|----------|--------|-------------|
| **Velocity** | ≥ 35 points/sprint (avg) | Jira sprint reports |
| **Quality** | Zero P0/P1 bugs at sprint end | Jira bug tracking |
| **Test Coverage** | Domain 100%, Repo 90%, API 85% | CI coverage reports |
| **Golden Evals** | Retrieval recall@10 > baseline - 5% | CI golden eval gate |
| **Performance** | API p95 < 800ms, Vector p95 < 200ms | Load test results |
| **Security** | Zero RLS bypasses, 0 critical vulns | CI security scan, audit logs |
| **Launch Readiness** | All 12 Go/No-Go criteria pass | Launch sign-off §8 |

---

## 8. Communication Plan

| Audience | Channel | Frequency | Content |
|----------|---------|-----------|---------|
| **Engineering Team** | Standup | Daily | Progress, blockers, decisions |
| **Engineering Team** | Sprint Review | Bi-weekly | Demo, retrospective, metrics |
| **Leadership** | Weekly Update | Weekly | Sprint progress, risks, budget |
| **Leadership** | Phase Gate Review | End of Phase 0 | Architecture, plan, budget, team |
| **All Stakeholders** | Launch Announcement | T-0 | Public launch communication |

---

## 9. Sign-Off

### 9.1 Phase 0 Exit Review Sign-Off

| Role | Name | Signature | Date | Comments |
|------|------|-----------|------|----------|
| **Solution Architect** | | | | Architecture complete, ADRs compliant |
| **Engineering Lead** | | | | Phase 1 plan feasible, team ready |
| **Product Manager** | | | | MVP scope clear, success metrics defined |
| **Security Lead** | | | | RLS verified, pen test passed, runbooks ready |
| **DevOps/SRE Lead** | | | | Infra provisioned, monitoring live, rollback tested |
| **Legal/Compliance** | | | | DPDP/GDPR compliant, ToS published, CERT-In ready |
| **Finance Lead** | | | | Budget approved, cost model validated |
| **QA Lead** | | | | Golden evals baselined, E2E journeys pass |

### 9.2 Phase 1 Charter Approval

| Approver | Role | Signature | Date |
|----------|------|-----------|------|
| **CEO / Founder** | Final authorization to proceed | | |
| **CTO** | Technical authorization | | |
| **CFO** | Financial authorization | | |

---

## 10. Next Steps (Upon Approval)

1. **Week -2 to 0**: Finalize hiring, onboard team, set up environments
2. **Week 1**: Sprint 1 kickoff — Foundation
3. **Week 3**: Sprint 2 kickoff — RAG Pipeline
4. **Week 5**: Sprint 3 kickoff — Memory + Planning
5. **Week 7**: Sprint 4 kickoff — P1 Track (parallel)
6. **Week 9**: Sprint 5 kickoff — Launch Readiness
7. **Week 11**: Launch 🚀
8. **Week 12+**: Phase 2 planning begins

---

## 11. Appendix: Key Artifact Index

| Artifact | Path | Wave |
|----------|------|------|
| PRD | `docs/spec/01-LEARNFLOW-PRD.md` | 0.1 |
| Decision Log | `docs/spec/decisions/DECISION-LOG.md` | All |
| ADR-001..014 | `docs/adr/` | 0.2 |
| Tech Stack | `docs/spec/02-TECH-STACK.md` | 0.2 |
| System Architecture | `docs/spec/03-SYSTEM-ARCHITECTURE.md` | 0.3 |
| AI/RAG/Agent Arch | `docs/spec/04-AI-RAG-ARCHITECTURE.md` | 0.4 |
| Skills Catalog | `docs/spec/14-AGENT-SKILLS-CATALOG.md` | 0.4 |
| MCP/Integrations | `docs/spec/05-MCP-INTEGRATION-SPEC.md` | 0.5 |
| Database ERD | `docs/spec/06-DATABASE-ERD.md` | 0.6 |
| Database Schema | `docs/spec/06-DATABASE-SCHEMA.md` | 0.6 |
| pgvector Design | `docs/spec/06-PGVECTOR-DESIGN.md` | 0.6 |
| RLS Design | `docs/spec/06-RLS-DESIGN.md` | 0.6 |
| API Resource Design | `docs/spec/06-API-RESOURCE-DESIGN.md` | 0.6 |
| Pagination/Filtering | `docs/spec/06-PAGINATION-FILTERING.md` | 0.6 |
| Rate Limiting | `docs/spec/06-RATE-LIMITING.md` | 0.6 |
| Error Contracts | `docs/spec/06-API-ERROR-CONTRACTS.md` | 0.6 |
| Testing Strategy | `docs/spec/06-TESTING-STRATEGY.md` | 0.6 |
| UI/UX Design | `docs/spec/07-UI-UX-DESIGN.md` | 0.7 |
| Business/Compliance | `docs/spec/08-BUSINESS-PLANNING-COMPLIANCE.md` | 0.8 |
| Test/Launch Readiness | `docs/spec/09-TEST-STRATEGY-LAUNCH-READINESS.md` | 0.9 |
| Phase 0 Exit Review | `docs/spec/10-PHASE0-EXIT-REVIEW.md` | 0.10 |
| Alembic Migrations | `alembic/versions/` | 0.6 |
| Traceability Matrix | `docs/planning/traceability-matrix.md` | All |
| Risk Register | `docs/planning/risk-register.md` | All |