<#
.SYNOPSIS
  Αντίγραφο ασφαλείας του ενεργού έργου BIM στον δίσκο αντιγράφων (BLD-01), με έλεγχο sha256 (BLD-07).

.DESCRIPTION
  - robocopy σε φάκελο ημερομηνίας: <Proorismos>\<yyyy-MM-dd>\
  - ΧΩΡΙΣ διαγραφές στον προορισμό (ποτέ /MIR, /PURGE, /MOV, /MOVE). Ό,τι υπάρχει ήδη εκεί μένει.
  - Ο F: είναι FAT32: αρχεία > 4 GB δεν χωρούν. Παραλείπονται ρητά (/MAX) και αναφέρονται, αντί να αποτύχουν στη
    μέση. Χρόνοι με ακρίβεια 2″ (/FFT), χωρίς ACL (/COPY:DAT).
  - Μετά την αντιγραφή: manifest sha256 κάθε αρχείου της πηγής (μορφή sha256sum, διαδρομές με «/») στον προορισμό,
    ως _antigrafo_manifest_<yyyy-MM-dd_HHmmss>.sha256 (νέο ανά εκτέλεση, κανένα δεν αντικαθίσταται), και
    ΕΠΑΝΕΛΕΓΧΟΣ: κάθε αρχείο του προορισμού ξαναδιαβάζεται και συγκρίνεται. Διαφορά ή απουσία = αποτυχία.
  - Log: <Pigi>\LOGS\antigrafo_<yyyy-MM-dd_HHmmss>.log (το τρέχον log εξαιρείται από αντιγραφή και manifest).
  - Κωδικός εξόδου: 0 = εντάξει, 1 = αποτυχία (και αποτυχία επανελέγχου), 2 = εντάξει αλλά παραλείφθηκαν αρχεία
    πάνω από το όριο.
  Προγραμματισμός στο Task Scheduler: ΜΟΝΟ πρόταση (README), δεν τον εγκαθιστά αυτό το script.

.PARAMETER Pigi
  Ο φάκελος του έργου. Χωρίς όρισμα: `antigrafo_pigi` της τοπικής ρύθμισης (tools\ergo_topika.ps1).
.PARAMETER Proorismos
  Ο φάκελος των αντιγράφων. Χωρίς όρισμα: `antigrafo_proorismos` της τοπικής ρύθμισης.
.PARAMETER Topika
  Άλλο αρχείο τοπικών ρυθμίσεων (προεπιλογή `%LOCALAPPDATA%\Pagonis\ergo.json`).
.PARAMETER SystimaArxeion
  Μόνο για δοκιμές: παρακάμπτει την ανίχνευση του συστήματος αρχείων του προορισμού (π.χ. 'FAT32').
.PARAMETER OrioArxeiou
  Μόνο για δοκιμές: όριο μεγέθους αρχείου σε bytes (0 = του συστήματος αρχείων: 4 GB − 1 στο FAT, κανένα αλλού).

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File tools\antigrafo_bim.ps1
#>
[CmdletBinding()]
param(
  [string]$Pigi = '',
  [string]$Proorismos = '',
  [string]$Imerominia = (Get-Date -Format 'yyyy-MM-dd'),
  [string]$SystimaArxeion = '',
  [long]$OrioArxeiou = 0,
  [string]$Topika = ''
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$ORIO_FAT32 = 4294967295  # bytes: μέγιστο μέγεθος αρχείου σε FAT32

function Lathos([string]$minima) {
  [Console]::Error.WriteLine("[antigrafo_bim] ✗ $minima")
  exit 1
}

# Σχετική διαδρομή με «/» (μορφή sha256sum, ίδια σε Windows και Linux).
function Sxetiki([string]$riza, [string]$plires) {
  return $plires.Substring($riza.Length).TrimStart('\').Replace('\', '/')
}

. (Join-Path $PSScriptRoot 'ergo_topika.ps1')
if (-not $Topika) { $Topika = TopikoArxeio }
try {
  if (-not $Pigi) { $Pigi = TopikiRythmisi 'antigrafo_pigi' $Topika }
  if (-not $Proorismos) { $Proorismos = TopikiRythmisi 'antigrafo_proorismos' $Topika }
} catch { Lathos $_.Exception.Message }

if ($Imerominia -notmatch '^\d{4}-\d{2}-\d{2}$') { Lathos "Μη έγκυρη ημερομηνία: $Imerominia" }
if (-not (Test-Path -LiteralPath $Pigi -PathType Container)) { Lathos "Δεν υπάρχει η πηγή: $Pigi" }

$pigiPlires = (Resolve-Path -LiteralPath $Pigi).Path.TrimEnd('\')
$stoxos = [IO.Path]::GetFullPath((Join-Path $Proorismos $Imerominia)).TrimEnd('\')
if ($stoxos.Equals($pigiPlires, [StringComparison]::OrdinalIgnoreCase) -or
  $stoxos.StartsWith($pigiPlires + '\', [StringComparison]::OrdinalIgnoreCase)) {
  Lathos "Ο προορισμός είναι μέσα στην πηγή: $stoxos"
}

$sfragida = Get-Date -Format 'yyyy-MM-dd_HHmmss'
$logFakelos = Join-Path $pigiPlires 'LOGS'
New-Item -ItemType Directory -Force -Path $logFakelos | Out-Null
$logOnoma = "antigrafo_$sfragida.log"
$log = Join-Path $logFakelos $logOnoma

# Σύστημα αρχείων του προορισμού (FAT ⇒ όριο 4 GB)
$fs = $SystimaArxeion
if (-not $fs) {
  try { $fs = (Get-Volume -DriveLetter ([IO.Path]::GetPathRoot($stoxos)).Substring(0, 1) -ErrorAction Stop).FileSystem }
  catch { $fs = 'άγνωστο' }
}
$orio = if ($OrioArxeiou -gt 0) { $OrioArxeiou } elseif ($fs -match '^FAT') { $ORIO_FAT32 } else { 0 }

$arxeiaPigis = @(Get-ChildItem -LiteralPath $pigiPlires -Recurse -File -Force |
    Where-Object { $_.FullName -ne $log } | Sort-Object FullName)
$megala = @($arxeiaPigis | Where-Object { $orio -gt 0 -and $_.Length -gt $orio })
$giaAntigrafi = @($arxeiaPigis | Where-Object { -not ($orio -gt 0 -and $_.Length -gt $orio) })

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
if ($orio -gt 0) { $orismata += "/MAX:$orio" }

$enarxi = Get-Date
"[antigrafo_bim] πηγή=$pigiPlires προορισμός=$stoxos σύστημα_αρχείων=$fs όριο=$orio" | Write-Host
& robocopy.exe @orismata
$kodikos = $LASTEXITCODE

# Manifest sha256 της πηγής + επανέλεγχος του προορισμού (3-2-1: ένα αντίγραφο αξίζει μόνο αν διαβάζεται σωστά)
$manifestOnoma = "_antigrafo_manifest_$sfragida.sha256"
$grammes = New-Object System.Collections.Generic.List[string]
$lathi = New-Object System.Collections.Generic.List[string]
foreach ($a in $giaAntigrafi) {
  $sxet = Sxetiki $pigiPlires $a.FullName
  $hashPigis = (Get-FileHash -LiteralPath $a.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
  $grammes.Add("$hashPigis  $sxet")
  $proor = Join-Path $stoxos ($sxet.Replace('/', '\'))
  if (-not (Test-Path -LiteralPath $proor -PathType Leaf)) { $lathi.Add("λείπει: $sxet"); continue }
  $hashProor = (Get-FileHash -LiteralPath $proor -Algorithm SHA256).Hash.ToLowerInvariant()
  if ($hashProor -ne $hashPigis) { $lathi.Add("διαφορετικό sha256: $sxet") }
}
[IO.File]::WriteAllLines((Join-Path $stoxos $manifestOnoma), $grammes, (New-Object System.Text.UTF8Encoding($false)))
$diarkeia = [Math]::Round(((Get-Date) - $enarxi).TotalSeconds, 1)

# robocopy: 0-7 = επιτυχία (με διάφορες σημαίες), >= 8 = αποτυχία
$apotelesma = if ($kodikos -ge 8 -or $lathi.Count -gt 0) { 1 } elseif ($megala.Count -gt 0) { 2 } else { 0 }

$perilipsi = @(
  '',
  "[antigrafo_bim] robocopy κωδικός=$kodikos διάρκεια=${diarkeia}s αποτέλεσμα=$apotelesma",
  "[antigrafo_bim] manifest: $manifestOnoma ($($grammes.Count) αρχεία) · επανέλεγχος: $(if ($lathi.Count) { "$($lathi.Count) ΣΦΑΛΜΑΤΑ" } else { 'εντάξει' })"
)
foreach ($l in $lathi) { $perilipsi += "[antigrafo_bim] ΕΠΑΝΕΛΕΓΧΟΣ ✗ $l" }
foreach ($m in $megala) {
  $perilipsi += ('[antigrafo_bim] ΠΑΡΑΛΕΙΦΘΗΚΕ (> όριο {0:N0} bytes, {1}): {2} ({3:N0} bytes)' -f $orio, $fs, $m.FullName, $m.Length)
}
$perilipsi | Write-Host
Add-Content -LiteralPath $log -Value $perilipsi -Encoding Unicode  # ίδια κωδικοποίηση με το /UNILOG (UTF-16)
exit $apotelesma
