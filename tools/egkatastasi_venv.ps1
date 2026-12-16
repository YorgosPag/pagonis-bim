<#
.SYNOPSIS
  Φτιάχνει το C:\pagonis-bim\.venv με Python 3.13 και τα πακέτα του requirements.lock (μόνο με hashes).
  Γράφει και ένα pagonis_bim.pth ώστε το `python -m pagonis_bim` να βρίσκει το src\ χωρίς εγκατάσταση πακέτου.
  Δεν κατεβάζει Python: χρησιμοποιεί την 3.13 που υπάρχει (py -3.13).
#>
[CmdletBinding()]
param([string]$Riza = '')
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
# στο PowerShell 5.1 το $PSScriptRoot δεν είναι διαθέσιμο στις προεπιλογές του param
if (-not $Riza) { $Riza = Split-Path -Parent $PSScriptRoot }

$venv = Join-Path $Riza '.venv'
$py = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path -LiteralPath $py)) {
  & py -3.13 -m venv $venv
  if ($LASTEXITCODE -ne 0) { Write-Error 'Δεν βρέθηκε Python 3.13 (py -3.13).'; exit 1 }
}
& $py -m pip install --require-hashes --no-deps -r (Join-Path $Riza 'requirements.lock')
if ($LASTEXITCODE -ne 0) { Write-Error 'Η εγκατάσταση των πακέτων απέτυχε.'; exit 1 }

# PowerShell 5.1: τα " μέσα σε όρισμα εξωτερικού προγράμματος χάνονται αν δεν γραφτούν ως \"
$site = (& $py -c 'import sysconfig; print(sysconfig.get_path(\"purelib\"))').Trim()
Set-Content -LiteralPath (Join-Path $site 'pagonis_bim.pth') -Value (Join-Path $Riza 'src') -Encoding ASCII
& $py -m pagonis_bim --help | Select-Object -First 1
& $py -c 'import ifcopenshell; print(ifcopenshell.version)'
exit $LASTEXITCODE
