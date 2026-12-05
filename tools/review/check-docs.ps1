# Deterministic: required document presence for the current phase state
param([string]$Root = (Get-Location).Path)
$fail = 0
$required = @(
  "docs/spec/01-LEARNFLOW-PRD.md",
  "docs/spec/02-TECH-STACK.md",
  "docs/spec/03-SYSTEM-ARCHITECTURE.md",
  "docs/spec/04-AI-RAG-ARCHITECTURE.md",
  "docs/spec/05-MCP-INTEGRATION-SPEC.md",
  "docs/spec/14-AGENT-SKILLS-CATALOG.md",
  "docs/architecture/technology-stack-overview.md",
  "docs/architecture/logical-architecture-overview.md",
  "docs/spec/decisions/DECISION-LOG.md",
  "docs/planning/risk-register.md",
  "docs/planning/traceability-matrix.md",
  "docs/reports/wave-0.1-review.md",
  "docs/reports/wave-0.2-completion-report.md"
)
# ADR-001..014 currently required
1..14 | ForEach-Object { $required += "docs/adr/ADR-$('{0:d3}' -f $_)-*.md" }
foreach ($r in $required) {
  $hit = Get-ChildItem -Path "$Root\$(Split-Path $r -Parent)" -Filter ((Split-Path $r -Leaf)) -ErrorAction SilentlyContinue
  if (-not $hit) { Write-Output "MISSING-DOC: $r"; $fail++ }
}
Write-Output ("check-docs: " + $(if ($fail -eq 0) { "PASS (all required documents present)" } else { "FAIL ($fail)" }))
exit $(if ($fail -gt 0) { 1 } else { 0 })
