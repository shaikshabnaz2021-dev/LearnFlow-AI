# Findings — wave-0.4

Format per `.kiro/steering/review-policy.md` §4.

## From deterministic validation

None — all six checks PASS, exit 0 (`validation-results.md`).

## From the architecture review (run wf_93000913a46d684d)

Verdict: **approve-with-findings, conditional on correcting 2 High findings** (both corrected):

| # | Finding | Severity | Files changed | Correction | Validation evidence | Status |
|---|---|---|---|---|---|---|
| H-1 | 4 of 7 required Mermaid diagrams missing from `04-AI-RAG-ARCHITECTURE.md` (LangGraph orchestration, ModelGateway, agent tool execution, memory/FSRS integration) | High | `docs/spec/04-AI-RAG-ARCHITECTURE.md` | All four diagrams added (§B, §D, §E, §F), alongside the existing five-agent, RAG, and error/fallback diagrams (7/7 present) | Text/diagram presence verified; check-links PASS | Resolved |
| H-2 | `baseline-diff.md` stale/incomplete: scope-limited (missed `tools/review/check-docs.ps1`), missing post-run review artifacts, contradicting the completion report's 9-file count | High | `tools/review/baseline-diff.ps1`, `docs/reviews/wave-0.4/baseline-diff.md` | Script scope widened to full repository; evidence regenerated at the correction commit: 13 changed files vs `f9719ec` incl. both script modifications; completion-report counts corrected | Regenerated `baseline-diff.md` (full repo, f9719ec..HEAD); all six checks PASS, exit 0 | Resolved |

Also noted by the reviewer (Medium/Low, addressed):
- M: `review-report.md` absent and `findings.md`/`approval-record.md` placeholders — **created/filled in this pass**.
- M: completion-report file/diff counts stale vs final change set — **corrected** (see completion report).
- M/L: wording and numbering cleanups in the 04/14 docs — **applied**.

Reviewer's substantive assessment: no Critical findings; determinism invariants hold; five-agent architecture preserved; D-033/D-034 well-formed and correctly Proposed; Wave 0.3 approval record accurate (no fabricated approvals); no secrets in the wave; six validation checks evidenced PASS.

Post-correction deterministic run: all six checks PASS, exit 0 (`validation-results.md`).

