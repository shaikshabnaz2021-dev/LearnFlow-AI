# Deterministic: traceability matrix completeness (FR groups -> ADR mapping present)
param([string]$Root = (Get-Location).Path)
$fail = 0
$m = [System.IO.File]::ReadAllText("$Root\docs\planning\traceability-matrix.md", [System.Text.Encoding]::UTF8)
$frGroups = @("FR-KB","FR-KE","FR-VS","FR-SC","FR-MC","FR-AC","FR-LA","FR-PL")
foreach ($g in $frGroups) {
  $row = ($m -split "`n" | Where-Object { $_ -match "\| $g" } | Select-Object -First 1)
  if (-not $row) { Write-Output "TRACE: no row for $g"; $fail++; continue }
  if ($row -notmatch "ADR-\d{3}") { Write-Output "TRACE: $g row lacks ADR mapping: $row"; $fail++ }
}
# every FR group defined in the PRD must appear in the matrix
$prd = [System.IO.File]::ReadAllText("$Root\docs\spec\01-LEARNFLOW-PRD.md", [System.Text.Encoding]::UTF8)
$frIds = [regex]::Matches($prd, 'FR-[A-Z]{2}-\d+') | ForEach-Object { $_.Value } | Sort-Object -Unique
foreach ($fr in $frIds) {
  $g = ($fr -split '-')[1]
  if ($m -notmatch "\| FR-$g") { Write-Output "TRACE: FR group $g (e.g. $fr) missing from matrix"; $fail++ }
}
# every FR-XX-n must be covered by a matrix row range FR-XX-1..M with M >= n
$rangeRows = [regex]::Matches($m, '\| FR-([A-Z]{2})-1\.\.(\d+)') | ForEach-Object { @{ g = $_.Groups[1].Value; max = [int]$_.Groups[2].Value } }
foreach ($fr in $frIds) {
  $parts = $fr -split '-'
  $g = $parts[1]; $n = [int]$parts[2]
  $row = $rangeRows | Where-Object { $_.g -eq $g } | Select-Object -First 1
  if (-not $row) { continue } # group-missing already reported above
  if ($row.max -lt $n) { Write-Output "TRACE: $fr not covered by matrix range FR-$g-1..$($row.max)"; $fail++ }
}
Write-Output ("check-traceability: " + $(if ($fail -eq 0) { "PASS ($($frIds.Count) FR-IDs; all 8 FR groups present with ADR group-level mapping)" } else { "FAIL ($fail)" }))
exit $(if ($fail -gt 0) { 1 } else { 0 })
