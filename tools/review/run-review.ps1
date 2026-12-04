# Orchestrator: run all deterministic review checks, write validation-results.md
# Usage: .\run-review.ps1 -WaveId <wave-0.3> [-Baseline <sha>] [-Root <repo>]
param(
  [Parameter(Mandatory=$true)][string]$WaveId,
  [string]$Baseline = "",
  [string]$Root = (Get-Location).Path
)
Set-StrictMode -Off
$scriptDir = "$Root\tools\review"
$results = @()
$results += "# Validation Results - $WaveId"
$results += ""
$results += "Run: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') | Root: $Root"
$results += ""

$checks = @("check-links.ps1","check-adr.ps1","check-decisions.ps1","check-docs.ps1","check-traceability.ps1","check-scope.ps1")
foreach ($c in $checks) {
  Write-Output "--- $c ---"
  $out = & powershell -NoProfile -ExecutionPolicy Bypass -File "$scriptDir\$c" -Root $Root 2>&1
  $code = $LASTEXITCODE
  $out | ForEach-Object { Write-Output $_ }
  $results += "### $c (exit $code)"
  $results += '```'
  $results += ($out -join "`n")
  $results += '```'
  $results += ""
}
if ($Baseline) {
  $outDir = "$Root\docs\reviews\$WaveId"
  New-Item -ItemType Directory -Force -Path $outDir | Out-Null
  & powershell -NoProfile -ExecutionPolicy Bypass -File "$scriptDir\baseline-diff.ps1" -Baseline $Baseline -OutFile "$outDir\baseline-diff.md" | Out-Null
  $results += "### baseline-diff.ps1"
  $results += '```'
  $results += (Get-Content "$outDir\baseline-diff.md" -Raw)
  $results += '```'
}
$outDir2 = "$Root\docs\reviews\$WaveId"
New-Item -ItemType Directory -Force -Path $outDir2 | Out-Null
[System.IO.File]::WriteAllText("$outDir2\validation-results.md", ($results -join "`n"))
Write-Output "Wrote: $outDir2\validation-results.md"
