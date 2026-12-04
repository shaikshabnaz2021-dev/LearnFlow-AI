# Final Evidence Reconciliation Report — wave-0.2

- **Task:** Reconcile baseline-diff.md, changed-files.txt, baseline-patch.diff against actual Git output; resolve the 40/49 discrepancy; regenerate all three artifacts from one revision
- **Date:** 2026-12-04 · **Compared range:** `300d651..7bd0dcc` · **Result:** Reconciled; all artifacts agree

## 1. What was compared

| Artifact | Before | After (single-revision regeneration) |
|---|---|---|
| `baseline-diff.md` | Scoped to `docs/`+`.kiro/` (38 files at then-HEAD); analysis numbers from an earlier revision | Full-repository analysis, 50 changed paths, script-verified, sets reconciled |
| `changed-files.txt` | 48 entries (generated at `bb5d9c3`) | 50 entries from `300d651..7bd0dcc` |
| `baseline-patch.diff` | Generated at `bb5d9c3` (pre-approval-commit content) | 2,704 lines / 358,924 bytes, SHA-256 `E4D8491...8353E`, byte-identical to a freshly extracted `git diff 300d651..7bd0dcc` |

## 2. The 40 vs 49 discrepancy, explained

- **40** = changed paths under `docs/` + `.kiro/` only (the baseline-diff script's scope — reviewed content).
- **49** = ZIP entries at the approval commit: a *directory snapshot* of `docs, project, tools, .kiro` plus the review index — not a diff — at an earlier revision. It included 1 file unchanged since baseline (`docs/reports/wave-0.1-review.md`) and excluded none of the then-current files.
- **50** = the true full-repository diff count at `7bd0dcc`: 40 (docs/.kiro) + `.gitignore` + `project/README.md` + 8 `tools/review/*.ps1`, including the two evidence artifacts added during the readiness pass.
- **51** = ZIP entries after the evidence artifacts and this report were added.

Every path in `changed-files.txt` was confirmed present in the actual `git diff --name-status 300d651..7bd0dcc` and vice versa (set equality verified).

## 3. Patch completeness

`baseline-patch.diff` regenerated from `7bd0dcc` and re-verified byte-for-byte against a second extraction (SHA-256 match). The patch contains the complete diff of the compared range.

## 4. Preserved content

- Final reviewer verdict (approve-with-findings, no Critical/High) — untouched in `review-report.md`.
- All resolved findings across four rounds — untouched in `findings.md`.
- Approval record — untouched in `approval-record.md`: user-approved 2026-12-04; approver unchanged; no fabrication.
- No architecture decision (D-017..D-030 Approved) or approved product requirement was modified.

## 5. Deterministic checks (post-reconciliation run)

All six pass, exit 0 each, orchestrator exit 0 (verbatim in `validation-results.md`):
check-links PASS · check-adr PASS · check-decisions PASS · check-docs PASS · check-traceability PASS (range-coverage rule active) · check-scope PASS.

## 6. Conclusion

The three evidence artifacts and actual Git output now agree on one revision and one scope. The earlier figures were artifacts of scope and revision differences, not unexplained changes; zero unexplained paths exist in the compared range. Wave 0.2 remains approved; Wave 0.3 not started.
