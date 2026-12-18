# Findings — wave-0.5

## From deterministic validation

None — all six checks PASS, exit 0 (`validation-results.md`).

## From the architecture review (run wf_6567250c01bbb146)

Verdict: **do-not-approve pending correction of 2 High findings** — both evidence-regeneration gaps, not design flaws. Both resolved:

| # | Finding | Severity | Files changed | Correction | Validation evidence | Status |
|---|---|---|---|---|---|---|
| H-1 | `baseline-diff.md` stale: did not cover the final `6ed2e39` change set (X13–X16, FR-PL traceability, review artifacts) | High | `docs/reviews/wave-0.5/baseline-diff.md` | Regenerated at the merged state: full-repo diff `e623d7f..db727e2`, all wave files listed | Regenerated file (full-repo scope) | Resolved |
| H-2 | `validation-results.md` pre-dated the final change set; `review-report.md`/`findings.md` not committed (reviewer had no write capability) | High | `docs/reviews/wave-0.5/validation-results.md`, `review-report.md`, `findings.md` | Fresh six-check run at the correction branch (= merged content) — all PASS, exit 0; report and findings committed | `validation-results.md` (fresh run); this file | Resolved |

Reviewer's substantive assessment: architecture consistent with ADR-013/ADR-005/D-029; tenant isolation and determinism invariants hold; D-035/D-036 well-formed and correctly Proposed; Wave 0.4 approval records accurate; MVP/P1/P2 boundaries clean. No design findings.

Post-correction deterministic run: all six checks PASS, exit 0.

