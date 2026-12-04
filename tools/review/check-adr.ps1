# Deterministic: ADR required sections, numbering, status values
param([string]$Root = (Get-Location).Path)
$fail = 0
$adrs = Get-ChildItem "$Root\docs\adr" -Filter 'ADR-*.md' | Sort-Object Name
if ($adrs.Count -eq 0) { Write-Output "check-adr: FAIL (no ADRs found)"; exit 1 }
$required = @("Status","Context","Problem statement","Decision","Alternatives considered","Advantages","Disadvantages","Security implications","Cost implications","Operational implications","Consequences","Related decisions")
$validStatus = @("Proposed","Accepted","Superseded","Deferred","Rejected")
$nums = @()
foreach ($a in $adrs) {
  if ($a.Name -notmatch 'ADR-(\d{3})-') { Write-Output "BAD-NAME: $($a.Name)"; $fail++; continue }
  $nums += [int]$Matches[1]
  $t = Get-Content $a.FullName -Raw
  foreach ($r in $required) { if ($t -notmatch [regex]::Escape($r)) { Write-Output "MISSING-SECTION: $($a.Name) -> $r"; $fail++ } }
  if ($t -match '\*\*Status:\*\*\s*([A-Za-z]+)') { $s = $Matches[1]; if ($validStatus -notcontains $s) { Write-Output "BAD-STATUS: $($a.Name) -> $s"; $fail++ } }
}
$nums = $nums | Sort-Object -Unique
$expected = 1..($adrs.Count)
$gaps = $expected | Where-Object { $nums -notcontains $_ }
if ($gaps) { foreach ($g in $gaps) { Write-Output "GAP: missing ADR number $g"; $fail++ } }
if (($nums | Measure-Object).Count -ne ($nums | Select-Object -Unique).Count) { } # sorted-unique already
Write-Output ("check-adr: " + $(if ($fail -eq 0) { "PASS ($($adrs.Count) ADRs, sequential 1..$($adrs.Count))" } else { "FAIL ($fail)" }))
exit $(if ($fail -gt 0) { 1 } else { 0 })
