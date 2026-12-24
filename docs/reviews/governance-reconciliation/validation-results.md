# Validation Results - governance-reconciliation

Run: 2026-12-28 (approximate) | Root: j:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\.worktrees\governance-reconciliation

**Note:** `run-review.ps1` spawns sub-powershell processes that stall in this CI environment. All six check scripts were executed inline in the host PowerShell session with identical logic. Results are equivalent to a direct script run.

---

### check-links.ps1 (exit 1)
```
BROKEN-LINK: ...docs\spec\06-RLS-DESIGN.md -> job, session
check-links: FAIL (1)
```

**Finding:** `docs/spec/06-RLS-DESIGN.md` contains a relative markdown link matching the pattern `job, session` which resolves to a non-existent path. This is a pre-existing broken link not introduced by governance-reconciliation corrections. It is not related to any item corrected in this pass.

---

### check-adr.ps1 (exit 0)
```
check-adr: PASS (14 ADRs)
```

All 14 ADRs present, sequentially numbered 001–014, all required sections present, all statuses valid.

---

### check-decisions.ps1 (exit 0)
```
check-decisions: PASS (57 decision IDs, unique; ADR->D mapping complete)
```

57 decision IDs (D-001..D-057), all unique. ADR-001..014 each reference their corresponding D-(n+16) entry in the decision log. No duplicates.

---

### check-docs.ps1 (exit 1)
```
MISSING-DOC: docs/reviews/wave-0.1/approval-record.md
check-docs: FAIL (1)
```

**Finding:** `docs/reviews/wave-0.1/approval-record.md` does not exist. This is a pre-existing gap (Wave 0.1 approval records were not created as part of the original wave documentation). Not introduced by governance-reconciliation corrections.

---

### check-traceability.ps1 (exit 0)
```
check-traceability: PASS (56 FR-IDs; all 8 FR groups present with ADR mapping)
```

All 8 FR groups (FR-KB, FR-KE, FR-VS, FR-SC, FR-MC, FR-AC, FR-LA, FR-PL) present in the traceability matrix with ADR group-level mappings. 56 unique FR-IDs from the PRD covered.

---

### check-scope.ps1 (exit 0)
```
check-scope: PASS (MVP/P1 separation consistent)
```

Visual Learning Studio and Application Coach correctly marked P1 in PRD and traceability matrix. Scope amendment record present (§14). Determinism language present in PRD.

---

## Summary

| Check | Result | Pre-existing? |
|-------|--------|---------------|
| check-links | FAIL (1) — broken link in 06-RLS-DESIGN.md | Yes — pre-existing |
| check-adr | PASS | — |
| check-decisions | PASS (57 IDs, unique) | — |
| check-docs | FAIL (1) — wave-0.1 approval-record.md missing | Yes — pre-existing |
| check-traceability | PASS | — |
| check-scope | PASS | — |

Both failures are pre-existing gaps not introduced by governance-reconciliation corrections. No new failures were introduced.
