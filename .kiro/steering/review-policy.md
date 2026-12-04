# Review Governance Policy — LearnFlow AI

Applies to every Phase 0 wave and all later phases. Reviews are evidence-based and deterministic checks are scripted; LLMs never replace them.

## 1. Evidence-based reviews

- Every finding must cite the exact file path and the exact text or structural evidence (line, section, table row).
- Every claim of validation must reference a script run (`tools/review/run-review.ps1`) or a committed artifact.
- **No fabricated test, validation, deployment, or review results.** A check that was not run is reported as "not run," never as passed.
- Assumptions are labeled as assumptions; planning targets are labeled as unvalidated.

## 2. Requirement traceability

- Every functional requirement (FR-ID) must trace to: architecture decision (ADR/D-ID), and — as waves progress — Jira story, Figma screen, API endpoint, database table, and test case.
- The traceability matrix (`docs/planning/traceability-matrix.md`) is the single source of truth; a wave is not complete with an unpopulated required cell.
- New requirements without trace entries are a High finding.

## 3. Severity classification

| Severity | Definition | Handling |
|---|---|---|
| **Critical** | Security/privacy exposure, data-loss risk, contradiction of an approved decision, fabricated evidence | Wave cannot be approved; correction required before anything else |
| **High** | Missing required deliverable, broken traceability, scope violation (MVP/P1 bleed), conflicting architecture decisions | Must be corrected before approval |
| **Medium** | Inconsistencies, stale references, incomplete sections, unowned deferred decisions | Must be scheduled; may block approval at reviewer discretion |
| **Low** | Formatting, wording, minor doc gaps | Correct opportunistically; never blocks approval alone |

## 4. Finding references

Format: `[SEV-n] <finding> — Evidence: <path>:<section/line> — Required correction: <action> — Owner: <role>`

## 5. Required corrections

- Corrections are applied by the **correction agent/workflow only when explicitly instructed** to resolve findings (separation of review and correction, §7).
- After corrections, the reviewer and the deterministic validation scripts run again; results are appended to `validation-results.md`.
- Corrections never delete or silently rewrite approved content; changes are recorded in the decision log / change history.

## 6. Validation evidence

- Deterministic checks live in `tools/review/` and are the authority for: link integrity, ADR sections and numbering, duplicate decision IDs, document presence, traceability completeness, MVP/P1 scope consistency, and git baseline comparison.
- An LLM never overrides a deterministic check result.
- Review reports quote the script output verbatim (or reference the committed run).

## 7. Review and correction separation

- **Reviewer** (`.kiro/agents/architecture-reviewer.json`, driven by `.kiro/skills/architecture-review/SKILL.md`): read-only. Produces findings. Never edits, commits, deploys, or approves.
- **Correction**: a separate, explicitly-instructed activity that may edit documentation or code, scoped to the findings list.
- Loop: review → correct (instructed) → re-validate → re-review until findings are resolved or explicitly accepted by the user.

## 8. Approval policy

Routine document generation, validation, and correction proceed without per-step approval. The following are **never automatic** and require explicit user instruction:

1. Approving major architectural decisions (D-0xx entries move Proposed → Approved only by user action).
2. Provisioning paid AWS resources.
3. Production deployment.
4. Creating external commitments (accounts, integrations, contracts).
5. Deleting important user data.
6. Merging to the protected production branch.

The approval record (`docs/reviews/<wave-id>/approval-record.md`) stays **Pending** until the user explicitly approves.

## 9. Baseline discipline

- Each wave starts from a git baseline (commit or tag). `baseline-diff.md` reports every change to previously approved content.
- Changes to approved content must appear in the decision log / change history; a silent change is a Critical finding.

## 10. Review outputs

Per wave: `docs/reviews/<wave-id>/` containing `review-report.md`, `findings.md`, `validation-results.md`, `baseline-diff.md`, `approval-record.md` (Pending until user approval). Routine reviews run in-repo; ZIP packages are only for external review handoff, never a prerequisite for internal review.
