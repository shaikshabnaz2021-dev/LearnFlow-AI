# Risk Register — LearnFlow AI (Phase 0, living document)

Maintained per wave. Severity = Impact × Likelihood (High/Med/Low). Each risk has an owner role and mitigation; closed risks get an outcome note.

| ID | Risk | Impact | Likelihood | Severity | Owner role | Mitigation | Status |
|----|------|--------|------------|----------|------------|------------|--------|
| R1 | YouTube transcript access blocked/changed (ToS/technical) | Core journey broken | Medium | High | AI/ML Architect | Skill-interface abstraction; audio-upload fallback; official-API path where permitted; ToS check in Wave 0.5 | Open |
| R2 | LLM cost overrun on Free tier | Unit economics | Medium | Medium | Cloud/DevOps Architect | Hard metering, routing tiers, per-request cost accounting (NFR-11) | Open |
| R3 | Streamlit UX/accessibility limits | UX debt | Medium | Medium | UX/UI Designer | Thin-client architecture; documented WCAG exceptions; React decision point in Phase 2 | Open |
| R4 | FSRS/scheduling correctness bugs | Trust loss | Low | Medium | QA Engineer | Golden tests vs FSRS reference implementation; deterministic scheduler unit tests | Open |
| R5 | Single-region MVP availability | Outages | Low-Med | Medium | SRE | Backups, RTO/RPO (NFR-12), runbooks | Open |
| R6 | Privacy non-compliance (India DPDP Act 2023, GDPR, CCPA) | Legal | Medium | Medium | Security Engineer | Wave 0.8 compliance spec covering DPDP (consent, notice, data-fiduciary duties, breach notification) alongside GDPR/CCPA; deletion pipeline in MVP (FR-PL-5) | Open |
| R7 | Scope creep in MVP | Timeline slip | High | Medium | PM | MVP scope frozen in PRD §6.1; P2/F items gated to later phases | Open |
| R8 | pgvector/RAG retrieval quality below expectations | Learning quality | Medium | Medium | RAG Engineer | Retrieval evaluation harness in MVP testing strategy (Wave 0.9) | Open |
| R9 | Cognito proves inadequate at Phase 1 auth design (UX or JWT constraints) | Rework of auth layer | Low-Med | Medium | Security Engineer | ADR-008 is explicitly a candidate; alternatives (Auth0/Firebase) pre-evaluated; decision gate X7 in Phase 1 S1 | Open (Wave 0.2) |
| R10 | AWS vendor lock-in constrains future options | Migration cost | High | Low | Solution Architect | Port/adapter seams (RetrievalPort, ModelGateway, storage adapters) keep exit paths open | Open (Wave 0.2) |
| R11 | India-first payment rails (Razorpay/UPI vs Stripe) unresolved | Billing launch blocker | Medium | Medium | PM + Solution Architect | Open decision X6; interfaces are provider-neutral so selection is non-breaking; resolution before Phase 1 S5 | Open |
| R13 | Cross-tenant data leakage in multi-user SaaS (pool/connection misuse, missed RLS context) | Privacy breach / trust loss | High | Low | Security Engineer | RLS on all user-owned tables (no BYPASSRLS), transaction-scoped tenant context (`SET LOCAL`), worker tenant context from job owner, merge-blocking cross-tenant negative tests (ADR-003, PRD §6.1) | Open (mitigated by design; validated by tests) |
| R14 | Outbox relay lag under load delays job pickup (user-visible import delays) | UX degradation | Medium | Low | SRE | Per-instance relay loops; `outbox-relay-lag-check` EventBridge alarm (5-min cadence); relay is self-healing; D-032 | Open (Wave 0.3) |
| R15 | NAT/ALB idle cost dominates tiny MVP bills (region-dependent) | Cost ceiling (NFR-7) | Medium | Medium | Cloud Architect | NAT single-AZ for MVP; alerting on NAT bytes; revisit with measured cost (X9) | Open (Wave 0.3) |
| R16 | Retrieval quality below gate (recall@10 drop) degrades learning quality | Learning quality | High | Medium | RAG Engineer | Golden-set eval in CI; >5-point recall drop blocks merge; X13 chunk tuning; D-033 | Open (Wave 0.4) |
| R17 | LLM cost drift per active user erodes unit economics | Cost (NFR-7/KPI) | Medium | Medium | AI/ML Architect | Per-call cost accounting (ADR-010); per-user daily budgets; profile routing; alert on cost/user KPI breach | Open (Wave 0.4) |
| R18 | Prompt injection via imported content (transcripts, PDFs) manipulates agent behavior | Security / data integrity | High | Medium | Security Engineer | Imported content is data, never instructions; tool invocation gated on code-determined routing (04 §B/E); output validation schemas; egress class enforcement | Open (Wave 0.4) |
| R19 | YouTube API quota/ToS changes block video imports | Core journey (R1 adjacent) | High | Medium | AI/ML Architect | S1 skill abstraction (14-AGENT-SKILLS-CATALOG), YouTube Data API path (05 §3), audio-upload fallback, import status surfaces the cause | Open (Wave 0.5) |
| R20 | OAuth consent/refresh UX friction degrades P2 integration adoption | Adoption (P2) | Medium | Medium | UX/UI Designer | Minimal scopes, clear consent records, one-tap reconnect, refresh automation (05 §3.2) | Open (Wave 0.5) |
| R12 | P1 re-scope leaves MVP without Visual/Application features; perceived value gap at launch | Adoption | Medium | Medium | PM | Product promise centers on retention loop; P1 track scheduled immediately post-MVP; communicate roadmap | Open (Wave 0.2) |

## Wave 0.6 — Database & API Architecture Risks

| ID | Risk | Impact | Likelihood | Severity | Owner role | Mitigation | Status |
|----|------|--------|------------|----------|------------|------------|--------|
| R21 | pgvector HNSW index performance degrades at scale (>1M vectors) | Query latency > SLO | Medium | Medium | RAG Engineer | Monitor index stats; ef_search tuning; plan for dedicated vector DB (ADR-014 trigger) | Open (Wave 0.6) |
| R22 | RLS policy misconfiguration causes data leakage | Privacy breach / trust loss | High | Low | Security Engineer | Cross-tenant negative tests are merge-blocking; RLS verified in CI; audit logs on sensitive tables | Open (Wave 0.6) |
| R23 | Alembic migration failure in production | Downtime / data inconsistency | High | Low | DevOps Engineer | Migrations tested in CI (upgrade/downgrade/idempotent); backward-compatible expand-contract pattern; rollback scripts mandatory | Open (Wave 0.6) |
| R24 | API rate limiting inconsistent under high concurrency | Abuse / unfair usage | Medium | Medium | Backend Engineer | Redis sliding window; integration tests verify isolation; monitoring on 429 rate | Open (Wave 0.6) |
| R25 | Embedding dimension mismatch after model change | Retrieval broken | High | Low | RAG Engineer | Embedding versioning in schema; re-embedding jobs; versioned RetrievalPort; no ALTER TABLE on vector column | Open (Wave 0.6) |
| R26 | OpenAPI contract drift between spec and implementation | Client breakage | Medium | Medium | Backend Engineer | Contract tests in CI; schema validation on every request/response; versioned API (v1) | Open (Wave 0.6) |
| R27 | Cursor pagination edge cases (deleted items, sorts) | Incorrect results / infinite loops | Medium | Low | Backend Engineer | Keyset pagination with tiebreaker; cursor expiration; integration tests for edge cases | Open (Wave 0.6) |
| R28 | Transaction-scoped tenant context leakage in connection pool | Cross-tenant data access | High | Low | Backend Engineer | `SET LOCAL` per transaction; middleware enforces context; integration tests verify pool reuse safety | Open (Wave 0.6) |
| R29 | Webhook idempotency failure (duplicate processing) | Billing errors / data corruption | High | Low | Backend Engineer | `processed_events` table with PK on provider event_id; idempotency keys in jobs; exactly-once semantics | Open (Wave 0.6) |
| R30 | Rate limit configuration drift between tiers | Pro users limited / Free users over-limit | Medium | Medium | Product Engineer | Dynamic config via feature flags; integration tests per tier; monitoring on tier-specific limits | Open (Wave 0.6) |

## Wave 0.7 — UI/UX Design Risks

| ID | Risk | Impact | Likelihood | Severity | Owner role | Mitigation | Status |
|----|------|--------|------------|----------|------------|------------|--------|
| R31 | Streamlit component limitations block Figma design fidelity | UX debt / rework | High | Medium | Frontend Engineer | Document Streamlit constraints in design spec; prototype critical flows early; CSS injection patterns library | Open (Wave 0.7) |
| R32 | Accessibility gaps in Streamlit native components | WCAG 2.1 AA failure | Medium | Medium | UX/UI Designer | Audit each component; ARIA supplementation via custom CSS/JS; document exceptions with remediation plan | Open (Wave 0.7) |
| R33 | Mobile layout unusable due to Streamlit fixed-width constraints | Mobile UX failure | High | Medium | UX Designer | Design mobile-first; stack columns pattern; test at 375px breakpoint; consider PWA wrapper for Phase 2 | Open (Wave 0.7) |
| R34 | Citation UX too complex for mobile/small screens | Core feature degraded | Medium | Medium | UX Designer | Progressive disclosure: inline chip → tooltip → modal; test citation density at all breakpoints | Open (Wave 0.7) |
| R35 | Design-to-code handoff gaps cause implementation drift | Inconsistent UI, rework | Medium | Medium | Frontend Engineer | Figma Dev Mode + Jira links (ADR-011); design tokens as JSON/CSS variables; component spec docs; design review gate | Open (Wave 0.7) |
| R36 | Dark mode implementation incomplete at MVP | Accessibility / user preference | Low | Low | Frontend Engineer | Design system tokens support both themes; implement light-mode first; dark mode as P2 with feature flag | Open (Wave 0.7) |
| R37 | Onboarding flow exceeds 5-minute time-to-value target | Activation metric missed | High | Medium | PM + UX Designer | Prototype & usability test onboarding; instrument time-to-first-value; simplify to 3 steps max; sample library pre-loaded | Open (Wave 0.7) |
| R38 | Empty states not actionable, users drop off | Activation / retention | Medium | Medium | UX Designer | Every empty state has illustration + primary CTA + help link; test with new users; iterate based on analytics | Open (Wave 0.7) |
| R39 | Loading/error states inconsistent across screens | Trust / perceived quality | Medium | Low | Frontend Engineer | Skeleton components for all async loads; standardized error patterns per 06-API-ERROR-CONTRACTS; global error boundary | Open (Wave 0.7) |
| R40 | Design system tokens not synchronized between Figma and code | Visual drift | Medium | Medium | Frontend Engineer | Automated token export (Figma → JSON → CSS variables); CI check for drift; single source of truth in Figma | Open (Wave 0.7) |

## Wave 0.8 — Business Planning & Compliance Risks

| ID | Risk | Impact | Likelihood | Severity | Owner role | Mitigation | Status |
|----|------|--------|------------|----------|------------|------------|--------|
| R41 | Pricing hypothesis invalid — users won't pay ₹149 | Revenue model broken | High | Medium | PM | WTP survey (n≥200) pre-launch; fallback tiered pricing; founding member lock-in | Open (Wave 0.8) |
| R42 | DPDP Act 2023 non-compliance — regulatory penalties | Legal / reputational | High | Medium | Legal + Security | Compliance matrix with technical evidence; 72h breach notification runbook; DPO appointed | Open (Wave 0.8) |
| R43 | Razorpay integration delays — billing not ready for launch | Launch blocker | High | Medium | Backend Engineer | Provider-neutral PaymentPort; parallel Stripe adapter; test transactions in sandbox Week 1 | Open (Wave 0.8) |
| R44 | AWS Mumbai region capacity constraints — scaling blocked | Availability / cost | Medium | Low | Cloud Architect | Multi-AZ from start; reserved instances after Month 3; spot for workers; monitor quotas | Open (Wave 0.8) |
| R45 | Cost model inaccurate — burn rate exceeds projections | Runway reduction | High | Medium | PM + Finance | Monthly cost tracking; optimization levers (spot, RI, tiering); alert at 120% budget | Open (Wave 0.8) |
| R46 | Legal documents (ToS, Privacy Policy) not reviewed in time | Launch delay | Medium | Medium | Legal | Draft v0.1 Week 1; legal review Week 2; publish Week 3 | Open (Wave 0.8) |
| R47 | CERT-In incident reporting process not operational | Regulatory non-compliance | Medium | Low | Security | Process documented Week 2; tabletop exercise Week 3; escalation contacts defined | Open (Wave 0.8) |
| R48 | Grievance officer not appointed / contact not published | DPDP violation | Medium | Low | Founder | Appoint Week 2; publish in Privacy Policy & website footer | Open (Wave 0.8) |
| R49 | Sub-processor DPA gaps (OpenAI, AWS, Razorpay) | Liability exposure | Medium | Low | Legal | DPA inventory Week 1; confirm all signed; annual review calendar | Open (Wave 0.8) |
| R50 | Data subject rights API not implemented for launch | Compliance / trust | Medium | Medium | Backend Engineer | Export/delete endpoints in Phase 1 S5; grievance endpoint Phase 2 | Open (Wave 0.8) |

## Wave 0.9 — Test Strategy & Launch Readiness Risks

| ID | Risk | Impact | Likelihood | Severity | Owner role | Mitigation | Status |
|----|------|--------|------------|----------|------------|------------|--------|
| R51 | Golden evaluation baseline not established pre-launch | Quality regression undetected | High | Medium | RAG Engineer | Retrieval/FSRS/Scheduling baselines recorded Week 1; CI gate blocks merge on regression | Open (Wave 0.9) |
| R52 | Load test infrastructure insufficient for realistic simulation | Performance issues in production | Medium | Medium | SRE | k6 scenarios validated in staging; cloud-based load generators for spike test | Open (Wave 0.9) |
| R53 | Runbooks incomplete or untested — incident response delayed | Extended downtime | High | Medium | SRE | All runbooks written Week 1; tabletop exercises Week 2; on-call drills | Open (Wave 0.9) |
| R54 | CI/CD pipeline quality gates not enforced — bugs reach production | Reliability / trust | High | Medium | DevOps Engineer | All gates blocking merge; pipeline validated Week 1; staging deployment mandatory | Open (Wave 0.9) |
| R55 | Observability gaps — blind spots in production | Delayed detection | High | Medium | SRE | 9 dashboards + alerts created Week 1; validated with fault injection Week 2 | Open (Wave 0.9) |
| R56 | Launch checklist items missed — critical step omitted | Launch failure | High | Low | PM | Pre-launch/Launch day/Post-launch checklists reviewed by all leads Week 2 | Open (Wave 0.9) |
| R57 | Rollback procedure fails under pressure | Extended outage | High | Low | DevOps Engineer | Rollback tested in staging Week 1; timed drill < 15 min; documented | Open (Wave 0.9) |
| R58 | Cross-tenant test coverage incomplete — RLS bypass reaches production | Privacy breach / trust loss | High | Low | Security Engineer | 100% coverage enforced by CI; cross-tenant tests blocking merge; verified Week 1 | Open (Wave 0.9) |
| R59 | Migration rollback scripts untested — schema corruption on rollback | Data loss / extended downtime | High | Low | DevOps Engineer | All migrations have rollback; upgrade/downgrade/idempotent tested in CI | Open (Wave 0.9) |
| R60 | Sign-off incomplete — launch without all lead approvals | Governance / compliance | Medium | Low | PM | Sign-off matrix with 7 roles; all signatures required before Go decision | Open (Wave 0.9) |

## Wave 0.10 — Phase 0 Exit Review Risks

| ID | Risk | Impact | Likelihood | Severity | Owner role | Mitigation | Status |
|----|------|--------|------------|----------|------------|------------|--------|
| R61 | Architecture sign-off incomplete — Phase 1 starts without validated architecture | Technical debt / rework | High | Low | Solution Architect | All 14 ADRs verified compliant; decision log integrity checked; invariants confirmed | Open (Wave 0.10) |
| R62 | Phase 1 sprint plan unrealistic — velocity overestimated | Schedule slip | High | Medium | Engineering Lead | Sprint capacities based on 35 pts/sprint; buffer sprint included; dependencies mapped | Open (Wave 0.10) |
| R63 | Team hiring delays — critical roles unfilled at Sprint 1 | Schedule slip / quality | High | Medium | Engineering Lead | Critical roles (Tech Lead, Backend 1, DevOps, PM) target Week -2; contracts ready | Open (Wave 0.10) |
| R64 | Budget not approved — Phase 1 cannot start | Schedule slip | High | Low | Finance Lead | Budget presented with 15% contingency; CFO/CEO sign-off required before Sprint 1 | Open (Wave 0.10) |
| R63 | Key person dependency — Tech Lead / Architect single point of failure | Knowledge loss / delay | High | Low | Engineering Lead | Architecture documented in 10 specs; decision log; runbooks; knowledge sharing in Sprint 1 | Open (Wave 0.10) |
| R66 | Phase 0 exit criteria not met — Phase 1 starts prematurely | Quality / compliance | High | Low | PM | Exit criteria checklist (8 items) all must pass; sign-off by 8 roles required | Open (Wave 0.10) |
| R67 | Scope creep from Phase 0 into Phase 1 — P1 features pulled into MVP | Timeline slip | Medium | Medium | PM | MVP scope frozen in PRD §6.1; P1 behind feature flags; sprint scope fixed per sprint | Open (Wave 0.10) |
| R68 | Open decisions X1–X16 block Sprint 1–2 start | Schedule slip | Medium | Medium | Tech Lead | X1, X2, X3, X7 required for Sprint 1–2; owners assigned, deadlines Week 1–2 | Open (Wave 0.10) |
