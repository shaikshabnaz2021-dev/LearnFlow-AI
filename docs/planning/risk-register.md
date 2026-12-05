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
