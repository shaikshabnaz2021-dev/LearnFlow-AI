# Deterministic: git baseline change report for previously approved content
# Usage: .\baseline-diff.ps1 -Baseline <ref|sha> [-Head <ref>] [-OutFile <path>]
param(
  [string]$Baseline = "",
  [string]$Head = "HEAD",
  [string]$OutFile = ""
)
if (-not $Baseline) { Write-Output "baseline-diff: FAIL (no baseline specified)"; exit 1 }
$files = git diff --stat $Baseline $Head
$out = @()
$out += "# Baseline Diff - $Baseline..$Head"
$out += ""
$out += "Generated: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
$out += "Scope: full repository"
$out += ""
$out += "## Changed files (all paths, previously approved content included)"
$out += '```'
$out += (git diff --name-status $Baseline $Head)
$out += '```'
$out += ""
$out += "## Diff stat"
$out += '```'
$out += (git diff --stat $Baseline $Head)
$out += '```'
$report = $out -join "`n"
if ($OutFile) { $d = Split-Path $OutFile -Parent; New-Item -ItemType Directory -Force -Path $d | Out-Null; [System.IO.File]::WriteAllText($OutFile, $report) }
$changed = (git diff --name-only $Baseline $Head -- docs .kiro | Measure-Object).Count
Write-Output "baseline-diff: $changed files changed between $Baseline and $Head"
exit 0
