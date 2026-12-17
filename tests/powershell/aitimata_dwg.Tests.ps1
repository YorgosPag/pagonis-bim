# Pester (ΣΥΜΠ-07 σημ. 2) για το tools\aitimata_dwg.ps1. Ίδιο ύφος με το antigrafo_bim.Tests.ps1: απλά throw (Pester 3.4
# και 5), κάθε εκτέλεση σε ΧΩΡΙΣΤΗ διεργασία powershell.exe (όπως από το Task Scheduler). Το accoreconsole είναι ψεύτικο
# (.cmd): γράφει out.dwg / out_rt.dxf δίπλα στο in.dxf, όπως το σενάριο του Claude. Η ειδοποίηση πάει σε αρχείο.

Describe 'aitimata_dwg.ps1' {
  BeforeAll {
    $script:Script = Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) 'tools\aitimata_dwg.ps1'
    $script:Utf8 = New-Object System.Text.UTF8Encoding($false)

    function Prepei([bool]$sinthiki, [string]$minima) { if (-not $sinthiki) { throw $minima } }
    function Md5([string]$p) { (Get-FileHash -LiteralPath $p -Algorithm MD5).Hash.ToLowerInvariant() }

    function PseftikoAccore([string]$fak, [int]$kodikos) {
      $p = Join-Path $fak 'accore_pseftiko.cmd'
      $grammes = @('@echo off', 'echo AcCoreConsole: StdOutConsoleMode', 'set D=%~dp2')
      if ($kodikos -eq 0) { $grammes += @('echo DWG>"%D%out.dwg"', 'echo RT>"%D%out_rt.dxf"', 'echo Command: _.QUIT', 'exit /b 0') }
      else { $grammes += @('echo Error: invalid drawing', "exit /b $kodikos") }
      [IO.File]::WriteAllLines($p, $grammes, (New-Object System.Text.ASCIIEncoding))
      return $p
    }

    # Νέο σενάριο δοκιμής: πηγή DXF με ελληνικά ονόματα, φάκελος αιτημάτων, έξοδος, φάκελος εργασίας.
    function NeaDokimi([string]$onoma, [int]$kodikos = 0) {
      $riza = Join-Path $TestDrive $onoma
      $d = [pscustomobject]@{
        Pigi = Join-Path $riza 'ΠΗΓΗ'; Aitimata = Join-Path $riza '_ΑΙΤΗΜΑΤΑ_DWG'; Exodos = Join-Path $riza 'ΕΞΟΔΟΣ'
        Ergasia = Join-Path $riza 'ergasia'; Eidopoiisi = Join-Path $riza 'eidopoiisi.txt'; Accore = ''; Scr = ''
      }
      New-Item -ItemType Directory -Force -Path $d.Pigi, $d.Aitimata | Out-Null
      foreach ($n in 'A-FP01_ΚΟΛΟΚΥΘΑ_1ΟΣ', 'A-FP02_ΚΟΛΟΚΥΘΑ_2ΟΣ') {
        [IO.File]::WriteAllText((Join-Path $d.Pigi "$n.dxf"), "0`nSECTION $n", $script:Utf8)
      }
      $d.Scr = Join-Path $riza 'dwg_apo_dxf.scr'
      [IO.File]::WriteAllText($d.Scr, "_.QUIT`n", $script:Utf8)
      $d.Accore = PseftikoAccore $riza $kodikos
      return $d
    }

    function Aitima($d, [string]$onoma, [string[]]$orofoi, [hashtable]$allages = @{}) {
      $arxeia = @($orofoi | ForEach-Object {
          $p = Join-Path $d.Pigi "$_.dxf"; [ordered]@{ dxf = $p; md5 = (Md5 $p) } })
      $a = [ordered]@{ senario = $d.Scr; senario_md5 = (Md5 $d.Scr); fakelos_exodou = $d.Exodos; arxeia = $arxeia }
      foreach ($k in $allages.Keys) { $a[$k] = $allages[$k] }
      [IO.File]::WriteAllText((Join-Path $d.Aitimata "$onoma.json"), ($a | ConvertTo-Json -Depth 5), $script:Utf8)
    }

    function Trexe($d) {
      $ErrorActionPreference = 'Continue'
      & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script:Script -Aitimata $d.Aitimata -Ergasia $d.Ergasia `
        -Accoreconsole $d.Accore -EidopoiisiDokimis $d.Eidopoiisi *> $null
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
    Aitima $d '2026-12-17_1500' @('A-FP01_ΚΟΛΟΚΥΘΑ_1ΟΣ', 'A-FP02_ΚΟΛΟΚΥΘΑ_2ΟΣ')
    $pigiPrin = @(Get-ChildItem -LiteralPath $d.Pigi).Count
    $k = Trexe $d
    Prepei ($k -eq 0) "κωδικός $k"
    $a = Apantisi $d '2026-12-17_1500'
    Prepei ($a.katastasi -eq 'ΟΚ') "κατάσταση $($a.katastasi): $($a.sfalmata -join ' | ')"
    Prepei (@($a.arxeia).Count -eq 2) "αρχεία $(@($a.arxeia).Count)"
    $dwg = Join-Path $d.Exodos 'DWG\A-FP01_ΚΟΛΟΚΥΘΑ_1ΟΣ.dwg'
    Prepei (Test-Path -LiteralPath $dwg) 'λείπει το DWG'
    Prepei (Test-Path -LiteralPath (Join-Path $d.Exodos 'RT\A-FP02_ΚΟΛΟΚΥΘΑ_2ΟΣ.dxf')) 'λείπει το RT'
    Prepei (Test-Path -LiteralPath (Join-Path $d.Exodos 'LOG\A-FP02_ΚΟΛΟΚΥΘΑ_2ΟΣ.txt')) 'λείπει το LOG'
    Prepei ($a.arxeia[0].dwg_md5 -eq (Md5 $dwg)) 'md5 DWG στην απάντηση'
    Prepei ($a.arxeia[0].md5_eisodou -eq (Md5 (Join-Path $d.Pigi 'A-FP01_ΚΟΛΟΚΥΘΑ_1ΟΣ.dxf'))) 'md5 εισόδου'
    Prepei ($a.arxeia[0].kodikos_exodou -eq 0) 'κωδικός εξόδου στην απάντηση'
    Prepei (-not (Eidopoiisi $d)) 'ειδοποίηση χωρίς σφάλμα'
    Prepei (@(Get-ChildItem -LiteralPath $d.Pigi).Count -eq $pigiPrin) 'γράφτηκε κάτι στον φάκελο πηγής'
    Prepei (-not (Test-Path -LiteralPath (Join-Path $d.Aitimata '2026-12-17_1500.kleidoma'))) 'έμεινε το κλείδωμα'
  }

  It 'λάθος md5 ⇒ ΣΤΟΠ ΠΡΙΝ από κάθε εκτέλεση, ειδοποίηση, κωδικός 1' {
    $d = NeaDokimi 'lathos_md5'
    Aitima $d 'a' @('A-FP01_ΚΟΛΟΚΥΘΑ_1ΟΣ')
    [IO.File]::AppendAllText((Join-Path $d.Pigi 'A-FP01_ΚΟΛΟΚΥΘΑ_1ΟΣ.dxf'), 'αλλαγή μετά το αίτημα')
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
    Aitima $d 'a' @('A-FP01_ΚΟΛΟΚΥΘΑ_1ΟΣ')
    [IO.File]::WriteAllText((Join-Path $d.Pigi 'A-FP01_ΚΟΛΟΚΥΘΑ_1ΟΣ.dwl'), 'κλείδωμα AutoCAD')
    $k = Trexe $d
    Prepei ($k -eq 1) "κωδικός $k"
    $a = Apantisi $d 'a'
    Prepei ($a.katastasi -eq 'ΣΤΟΠ' -and ($a.sfalmata -join ' ') -match 'ανοιχτό σχέδιο') "απάντηση: $($a.sfalmata -join ' | ')"
    Prepei (-not (Test-Path -LiteralPath $d.Exodos)) 'έτρεξε μετατροπή παρά το .dwl'
  }

  It 'δύο αιτήματα ταυτόχρονα: εκτελούνται ένα-ένα, το καθένα με τη δική του απάντηση' {
    $d = NeaDokimi 'dyo'
    $d2 = $d.Exodos + '_2'
    Aitima $d '2026-12-17_1500' @('A-FP01_ΚΟΛΟΚΥΘΑ_1ΟΣ')
    Aitima $d '2026-12-17_1501' @('A-FP02_ΚΟΛΟΚΥΘΑ_2ΟΣ') @{ fakelos_exodou = $d2 }
    Prepei ((Trexe $d) -eq 0) 'κωδικός'
    Prepei ((Apantisi $d '2026-12-17_1500').katastasi -eq 'ΟΚ') 'πρώτο'
    Prepei ((Apantisi $d '2026-12-17_1501').katastasi -eq 'ΟΚ') 'δεύτερο'
    Prepei (Test-Path -LiteralPath (Join-Path $d2 'DWG\A-FP02_ΚΟΛΟΚΥΘΑ_2ΟΣ.dwg')) 'έξοδος του δεύτερου'
    Prepei (-not (Test-Path -LiteralPath (Join-Path $d.Exodos 'DWG\A-FP02_ΚΟΛΟΚΥΘΑ_2ΟΣ.dwg'))) 'ανακατεύτηκαν οι έξοδοι'
  }

  It 'δεύτερη εκτέλεση ενώ τρέχει η πρώτη (κλείδωμα): δεν αγγίζει τίποτα· μετά απαντά μία φορά' {
    $d = NeaDokimi 'kleidoma'
    Aitima $d 'a' @('A-FP01_ΚΟΛΟΚΥΘΑ_1ΟΣ')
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
    Aitima $d 'a' @('A-FP01_ΚΟΛΟΚΥΘΑ_1ΟΣ') @{ fakelos_exodou = $d.Pigi }
    Prepei ((Trexe $d) -eq 1) 'κωδικός'
    $a = Apantisi $d 'a'
    Prepei ($a.katastasi -eq 'ΣΤΟΠ' -and ($a.sfalmata -join ' ') -match 'κύρια DWG') "απάντηση: $($a.sfalmata -join ' | ')"
    Prepei (-not (Test-Path -LiteralPath (Join-Path $d.Pigi 'DWG'))) 'γράφτηκε στον φάκελο πηγής'
  }

  It 'το accoreconsole αποτυγχάνει ⇒ ΣΤΟΠ με κωδικό και γραμμές σφάλματος, ειδοποίηση' {
    $d = NeaDokimi 'apotyxia' 3
    Aitima $d 'a' @('A-FP01_ΚΟΛΟΚΥΘΑ_1ΟΣ', 'A-FP02_ΚΟΛΟΚΥΘΑ_2ΟΣ')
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
    Aitima $d 'a' @('A-FP01_ΚΟΛΟΚΥΘΑ_1ΟΣ') @{ senario_md5 = '0' }
    $palio = $env:LOCALAPPDATA
    $env:LOCALAPPDATA = Join-Path $TestDrive 'keno_localappdata'
    try {
      $ErrorActionPreference = 'Continue'
      & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script:Script -Aitimata $d.Aitimata -Ergasia $d.Ergasia `
        -Accoreconsole $d.Accore *> $null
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
}
