<#
.SYNOPSIS
  Τρέχει όλα τα tests\powershell\*.Tests.ps1 (BLD-07). Ίδια εντολή τοπικά και στο CI.
.DESCRIPTION
  Προτιμά το Pester 3.4.0 που έχουν τα Windows (καμία λήψη)· αλλιώς ό,τι Pester υπάρχει. Τα τεστ είναι γραμμένα
  ώστε να τρέχουν και στις δύο σειρές (3.x και 5.x). Κωδικός εξόδου: 0 = όλα πέρασαν, 1 = κάποιο απέτυχε ή κανένα δεν έτρεξε.
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File tests\powershell\trexe_pester.ps1
#>
$ErrorActionPreference = 'Stop'
$diathesima = @(Get-Module -ListAvailable Pester | Sort-Object Version -Descending)
if (-not $diathesima) { [Console]::Error.WriteLine('δεν υπάρχει Pester'); exit 1 }
$pester = $diathesima | Where-Object { $_.Version -eq [version]'3.4.0' } | Select-Object -First 1
if (-not $pester) { $pester = $diathesima[0] }
Import-Module $pester.Path -Force
Write-Host "Pester $($pester.Version) · PowerShell $($PSVersionTable.PSVersion)"

if ($pester.Version.Major -ge 5) {
  $r = Invoke-Pester -Path $PSScriptRoot -PassThru -Output Detailed
} else {
  $r = Invoke-Pester -Script $PSScriptRoot -PassThru
}
Write-Host ("πέρασαν {0} · απέτυχαν {1}" -f $r.PassedCount, $r.FailedCount)
if ($r.FailedCount -gt 0 -or $r.PassedCount -eq 0) { exit 1 }
exit 0
