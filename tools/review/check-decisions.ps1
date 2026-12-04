# Deterministic: duplicate decision identifiers + ADR<->D-ID mapping
param([string]$Root = (Get-Location).Path)
$fail = 0
$log = Get-Content "$Root\docs\spec\decisions\DECISION-LOG.md" -Raw
# collect D-xxx occurrences in the decision-ID column format "| D-xxx |"
$ids = [regex]::Matches($log, '\|\s*(D-\d{3})\s*\|') | ForEach-Object { $_.Groups[1].Value }
$dups = $ids | Group-Object | Where-Object { $_.Count -gt 1 }
foreach ($d in $dups) { Write-Output "DUPLICATE-DECISION: $($d.Name) appears $($d.Count)x in decision log"; $fail++ }
# mapping ADR-nn -> D-(nn+16) must be mentioned in each ADR
$adrs = Get-ChildItem "$Root\docs\adr" -Filter 'ADR-*.md'
foreach ($a in $adrs) {
  $n = [int]($a.Name -replace 'ADR-(\d{3}).*','$1')
  $expected = "D-$('{0:d3}' -f ($n + 16))"
  $t = Get-Content $a.FullName -Raw
  if ($t -notmatch [regex]::Escape($expected)) { Write-Output "MAPPING: $($a.Name) does not reference its decision entry $expected"; $fail++ }
  if (-not ($log -match [regex]::Escape($expected))) { Write-Output "MAPPING: decision log missing $expected for $($a.Name)"; $fail++ }
}
Write-Output ("check-decisions: " + $(if ($fail -eq 0) { "PASS ($($ids.Count) decision IDs, unique; ADR->D mapping complete)" } else { "FAIL ($fail)" }))
exit $(if ($fail -gt 0) { 1 } else { 0 })
