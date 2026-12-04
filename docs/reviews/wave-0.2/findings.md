# Findings & Resolution Matrix — Wave 0.2 (correction pass)

Findings from the latest review, their corrections, and validation evidence. Format per `.kiro/steering/review-policy.md` §4.

| Finding ID | Original issue | Files changed | Correction | Validation evidence | Status |
|---|---|---|---|---|---|
| F1 | PRD §6.1 described MVP as "one user (single-tenant data)"; no RLS/tenant-context/worker-isolation/negative-test requirements | `docs/spec/01-LEARNFLOW-PRD.md` (§6.1, NFR-4, US-6.2, FR-PL-5, change history v0.3), `docs/adr/ADR-003-postgresql-pgvector.md`, `docs/spec/02-TECH-STACK.md` (§3), `docs/architecture/logical-architecture-overview.md` (§3, §5), `docs/spec/decisions/DECISION-LOG.md` (D-019), `docs/planning/traceability-matrix.md` (FR-PL row) | Multi-user B2C SaaS specified: PostgreSQL RLS on all user-owned tables, transaction-scoped tenant context (`SET LOCAL app.current_user_id`), worker tenant context from job owner, no BYPASSRLS roles, cross-tenant negative tests as merge-blocking gate | `docs/reviews/wave-0.2/validation-results.md`: check-scope PASS (determinism + agents), check-traceability PASS (56 FR-IDs mapped); text presence verified in all listed files | Resolved |
| F2 | Stripe-specific architectural assumptions (FR-PL-3, US-6.1, §7.2, architecture diagram) while payment provider is unresolved | `docs/spec/01-LEARNFLOW-PRD.md` (FR-PL-3, US-6.1, new US-6.4, §7.2), `docs/architecture/logical-architecture-overview.md` (diagram), `docs/spec/02-TECH-STACK.md` (§7, X6), `docs/planning/risk-register.md` (R11) | Payment interfaces made provider-neutral (checkout, portal, webhook verify, plan-state events); Razorpay/UPI vs Stripe explicitly unresolved under X6; no non-X6 Stripe coupling remains | Grep evidence: no Stripe coupling outside X6 references (checked in review); check-links PASS | Resolved |
| F3 | ADR-001 said "Proposed (approved at Wave 0.2 review)"; statuses inconsistent; implied user approval | all 14 `docs/adr/ADR-*.md`, `docs/reports/wave-0.2-completion-report.md`, `docs/spec/decisions/DECISION-LOG.md` (D-017..D-030 marked Proposed) | All ADRs uniformly "Proposed — Pending User Approval"; ADR-008 keeps its candidate-IdP caveat; no document implies user approval | `docs/reviews/wave-0.2/validation-results.md`: check-adr PASS (14 ADRs, all sections, valid statuses) | Resolved |
| F4 | Per-user OAuth tokens placed in Secrets Manager (unscalable, no per-user access control) | `docs/adr/ADR-013-mcp-boundary.md` (§4 token-store design), `docs/adr/ADR-007-aws-runtime.md` (Secrets/Keys), `docs/spec/02-TECH-STACK.md` (§7), `docs/spec/decisions/DECISION-LOG.md` (D-029) | Encrypted token store: `integration_tokens` table, KMS envelope encryption (AES-256-GCM per-token data keys), single narrow repository path, RLS isolation, audit-logged access, rotation (token + data-key), revocation cascades, consent records; provider specifics deferred to Waves 0.5/0.6 | Design text verified in ADR-013/ADR-007; Secrets Manager scoped to app/provider credentials only | Resolved |
| F5 | Async jobs had a commit-then-enqueue gap (orphaned rows reconciled only by sweeper); no reliable publisher | `docs/adr/ADR-006-sqs-eventbridge.md`, `docs/architecture/logical-architecture-overview.md` (§6), `docs/spec/02-TECH-STACK.md` (§5), `docs/spec/decisions/DECISION-LOG.md` (D-022) | Transactional outbox: atomic job+outbox insertion, at-least-once relay publish, idempotent consumers (job_id + idempotency key), self-healing relay, reconciliation sweeper, DLQ replay with original idempotency key; `jobs` table authoritative | Design text verified; consistent across ADR-006, logical architecture, tech stack | Resolved |
| F6 | Roadmap inconsistencies (PRD §6.4 "Waves 0.6–0.8" vs test cases in 0.9); India DPDP absent from privacy planning | `docs/spec/01-LEARNFLOW-PRD.md` (§6.4, NFR-5, FR-PL-5, §12 R6), `docs/planning/risk-register.md` (R6), `docs/spec/02-TECH-STACK.md` (§7) | §6.4 corrected to 0.6–0.9 with per-column milestones; India DPDP Act 2023 (consent, notice, fiduciary duties, breach notification) added alongside GDPR/CCPA; R6 re-scoped | `docs/reviews/wave-0.2/validation-results.md`: all six checks PASS, re-run after corrections | Resolved |

## Post-correction review

The read-only Architecture Reviewer re-reviewed the corrected deliverables (run `wf_b127865585355b4a`); its report is `docs/reviews/wave-0.2/review-report.md`. Verdict: **approve-with-findings** — no Critical/High; 4 Medium + 4 Low new findings.

## Post-review touch-up (second correction round)

| # | New finding (reviewer) | Severity | Files changed | Correction | Validation evidence | Status |
|---|---|---|---|---|---|---|
| M1 | Stale USD pricing row in PRD §11 (D2: $12/mo) | Medium | `docs/spec/01-LEARNFLOW-PRD.md` | D2 row replaced: resolved → ₹149/month hypothesis (D-010), annual TBD, Wave 0.8 validation | `validation-results.md` re-run after fix: all 6 PASS | Resolved |
| M2 | FR-KE-6 named LiteLLM, conflicting with ModelGateway (D-021) | Medium | `docs/spec/01-LEARNFLOW-PRD.md` | Reworded to ModelGateway (OpenAI initial, Ollama optional, capability profiles) | 0 LiteLLM mentions remain in PRD (grep); check-links PASS | Resolved |
| M3 | Malformed R6 row in PRD §12 (column mismatch) | Medium | `docs/spec/01-LEARNFLOW-PRD.md` | Row rebuilt to the 5-column register shape | Row renders in header shape; check-scope PASS | Resolved |
| M4 | Completion report implied ADRs "approved here" | Medium | `docs/reports/wave-0.2-completion-report.md` | Reworded: Wave 0.3 begins "only after the user approves Wave 0.2" | Text verified | Resolved |
| L1 | Traceability matrix cited PRD v0.2 (stale) | Low | `docs/planning/traceability-matrix.md` | Updated to v0.3 | Text verified | Resolved |
| L2–L4 | Cosmetic wording/labels (e.g., payment-provider diagram label) | Low | `docs/architecture/logical-architecture-overview.md` | Label clarified | Text verified | Resolved |

Deterministic checks re-run after the touch-up: all six PASS, exit 0 (`validation-results.md`).

## Approval-readiness pass (third round)

| # | Finding (user-directed check) | Severity | Files changed | Correction | Validation evidence | Status |
|---|---|---|---|---|---|---|
| R1 | Journey A (PRD §3.1) MVP exit criteria required all 8 lifecycle steps, including P1 features (Visualize, Apply) — an MVP/P1 inconsistency | High (scope violation class) | `docs/spec/01-LEARNFLOW-PRD.md` (§3.1, change history v0.4) | Steps 4 and 7 marked P1 and excluded from MVP exit criteria; MVP-scoped exit criteria = steps 1, 2, 3, 5, 6, 8; MVP module confirmation paragraph added (KB, KE, Memory Coach+FSRS, Study Coach, core Memory Analytics = MVP; VS, AC, expanded analytics = P1); five-agent architecture preserved with Visual/Application agents activated in P1 | `validation-results.md` (run 2026-12-04 23:01:54): all six checks PASS, exit 0 — including check-scope (MVP/P1 separation consistent) | Resolved |

## Final approval-readiness review (fourth round, post-approval delivery)

Reviewer run `wf_58186adf95e3daac`: **approve-with-findings**, no Critical/High. Medium findings resolved:

| # | Finding | Severity | Files changed | Correction | Validation evidence | Status |
|---|---|---|---|---|---|---|
| M1 | Review evidence uncommitted at reviewed HEAD `bb5d9c3` | Medium | (no doc change needed) | Evidence committed in `2250222` (this repository state) | `git log`; files present under `docs/reviews/wave-0.2/` | Resolved |
| M2 | Matrix ranges omitted 4 P2 FR-IDs (FR-KB-9..11, FR-KE-7); "all mapped" overstated | Medium | `docs/planning/traceability-matrix.md`, `tools/review/check-traceability.ps1` | Rows extended (FR-KB-1..11, FR-KE-1..7); check reworded + range-coverage rule added | check-traceability re-run: PASS, exit 0 | Resolved |

Plus 2 Low cosmetic findings, resolved. All prior findings verified resolved with no regression by the reviewer.

