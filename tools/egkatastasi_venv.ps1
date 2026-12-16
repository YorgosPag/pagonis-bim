<#
.SYNOPSIS
  Φτιάχνει το <Riza>\.venv με την κλειδωμένη Python (3.13.17) και τα πακέτα του requirements.lock (μόνο με hashes),
  και εγκαθιστά το ίδιο το πακέτο κανονικά (pip install -e ., build backend hatchling από το lock).

.DESCRIPTION
  - Δεν κατεβάζει Python: χρησιμοποιεί την -Python (προεπιλογή C:\PAGONIS_BIM\_TOOLS\python-3.13.17, BLD-07).
  - Ελέγχει ότι η έκδοσή της είναι ακριβώς η -Ekdosi· αλλιώς σταματά.
  - Υπάρχον .venv με άλλη έκδοση: σταματά. Με -Xanaftiaxe το μετονομάζει σε .venv.palio-<ημερομηνία_ώρα> (ΔΕΝ το
    σβήνει) και φτιάχνει νέο.
  - Πακέτα: pip install --require-hashes --no-deps -r requirements.lock · μετά pip install --no-deps
    --no-build-isolation -e . (καμία λήψη: το hatchling έρχεται από το lock) · pip check.
  Κωδικός εξόδου: 0 = εντάξει, 1 = αποτυχία.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File tools\egkatastasi_venv.ps1
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File tools\egkatastasi_venv.ps1 -Xanaftiaxe
#>
[CmdletBinding()]
param(
  [string]$Riza = '',
  [string]$Python = 'C:\PAGONIS_BIM\_TOOLS\python-3.13.17\python.exe',
  [string]$Ekdosi = '3.13.17',
  [switch]$Xanaftiaxe
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
# στο PowerShell 5.1 το $PSScriptRoot δεν είναι διαθέσιμο στις προεπιλογές του param
if (-not $Riza) { $Riza = Split-Path -Parent $PSScriptRoot }

function Lathos([string]$minima) {
  [Console]::Error.WriteLine("[egkatastasi_venv] ✗ $minima")
  exit 1
}

# Η έκδοση ενός διερμηνέα (ή κενό αν δεν απαντά).
function EkdosiPython([string]$exe) {
  $v = & $exe -I -c 'import sys; print(\"%d.%d.%d\" % sys.version_info[:3])' 2>$null
  if ($LASTEXITCODE -ne 0 -or -not $v) { return '' }
  return ([string]$v).Trim()
}

if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { Lathos "δεν υπάρχει η Python: $Python" }
$vPython = EkdosiPython $Python
if ($vPython -ne $Ekdosi) { Lathos "η $Python είναι «$vPython», χρειάζεται ακριβώς $Ekdosi" }

$lock = Join-Path $Riza 'requirements.lock'
if (-not (Test-Path -LiteralPath $lock -PathType Leaf)) { Lathos "δεν υπάρχει το $lock" }
if (-not (Test-Path -LiteralPath (Join-Path $Riza 'pyproject.toml') -PathType Leaf)) { Lathos "δεν υπάρχει pyproject.toml στο $Riza" }

$venv = Join-Path $Riza '.venv'
$py = Join-Path $venv 'Scripts\python.exe'
if (Test-Path -LiteralPath $venv) {
  $vVenv = if (Test-Path -LiteralPath $py -PathType Leaf) { EkdosiPython $py } else { '' }
  if ($vVenv -ne $Ekdosi) {
    if (-not $Xanaftiaxe) { Lathos "το $venv είναι «$vVenv», όχι $Ekdosi· ξανατρέξε με -Xanaftiaxe (το παλιό μετονομάζεται, δεν σβήνεται)" }
    $palio = '{0}.palio-{1}' -f $venv, (Get-Date -Format 'yyyy-MM-dd_HHmmss')
    Rename-Item -LiteralPath $venv -NewName (Split-Path -Leaf $palio)
    Write-Host "[egkatastasi_venv] το παλιό .venv ($vVenv) μετονομάστηκε σε $palio"
  }
}
if (-not (Test-Path -LiteralPath $py -PathType Leaf)) {
  & $Python -I -m venv $venv
  if ($LASTEXITCODE -ne 0) { Lathos "το venv δεν φτιάχτηκε ($venv)" }
}

& $py -m pip install --disable-pip-version-check --require-hashes --no-deps -r $lock
if ($LASTEXITCODE -ne 0) { Lathos 'η εγκατάσταση των πακέτων από το lock απέτυχε' }
& $py -m pip install --disable-pip-version-check --no-deps --no-build-isolation -e $Riza
if ($LASTEXITCODE -ne 0) { Lathos 'η εγκατάσταση του πακέτου (pip install -e .) απέτυχε' }
& $py -m pip check --disable-pip-version-check
if ($LASTEXITCODE -ne 0) { Lathos 'pip check: ασυνέπεια εξαρτήσεων' }

& $py -m pagonis_bim --help | Select-Object -First 1
& $py -c 'import sys, ifcopenshell; print(sys.version.split()[0], ifcopenshell.version)'
exit $LASTEXITCODE
