# Wave 0.2 Completion Report — Technology Stack & ADRs

- **Status:** Complete, awaiting user approval

## Files created

| Path | Content |
|---|---|
| `docs/spec/02-TECH-STACK.md` | Technology stack specification with binding backend/database/AI/async/AWS/security/workflow constraints and the deferred-decision register (X1–X11) |
| `docs/architecture/technology-stack-overview.md` | Stack layer diagram (Mermaid) + module layout + CI import-lint constraint |
| `docs/architecture/logical-architecture-overview.md` | System context, service boundaries, import-to-memory sequence diagram, determinism boundary, job model |
| `docs/adr/ADR-001` … `ADR-014` (14 files) | Architecture decision records |
| `project/README.md` | Pointers to canonical records (no duplication) |
| `docs/reports/wave-0.2-completion-report.md` | This report |

## Files updated

| Path | Change |
|---|---|
| `docs/spec/01-LEARNFLOW-PRD.md` | v0.1 → v0.2: user-directed scope amendment (§14) — India-first, ₹149/mo hypothesis, VS/AC/expanded-analytics → P1; module and FR tables re-marked; change history recorded. Nothing else altered. |
| `docs/spec/decisions/DECISION-LOG.md` | Added D-009..D-016 (scope amendments, user-directed) and D-017..D-030 (one per ADR); resolved D-002's pricing default into D-010 |
| `docs/planning/risk-register.md` | Added R9–R12 (Cognito reversal, AWS lock-in, payment rails, P1 value-gap) |
| `docs/planning/traceability-matrix.md` | Added FR-group → ADR mapping; MVP/P1 separation check |

## ADRs completed (14/14)

ADR-001 modular monolith · 002 FastAPI/Streamlit · 003 PostgreSQL+pgvector · 004 LangGraph · 005 ModelGateway · 006 SQS/EventBridge · 007 AWS runtime · 008 Cognito · 009 Terraform/GitHub OIDC · 010 Observability · 011 Stitch/Figma/Jira workflow · 012 Agent skills · 013 MCP boundary · 014 Premature-infrastructure avoidance. All contain the required sections (status, context, problem, decision, alternatives, advantages, disadvantages, security/cost/operational implications, consequences, related decisions).

## Decisions recorded

- D-009..D-016: Wave 0.2 user-directed scope amendments (accepted).
- D-017..D-030: architecture decisions, status **Proposed — Pending User Approval** (approval is the user's action, not this report's).

## Risks identified this wave

R9 Cognito candidate reversal · R10 AWS vendor lock-in · R11 India payment rails unresolved · R12 MVP value-gap from P1 re-scope. (Register now R1–R12.)

## Deferred decisions

X1 LLM models · X2 embedding model/dims · X3 extraction library · X4 transcription provider · X5 Ollama hardware · X6 payment provider · X7 Cognito config · X8 region/sizing · X9 AWS cost · X10 P1 infographic details · X11 React migration. Owners and resolution milestones: `docs/spec/02-TECH-STACK.md` §9.

## Validation results

| # | Check | Result |
|---|---|---|
| 1 | All 14 ADRs exist | Pass (automated check) |
| 2 | Every ADR has required sections | Pass (automated section check) |
| 3 | Tech stack matches ADR decisions | Pass — 02-TECH-STACK table carries an ADR column; no stack entry lacks an ADR |
| 4 | No silent change to approved Wave 0.1 content | Pass — changes are user-directed and recorded (PRD §14, decision log D-009..D-016); Wave 0.1 baseline commit `300d651` preserved in history |
| 5 | MVP/P1 scope separation | Pass — FR-VS-*, FR-AC-1..3, expanded analytics marked P1 in PRD and traceability matrix |
| 6 | Five-agent architecture preserved | Pass — ADR-004; Visual/Application agents retained with P1 delivery |
| 7 | Study Coach + FSRS deterministic | Pass — determinism boundary table (logical architecture §4); D-016 |
| 8 | Internal links and references | Pass — ADR↔decision-ID cross-references normalized (ADR-n → D-(n+16)) |
| 9 | Conflicting technology choices | None found — LiteLLM noted only as a possible internal adapter inside ModelGateway (not the boundary itself); no vector DB, no K8s, no Kafka |
| 10 | Unresolved decisions and risks | Listed (X1–X11; R1–R12) |
| 11 | Markdown formatting | Pass (linter-clean tables; Mermaid blocks fenced) |
| 12 | Requirements→architecture traceability | Pass — matrix updated with FR-group → ADR mapping |

## Claims not made

No tests, deployments, cloud provisioning, external account connections, or Jira/Figma artifacts exist. No credentials generated. Nothing in this wave executed software; it is documentation only.

## Blockers

None. Note for the user: the Wave 0.2 brief's product context (India-first, ₹149, P1 re-scope) was applied as an **explicit amendment** to the approved PRD, recorded in §14 and the decision log, not as a silent replacement.

## Recommended next wave

Wave 0.3 — System Architecture and Service Boundaries (detailed component, deployment, network, and data-flow diagrams; module interface contracts; per-module responsibility matrices), building on the logical overview and the ADRs — to begin only after the user approves Wave 0.2.

---

## Wave 0.2 Correction Pass (post-review)

Six findings from the latest review were resolved in this pass; full mapping in `docs/reviews/wave-0.2/findings.md` (findings-resolution matrix):

1. **Multi-user SaaS:** PRD §6.1 corrected (was "one user (single-tenant data)"); multi-user B2C tenant isolation specified — PostgreSQL RLS, transaction-scoped tenant context (`SET LOCAL app.current_user_id`), worker isolation from job owner, cross-tenant negative tests as a merge-blocking gate (PRD §6.1, NFR-4, US-6.2, ADR-003, tech-stack §3, logical architecture §3).
2. **Payment provider:** all Stripe-specific assumptions removed; provider-neutral interfaces (checkout, portal, webhook verify, plan-state events); Razorpay/UPI vs Stripe stays open under X6 (PRD FR-PL-3, US-6.1/6.4, §7.2, logical architecture diagram, X6).
3. **ADR status:** all 14 ADRs now uniformly "Proposed — Pending User Approval"; no text implies user approval (the earlier "Proposed (approved at Wave 0.2 review)" on ADR-001 was self-contradictory and is corrected).
4. **OAuth token storage:** per-user token storage removed from Secrets Manager; scalable encrypted token store specified — `integration_tokens` table, KMS envelope encryption (AES-256-GCM), narrow repository access, rotation, revocation cascades, consent records (ADR-013 §4, ADR-007, tech-stack §7). Provider specifics deferred to Waves 0.5/0.6.
5. **Async job reliability:** transactional outbox adopted — atomic job+outbox insertion, relay publishes at-least-once, idempotent consumers, self-healing relay, reconciliation sweeper, DLQ replay with original idempotency key; `jobs` table remains authoritative (ADR-006, logical architecture §6, tech-stack §5).
6. **Validation and roadmap:** PRD §6.4 corrected to "Waves 0.6–0.9"; India DPDP Act 2023 added to privacy planning (NFR-5, FR-PL-5, R6); all checks re-run — see `docs/reviews/wave-0.2/validation-results.md` (all six pass, verbatim).

**Wave 0.1 baseline preserved:** all changes are additions/amendments recorded in the PRD change history (v0.3) and the decision-log change log; baseline diff vs `300d651` in `docs/reviews/wave-0.2/baseline-diff.md`.

**Post-review touch-up:** the read-only Architecture Reviewer (run `wf_b127865585355b4a`) returned **approve-with-findings** — no Critical/High; 4 Medium (stale USD pricing row D2, LiteLLM naming in FR-KE-6, malformed R6 row, approval-implying wording here) and 4 Low (cosmetic). All were resolved in a second touch-up round (see `docs/reviews/wave-0.2/findings.md`); deterministic checks re-run after the fixes: all six PASS, exit 0. Full reviewer report: `docs/reviews/wave-0.2/review-report.md`. Approval remains with the user.
