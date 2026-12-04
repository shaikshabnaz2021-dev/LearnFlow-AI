# Deterministic: markdown link integrity + ADR reference existence
param([string]$Root = (Get-Location).Path)
$fail = 0
$mds = Get-ChildItem -Recurse -Filter *.md -Path "$Root\docs", "$Root\.kiro" -ErrorAction SilentlyContinue
foreach ($f in $mds) {
  $text = Get-Content $f.FullName -Raw
  # relative markdown links
  $rel = [regex]::Matches($text, '\[[^\]]*\]\((?!http)([^)#]+)')
  foreach ($m in $rel) {
    $target = Join-Path $f.DirectoryName ($m.Groups[1].Value -replace '/','\')
    if (-not (Test-Path $target)) { Write-Output "BROKEN-LINK: $($f.FullName) -> $($m.Groups[1].Value)"; $fail++ }
  }
  # ADR references
  $adrs = [regex]::Matches($text, 'ADR-\d{3}') | ForEach-Object { $_.Value } | Sort-Object -Unique
  foreach ($a in $adrs) {
    if (-not (Get-ChildItem "$Root\docs\adr" -Filter "$a-*.md" -ErrorAction SilentlyContinue)) { Write-Output "MISSING-ADR-REF: $($f.Name) references $a"; $fail++ }
  }
}
Write-Output ("check-links: " + $(if ($fail -eq 0) { "PASS (0 broken)" } else { "FAIL ($fail)" }))
exit $(if ($fail -gt 0) { 1 } else { 0 })
