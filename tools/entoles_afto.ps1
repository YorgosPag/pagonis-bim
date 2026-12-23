<#
.SYNOPSIS
  ΕΝΤ-ΑΥΤΟ-01 (#311): ένας γύρος του worker αυτόματων εντολών (από το Task Scheduler, κάθε 1′) + αποστολή της ουράς
  μηνυμάτων στο Telegram. ΔΕΝ εγκαθίσταται από εδώ· την εργασία των Windows τη στήνει ο Γιώργος.

.DESCRIPTION
  1. Κλείδωμα `<Riza>\.kleidoma` (μία εκτέλεση τη φορά· κλειδωμένο ⇒ τίποτα τώρα).
  2. `python -m pagonis_bim entoles-afto gyros --riza <Riza>`: αποφάσεις → δημοσίευση / απόρριψη · ΜΙΑ νέα εντολή σε WIP.
     Ο worker ΔΕΝ διαβάζει κλειδιά και δεν μιλά με το Telegram· γράφει μηνύματα στο `<Riza>\exerxomena\telegram\`.
  3. Κάθε μήνυμα της ουράς (με τη σειρά) πάει στο προσωπικό Telegram του Γιώργου, με τα κουμπιά του (callback_data
     `afto:<id>:egkrisi|aporripsi`), και μετακινείται στο `stalthikan\`. Αποτυχία ⇒ μένει για τον επόμενο γύρο.
  Κλειδί και chat id: ΜΟΝΟ από το `%LOCALAPPDATA%\Pagonis\egkriseis_telegram.xml` (DPAPI) / `.json`, όπως οι εγκρίσεις
  του pagonis-elegxoi· ποτέ σε αρχείο του git. Το bot των εγκρίσεων διαβάζει τα κουμπιά (getUpdates)· εδώ μόνο αποστολή.
  Κωδικός εξόδου: 0 = εντάξει (ή τίποτα να γίνει) · 1 = σφάλμα του worker ή αποτυχία αποστολής.

.PARAMETER Riza
  Ο φάκελος του worker (SHARED, WIP, eiserxomena, …). Υποχρεωτικός.
.PARAMETER Python
  Το python του venv (με εγκατεστημένο το pagonis_bim).
.PARAMETER EidopoiisiDokimis
  Μόνο για δοκιμές: τα μηνύματα γράφονται σε αυτό το αρχείο (μία γραμμή JSON το καθένα) αντί για το Telegram.
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File tools\entoles_afto.ps1 -Riza C:\PAGONIS_BIM\entoles_afto
#>
[CmdletBinding()]
param(
  [string]$Riza = '',
  [string]$Python = 'C:\pagonis-bim\.venv\Scripts\python.exe',
  [string]$EidopoiisiDokimis = ''
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$UTF8 = New-Object System.Text.UTF8Encoding($false)

if (-not $Riza) { [Console]::Error.WriteLine('λείπει το -Riza'); exit 2 }
if (-not (Test-Path -LiteralPath $Riza -PathType Container)) { [Console]::Error.WriteLine("δεν υπάρχει η ρίζα: $Riza"); exit 2 }

function Kleidose([string]$p) {
  try { return [IO.File]::Open($p, 'OpenOrCreate', 'ReadWrite', 'None') } catch [IO.IOException] { return $null }
}

# Ένα μήνυμα της ουράς ({text, reply_markup?}) στο Telegram· το chat_id μπαίνει ΕΔΩ, όχι από τον worker.
function Steile([string]$json) {
  $m = $json | ConvertFrom-Json
  if ($EidopoiisiDokimis) { [IO.File]::AppendAllText($EidopoiisiDokimis, ($m | ConvertTo-Json -Depth 8 -Compress) + "`n", $UTF8); return }
  $fakelos = Join-Path $env:LOCALAPPDATA 'Pagonis'
  $sec = Import-Clixml -LiteralPath (Join-Path $fakelos 'egkriseis_telegram.xml')
  $kleidi = (New-Object Net.NetworkCredential('x', $sec)).Password
  $chat = [string]((Get-Content -LiteralPath (Join-Path $fakelos 'egkriseis_telegram.json') -Raw -Encoding UTF8 | ConvertFrom-Json).chat_id)
  if ($chat -notmatch '^\d+$') { throw 'λείπει το chat id (egkriseis_telegram.json)' }
  $swma = [ordered]@{ chat_id = $chat; text = [string]$m.text }
  if ($m.PSObject.Properties['reply_markup']) { $swma.reply_markup = $m.reply_markup }
  [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
  $r = Invoke-RestMethod -Uri "https://api.telegram.org/bot$kleidi/sendMessage" -Method Post `
    -Body $UTF8.GetBytes(($swma | ConvertTo-Json -Depth 8 -Compress)) -ContentType 'application/json; charset=utf-8' -TimeoutSec 30
  if (-not $r.ok) { throw 'το Telegram δεν απάντησε ok' }
}

function SteileOura {
  $oura = Join-Path $Riza 'exerxomena\telegram'
  if (-not (Test-Path -LiteralPath $oura)) { return $true }
  $stalthikan = Join-Path $oura 'stalthikan'
  $ok = $true
  foreach ($a in @(Get-ChildItem -LiteralPath $oura -Filter '*.json' -File | Sort-Object Name)) {
    try {
      Steile ([IO.File]::ReadAllText($a.FullName, $UTF8))
      New-Item -ItemType Directory -Force -Path $stalthikan | Out-Null
      Move-Item -LiteralPath $a.FullName -Destination (Join-Path $stalthikan $a.Name) -Force
    } catch {
      [Console]::Error.WriteLine("[entoles_afto] αποστολή $($a.Name): $($_.Exception.Message)")
      $ok = $false
      break  # η σειρά των μηνυμάτων μετρά: τα υπόλοιπα στον επόμενο γύρο
    }
  }
  return $ok
}

$klPath = Join-Path $Riza '.kleidoma'
$kl = Kleidose $klPath
if (-not $kl) { Write-Host '[entoles_afto] τρέχει ήδη άλλη εκτέλεση· τίποτα τώρα'; exit 0 }
$kodikos = 0
try {
  $ErrorActionPreference = 'Continue'  # 5.1: το stderr του python δεν είναι σφάλμα του script· μετρά ο κωδικός εξόδου
  $exodos = & $Python -m pagonis_bim entoles-afto gyros --riza $Riza 2>&1 | ForEach-Object { "$_" }
  $kp = $LASTEXITCODE
  $ErrorActionPreference = 'Stop'
  $exodos | ForEach-Object { Write-Host "[entoles_afto] $_" }
  if ($kp -ne 0) {
    $kodikos = 1
    $keimeno = "⛔ Worker εντολών: σφάλμα (κωδικός $kp)`n" + ((@($exodos) | Select-Object -Last 15) -join "`n")
    $n = Join-Path $Riza 'exerxomena\telegram'
    New-Item -ItemType Directory -Force -Path $n | Out-Null
    $onoma = 'zz_sfalma_' + (Get-Date).ToString('yyyyMMddHHmmss') + '.json'
    [IO.File]::WriteAllText((Join-Path $n $onoma), (@{ text = $keimeno } | ConvertTo-Json -Compress), $UTF8)
  }
  if (-not (SteileOura)) { $kodikos = 1 }
} finally {
  $kl.Dispose(); Remove-Item -LiteralPath $klPath -Force -ErrorAction SilentlyContinue
}
exit $kodikos
