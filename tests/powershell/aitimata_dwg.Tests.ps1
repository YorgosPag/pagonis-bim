# Pester (ΣΥΜΠ-07 σημ. 2) για το tools\aitimata_dwg.ps1. Ίδιο ύφος με το antigrafo_bim.Tests.ps1: απλά throw (Pester 3.4
# και 5), κάθε εκτέλεση σε ΧΩΡΙΣΤΗ διεργασία powershell.exe (όπως από το Task Scheduler). Το accoreconsole είναι ψεύτικο
# (.cmd): γράφει out.dwg / out_rt.dxf δίπλα στο in.dxf, όπως το σενάριο του Claude. Η ειδοποίηση πάει σε αρχείο.

Describe 'aitimata_dwg.ps1' {
  BeforeAll {
    $script:Script = Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) 'tools\aitimata_dwg.ps1'
    $script:Utf8 = New-Object System.Text.UTF8Encoding($false)

    function Prepei([bool]$sinthiki, [string]$minima) { if (-not $sinthiki) { throw $minima } }
    function Md5([string]$p) { (Get-FileHash -LiteralPath $p -Algorithm MD5).Hash.ToLowerInvariant() }

    # Ψεύτικο προφίλ AutoCAD: ΠΟΤΕ το πραγματικό. Ρίζα μοναδική ανά εκτέλεση, σβήνεται στο AfterAll.
    $script:KleidiRiza = "HKCU:\Software\PagonisTest\aitimata_dwg_$([guid]::NewGuid().ToString('N'))"

    # $prin: γραμμές που τρέχουν πριν από την «εργασία» του ψεύτικου (π.χ. αλλαγή προφίλ, αναμονή).
    function PseftikoAccore([string]$fak, [int]$kodikos, [string[]]$prin = @()) {
      $p = Join-Path $fak 'accore_pseftiko.cmd'
      $grammes = @('@echo off', 'echo AcCoreConsole: StdOutConsoleMode', 'set D=%~dp2') + $prin
      if ($kodikos -eq 0) { $grammes += @('echo DWG>"%D%out.dwg"', 'echo RT>"%D%out_rt.dxf"', 'echo Command: _.QUIT', 'exit /b 0') }
      else { $grammes += @('echo Error: invalid drawing', "exit /b $kodikos") }
      [IO.File]::WriteAllLines($p, $grammes, (New-Object System.Text.ASCIIEncoding))
      return $p
    }

    # Νέο σενάριο δοκιμής: πηγή DXF με ελληνικά ονόματα, φάκελος αιτημάτων, έξοδος, φάκελος εργασίας.
    # + λευκή λίστα δοκιμής (το σενάριο της δοκιμής, ρίζα = ο φάκελος της δοκιμής) και ψεύτικο κλειδί προφίλ με
    #   FileDialog = 1, CommandDialogs = 1 (DWORD), όπως στο πραγματικό μετά το (h) (CMDDIA ↔ CommandDialogs, AutoCAD 2021).
    function NeaDokimi([string]$onoma, [int]$kodikos = 0, [string[]]$prin = @()) {
      $riza = Join-Path $TestDrive $onoma
      $d = [pscustomobject]@{
        Riza = $riza; Pigi = Join-Path $riza 'ΠΗΓΗ'; Aitimata = Join-Path $riza '_ΑΙΤΗΜΑΤΑ_DWG'; Exodos = Join-Path $riza 'ΕΞΟΔΟΣ'
        Ergasia = Join-Path $riza 'ergasia'; Eidopoiisi = Join-Path $riza 'eidopoiisi.txt'; Accore = ''; Scr = ''
        Lista = Join-Path $riza 'lista.json'; Kleidi = "$script:KleidiRiza\$onoma\General Configuration"; Orio = 900
      }
      New-Item -ItemType Directory -Force -Path $d.Pigi, $d.Aitimata | Out-Null
      foreach ($n in 'A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ', 'A-FP02_ΔΟΚΙΜΑΣΤΙΚΟ_2ΟΣ') {
        [IO.File]::WriteAllText((Join-Path $d.Pigi "$n.dxf"), "0`nSECTION $n", $script:Utf8)
      }
      $d.Scr = Join-Path $riza 'dwg_apo_dxf.scr'
      [IO.File]::WriteAllText($d.Scr, "_.QUIT`n", $script:Utf8)
      $lista = [ordered]@{ senaria = @([ordered]@{ onoma = 'dwg_apo_dxf.scr'; md5 = (Md5 $d.Scr) }); rizes = @($riza) }
      [IO.File]::WriteAllText($d.Lista, ($lista | ConvertTo-Json -Depth 4), $script:Utf8)
      New-Item -Force -Path $d.Kleidi | Out-Null
      foreach ($t in 'FileDialog', 'CommandDialogs') { New-ItemProperty -LiteralPath $d.Kleidi -Name $t -Value 1 -PropertyType DWord -Force | Out-Null }
      $d.Accore = PseftikoAccore $riza $kodikos ($prin | ForEach-Object { $_.Replace('{KLEIDI}', $d.Kleidi.Replace('HKCU:\', 'HKCU\')) })
      return $d
    }

    function Profil($d, [string]$timi) { (Get-ItemProperty -LiteralPath $d.Kleidi -Name $timi).$timi }

    function Aitima($d, [string]$onoma, [string[]]$orofoi, [hashtable]$allages = @{}) {
      $arxeia = @($orofoi | ForEach-Object {
          $p = Join-Path $d.Pigi "$_.dxf"; [ordered]@{ dxf = $p; md5 = (Md5 $p) } })
      $a = [ordered]@{ senario = $d.Scr; senario_md5 = (Md5 $d.Scr); fakelos_exodou = $d.Exodos; arxeia = $arxeia }
      foreach ($k in $allages.Keys) { $a[$k] = $allages[$k] }
      [IO.File]::WriteAllText((Join-Path $d.Aitimata "$onoma.json"), ($a | ConvertTo-Json -Depth 5), $script:Utf8)
    }

    function Trexe($d, [string[]]$epipleon = @()) {
      $ErrorActionPreference = 'Continue'
      & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script:Script -Aitimata $d.Aitimata -Ergasia $d.Ergasia `
        -Accoreconsole $d.Accore -Lista $d.Lista -ProfilKleidi $d.Kleidi -OrioDeyteroleptwn $d.Orio `
        -EidopoiisiDokimis $d.Eidopoiisi @epipleon *> $null
      return $LASTEXITCODE
    }

    function Apantisi($d, [string]$onoma) {
      $p = Join-Path $d.Aitimata "$($onoma)_ΑΠΑΝΤΗΣΗ.json"
      if (-not (Test-Path -LiteralPath $p)) { return $null }
      return [IO.File]::ReadAllText($p, $script:Utf8) | ConvertFrom-Json
    }

    function Eidopoiisi($d) {
      if (-not (Test-Path -LiteralPath $d.Eidopoiisi)) { return '' }
      return [IO.File]::ReadAllText($d.Eidopoiisi, $script:Utf8)
    }
  }

  It 'κανονικό αίτημα: DWG + RT + LOG με το όνομα της πηγής, md5 στην απάντηση, καμία ειδοποίηση, κωδικός 0' {
    $d = NeaDokimi 'kanoniko'
    Aitima $d '2026-12-17_1500' @('A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ', 'A-FP02_ΔΟΚΙΜΑΣΤΙΚΟ_2ΟΣ')
    $pigiPrin = @(Get-ChildItem -LiteralPath $d.Pigi).Count
    $k = Trexe $d
    Prepei ($k -eq 0) "κωδικός $k"
    $a = Apantisi $d '2026-12-17_1500'
    Prepei ($a.katastasi -eq 'ΟΚ') "κατάσταση $($a.katastasi): $($a.sfalmata -join ' | ')"
    Prepei (@($a.arxeia).Count -eq 2) "αρχεία $(@($a.arxeia).Count)"
    $dwg = Join-Path $d.Exodos 'DWG\A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ.dwg'
    Prepei (Test-Path -LiteralPath $dwg) 'λείπει το DWG'
    Prepei (Test-Path -LiteralPath (Join-Path $d.Exodos 'RT\A-FP02_ΔΟΚΙΜΑΣΤΙΚΟ_2ΟΣ.dxf')) 'λείπει το RT'
    Prepei (Test-Path -LiteralPath (Join-Path $d.Exodos 'LOG\A-FP02_ΔΟΚΙΜΑΣΤΙΚΟ_2ΟΣ.txt')) 'λείπει το LOG'
    Prepei ($a.arxeia[0].dwg_md5 -eq (Md5 $dwg)) 'md5 DWG στην απάντηση'
    Prepei ($a.arxeia[0].md5_eisodou -eq (Md5 (Join-Path $d.Pigi 'A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ.dxf'))) 'md5 εισόδου'
    Prepei ($a.arxeia[0].kodikos_exodou -eq 0) 'κωδικός εξόδου στην απάντηση'
    Prepei (-not (Eidopoiisi $d)) 'ειδοποίηση χωρίς σφάλμα'
    Prepei (@(Get-ChildItem -LiteralPath $d.Pigi).Count -eq $pigiPrin) 'γράφτηκε κάτι στον φάκελο πηγής'
    Prepei (-not (Test-Path -LiteralPath (Join-Path $d.Aitimata '2026-12-17_1500.kleidoma'))) 'έμεινε το κλείδωμα'
  }

  It 'λάθος md5 ⇒ ΣΤΟΠ ΠΡΙΝ από κάθε εκτέλεση, ειδοποίηση, κωδικός 1' {
    $d = NeaDokimi 'lathos_md5'
    Aitima $d 'a' @('A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ')
    [IO.File]::AppendAllText((Join-Path $d.Pigi 'A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ.dxf'), 'αλλαγή μετά το αίτημα')
    $k = Trexe $d
    Prepei ($k -eq 1) "κωδικός $k"
    $a = Apantisi $d 'a'
    Prepei ($a.katastasi -eq 'ΣΤΟΠ') "κατάσταση $($a.katastasi)"
    Prepei (($a.sfalmata -join ' ') -match 'md5 A-FP01') "σφάλματα: $($a.sfalmata -join ' | ')"
    Prepei (-not (Test-Path -LiteralPath $d.Exodos)) 'έτρεξε μετατροπή παρά το ΣΤΟΠ'
    Prepei ((Eidopoiisi $d) -match 'ΣΤΟΠ') 'καμία ειδοποίηση'
    Prepei ($a.eidopoiisi -eq 'στάλθηκε') "ειδοποίηση: $($a.eidopoiisi)"
  }

  It 'ανοιχτό σχέδιο (.dwl δίπλα στην πηγή) ⇒ ΣΤΟΠ, καμία εκτέλεση' {
    $d = NeaDokimi 'anoixto'
    Aitima $d 'a' @('A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ')
    [IO.File]::WriteAllText((Join-Path $d.Pigi 'A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ.dwl'), 'κλείδωμα AutoCAD')
    $k = Trexe $d
    Prepei ($k -eq 1) "κωδικός $k"
    $a = Apantisi $d 'a'
    Prepei ($a.katastasi -eq 'ΣΤΟΠ' -and ($a.sfalmata -join ' ') -match 'ανοιχτό σχέδιο') "απάντηση: $($a.sfalmata -join ' | ')"
    Prepei (-not (Test-Path -LiteralPath $d.Exodos)) 'έτρεξε μετατροπή παρά το .dwl'
  }

  It 'δύο αιτήματα ταυτόχρονα: εκτελούνται ένα-ένα, το καθένα με τη δική του απάντηση' {
    $d = NeaDokimi 'dyo'
    $d2 = $d.Exodos + '_2'
    Aitima $d '2026-12-17_1500' @('A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ')
    Aitima $d '2026-12-17_1501' @('A-FP02_ΔΟΚΙΜΑΣΤΙΚΟ_2ΟΣ') @{ fakelos_exodou = $d2 }
    Prepei ((Trexe $d) -eq 0) 'κωδικός'
    Prepei ((Apantisi $d '2026-12-17_1500').katastasi -eq 'ΟΚ') 'πρώτο'
    Prepei ((Apantisi $d '2026-12-17_1501').katastasi -eq 'ΟΚ') 'δεύτερο'
    Prepei (Test-Path -LiteralPath (Join-Path $d2 'DWG\A-FP02_ΔΟΚΙΜΑΣΤΙΚΟ_2ΟΣ.dwg')) 'έξοδος του δεύτερου'
    Prepei (-not (Test-Path -LiteralPath (Join-Path $d.Exodos 'DWG\A-FP02_ΔΟΚΙΜΑΣΤΙΚΟ_2ΟΣ.dwg'))) 'ανακατεύτηκαν οι έξοδοι'
  }

  It 'δεύτερη εκτέλεση ενώ τρέχει η πρώτη (κλείδωμα): δεν αγγίζει τίποτα· μετά απαντά μία φορά' {
    $d = NeaDokimi 'kleidoma'
    Aitima $d 'a' @('A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ')
    New-Item -ItemType Directory -Force -Path $d.Ergasia | Out-Null
    $kl = [IO.File]::Open((Join-Path $d.Ergasia '.kleidoma'), 'OpenOrCreate', 'ReadWrite', 'None')
    try {
      Prepei ((Trexe $d) -eq 0) 'κωδικός με κλείδωμα'
      Prepei ($null -eq (Apantisi $d 'a')) 'απάντησε ενώ κρατιόταν το κλείδωμα'
    } finally { $kl.Dispose() }
    Prepei ((Trexe $d) -eq 0) 'κωδικός μετά'
    $xronos = (Get-Item -LiteralPath (Join-Path $d.Aitimata 'a_ΑΠΑΝΤΗΣΗ.json')).LastWriteTimeUtc
    Prepei ((Trexe $d) -eq 0) 'τρίτη εκτέλεση'
    Prepei ((Get-Item -LiteralPath (Join-Path $d.Aitimata 'a_ΑΠΑΝΤΗΣΗ.json')).LastWriteTimeUtc -eq $xronos) 'ξαναέτρεξε αίτημα με απάντηση'
  }

  It 'φάκελος εξόδου = φάκελος πηγής ⇒ ΣΤΟΠ (τα κύρια DWG ποτέ)' {
    $d = NeaDokimi 'kyria'
    Aitima $d 'a' @('A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ') @{ fakelos_exodou = $d.Pigi }
    Prepei ((Trexe $d) -eq 1) 'κωδικός'
    $a = Apantisi $d 'a'
    Prepei ($a.katastasi -eq 'ΣΤΟΠ' -and ($a.sfalmata -join ' ') -match 'κύρια DWG') "απάντηση: $($a.sfalmata -join ' | ')"
    Prepei (-not (Test-Path -LiteralPath (Join-Path $d.Pigi 'DWG'))) 'γράφτηκε στον φάκελο πηγής'
  }

  It 'το accoreconsole αποτυγχάνει ⇒ ΣΤΟΠ με κωδικό και γραμμές σφάλματος, ειδοποίηση' {
    $d = NeaDokimi 'apotyxia' 3
    Aitima $d 'a' @('A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ', 'A-FP02_ΔΟΚΙΜΑΣΤΙΚΟ_2ΟΣ')
    Prepei ((Trexe $d) -eq 1) 'κωδικός'
    $a = Apantisi $d 'a'
    Prepei ($a.katastasi -eq 'ΣΤΟΠ') 'κατάσταση'
    Prepei (@($a.arxeia).Count -eq 1) 'συνέχισε μετά τον όροφο που απέτυχε'
    Prepei ($a.arxeia[0].kodikos_exodou -eq 3) "κωδικός εξόδου $($a.arxeia[0].kodikos_exodou)"
    Prepei ((@($a.arxeia[0].grammes_sfalmatos) -join ' ') -match 'invalid') 'γραμμές σφάλματος'
    Prepei ((Eidopoiisi $d) -match 'ΣΤΟΠ') 'καμία ειδοποίηση'
  }

  It 'η ειδοποίηση αποτυγχάνει (χωρίς ρύθμιση Telegram) ⇒ γράφεται στην απάντηση, κωδικός 1 — ποτέ σιωπηλά' {
    $d = NeaDokimi 'xoris_telegram'
    Aitima $d 'a' @('A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ') @{ senario_md5 = '0' }
    $palio = $env:LOCALAPPDATA
    $env:LOCALAPPDATA = Join-Path $TestDrive 'keno_localappdata'
    try {
      $ErrorActionPreference = 'Continue'
      & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script:Script -Aitimata $d.Aitimata -Ergasia $d.Ergasia `
        -Accoreconsole $d.Accore -Lista $d.Lista -ProfilKleidi $d.Kleidi *> $null
      $k = $LASTEXITCODE
    } finally { $env:LOCALAPPDATA = $palio }
    Prepei ($k -eq 1) "κωδικός $k"
    $a = Apantisi $d 'a'
    Prepei ($a.katastasi -eq 'ΣΤΟΠ' -and $a.eidopoiisi -match '^ΑΠΕΤΥΧΕ') "ειδοποίηση: $($a.eidopoiisi)"
  }

  It 'κανένα αίτημα ή κανένας φάκελος ⇒ κωδικός 0, τίποτα δεν φτιάχνεται' {
    $d = NeaDokimi 'keno'
    Prepei ((Trexe $d) -eq 0) 'κενός φάκελος'
    Prepei (-not (Test-Path -LiteralPath $d.Ergasia)) 'φτιάχτηκε φάκελος εργασίας χωρίς αίτημα'
    $d.Aitimata = Join-Path $TestDrive 'den_yparxei'
    Prepei ((Trexe $d) -eq 0) 'χωρίς φάκελο'
  }

  # --- Υποχρεωτικό 1 του ελέγχου του #43: λευκή λίστα σεναρίων + ρίζες διαδρομών ---

  It 'άγνωστο σενάριο με ΣΩΣΤΟ md5 στο αίτημα ⇒ ΣΤΟΠ, καμία εκτέλεση, ειδοποίηση' {
    $d = NeaDokimi 'agnosto_senario'
    $allo = Join-Path $d.Riza 'allo.scr'
    [IO.File]::WriteAllText($allo, "(command `"_.SHELL`" `"calc`")`n_.QUIT`n", $script:Utf8)
    Aitima $d 'a' @('A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ') @{ senario = $allo; senario_md5 = (Md5 $allo) }
    Prepei ((Trexe $d) -eq 1) 'κωδικός'
    $a = Apantisi $d 'a'
    Prepei ($a.katastasi -eq 'ΣΤΟΠ' -and ($a.sfalmata -join ' ') -match 'λευκής λίστας') "απάντηση: $($a.sfalmata -join ' | ')"
    Prepei (-not (Test-Path -LiteralPath $d.Exodos)) 'έτρεξε μετατροπή με άγνωστο σενάριο'
    Prepei (-not (Test-Path -LiteralPath (Join-Path $d.Ergasia 'senario.scr'))) 'αντιγράφηκε το άγνωστο σενάριο'
    Prepei ((Eidopoiisi $d) -match 'ΣΤΟΠ') 'καμία ειδοποίηση'
  }

  It 'φάκελος εξόδου εκτός των ριζών ⇒ ΣΤΟΠ, τίποτα δεν γράφεται εκεί' {
    $d = NeaDokimi 'ektos_rizas'
    $ektos = Join-Path $TestDrive 'ektos_rizas_exodos'
    Aitima $d 'a' @('A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ') @{ fakelos_exodou = $ektos }
    Prepei ((Trexe $d) -eq 1) 'κωδικός'
    $a = Apantisi $d 'a'
    Prepei ($a.katastasi -eq 'ΣΤΟΠ' -and ($a.sfalmata -join ' ') -match 'εκτός των ριζών') "απάντηση: $($a.sfalmata -join ' | ')"
    Prepei (-not (Test-Path -LiteralPath $ektos)) 'γράφτηκε εκτός ρίζας'
  }

  It "'..' στη διαδρομή ⇒ ΣΤΟΠ, ακόμη κι αν καταλήγει μέσα στη ρίζα" {
    $d = NeaDokimi 'teleies'
    $me = Join-Path $d.Exodos '..\ΕΞΟΔΟΣ_2'
    Aitima $d 'a' @('A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ') @{ fakelos_exodou = $me }
    Prepei ((Trexe $d) -eq 1) 'κωδικός'
    $a = Apantisi $d 'a'
    Prepei ($a.katastasi -eq 'ΣΤΟΠ' -and ($a.sfalmata -join ' ') -match "'\.\.'") "απάντηση: $($a.sfalmata -join ' | ')"
    Prepei (-not (Test-Path -LiteralPath (Join-Path $d.Riza 'ΕΞΟΔΟΣ_2'))) "γράφτηκε με '..'"
  }

  It 'χωρίς -Lista (όπως από το Task Scheduler) ⇒ διαβάζεται η λίστα του repository, που θέλει τις τοπικές ρίζες: ΣΤΟΠ' {
    $d = NeaDokimi 'xoris_lista'
    Aitima $d 'a' @('A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ')
    $ErrorActionPreference = 'Continue'
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script:Script -Aitimata $d.Aitimata -Ergasia $d.Ergasia `
      -Accoreconsole $d.Accore -ProfilKleidi $d.Kleidi -EidopoiisiDokimis $d.Eidopoiisi `
      -Topika (Join-Path $d.Riza 'den_yparxei.json') *> $null
    Prepei ($LASTEXITCODE -eq 1) "κωδικός $LASTEXITCODE"
    $a = Apantisi $d 'a'
    Prepei ($null -ne $a) 'καμία απάντηση: το script δεν ξεκίνησε χωρίς -Lista'
    Prepei ($a.katastasi -eq 'ΣΤΟΠ' -and ($a.sfalmata -join ' ') -match 'aitimata_dwg_alati') "απάντηση: $($a.sfalmata -join ' | ')"
    Prepei (-not (Test-Path -LiteralPath $d.Exodos)) 'έτρεξε μετατροπή'
  }

  # --- Έλεγχος τύπων του JSON (2ος έλεγχος του #43) ---

  It 'λάθος τύποι στο αίτημα (arxeia αντικείμενο · md5 αριθμός) ⇒ ΣΤΟΠ πριν από κάθε άλλο έλεγχο, καμία εκτέλεση' {
    $d = NeaDokimi 'typoi'
    $dxf = Join-Path $d.Pigi 'A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ.dxf'
    $vasi = [ordered]@{ senario = $d.Scr; senario_md5 = (Md5 $d.Scr); fakelos_exodou = $d.Exodos }
    $a1 = [ordered]@{} + $vasi; $a1.arxeia = [ordered]@{ dxf = $dxf; md5 = (Md5 $dxf) }
    $a2 = [ordered]@{} + $vasi; $a2.arxeia = @([ordered]@{ dxf = $dxf; md5 = 12345 })
    [IO.File]::WriteAllText((Join-Path $d.Aitimata 'a.json'), ($a1 | ConvertTo-Json -Depth 5), $script:Utf8)
    [IO.File]::WriteAllText((Join-Path $d.Aitimata 'b.json'), ($a2 | ConvertTo-Json -Depth 5), $script:Utf8)
    Prepei ((Trexe $d) -eq 1) 'κωδικός'
    $a = Apantisi $d 'a'
    Prepei ($a.katastasi -eq 'ΣΤΟΠ' -and ($a.sfalmata -join ' ') -match 'arxeia πρέπει να είναι πίνακας') "a: $($a.sfalmata -join ' | ')"
    $b = Apantisi $d 'b'
    Prepei ($b.katastasi -eq 'ΣΤΟΠ' -and ($b.sfalmata -join ' ') -match 'arxeia\[0\]\.md5') "b: $($b.sfalmata -join ' | ')"
    Prepei (-not (Test-Path -LiteralPath $d.Exodos)) 'έτρεξε μετατροπή με λάθος τύπους'
    Prepei ((Eidopoiisi $d) -match 'ΣΤΟΠ') 'καμία ειδοποίηση'
  }

  # --- Υποχρεωτικό 2: md5 των ΑΝΤΙΓΡΑΦΩΝ αμέσως πριν από το accoreconsole (TOCTOU) ---
  # Το ψεύτικο, όσο «μετατρέπει» τον 1ο όροφο, αλλάζει την πηγή του 2ου (ήδη ελεγμένη) ⇒ ο 2ος ΔΕΝ πρέπει να τρέξει.

  It 'το DXF αλλάζει μετά τον έλεγχο ⇒ ΣΤΟΠ πριν από την εκτέλεσή του· md5_eisodou = md5 του αντιγράφου' {
    $d = NeaDokimi 'toctou_dxf' 0 @('if defined PGH_TEST_ALLAGI echo ALLAGI>>"%PGH_TEST_ALLAGI%"')
    Aitima $d 'a' @('A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ', 'A-FP02_ΔΟΚΙΜΑΣΤΙΚΟ_2ΟΣ')
    $env:PGH_TEST_ALLAGI = Join-Path $d.Pigi 'A-FP02_ΔΟΚΙΜΑΣΤΙΚΟ_2ΟΣ.dxf'
    try { $k = Trexe $d } finally { Remove-Item Env:\PGH_TEST_ALLAGI -ErrorAction SilentlyContinue }
    Prepei ($k -eq 1) "κωδικός $k"
    $a = Apantisi $d 'a'
    Prepei ($a.katastasi -eq 'ΣΤΟΠ' -and ($a.sfalmata -join ' ') -match 'αντιγράφου in\.dxf') "απάντηση: $($a.sfalmata -join ' | ')"
    Prepei (@($a.arxeia).Count -eq 1) "αρχεία $(@($a.arxeia).Count): εκτελέστηκε το αλλαγμένο DXF"
    Prepei (-not (Test-Path -LiteralPath (Join-Path $d.Exodos 'DWG\A-FP02_ΔΟΚΙΜΑΣΤΙΚΟ_2ΟΣ.dwg'))) 'DWG από αλλαγμένο DXF'
    Prepei ($a.arxeia[0].md5_eisodou -eq (Md5 (Join-Path $d.Pigi 'A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ.dxf'))) 'md5_eisodou'
    Prepei ((Eidopoiisi $d) -match 'ΣΤΟΠ') 'καμία ειδοποίηση'
  }

  It 'το αντίγραφο senario.scr αλλάζει μετά τον έλεγχο ⇒ ΣΤΟΠ πριν από την επόμενη εκτέλεση' {
    $d = NeaDokimi 'toctou_scr' 0 @('echo (alert "x")>>"%~4"')
    Aitima $d 'a' @('A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ', 'A-FP02_ΔΟΚΙΜΑΣΤΙΚΟ_2ΟΣ')
    Prepei ((Trexe $d) -eq 1) 'κωδικός'
    $a = Apantisi $d 'a'
    Prepei ($a.katastasi -eq 'ΣΤΟΠ' -and ($a.sfalmata -join ' ') -match 'αντιγράφου senario\.scr') "απάντηση: $($a.sfalmata -join ' | ')"
    Prepei (@($a.arxeia).Count -eq 1) "αρχεία $(@($a.arxeia).Count)"
  }

  # --- Ρίζες του έργου στην τοπική ρύθμιση, αποτύπωμα στη λευκή λίστα (ADR-0015) ---

  It 'ρίζα της τοπικής ρύθμισης: δεκτή με εγκεκριμένο αποτύπωμα, ΣΤΟΠ με άλλη ρίζα, άλλο αλάτι ή χωρίς ρύθμιση' {
    $d = NeaDokimi 'topiki_riza'
    . (Join-Path (Split-Path -Parent $script:Script) 'ergo_topika.ps1')
    $lista = [ordered]@{ senaria = @([ordered]@{ onoma = 'dwg_apo_dxf.scr'; md5 = (Md5 $d.Scr) })
      rizes_apotypoma = @(Apotypoma ($d.Riza.ToUpperInvariant() + '\') 'ena-alati') }
    [IO.File]::WriteAllText($d.Lista, ($lista | ConvertTo-Json -Depth 4), $script:Utf8)
    $topika = Join-Path $d.Riza 'ergo.json'
    function Grapse([string]$riza, [string]$alati) {
      [IO.File]::WriteAllText($topika, ([ordered]@{ aitimata_dwg_rizes = @($riza); aitimata_dwg_alati = $alati } | ConvertTo-Json), $script:Utf8)
    }
    function TrexeMe([string]$onoma) {
      Aitima $d $onoma @('A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ') @{ fakelos_exodou = (Join-Path $d.Riza "ΕΞΟΔΟΣ_$onoma") }
      $null = Trexe $d @('-Topika', $topika)
      return Apantisi $d $onoma
    }
    $a = TrexeMe 'xoris'
    Prepei ($a.katastasi -eq 'ΣΤΟΠ' -and ($a.sfalmata -join ' ') -match 'λείπει η τοπική ρύθμιση') "χωρίς ρύθμιση: $($a.sfalmata -join ' | ')"
    Grapse (Split-Path -Parent $d.Riza) 'ena-alati'
    $a = TrexeMe 'alli'
    Prepei ($a.katastasi -eq 'ΣΤΟΠ' -and ($a.sfalmata -join ' ') -match 'εκτός λευκής λίστας') "άλλη ρίζα: $($a.sfalmata -join ' | ')"
    Grapse $d.Riza 'allo-alati'
    $a = TrexeMe 'alati'
    Prepei ($a.katastasi -eq 'ΣΤΟΠ' -and ($a.sfalmata -join ' ') -match 'εκτός λευκής λίστας') "άλλο αλάτι: $($a.sfalmata -join ' | ')"
    Grapse $d.Riza 'ena-alati'
    $a = TrexeMe 'sosti'
    Prepei ($a.katastasi -eq 'ΟΚ') "εγκεκριμένη ρίζα: $($a.sfalmata -join ' | ')"
  }

  It 'η λευκή λίστα του repository δεν γράφει καμία διαδρομή, μόνο αποτυπώματα' {
    $l = [IO.File]::ReadAllText((Join-Path (Split-Path -Parent $script:Script) 'aitimata_dwg_senaria.json'), $script:Utf8) | ConvertFrom-Json
    Prepei (-not $l.PSObject.Properties['rizes']) 'η λίστα έχει διαδρομές (rizes)'
    Prepei (@($l.rizes_apotypoma).Count -ge 1 -and -not @(@($l.rizes_apotypoma) | Where-Object { $_ -notmatch '^[0-9a-f]{64}$' })) 'rizes_apotypoma'
  }

  It 'κάθε σενάριο της λευκής λίστας έχει δικό του όνομα με έκδοση, md5 και περιγραφή' {
    $l = [IO.File]::ReadAllText((Join-Path (Split-Path -Parent $script:Script) 'aitimata_dwg_senaria.json'), $script:Utf8) | ConvertFrom-Json
    foreach ($x in @($l.senaria)) {
      Prepei ($x.onoma -cmatch '^[a-z0-9_]+_v\d+\.scr$' -and $x.md5 -cmatch '^[0-9a-f]{32}$' -and $x.perigrafi) "εγγραφή $($x.onoma)"
    }
    foreach ($k in 'onoma', 'md5') {
      Prepei (@(@($l.senaria).$k | Select-Object -Unique).Count -eq @($l.senaria).Count) "δύο σενάρια με ίδιο $k"
    }
  }

  # --- Φύλακας προφίλ AutoCAD (εύρημα του (h)) — ΜΟΝΟ σε ψεύτικο κλειδί HKCU:\Software\PagonisTest\… ---

  It 'καθαρή έξοδος χωρίς αλλαγή προφίλ ⇒ κενό profil_allagi, καμία ειδοποίηση, τιμές ίδιες' {
    $d = NeaDokimi 'profil_kathari'
    Aitima $d 'a' @('A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ')
    Prepei ((Trexe $d) -eq 0) 'κωδικός'
    $a = Apantisi $d 'a'
    Prepei ($a.katastasi -eq 'ΟΚ') "κατάσταση $($a.katastasi): $($a.sfalmata -join ' | ')"
    Prepei (@($a.profil_allagi).Count -eq 0) "profil_allagi: $($a.profil_allagi | ConvertTo-Json -Compress)"
    Prepei (-not (Eidopoiisi $d)) 'ειδοποίηση χωρίς αλλαγή'
    Prepei ((Profil $d 'FileDialog') -eq 1 -and (Profil $d 'CommandDialogs') -eq 1) 'άλλαξαν οι τιμές'
  }

  It 'λήξη χρόνου ενώ το προφίλ άλλαξε ⇒ taskkill, επαναφορά του «πριν», profil_allagi, ειδοποίηση' {
    $d = NeaDokimi 'profil_lixi' 0 @(
      'reg add "{KLEIDI}" /v FileDialog /t REG_DWORD /d 0 /f >nul',
      'set /p PGH_ANAMONI=')  # αναμονή χωρίς νέα διεργασία (όχι ping: 0xc0000142 υπό φόρτο στο γραφείο)
    $d.Orio = 5
    Aitima $d 'a' @('A-FP01_ΔΟΚΙΜΑΣΤΙΚΟ_1ΟΣ')
    Prepei ((Trexe $d) -eq 1) 'κωδικός'
    $a = Apantisi $d 'a'
    Prepei ($a.katastasi -eq 'ΣΤΟΠ') "κατάσταση $($a.katastasi)"
    Prepei ($a.arxeia[0].kodikos_exodou -eq 'ΛΗΞΗ ΧΡΟΝΟΥ') "κωδικός εξόδου $($a.arxeia[0].kodikos_exodou): $($a.sfalmata -join ' | ')"
    Prepei ((Profil $d 'FileDialog') -eq 1) "FileDialog = $(Profil $d 'FileDialog'): δεν επανήλθε"
    Prepei ((Profil $d 'CommandDialogs') -eq 1) 'CommandDialogs'
    $al = @($a.profil_allagi)
    Prepei ($al.Count -eq 1) "profil_allagi: $($a.profil_allagi | ConvertTo-Json -Compress)"
    Prepei ($al[0].timi -eq 'FileDialog' -and $al[0].prin -match '^1 ' -and $al[0].meta -match '^0 ' -and $al[0].epanafora -eq 'ναι') `
      "profil_allagi: $($al[0] | ConvertTo-Json -Compress)"
    Prepei ((Eidopoiisi $d) -match 'profil_allagi' -and (Eidopoiisi $d) -match 'FileDialog') "ειδοποίηση: $(Eidopoiisi $d)"
  }

  AfterAll {
    Remove-Item -LiteralPath $script:KleidiRiza -Recurse -Force -ErrorAction SilentlyContinue
    $goneas = 'HKCU:\Software\PagonisTest'
    if ((Test-Path -LiteralPath $goneas) -and -not @(Get-ChildItem -LiteralPath $goneas).Count) {
      Remove-Item -LiteralPath $goneas -Force
    }
  }
}
