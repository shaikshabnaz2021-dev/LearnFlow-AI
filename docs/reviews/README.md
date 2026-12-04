# Review Records — LearnFlow AI

Each wave gets a directory: `docs/reviews/<wave-id>/` containing exactly:

| File | Purpose | Produced by |
|---|---|---|
| `review-report.md` | Narrative review, wave scope check, recommendation | Reviewer (read-only) |
| `findings.md` | Findings with severity, evidence, required correction, owner | Reviewer |
| `validation-results.md` | Verbatim output of `tools/review/run-review.ps1` | Orchestrator (deterministic) |
| `baseline-diff.md` | Changes vs the approved baseline | `baseline-diff.ps1` |
| `approval-record.md` | **Pending** until the user explicitly approves | Orchestrator |

## Existing runs

- `setup-validation/` — governance setup self-validation (all 6 checks pass)

## How to run a review

```powershell
# from repo root, after the wave's deliverables are committed
powershell -NoProfile -ExecutionPolicy Bypass -File tools\review\run-review.ps1 -WaveId <wave-0.x> -Baseline <approved-baseline-sha>
```

Then the architecture-reviewer agent (`.kiro/agents/architecture-reviewer.json`, procedure in `.kiro/skills/architecture-review/SKILL.md`) reads the repository and produces `review-report.md` + `findings.md`. Corrections are applied only when explicitly instructed; then validation and review run again.

## Templates

`docs/reviews/_templates/` holds the five standard file templates.
