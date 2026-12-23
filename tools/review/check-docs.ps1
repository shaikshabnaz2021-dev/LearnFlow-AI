# Deterministic: required document presence for the current phase state
param([string]$Root = (Get-Location).Path)
$fail = 0
$required = @(
  "docs/spec/01-LEARNFLOW-PRD.md",
  "docs/spec/02-TECH-STACK.md",
  "docs/spec/03-SYSTEM-ARCHITECTURE.md",
  "docs/spec/04-AI-RAG-ARCHITECTURE.md",
  "docs/spec/05-MCP-INTEGRATION-SPEC.md",
  "docs/spec/06-DATABASE-ERD.md",
  "docs/spec/06-DATABASE-SCHEMA.md",
  "docs/spec/06-PGVECTOR-DESIGN.md",
  "docs/spec/06-RLS-DESIGN.md",
  "docs/spec/06-API-RESOURCE-DESIGN.md",
  "docs/spec/06-PAGINATION-FILTERING.md",
  "docs/spec/06-RATE-LIMITING.md",
  "docs/spec/06-API-ERROR-CONTRACTS.md",
  "docs/spec/06-TESTING-STRATEGY.md",
  "docs/spec/07-UI-UX-DESIGN.md",
  "docs/spec/08-BUSINESS-PLANNING-COMPLIANCE.md",
  "docs/spec/09-TEST-STRATEGY-LAUNCH-READINESS.md",
  "docs/spec/10-PHASE0-EXIT-REVIEW.md",
  "docs/spec/14-AGENT-SKILLS-CATALOG.md",
  "docs/architecture/technology-stack-overview.md",
  "docs/architecture/logical-architecture-overview.md",
  "docs/spec/decisions/DECISION-LOG.md",
  "docs/planning/risk-register.md",
  "docs/planning/traceability-matrix.md",
  "docs/reports/wave-0.1-review.md",
  "docs/reports/wave-0.2-completion-report.md",
  "docs/reports/wave-0.3-completion-report.md",
  "docs/reports/wave-0.4-completion-report.md",
  "docs/reports/wave-0.5-completion-report.md",
  "docs/reports/wave-0.6-completion-report.md",
  "docs/reports/wave-0.7-completion-report.md",
  "docs/reports/wave-0.8-completion-report.md",
  "docs/reports/wave-0.9-completion-report.md"
)
# ADR-001..014 currently required
1..14 | ForEach-Object { $required += "docs/adr/ADR-$('{0:d3}' -f $_)-*.md" }
# Alembic migrations required for Wave 0.6+
$required += "alembic.ini"
$required += "alembic/env.py"
$required += "alembic/versions/*.py"
# Review records required for completed waves
$required += "docs/reviews/wave-0.1/approval-record.md"
$required += "docs/reviews/wave-0.2/approval-record.md"
$required += "docs/reviews/wave-0.3/approval-record.md"
$required += "docs/reviews/wave-0.4/approval-record.md"
$required += "docs/reviews/wave-0.5/approval-record.md"
$required += "docs/reviews/wave-0.6/approval-record.md"
$required += "docs/reviews/wave-0.7/approval-record.md"
$required += "docs/reviews/wave-0.8/approval-record.md"
$required += "docs/reviews/wave-0.9/approval-record.md"
$required += "docs/reviews/wave-0.10/approval-record.md"
foreach ($r in $required) {
  $hit = Get-ChildItem -Path "$Root\$(Split-Path $r -Parent)" -Filter ((Split-Path $r -Leaf)) -ErrorAction SilentlyContinue
  if (-not $hit) { Write-Output "MISSING-DOC: $r"; $fail++ }
}
Write-Output ("check-docs: " + $(if ($fail -eq 0) { "PASS (all required documents present)" } else { "FAIL ($fail)" }))
exit $(if ($fail -gt 0) { 1 } else { 0 })
