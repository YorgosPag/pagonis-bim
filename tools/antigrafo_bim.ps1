<#
.SYNOPSIS
  Αντίγραφο ασφαλείας του ενεργού έργου BIM (C:\PAGONIS_BIM\KOLEVO) στον F: (BLD-01).

.DESCRIPTION
  - robocopy σε φάκελο ημερομηνίας: <Proorismos>\<yyyy-MM-dd>\
  - ΧΩΡΙΣ διαγραφές στον προορισμό (ποτέ /MIR, /PURGE, /MOV, /MOVE).
  - Ο F: είναι FAT32: αρχεία > 4 GB δεν χωρούν. Παραλείπονται ρητά (/MAX) και αναφέρονται, αντί να
    αποτύχουν στη μέση. Χρόνοι με ακρίβεια 2″ (/FFT), χωρίς ACL (/COPY:DAT).
  - Log: <Pigi>\LOGS\antigrafo_<yyyy-MM-dd_HHmmss>.log (το τρέχον log εξαιρείται από την αντιγραφή).
  - Κωδικός εξόδου: 0 = εντάξει, 1 = αποτυχία, 2 = εντάξει αλλά παραλείφθηκαν αρχεία > 4 GB.
  Προγραμματισμός στο Task Scheduler: ΜΟΝΟ πρόταση (README), δεν τον εγκαθιστά αυτό το script.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File tools\antigrafo_bim.ps1
#>
[CmdletBinding()]
param(
  [string]$Pigi = 'C:\PAGONIS_BIM\KOLEVO',
  [string]$Proorismos = 'F:\Shared\Pagonis - Ecobuild\ΕΡΓΑ\ΖΕΡΒΑ_ΚΟΛΟΚΥΘΑ_ΣΜΥΡΝΗΣ_ΕΥΟΣΜΟΣ\015_ΠΡΟΜΕΛΕΤΕΣ\ΣΧΕΔΙΟ_ΓΡΗΓΟΡΗ\ΦΩΤΟΡΕΑΛΙΣΜΟΙ\_BIM_ANTIGRAFA',
  [string]$Imerominia = (Get-Date -Format 'yyyy-MM-dd')
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$ORIO_FAT32 = 4294967295  # bytes: μέγιστο μέγεθος αρχείου σε FAT32

if ($Imerominia -notmatch '^\d{4}-\d{2}-\d{2}$') { Write-Error "Μη έγκυρη ημερομηνία: $Imerominia"; exit 1 }
if (-not (Test-Path -LiteralPath $Pigi -PathType Container)) { Write-Error "Δεν υπάρχει η πηγή: $Pigi"; exit 1 }

$pigiPlires = (Resolve-Path -LiteralPath $Pigi).Path.TrimEnd('\')
$stoxos = Join-Path $Proorismos $Imerominia
if ($stoxos.StartsWith($pigiPlires + '\', [StringComparison]::OrdinalIgnoreCase)) {
  Write-Error "Ο προορισμός είναι μέσα στην πηγή: $stoxos"; exit 1
}

$logFakelos = Join-Path $pigiPlires 'LOGS'
New-Item -ItemType Directory -Force -Path $logFakelos | Out-Null
$logOnoma = 'antigrafo_{0}.log' -f (Get-Date -Format 'yyyy-MM-dd_HHmmss')
$log = Join-Path $logFakelos $logOnoma

# Σύστημα αρχείων του προορισμού (FAT32 ⇒ όριο 4 GB)
$riza = [IO.Path]::GetPathRoot($Proorismos)
$fs = $null
try { $fs = (Get-Volume -DriveLetter $riza.Substring(0, 1) -ErrorAction Stop).FileSystem } catch { $fs = 'άγνωστο' }
$fat = $fs -match '^FAT'

$megala = @()
if ($fat) {
  $megala = @(Get-ChildItem -LiteralPath $pigiPlires -Recurse -File -Force -ErrorAction SilentlyContinue |
      Where-Object { $_.Length -gt $ORIO_FAT32 })
}

New-Item -ItemType Directory -Force -Path $stoxos | Out-Null

$orismata = @(
  $pigiPlires, $stoxos,
  '/E',            # όλοι οι υποφάκελοι, και οι κενοί
  '/COPY:DAT',     # δεδομένα, ιδιότητες, χρόνοι (όχι ACL: ο FAT32 δεν τα κρατά)
  '/DCOPY:T',
  '/FFT',          # χρόνοι FAT (ακρίβεια 2″), ώστε να μην ξαναντιγράφονται άσκοπα
  '/XJ',           # χωρίς junctions (αποφυγή βρόχων)
  '/R:2', '/W:5',
  '/NP',
  "/UNILOG:$log",  # νέο αρχείο ανά εκτέλεση: UTF-16 με BOM (το /UNILOG+ σε νέο αρχείο γράφει ANSI — μετρημένο)
  '/TEE',
  '/XF', $logOnoma
)
if ($fat) { $orismata += "/MAX:$ORIO_FAT32" }

$enarxi = Get-Date
"[antigrafo_bim] πηγή=$pigiPlires προορισμός=$stoxos σύστημα_αρχείων=$fs" | Write-Host
& robocopy.exe @orismata
$kodikos = $LASTEXITCODE
$diarkeia = [Math]::Round(((Get-Date) - $enarxi).TotalSeconds, 1)

# robocopy: 0-7 = επιτυχία (με διάφορες σημαίες), >= 8 = αποτυχία
$apotelesma = if ($kodikos -ge 8) { 1 } elseif ($megala.Count -gt 0) { 2 } else { 0 }

$perilipsi = @(
  '',
  "[antigrafo_bim] robocopy κωδικός=$kodikos διάρκεια=${diarkeia}s αποτέλεσμα=$apotelesma"
)
foreach ($m in $megala) {
  $perilipsi += ('[antigrafo_bim] ΠΑΡΑΛΕΙΦΘΗΚΕ (> 4 GB, FAT32): {0} ({1:N0} bytes)' -f $m.FullName, $m.Length)
}
$perilipsi | Write-Host
Add-Content -LiteralPath $log -Value $perilipsi -Encoding Unicode  # ίδια κωδικοποίηση με το /UNILOG (UTF-16)
exit $apotelesma
