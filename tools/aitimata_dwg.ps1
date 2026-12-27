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
  Λευκή λίστα (`tools\aitimata_dwg_senaria.json`, στο repository· αλλαγή μόνο με PR): επιτρεπόμενα σενάρια κατά md5 και
  ρίζες διαδρομών. Το md5 μέσα στο αίτημα ελέγχει μόνο ακεραιότητα· το ΠΟΙΟΣ ενέκρινε το σενάριο το λέει η λίστα.
  Ροή ανά αίτημα χωρίς απάντηση:
    1. Κλείδωμα: ένα για όλο το script (`<Ergasia>\.kleidoma`, μία εκτέλεση accoreconsole τη φορά) και ένα ανά αίτημα
       (`<όνομα>.kleidoma` δίπλα του). Κλειδωμένο ⇒ το αφήνει για τον επόμενο γύρο.
    2. Έλεγχοι ΠΡΙΝ από κάθε εκτέλεση: τύποι του JSON (`senario` / `senario_md5` / `fakelos_exodou` κείμενο ·
       `arxeia` πίνακας με `dxf` / `md5` κείμενο — αλλιώς ΣΤΟΠ πριν από κάθε άλλο έλεγχο) · σενάριο στη λευκή λίστα + md5 · κάθε DXF + md5 · DXF και φάκελος εξόδου μόνο
       κάτω από τις ρίζες της λίστας, χωρίς `..` · κανένα `.dwl` / `.dwl2` δίπλα στο DXF ή στην έξοδο · ο φάκελος
       εξόδου ΔΕΝ είναι φάκελος πηγής (τα κύρια DWG ποτέ) · κανένα αρχείο εξόδου δεν υπάρχει ήδη.
    3. Ανά DXF: αντίγραφο σε `<Ergasia>\in.dxf` → md5 των ΑΝΤΙΓΡΑΦΩΝ (`in.dxf`, `senario.scr`) αμέσως πριν από το
       accoreconsole (ό,τι άλλαξε μετά τον έλεγχο ⇒ ΣΤΟΠ) → φύλακας προφίλ AutoCAD γύρω από το accoreconsole →
       φρέσκα out.dwg / out_rt.dxf → αντιγραφή σε `<έξοδος>\DWG\<όνομα>.dwg`, `<έξοδος>\RT\<όνομα>.dxf`,
       `<έξοδος>\LOG\<όνομα>.txt` (όνομα = όνομα του DXF).
    4. Απάντηση `<όνομα>_ΑΠΑΝΤΗΣΗ.json`: md5, χρόνοι, κωδικοί εξόδου, γραμμές σφάλματος, `profil_allagi`. Σφάλμα ⇒
       "katastasi": "ΣΤΟΠ" και ειδοποίηση Telegram (ποτέ σιωπηλά· αν αποτύχει κι αυτή, γράφεται στην απάντηση και ο
       κωδικός εξόδου είναι 1). Αλλαγή του προφίλ ⇒ επαναφορά + ειδοποίηση, ακόμη κι αν η μετατροπή πέτυχε.
  Φύλακας προφίλ (εύρημα του (h)): πριν από κάθε accoreconsole διαβάζονται οι τιμές `FileDialog` και `CommandDialogs` (όσες
  υπάρχουν) του κλειδιού `ProfilKleidi`· μετά — σε `finally`, άρα και μετά από λήξη χρόνου / `taskkill` — συγκρίνονται
  και, αν άλλαξαν, επανέρχονται οι τιμές του «πριν» (τιμή που δεν υπήρχε ⇒ σβήνεται). Αποτυχία επαναφοράς ⇒ ΣΤΟΠ.
  Σημείωση: FILEDIA ↔ `FileDialog` και CMDDIA ↔ `CommandDialogs` στο AutoCAD 2021 (τιμή `CmdDia` δεν υπάρχει στο προφίλ).
  Κωδικός εξόδου: 0 = όλα εντάξει (ή τίποτα να γίνει) · 1 = τουλάχιστον ένα ΣΤΟΠ ή αποτυχία ειδοποίησης.

.PARAMETER Aitimata
  Ο φάκελος των αιτημάτων (το `.vbs` τον δίνει πάντα). Χωρίς όρισμα: `aitimata_dwg` της τοπικής ρύθμισης.
.PARAMETER Topika
  Άλλο αρχείο τοπικών ρυθμίσεων (προεπιλογή `%LOCALAPPDATA%\Pagonis\ergo.json`, tools\ergo_topika.ps1).
.PARAMETER Lista
  Η λευκή λίστα σεναρίων και ριζών (προεπιλογή: `tools\aitimata_dwg_senaria.json` δίπλα στο script).
.PARAMETER ProfilKleidi
  Το κλειδί του προφίλ AutoCAD που φυλάγεται (προεπιλογή: το πραγματικό). Τα τεστ δίνουν ψεύτικο κλειδί, ώστε να μην
  αγγίζουν ποτέ το πραγματικό προφίλ.
.PARAMETER EidopoiisiDokimis
  Μόνο για δοκιμές: η ειδοποίηση γράφεται σε αυτό το αρχείο αντί για το Telegram.
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File tools\aitimata_dwg.ps1
#>
[CmdletBinding()]
param(
  [string]$Aitimata = '',
  [string]$Ergasia = 'C:\tmp\pgh_dwg',
  [string]$Accoreconsole = 'C:\Program Files\Autodesk\AutoCAD 2021\accoreconsole.exe',
  [int]$OrioDeyteroleptwn = 900,
  [string]$Lista = '',
  [string]$ProfilKleidi = 'HKCU:\Software\Autodesk\AutoCAD\R24.0\ACAD-4101:409\FixedProfile\General Configuration',
  [string]$EidopoiisiDokimis = '',
  [string]$Topika = ''
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
# Στο PowerShell 5.1 το $PSScriptRoot είναι κενό στις προεπιλογές του param (ίδιο μοτίβο με το egkatastasi_venv.ps1).
if (-not $Lista) { $Lista = Join-Path $PSScriptRoot 'aitimata_dwg_senaria.json' }
. (Join-Path $PSScriptRoot 'ergo_topika.ps1')
if (-not $Topika) { $Topika = TopikoArxeio }
if (-not $Aitimata) { $Aitimata = TopikiRythmisi 'aitimata_dwg' $Topika }

$KATALIXI = '_ΑΠΑΝΤΗΣΗ'
$UTF8 = New-Object System.Text.UTF8Encoding($false)
$PROFIL_TIMES = @('FileDialog', 'CommandDialogs')  # CMDDIA ↔ CommandDialogs (AutoCAD 2021)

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
  # Όχι ReadAllBytes (FileShare.Read): μετά από taskkill παιδί που δεν έχει κλείσει ακόμη κρατά το log για εγγραφή.
  $fs = New-Object IO.FileStream($p, [IO.FileMode]::Open, [IO.FileAccess]::Read, ([IO.FileShare]'ReadWrite, Delete'))
  try { $ms = New-Object IO.MemoryStream; $fs.CopyTo($ms); $b = $ms.ToArray() } finally { $fs.Dispose() }
  if ($b.Length -ge 2 -and ($b[1] -eq 0 -or ($b[0] -eq 0xFF -and $b[1] -eq 0xFE))) { return [Text.Encoding]::Unicode.GetString($b).Replace("`0", '') }
  return $UTF8.GetString($b)
}

# Λευκή λίστα του repository: md5 των επιτρεπόμενων σεναρίων + ρίζες διαδρομών (πλήρεις, χωρίς τελικό '\').
# Οι διαδρομές του έργου δεν γράφονται στο repository: η λίστα έχει το αποτύπωμά τους (`rizes_apotypoma`) και η τοπική
# ρύθμιση τις ίδιες. Ρίζα χωρίς εγκεκριμένο αποτύπωμα ⇒ ΣΤΟΠ, άρα νέα ρίζα μπαίνει πάλι μόνο με PR.
function DiavaseLista {
  $l = Get-Content -LiteralPath $Lista -Raw -Encoding UTF8 | ConvertFrom-Json
  $md5 = @(@($l.senaria) | ForEach-Object { ([string]$_.md5).ToLowerInvariant() } | Where-Object { $_ -match '^[0-9a-f]{32}$' })
  $dose = { param($k) if ($l.PSObject.Properties[$k]) { @($l.$k) | Where-Object { [string]$_ } } }
  $rizes = @(& $dose 'rizes' | ForEach-Object { [IO.Path]::GetFullPath([string]$_).TrimEnd('\') })
  $apotypomata = @(& $dose 'rizes_apotypoma')
  if ($apotypomata.Count) {
    $alati = [string](TopikiRythmisi 'aitimata_dwg_alati' $Topika)
    foreach ($r in @(TopikiRythmisi 'aitimata_dwg_rizes' $Topika)) {
      if ($apotypomata -notcontains (Apotypoma $r $alati)) { throw "ρίζα της τοπικής ρύθμισης εκτός λευκής λίστας: $r" }
      $rizes += [IO.Path]::GetFullPath([string]$r).TrimEnd('\')
    }
  }
  if (-not $md5.Count -or -not $rizes.Count) { throw "κενή ή άκυρη λευκή λίστα: $Lista" }
  return @{ md5 = $md5; rizes = $rizes }
}

# Διαδρομή μόνο κάτω από μία ρίζα της λίστας (μετά από GetFullPath) και χωρίς `..`· επιστρέφει σφάλμα ή $null.
function ElegxosDiadromis([string]$p, $rizes, [string]$ti) {
  if (@($p -split '[\\/]') -contains '..') { return "$ti με '..' στη διαδρομή: $p" }
  try { $pliris = [IO.Path]::GetFullPath($p) } catch { return "$ti — άκυρη διαδρομή: $p" }
  foreach ($r in $rizes) { if ($pliris.StartsWith($r + '\', [StringComparison]::OrdinalIgnoreCase)) { return $null } }
  return "$ti εκτός των ριζών της λευκής λίστας: $pliris"
}

# Φύλακας προφίλ AutoCAD: στιγμιότυπο των τιμών $PROFIL_TIMES του $ProfilKleidi (υπάρχει; τιμή; είδος).
function DiavaseProfil {
  $st = [ordered]@{}
  $kl = Get-Item -LiteralPath $ProfilKleidi -ErrorAction SilentlyContinue
  foreach ($n in $PROFIL_TIMES) {
    if ($kl -and (@($kl.GetValueNames()) -contains $n)) {
      $st[$n] = @{ yparxei = $true; timi = $kl.GetValue($n); eidos = [string]$kl.GetValueKind($n) }
    } else { $st[$n] = @{ yparxei = $false; timi = $null; eidos = $null } }
  }
  return $st
}
function KeimenoTimis($t) { if ($t.yparxei) { "$($t.timi) ($($t.eidos))" } else { '(δεν υπάρχει)' } }

# Μετά το accoreconsole (καλείται ΜΟΝΟ από finally): σύγκριση με το «πριν»· ό,τι άλλαξε επανέρχεται και γράφεται στο
# $script:ProfilAllages (→ `profil_allagi` της απάντησης). Η επαναφορά επαληθεύεται με νέα ανάγνωση.
function FylakasProfil($prin, [string]$dxf) {
  $meta = DiavaseProfil
  foreach ($n in $PROFIL_TIMES) {
    $p = $prin[$n]; $m = $meta[$n]
    if ((KeimenoTimis $p) -eq (KeimenoTimis $m)) { continue }
    $epanafora = 'ναι'
    try {
      if ($p.yparxei) { Set-ItemProperty -LiteralPath $ProfilKleidi -Name $n -Value $p.timi -Type $p.eidos }
      else { Remove-ItemProperty -LiteralPath $ProfilKleidi -Name $n }
      $tora = (DiavaseProfil)[$n]
      if ((KeimenoTimis $tora) -ne (KeimenoTimis $p)) { throw "μετά την επαναφορά: $(KeimenoTimis $tora)" }
    } catch { $epanafora = "ΑΠΕΤΥΧΕ: $($_.Exception.Message)" }
    $script:ProfilAllages.Add([ordered]@{ dxf = [IO.Path]::GetFileName($dxf); timi = $n
        prin = (KeimenoTimis $p); meta = (KeimenoTimis $m); epanafora = $epanafora })
  }
}

# Έλεγχος τύπων του αιτήματος, πριν από κάθε άλλο έλεγχο: αντικείμενο JSON · senario / senario_md5 / fakelos_exodou
# κείμενο · arxeia πίνακας αντικειμένων με dxf / md5 κείμενο. Επιστρέφει λίστα σφαλμάτων (κενή = εντάξει).
function ElegxosTypon($a) {
  $s = New-Object System.Collections.Generic.List[string]
  if ($a -isnot [Management.Automation.PSCustomObject]) { $s.Add('το αίτημα δεν είναι αντικείμενο JSON'); return , $s }
  foreach ($k in 'senario', 'senario_md5', 'fakelos_exodou') {
    $p = $a.PSObject.Properties[$k]
    if (-not $p -or $p.Value -isnot [string]) { $s.Add("τύπος: το $k πρέπει να είναι κείμενο") }
  }
  $p = $a.PSObject.Properties['arxeia']
  if (-not $p -or $p.Value -isnot [array]) { $s.Add('τύπος: το arxeia πρέπει να είναι πίνακας'); return , $s }
  for ($i = 0; $i -lt $p.Value.Count; $i++) {
    $x = $p.Value[$i]
    foreach ($k in 'dxf', 'md5') {
      $q = if ($x -is [Management.Automation.PSCustomObject]) { $x.PSObject.Properties[$k] } else { $null }
      if (-not $q -or $q.Value -isnot [string]) { $s.Add("τύπος: το arxeia[$i].$k πρέπει να είναι κείμενο") }
    }
  }
  return , $s
}

# Έλεγχοι πριν από κάθε εκτέλεση· επιστρέφει λίστα σφαλμάτων (κενή = εντάξει).
function Elegxoi($a, [string]$exodos, $lista) {
  $s = New-Object System.Collections.Generic.List[string]
  if (-not (Test-Path -LiteralPath $a.senario -PathType Leaf)) { $s.Add("λείπει το σενάριο: $($a.senario)") }
  else {
    $ms = Md5 $a.senario
    if ($ms -ne ([string]$a.senario_md5).ToLowerInvariant()) { $s.Add("md5 σεναρίου: $ms ≠ $($a.senario_md5)") }
    if ($lista.md5 -notcontains $ms) { $s.Add("σενάριο εκτός λευκής λίστας (md5 $ms): $($a.senario)") }
  }
  $lathosExodos = ElegxosDiadromis $exodos $lista.rizes 'φάκελος εξόδου'
  if ($lathosExodos) { $s.Add($lathosExodos); return , $s }
  foreach ($x in @($a.arxeia)) {
    $dxf = [string]$x.dxf
    $lathosDxf = ElegxosDiadromis $dxf $lista.rizes 'DXF'
    if ($lathosDxf) { $s.Add($lathosDxf); continue }
    $fak = Split-Path -Parent $dxf; $vasi = [IO.Path]::GetFileNameWithoutExtension($dxf)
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

# Μία εκτέλεση accoreconsole· κωδικός εξόδου. Λήξη χρόνου ⇒ taskkill /T (και το accoreconsole) και TimeoutException.
function TrexeAccore([string]$in, [string]$scr, [string]$log) {
  $entoli = "`"`"$Accoreconsole`" /i `"$in`" /s `"$scr`" /l en-US > `"$log`" 2>&1`""
  $p = Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', $entoli -WindowStyle Hidden -PassThru
  $null = $p.Handle  # κρατά τη λαβή ώστε να διαβαστεί ο κωδικός εξόδου
  if ($p.WaitForExit($OrioDeyteroleptwn * 1000)) { return $p.ExitCode }
  # 5.1: μία γραμμή του taskkill στο stderr (π.χ. παιδί που έκλεισε ή κόλλησε) με 'Stop' ⇒ RemoteException αντί για
  # TimeoutException, που βγαίνει από το Metatropi χωρίς εγγραφή. Εδώ μόνο 'Continue' και αναμονή να κλείσει το δέντρο.
  $ErrorActionPreference = 'Continue'
  & taskkill.exe /PID $p.Id /T /F *> $null
  $null = $p.WaitForExit(10000)
  throw (New-Object TimeoutException "λήξη χρόνου ($OrioDeyteroleptwn s)")
}

# Ένα DXF: αντίγραφο → md5 των αντιγράφων → accoreconsole (με φύλακα προφίλ) → αντιγραφή αποτελεσμάτων.
# Επιστρέφει την εγγραφή της απάντησης· αντίγραφο που δεν συμφωνεί με το md5 του ελέγχου ⇒ throw (ΣΤΟΠ, καμία εκτέλεση).
function Metatropi([string]$dxf, [string]$md5Dxf, [string]$scr, [string]$md5Scr, [string]$exodos) {
  $vasi = [IO.Path]::GetFileNameWithoutExtension($dxf)
  $in = Join-Path $Ergasia 'in.dxf'; $dwg = Join-Path $Ergasia 'out.dwg'; $rt = Join-Path $Ergasia 'out_rt.dxf'
  $log = Join-Path $Ergasia 'konsola.txt'
  foreach ($p in @($in, $dwg, $rt, $log)) { Remove-Item -LiteralPath $p -Force -ErrorAction SilentlyContinue }
  Copy-Item -LiteralPath $dxf -Destination $in
  # TOCTOU: ελέγχεται ό,τι ΘΑ εκτελεστεί (τα αντίγραφα), αμέσως πριν από το accoreconsole — όχι μόνο η πηγή.
  $mIn = Md5 $in; $mScr = Md5 $scr
  if ($mIn -ne $md5Dxf) { throw "md5 του αντιγράφου in.dxf ($vasi): $mIn ≠ $md5Dxf — άλλαξε μετά τον έλεγχο" }
  if ($mScr -ne $md5Scr) { throw "md5 του αντιγράφου senario.scr: $mScr ≠ $md5Scr — άλλαξε μετά τον έλεγχο" }
  $enarxi = Get-Date
  $e = [ordered]@{ dxf = $dxf; md5_eisodou = $mIn; kodikos_exodou = $null; diarkeia_s = $null
    grammes_sfalmatos = @(); dwg = $null; dwg_md5 = $null; rt = $null; rt_md5 = $null; log = $null }
  try {
    $prin = DiavaseProfil
    try { $e.kodikos_exodou = TrexeAccore $in $scr $log }
    finally { FylakasProfil $prin $dxf }  # και μετά από λήξη χρόνου / taskkill / οποιοδήποτε σφάλμα
  } catch [TimeoutException] { $e.kodikos_exodou = 'ΛΗΞΗ ΧΡΟΝΟΥ' }
  $e.diarkeia_s = [Math]::Round(((Get-Date) - $enarxi).TotalSeconds, 1)
  $keimeno = DiavaseLog $log
  $e.grammes_sfalmatos = @($keimeno -split "`r?`n" | Where-Object { $_ -match '(?i)error|invalid|unknown command|cannot|failed|not found' } |
      ForEach-Object { $_.Trim() } | Select-Object -First 20)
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
  $apantisi = [ordered]@{ aitima = $arxeio.Name; katastasi = 'ΟΚ'; enarxi = (Ora); telos = $null; sfalmata = @(); arxeia = @()
    profil_allagi = @(); eidopoiisi = $null }
  $script:ProfilAllages = New-Object System.Collections.Generic.List[object]
  try {
    $lista = DiavaseLista
    $a = Get-Content -LiteralPath $arxeio.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
    $sfalmata = ElegxosTypon $a
    if (-not $sfalmata.Count) {
      $exodos = [string]$a.fakelos_exodou
      if (-not $exodos) { throw 'λείπει το fakelos_exodou' }
      $sfalmata = Elegxoi $a $exodos $lista
    }
    if ($sfalmata.Count) { $apantisi.sfalmata = @($sfalmata) }
    else {
      New-Item -ItemType Directory -Force -Path $Ergasia | Out-Null
      $scr = Join-Path $Ergasia 'senario.scr'
      Copy-Item -LiteralPath $a.senario -Destination $scr -Force
      foreach ($x in @($a.arxeia)) {
        $e = Metatropi ([string]$x.dxf) ([string]$x.md5).ToLowerInvariant() $scr ([string]$a.senario_md5).ToLowerInvariant() $exodos
        $apantisi.arxeia += $e
        if ($e.kodikos_exodou -ne 0 -or -not $e.dwg -or -not $e.rt) {
          $apantisi.sfalmata += "$([IO.Path]::GetFileName([string]$x.dxf)): κωδικός $($e.kodikos_exodou), DWG $([bool]$e.dwg), RT $([bool]$e.rt)"
          break  # ΣΤΟΠ στον πρώτο όροφο που απέτυχε
        }
      }
    }
  } catch { $apantisi.sfalmata += "σφάλμα: $($_.Exception.Message)" }
  $apantisi.profil_allagi = $script:ProfilAllages.ToArray()  # όχι @(List): σε άδεια λίστα το PS 5.1 πετά ArgumentException
  foreach ($x in $script:ProfilAllages) {
    if ($x.epanafora -ne 'ναι') { $apantisi.sfalmata += "προφίλ AutoCAD: η επαναφορά του $($x.timi) $($x.epanafora)" }
  }
  if (@($apantisi.sfalmata).Count) { $apantisi.katastasi = 'ΣΤΟΠ' }
  $apantisi.telos = Ora
  $ok = $true
  $minima = @()
  if ($apantisi.katastasi -eq 'ΣΤΟΠ') { $minima += "⛔ Αίτημα DWG $onoma — ΣΤΟΠ"; $minima += @($apantisi.sfalmata) }
  if ($script:ProfilAllages.Count) {
    if (-not $minima.Count) { $minima += "⚠️ Αίτημα DWG $onoma" }
    $minima += 'Άλλαξε το προφίλ AutoCAD κατά την εκτέλεση (profil_allagi):'
    $minima += @($script:ProfilAllages | ForEach-Object { "$($_.dxf): $($_.timi) $($_.prin) → $($_.meta) · επαναφορά $($_.epanafora)" })
  }
  if ($minima.Count) {
    try { Eidopoiise ($minima -join "`n"); $apantisi.eidopoiisi = 'στάλθηκε' }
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
