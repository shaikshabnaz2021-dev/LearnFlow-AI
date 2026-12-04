# Deterministic: MVP/P1 scope consistency across PRD and traceability matrix
param([string]$Root = (Get-Location).Path)
$fail = 0
$prd = [System.IO.File]::ReadAllText("$Root\docs\spec\01-LEARNFLOW-PRD.md", [System.Text.Encoding]::UTF8)
$tm  = [System.IO.File]::ReadAllText("$Root\docs\planning\traceability-matrix.md", [System.Text.Encoding]::UTF8)

# 1. P1 features must not be marked M in PRD FR tables
$vsRows = [regex]::Matches($prd, '\| FR-VS-\d+ \|[^\n]*')
foreach ($r in $vsRows) { if ($r.Value -match '\|\s*M\s*\|') { Write-Output "SCOPE: VS row still MVP: $($r.Value)"; $fail++ } }
$acRows = [regex]::Matches($prd, '\| FR-AC-\d+ \|[^\n]*')
foreach ($r in $acRows) { if ($r.Value -match '\|\s*M\s*\|') { Write-Output "SCOPE: AC row still MVP: $($r.Value)"; $fail++ } }

# 2. P1 markers must exist
if ($prd -notmatch 'FR-VS-1 \|[^\n]*\| P1') { Write-Output "SCOPE: FR-VS not marked P1"; $fail++ }
if ($prd -notmatch 'FR-AC-1 \|[^\n]*\| P1') { Write-Output "SCOPE: FR-AC-1 not marked P1"; $fail++ }
if ($prd -notmatch 'Visual Learning Studio.*P1') { Write-Output "SCOPE: module table missing VS P1 marker"; $fail++ }
if ($prd -notmatch 'Application Coach.*P1') { Write-Output "SCOPE: module table missing AC P1 marker"; $fail++ }
if ($prd -notmatch '## 14\. Wave 0\.2 Scope Amendment Record') { Write-Output "SCOPE: scope amendment record missing"; $fail++ }

# 3. Traceability matrix must reflect P1
if ($tm -notmatch 'FR-VS-1\.\.5 .*P1') { Write-Output "SCOPE: traceability VS row not marked P1"; $fail++ }
if ($tm -notmatch 'FR-AC-1\.\.5 .*P1') { Write-Output "SCOPE: traceability AC row not marked P1"; $fail++ }

# 4. Five-agent architecture: all five agent names present in the stack spec's agent line and in ADR-004
$ts = [System.IO.File]::ReadAllText("$Root\docs\spec\02-TECH-STACK.md", [System.Text.Encoding]::UTF8)
foreach ($n in @("Knowledge","Memory","Tutor","Visual","Application")) {
  if ($ts -notmatch "Five agents.*$n") { Write-Output "SCOPE: agent '$n' missing from five-agent line in 02-TECH-STACK.md"; $fail++ }
}
$adr4 = Get-Content "$Root\docs\adr\ADR-004-langgraph.md" -Raw
if ($adr4 -notmatch 'Knowledge.*Memory.*Tutor.*Visual.*Application') { Write-Output "SCOPE: ADR-004 does not enumerate the five agents"; $fail++ }
if (-not ($prd -match 'deterministic')) { Write-Output "SCOPE: determinism language missing from PRD"; $fail++ }

# 5. MVP scope list must not include Visual Learning Studio or Application Coach
$inScope = [regex]::Match($prd, '\*\*In scope \(MVP\):\*\*([^\n]+)').Groups[1].Value
if ($inScope -match 'Visual Learning Studio') { Write-Output "SCOPE: Visual Learning Studio wrongly in MVP scope list"; $fail++ }
if ($inScope -match 'Application Coach') { Write-Output "SCOPE: Application Coach wrongly in MVP scope list"; $fail++ }

Write-Output ("check-scope: " + $(if ($fail -eq 0) { "PASS (MVP/P1 separation consistent; five agents present; determinism stated)" } else { "FAIL ($fail)" }))
exit $(if ($fail -gt 0) { 1 } else { 0 })
