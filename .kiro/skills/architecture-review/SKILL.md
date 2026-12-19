---
name: architecture-review
description: 
---
# Skill: architecture-review

Repeatable, evidence-based review of a LearnFlow AI Phase 0 wave (or any documentation set) against the approved baseline.

## Preconditions

- The wave's deliverables are committed.
- `tools/review/run-review.ps1` has been run (or is run by the operator) and its output is available/committed.
- The approved baseline (previous approved wave commit or tag) is known.

## Procedure

1. **Identify the wave and its scope.** Read the wave brief / completion report. List the deliverables the wave claims.
2. **Identify the approved baseline.** `git log` to the baseline commit; use `baseline-diff.md` (produced by `tools/review/baseline-diff.ps1`) to see every change to previously approved content.
3. **Inspect all relevant deliverables.** Read the actual files (PRD, tech stack, ADRs, architecture docs, decision log, risk register, traceability matrix, review reports). Never review from a summary alone.
4. **Check requirements against decisions.** Every FR-ID must map to ADRs/decision IDs; every decision the brief mandated must exist; no decision may contradict an approved one (silent change = Critical).
5. **Check cross-document consistency.** Decision IDs ↔ ADR numbers, stack table ↔ ADR choices, MVP/P1 scope markers consistent across PRD, traceability matrix, and ADRs.
6. **Check security and operational risks.** Tenant isolation (per-user row ownership, no cross-tenant path), secrets posture, LLM egress rules, MCP boundary, reliability targets, and that new risks are registered.
7. **Verify evidence.** Confirm every "pass" claimed by a completion report appears in `validation-results.md` from an actual script run. Any unverified "pass" is a Critical finding (fabricated evidence).
8. **Classify findings.** Critical / High / Medium / Low per `.kiro/steering/review-policy.md` §3. Each finding: evidence path, required correction, owner.
9. **Produce the review report.** Write (as the reviewing party's report location, without modifying reviewed deliverables) into `docs/reviews/<wave-id>/`: `review-report.md`, `findings.md`, `validation-results.md` (referenced), `baseline-diff.md`, `approval-record.md` (Pending).
10. **Give an explicit recommendation.** One of: `approve`, `approve-with-findings` (findings listed, non-blocking), `do-not-approve` (Critical/High unresolved). The user, not the reviewer, approves.

## Rules

- Read-only: no edits to project files, no commits, no deploys, no approvals.
- Deterministic checks are authoritative for their domains; the reviewer interprets, never overrides.
- No fabricated results; "not run" is a valid and honest outcome.
- MVP/P1 scope separation, five-agent architecture, and Study Coach/FSRS determinism are standing checks every wave.

## Output locations

`docs/reviews/<wave-id>/review-report.md` — narrative review and recommendation
`docs/reviews/<wave-id>/findings.md` — the findings list (severity, evidence, correction, owner)
`docs/reviews/<wave-id>/validation-results.md` — verbatim deterministic script output
`docs/reviews/<wave-id>/baseline-diff.md` — changes vs approved baseline
`docs/reviews/<wave-id>/approval-record.md` — Pending until the user approves
