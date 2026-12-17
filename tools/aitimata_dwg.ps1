<#
.SYNOPSIS
  Αιτήματα DXF → DWG χωρίς παράδοση από τη συνομιλία (ΣΥΜΠ-07 σημ. 2, Κ-097): ο Claude γράφει αίτημα JSON, αυτό το
  script (από το Task Scheduler, κάθε 1′) το εκτελεί με accoreconsole και γράφει απάντηση JSON δίπλα του.

.DESCRIPTION
  Αίτημα `<Aitimata>\<ΗΗΗΗ-ΜΜ-ΗΗ_ΩΩΛΛ>.json` (UTF-8), γραμμένο ΜΟΝΟ από τον Claude:
    { "senario": "<.scr του Claude>", "senario_md5": "…",
      "fakelos_exodou": "<φάκελος>",
      "arxeia": [ { "dxf": "<διαδρομή>", "md5": "…" }, … ] }
  Σύμβαση σεναρίου: ανοίγει `<Ergasia>\in.dxf`, γράφει `<Ergasia>\out.dwg` και `<Ergasia>\out_rt.dxf` (διαδρομή χωρίς
  ελληνικά). Το σενάριο ΔΕΝ αλλάζει εδώ (Κ-097): ελέγχεται μόνο το md5 του.
  Ροή ανά αίτημα χωρίς απάντηση:
    1. Κλείδωμα: ένα για όλο το script (`<Ergasia>\.kleidoma`, μία εκτέλεση accoreconsole τη φορά) και ένα ανά αίτημα
       (`<όνομα>.kleidoma` δίπλα του). Κλειδωμένο ⇒ το αφήνει για τον επόμενο γύρο.
    2. Έλεγχοι ΠΡΙΝ από κάθε εκτέλεση: σενάριο + md5 · κάθε DXF + md5 · κανένα `.dwl` / `.dwl2` δίπλα στο DXF ή στην
       έξοδο · ο φάκελος εξόδου ΔΕΝ είναι φάκελος πηγής (τα κύρια DWG ποτέ) · κανένα αρχείο εξόδου δεν υπάρχει ήδη.
    3. Ανά DXF: αντίγραφο σε `<Ergasia>\in.dxf` → accoreconsole → φρέσκα out.dwg / out_rt.dxf → αντιγραφή σε
       `<έξοδος>\DWG\<όνομα>.dwg`, `<έξοδος>\RT\<όνομα>.dxf`, `<έξοδος>\LOG\<όνομα>.txt` (όνομα = όνομα του DXF).
    4. Απάντηση `<όνομα>_ΑΠΑΝΤΗΣΗ.json`: md5, χρόνοι, κωδικοί εξόδου, γραμμές σφάλματος. Σφάλμα ⇒ "katastasi": "ΣΤΟΠ"
       και ειδοποίηση Telegram (ποτέ σιωπηλά· αν αποτύχει κι αυτή, γράφεται στην απάντηση και ο κωδικός εξόδου είναι 1).
  Κωδικός εξόδου: 0 = όλα εντάξει (ή τίποτα να γίνει) · 1 = τουλάχιστον ένα ΣΤΟΠ ή αποτυχία ειδοποίησης.

.PARAMETER EidopoiisiDokimis
  Μόνο για δοκιμές: η ειδοποίηση γράφεται σε αυτό το αρχείο αντί για το Telegram.
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File tools\aitimata_dwg.ps1
#>
[CmdletBinding()]
param(
  [string]$Aitimata = 'F:\Shared\Pagonis - Ecobuild\ΕΡΓΑ\ΖΕΡΒΑ_ΚΟΛΟΚΥΘΑ_ΣΜΥΡΝΗΣ_ΕΥΟΣΜΟΣ\015_ΠΡΟΜΕΛΕΤΕΣ\ΣΧΕΔΙΟ_ΓΡΗΓΟΡΗ\ΦΩΤΟΡΕΑΛΙΣΜΟΙ\_CLAUDE\AUTOCAD\_ΑΙΤΗΜΑΤΑ_DWG',
  [string]$Ergasia = 'C:\tmp\pgh_dwg',
  [string]$Accoreconsole = 'C:\Program Files\Autodesk\AutoCAD 2021\accoreconsole.exe',
  [int]$OrioDeyteroleptwn = 900,
  [string]$EidopoiisiDokimis = ''
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$KATALIXI = '_ΑΠΑΝΤΗΣΗ'
$UTF8 = New-Object System.Text.UTF8Encoding($false)

function Md5([string]$p) { (Get-FileHash -LiteralPath $p -Algorithm MD5).Hash.ToLowerInvariant() }
function Ora { (Get-Date).ToString('yyyy-MM-ddTHH:mm:ss') }

# Αποκλειστικό κλείδωμα αρχείου· $null αν το κρατά άλλη διεργασία. Αρχείο που έμεινε από κατάρρευση δεν κρατιέται ⇒ ανοίγει.
function Kleidose([string]$p) {
  try { return [IO.File]::Open($p, 'OpenOrCreate', 'ReadWrite', 'None') } catch [IO.IOException] { return $null }
}
function Xekleidose($rei, [string]$p) {
  if ($rei) { $rei.Dispose(); Remove-Item -LiteralPath $p -Force -ErrorAction SilentlyContinue }
}

# Ειδοποίηση στο προσωπικό Telegram του Γιώργου (ίδιο bot και ίδια ρύθμιση DPAPI με τις εγκρίσεις του pagonis-elegxoi).
function Eidopoiise([string]$keimeno) {
  if ($EidopoiisiDokimis) { [IO.File]::AppendAllText($EidopoiisiDokimis, $keimeno + "`n", $UTF8); return }
  $fakelos = Join-Path $env:LOCALAPPDATA 'Pagonis'
  $sec = Import-Clixml -LiteralPath (Join-Path $fakelos 'egkriseis_telegram.xml')
  $kleidi = (New-Object Net.NetworkCredential('x', $sec)).Password
  $chat = [string]((Get-Content -LiteralPath (Join-Path $fakelos 'egkriseis_telegram.json') -Raw -Encoding UTF8 | ConvertFrom-Json).chat_id)
  if ($chat -notmatch '^\d+$') { throw 'λείπει το chat id (egkriseis_telegram.json)' }
  [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
  $swma = $UTF8.GetBytes((@{ chat_id = $chat; text = $keimeno } | ConvertTo-Json -Compress))
  $r = Invoke-RestMethod -Uri "https://api.telegram.org/bot$kleidi/sendMessage" -Method Post -Body $swma `
    -ContentType 'application/json; charset=utf-8' -TimeoutSec 30
  if (-not $r.ok) { throw 'το Telegram δεν απάντησε ok' }
}

# Το accoreconsole γράφει UTF-16· ό,τι άλλο (π.χ. ψεύτικο των δοκιμών) διαβάζεται ως UTF-8.
function DiavaseLog([string]$p) {
  if (-not (Test-Path -LiteralPath $p)) { return '' }
  $b = [IO.File]::ReadAllBytes($p)
  if ($b.Length -ge 2 -and ($b[1] -eq 0 -or ($b[0] -eq 0xFF -and $b[1] -eq 0xFE))) { return [Text.Encoding]::Unicode.GetString($b).Replace("`0", '') }
  return $UTF8.GetString($b)
}

# Έλεγχοι πριν από κάθε εκτέλεση· επιστρέφει λίστα σφαλμάτων (κενή = εντάξει).
function Elegxoi($a, [string]$exodos) {
  $s = New-Object System.Collections.Generic.List[string]
  if (-not (Test-Path -LiteralPath $a.senario -PathType Leaf)) { $s.Add("λείπει το σενάριο: $($a.senario)") }
  elseif ((Md5 $a.senario) -ne ([string]$a.senario_md5).ToLowerInvariant()) { $s.Add("md5 σεναρίου: $(Md5 $a.senario) ≠ $($a.senario_md5)") }
  foreach ($x in @($a.arxeia)) {
    $dxf = [string]$x.dxf; $fak = Split-Path -Parent $dxf; $vasi = [IO.Path]::GetFileNameWithoutExtension($dxf)
    if (-not (Test-Path -LiteralPath $dxf -PathType Leaf)) { $s.Add("λείπει: $dxf"); continue }
    $m = Md5 $dxf
    if ($m -ne ([string]$x.md5).ToLowerInvariant()) { $s.Add("md5 $vasi : $m ≠ $($x.md5)") }
    foreach ($dwl in @("$vasi.dwl", "$vasi.dwl2")) {
      foreach ($f in @($fak, (Join-Path $exodos 'DWG'))) {
        if (Test-Path -LiteralPath (Join-Path $f $dwl)) { $s.Add("ανοιχτό σχέδιο: $(Join-Path $f $dwl)") }
      }
    }
    if ([IO.Path]::GetFullPath($fak).TrimEnd('\') -ieq [IO.Path]::GetFullPath($exodos).TrimEnd('\')) {
      $s.Add("ο φάκελος εξόδου είναι ο φάκελος πηγής ($fak): τα κύρια DWG δεν γράφονται ποτέ από εδώ")
    }
    foreach ($e in @("DWG\$vasi.dwg", "RT\$vasi.dxf")) {
      if (Test-Path -LiteralPath (Join-Path $exodos $e)) { $s.Add("υπάρχει ήδη: $(Join-Path $exodos $e)") }
    }
  }
  if (@($a.arxeia).Count -eq 0) { $s.Add('κανένα DXF στο αίτημα') }
  return , $s
}

# Ένα DXF: αντίγραφο → accoreconsole → αντιγραφή αποτελεσμάτων. Επιστρέφει την εγγραφή της απάντησης.
function Metatropi([string]$dxf, [string]$scr, [string]$exodos) {
  $vasi = [IO.Path]::GetFileNameWithoutExtension($dxf)
  $in = Join-Path $Ergasia 'in.dxf'; $dwg = Join-Path $Ergasia 'out.dwg'; $rt = Join-Path $Ergasia 'out_rt.dxf'
  $log = Join-Path $Ergasia 'konsola.txt'
  foreach ($p in @($in, $dwg, $rt, $log)) { Remove-Item -LiteralPath $p -Force -ErrorAction SilentlyContinue }
  Copy-Item -LiteralPath $dxf -Destination $in
  $enarxi = Get-Date
  $entoli = "`"`"$Accoreconsole`" /i `"$in`" /s `"$scr`" /l en-US > `"$log`" 2>&1`""
  $p = Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', $entoli -WindowStyle Hidden -PassThru
  $null = $p.Handle  # κρατά τη λαβή ώστε να διαβαστεί ο κωδικός εξόδου
  $kodikos = if ($p.WaitForExit($OrioDeyteroleptwn * 1000)) { $p.ExitCode } else { & taskkill.exe /PID $p.Id /T /F 2>&1 | Out-Null; 'ΛΗΞΗ ΧΡΟΝΟΥ' }  # /T: και το accoreconsole
  $keimeno = DiavaseLog $log
  $lathi = @($keimeno -split "`r?`n" | Where-Object { $_ -match '(?i)error|invalid|unknown command|cannot|failed|not found' } |
      ForEach-Object { $_.Trim() } | Select-Object -First 20)
  $e = [ordered]@{ dxf = $dxf; kodikos_exodou = $kodikos; diarkeia_s = [Math]::Round(((Get-Date) - $enarxi).TotalSeconds, 1)
    grammes_sfalmatos = $lathi; dwg = $null; dwg_md5 = $null; rt = $null; rt_md5 = $null; log = $null }
  foreach ($f in @('DWG', 'RT', 'LOG')) { New-Item -ItemType Directory -Force -Path (Join-Path $exodos $f) | Out-Null }
  $e.log = Join-Path $exodos "LOG\$vasi.txt"
  if (Test-Path -LiteralPath $log) { Copy-Item -LiteralPath $log -Destination $e.log }
  foreach ($zeugos in @(@($dwg, 'dwg', "DWG\$vasi.dwg"), @($rt, 'rt', "RT\$vasi.dxf"))) {
    $pig = $zeugos[0]
    if ((Test-Path -LiteralPath $pig) -and (Get-Item -LiteralPath $pig).LastWriteTime -ge $enarxi.AddSeconds(-2)) {
      $stoxos = Join-Path $exodos $zeugos[2]
      Copy-Item -LiteralPath $pig -Destination $stoxos
      $e[$zeugos[1]] = $stoxos; $e[$zeugos[1] + '_md5'] = Md5 $stoxos
    }
  }
  return $e
}

function Ekteleese([IO.FileInfo]$arxeio) {
  $onoma = $arxeio.BaseName
  $apantisi = [ordered]@{ aitima = $arxeio.Name; katastasi = 'ΟΚ'; enarxi = (Ora); telos = $null; sfalmata = @(); arxeia = @(); eidopoiisi = $null }
  try {
    $a = Get-Content -LiteralPath $arxeio.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
    $exodos = [string]$a.fakelos_exodou
    if (-not $exodos) { throw 'λείπει το fakelos_exodou' }
    $sfalmata = Elegxoi $a $exodos
    if ($sfalmata.Count) { $apantisi.sfalmata = @($sfalmata) }
    else {
      New-Item -ItemType Directory -Force -Path $Ergasia | Out-Null
      $scr = Join-Path $Ergasia 'senario.scr'
      Copy-Item -LiteralPath $a.senario -Destination $scr -Force
      foreach ($x in @($a.arxeia)) {
        $e = Metatropi ([string]$x.dxf) $scr $exodos
        $e['md5_eisodou'] = Md5 ([string]$x.dxf)
        $apantisi.arxeia += $e
        if ($e.kodikos_exodou -ne 0 -or -not $e.dwg -or -not $e.rt) {
          $apantisi.sfalmata += "$([IO.Path]::GetFileName([string]$x.dxf)): κωδικός $($e.kodikos_exodou), DWG $([bool]$e.dwg), RT $([bool]$e.rt)"
          break  # ΣΤΟΠ στον πρώτο όροφο που απέτυχε
        }
      }
    }
  } catch { $apantisi.sfalmata += "σφάλμα: $($_.Exception.Message)" }
  if (@($apantisi.sfalmata).Count) { $apantisi.katastasi = 'ΣΤΟΠ' }
  $apantisi.telos = Ora
  $ok = $true
  if ($apantisi.katastasi -eq 'ΣΤΟΠ') {
    try { Eidopoiise ("⛔ Αίτημα DWG $onoma — ΣΤΟΠ`n" + (@($apantisi.sfalmata) -join "`n")); $apantisi.eidopoiisi = 'στάλθηκε' }
    catch { $apantisi.eidopoiisi = "ΑΠΕΤΥΧΕ: $($_.Exception.Message)"; $ok = $false }
  }
  $json = $apantisi | ConvertTo-Json -Depth 6
  [IO.File]::WriteAllText((Join-Path $arxeio.DirectoryName "$onoma$KATALIXI.json"), $json, $UTF8)
  return ($ok -and $apantisi.katastasi -eq 'ΟΚ')
}

if (-not (Test-Path -LiteralPath $Aitimata -PathType Container)) { exit 0 }
$ekkremi = @(Get-ChildItem -LiteralPath $Aitimata -Filter '*.json' -File | Where-Object {
    $_.BaseName -notlike "*$KATALIXI" -and -not (Test-Path -LiteralPath (Join-Path $_.DirectoryName "$($_.BaseName)$KATALIXI.json"))
  } | Sort-Object Name)
if (-not $ekkremi.Count) { exit 0 }

New-Item -ItemType Directory -Force -Path $Ergasia | Out-Null
$genikoKl = Join-Path $Ergasia '.kleidoma'
$geniko = Kleidose $genikoKl
if (-not $geniko) { Write-Host '[aitimata_dwg] τρέχει ήδη άλλη εκτέλεση· τίποτα τώρα'; exit 0 }
$kodikosExodou = 0
try {
  foreach ($arxeio in $ekkremi) {
    $kl = Join-Path $arxeio.DirectoryName "$($arxeio.BaseName).kleidoma"
    $rei = Kleidose $kl
    if (-not $rei) { continue }
    try {
      if (Test-Path -LiteralPath (Join-Path $arxeio.DirectoryName "$($arxeio.BaseName)$KATALIXI.json")) { continue }
      if (-not (Ekteleese $arxeio)) { $kodikosExodou = 1 }
      Write-Host "[aitimata_dwg] $($arxeio.Name) → απάντηση"
    } finally { Xekleidose $rei $kl }
  }
} finally { Xekleidose $geniko $genikoKl }
exit $kodikosExodou
