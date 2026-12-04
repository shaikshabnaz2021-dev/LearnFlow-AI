# Review Governance Setup Report

- **Task:** Establish reusable, production-oriented review governance in Kiro (no Wave 0.3 work; no Wave 0.2 deliverable modifications)
- **Date:** 2026-12-03
- **Result:** Complete; all deterministic checks pass against the current repository state

## 1. Existing .kiro configuration

Inspected first: no `.kiro/` directory existed (fresh workspace). Nothing was overwritten; all components below are new.

## 2. Components created

| Component | Path | Notes |
|---|---|---|
| Review policy | `.kiro/steering/review-policy.md` | Evidence-based reviews, traceability, severity classes (Critical/High/Medium/Low), finding format, review/correction separation, approval policy (never-automatic list), baseline discipline, in-repo review outputs |
| Read-only reviewer agent | `.kiro/agents/architecture-reviewer.json` | Read-only tools only (read/grep/list/git-log/diff/show/status); write, shell, workflow, commit and deploy tools explicitly prohibited; guardrails: no edits, commits, deploys, provisioning, approvals |
| Review skill | `.kiro/skills/architecture-review/SKILL.md` | 10-step repeatable procedure, preconditions, rules, output locations |
| Deterministic scripts | `tools/review/*.ps1` (8 scripts) | run-review orchestrator + checks: links, ADR sections/numbering/status, decision duplicates + ADR→D mapping, required docs, traceability completeness, MVP/P1 scope consistency, git baseline diff |
| Standard report structure | `docs/reviews/` + `_templates/` (5 templates) | Per-wave: review-report, findings, validation-results, baseline-diff, approval-record (Pending until user approval) |

## 3. Validation of the configuration

Script run (verbatim in `docs/reviews/setup-validation/validation-results.md`):

```
check-links:         PASS (0 broken)
check-adr:           PASS (14 ADRs, sequential 1..14)
check-decisions:     PASS (30 decision IDs, unique; ADR->D mapping complete)
check-docs:          PASS (all required documents present)
check-traceability: PASS (56 FR-IDs across 8 groups, all mapped to ADRs)
check-scope:         PASS (MVP/P1 separation consistent; five agents present; determinism stated)
```

During development the scripts themselves surfaced two check-design defects (over-strict D-ID pattern; agent-name check keyed on the literal "X Agent" suffix), which were fixed in the **scripts** — no repository deliverable was modified.

Note on encoding: scripts are written ASCII-only (Windows PowerShell 5.1 reads unmarked UTF-8 as ANSI); a documented convention for `tools/review`.

## 4. Corrections separation (how to use)

1. Run: `powershell -NoProfile -ExecutionPolicy Bypass -File tools\review\run-review.ps1 -WaveId <wave-id> -Baseline <sha>`
2. The architecture-reviewer agent reviews (read-only) and writes `review-report.md` + `findings.md`.
3. Corrections are applied **only when explicitly instructed** (separate correction activity, scoped to findings).
4. Re-run validation + review after corrections; loop until clean or findings explicitly accepted.
5. The user approves; `approval-record.md` moves Pending → Approved.

## 5. Never-automatic actions (per policy §8)

Approving architectural decisions · provisioning paid AWS resources · production deploys · external commitments · deletion of user data · merges to the protected production branch.

## 6. Constraints honored

- Wave 0.3 not started.
- Wave 0.2 deliverables untouched (the only changes under `docs/` are new files: `docs/reviews/**`, `docs/reports/review-governance-setup.md`).
- No external accounts, credentials, or resources created.

## 7. Next step (pending user instruction)

Apply the governance stack to the outstanding Wave 0.2 approval: run the reviewer + deterministic checks under `docs/reviews/wave-0.2/` with baseline `300d651`, then proceed to Wave 0.3 upon explicit approval.
