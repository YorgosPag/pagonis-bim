# Pester (BLD-07) για το tools\antigrafo_bim.ps1. Τρέχει με το Pester 3.4 των Windows (και με το 5): οι έλεγχοι είναι
# απλά throw, όχι Should, ώστε η σύνταξη να μην εξαρτάται από την έκδοση. Κάθε εκτέλεση του script γίνεται σε ΧΩΡΙΣΤΗ
# διεργασία powershell.exe (όπως από το Task Scheduler), ώστε να μετρά ο πραγματικός κωδικός εξόδου.
# Εκτέλεση: powershell -NoProfile -ExecutionPolicy Bypass -File tests\powershell\trexe_pester.ps1

Describe 'antigrafo_bim.ps1' {
  BeforeAll {
    $script:Script = Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) 'tools\antigrafo_bim.ps1'
    $script:Imera = '2026-12-16'

    function Prepei([bool]$sinthiki, [string]$minima) { if (-not $sinthiki) { throw $minima } }

    # Νέα πηγή + προορισμός με ελληνικά στη διαδρομή, μέσα στο $TestDrive.
    function NeaDokimi([string]$onoma) {
      $riza = Join-Path $TestDrive $onoma
      $pigi = Join-Path $riza 'DOKIMASTIKO'
      $proor = Join-Path $riza 'Αντίγραφα Δοκιμής\_BIM_ANTIGRAFA'
      New-Item -ItemType Directory -Force -Path (Join-Path $pigi '00_WIP\Όροφος 1'), (Join-Path $pigi 'LOGS'), $proor | Out-Null
      [IO.File]::WriteAllText((Join-Path $pigi '00_WIP\Όροφος 1\σημείωμα.txt'), 'γεια σου', [Text.Encoding]::UTF8)
      [IO.File]::WriteAllBytes((Join-Path $pigi '00_WIP\a.bin'), [byte[]](1..200))
      return [pscustomobject]@{ Pigi = $pigi; Proorismos = $proor; Stoxos = (Join-Path $proor $script:Imera) }
    }

    function Trexe([string[]]$orismata) {
      # PowerShell 5.1: με Stop, κάθε γραμμή stderr της παιδικής διεργασίας θα γινόταν τερματικό σφάλμα
      $ErrorActionPreference = 'Continue'
      & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script:Script @orismata *> $null
      return $LASTEXITCODE
    }

    function TeleytaioLog([string]$pigi) {
      $l = Get-ChildItem -LiteralPath (Join-Path $pigi 'LOGS') -Filter 'antigrafo_*.log' | Sort-Object Name | Select-Object -Last 1
      return [IO.File]::ReadAllText($l.FullName, [Text.Encoding]::Unicode)
    }

    function Manifest([string]$stoxos) {
      return @(Get-ChildItem -LiteralPath $stoxos -Filter '_antigrafo_manifest_*.sha256')
    }
  }

  It 'αντιγράφει (με ελληνικά στη διαδρομή), γράφει manifest sha256 και επανελέγχει: κωδικός 0' {
    $d = NeaDokimi 'kanoniko'
    $k = Trexe @('-Pigi', $d.Pigi, '-Proorismos', $d.Proorismos, '-Imerominia', $script:Imera)
    Prepei ($k -eq 0) "κωδικός $k"
    $sim = Join-Path $d.Stoxos '00_WIP\Όροφος 1\σημείωμα.txt'
    Prepei (Test-Path -LiteralPath $sim) 'λείπει το αρχείο με ελληνικό όνομα'
    Prepei ([IO.File]::ReadAllText($sim, [Text.Encoding]::UTF8) -eq 'γεια σου') 'αλλοιωμένο περιεχόμενο'
    $m = Manifest $d.Stoxos
    Prepei ($m.Count -eq 1) "manifest: $($m.Count)"
    $grammes = [IO.File]::ReadAllLines($m[0].FullName, [Text.Encoding]::UTF8)
    $anamenomeno = (Get-FileHash -LiteralPath $sim -Algorithm SHA256).Hash.ToLowerInvariant() + '  00_WIP/Όροφος 1/σημείωμα.txt'
    Prepei ($grammes -contains $anamenomeno) "γραμμή manifest: $($grammes -join ' | ')"
    $logOnoma = (Get-ChildItem -LiteralPath (Join-Path $d.Pigi 'LOGS') -Filter 'antigrafo_*.log')[0].Name
    Prepei (-not ($grammes | Where-Object { $_.EndsWith("LOGS/$logOnoma") })) 'το τρέχον log μπήκε στο manifest'
    Prepei ((TeleytaioLog $d.Pigi) -match 'επανέλεγχος: εντάξει') 'περίληψη επανελέγχου στο log'
  }

  It 'δεν σβήνει τίποτα στον προορισμό (ούτε όσα έφυγαν από την πηγή)' {
    $d = NeaDokimi 'xoris_diagrafes'
    New-Item -ItemType Directory -Force -Path $d.Stoxos | Out-Null
    [IO.File]::WriteAllText((Join-Path $d.Stoxos 'ksenos.txt'), 'μένει')
    Prepei ((Trexe @('-Pigi', $d.Pigi, '-Proorismos', $d.Proorismos, '-Imerominia', $script:Imera)) -eq 0) 'πρώτη εκτέλεση'
    Remove-Item -LiteralPath (Join-Path $d.Pigi '00_WIP\a.bin')
    Prepei ((Trexe @('-Pigi', $d.Pigi, '-Proorismos', $d.Proorismos, '-Imerominia', $script:Imera)) -eq 0) 'δεύτερη εκτέλεση'
    Prepei (Test-Path -LiteralPath (Join-Path $d.Stoxos 'ksenos.txt')) 'σβήστηκε ξένο αρχείο του προορισμού'
    Prepei (Test-Path -LiteralPath (Join-Path $d.Stoxos '00_WIP\a.bin')) 'σβήστηκε αρχείο που έφυγε από την πηγή'
    Prepei ((Manifest $d.Stoxos).Count -ge 1) 'manifest'
  }

  It 'κανένα όρισμα διαγραφής/μετακίνησης στις εντολές του robocopy' {
    $kodikas = (Get-Content -LiteralPath $script:Script -Encoding UTF8) | Where-Object { $_ -notmatch '^\s*#' } |
      ForEach-Object { ($_ -split '#', 2)[0] }
    $kodikas = ($kodikas -join "`n") -replace '(?s)<#.*?#>', ''
    foreach ($s in '/MIR', '/PURGE', '/MOV', '/MOVE') {
      Prepei (-not ($kodikas -match [regex]::Escape("'$s"))) "βρέθηκε $s"
    }
  }

  It 'FAT32 (με μικρό όριο): το μεγάλο αρχείο παραλείπεται ρητά, αναφέρεται, κωδικός 2' {
    $d = NeaDokimi 'fat'
    [IO.File]::WriteAllBytes((Join-Path $d.Pigi '00_WIP\megalo.ifc'), (New-Object byte[] 5000))
    $k = Trexe @('-Pigi', $d.Pigi, '-Proorismos', $d.Proorismos, '-Imerominia', $script:Imera,
      '-SystimaArxeion', 'FAT32', '-OrioArxeiou', '1000')
    Prepei ($k -eq 2) "κωδικός $k"
    Prepei (-not (Test-Path -LiteralPath (Join-Path $d.Stoxos '00_WIP\megalo.ifc'))) 'το μεγάλο αρχείο αντιγράφηκε'
    Prepei (Test-Path -LiteralPath (Join-Path $d.Stoxos '00_WIP\a.bin')) 'το μικρό αρχείο δεν αντιγράφηκε'
    $log = TeleytaioLog $d.Pigi
    Prepei ($log -match 'ΠΑΡΑΛΕΙΦΘΗΚΕ' -and $log -match 'megalo\.ifc') 'δεν αναφέρθηκε στο log'
    $grammes = [IO.File]::ReadAllLines((Manifest $d.Stoxos)[0].FullName, [Text.Encoding]::UTF8)
    Prepei (-not ($grammes -match 'megalo\.ifc')) 'το παραλειμμένο αρχείο μπήκε στο manifest'
  }

  It 'επανέλεγχος: αρχείο ίδιου μεγέθους και χρόνου αλλά άλλου περιεχομένου στον προορισμό ⇒ κωδικός 1' {
    $d = NeaDokimi 'allo_periexomeno'
    $pigiArxeio = Join-Path $d.Pigi '00_WIP\a.bin'
    $xalasmeno = Join-Path $d.Stoxos '00_WIP\a.bin'
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $xalasmeno) | Out-Null
    [IO.File]::WriteAllBytes($xalasmeno, (New-Object byte[] 200))  # ίδιο μέγεθος, άλλα bytes
    (Get-Item -LiteralPath $xalasmeno).LastWriteTime = (Get-Item -LiteralPath $pigiArxeio).LastWriteTime
    $k = Trexe @('-Pigi', $d.Pigi, '-Proorismos', $d.Proorismos, '-Imerominia', $script:Imera)
    Prepei ($k -eq 1) "κωδικός $k (το robocopy το θεωρεί ίδιο· μόνο το sha256 το πιάνει)"
    Prepei ((TeleytaioLog $d.Pigi) -match 'διαφορετικό sha256: 00_WIP/a\.bin') 'δεν αναφέρθηκε'
  }

  It 'προορισμός μέσα στην πηγή ⇒ κωδικός 1, τίποτα δεν φτιάχνεται' {
    $d = NeaDokimi 'mesa'
    $mesa = Join-Path $d.Pigi '10_SHARED'
    $k = Trexe @('-Pigi', $d.Pigi, '-Proorismos', $mesa, '-Imerominia', $script:Imera)
    Prepei ($k -eq 1) "κωδικός $k"
    Prepei (-not (Test-Path -LiteralPath $mesa)) 'φτιάχτηκε φάκελος μέσα στην πηγή'
  }

  It 'πηγή που δεν υπάρχει ⇒ κωδικός 1' {
    $k = Trexe @('-Pigi', (Join-Path $TestDrive 'den_yparxei'), '-Proorismos', (Join-Path $TestDrive 'p'), '-Imerominia', $script:Imera)
    Prepei ($k -eq 1) "κωδικός $k"
  }

  It 'χωρίς -Pigi και -Proorismos: από την τοπική ρύθμιση, αλλιώς κωδικός 1 (ποτέ προεπιλεγμένο έργο, ADR-0015)' {
    $d = NeaDokimi 'topiki_rythmisi'
    $topika = Join-Path $TestDrive 'ergo_antigrafo.json'
    Prepei ((Trexe @('-Imerominia', $script:Imera, '-Topika', $topika)) -eq 1) 'χωρίς ρύθμιση δεν σταμάτησε'
    [IO.File]::WriteAllText($topika, (@{ antigrafo_pigi = $d.Pigi } | ConvertTo-Json), [Text.Encoding]::UTF8)
    Prepei ((Trexe @('-Imerominia', $script:Imera, '-Topika', $topika)) -eq 1) 'μισή ρύθμιση δεν σταμάτησε'
    Prepei (-not (Test-Path -LiteralPath $d.Stoxos)) 'φτιάχτηκε φάκελος'
    [IO.File]::WriteAllText($topika, (@{ antigrafo_pigi = $d.Pigi; antigrafo_proorismos = $d.Proorismos } | ConvertTo-Json), [Text.Encoding]::UTF8)
    $k = Trexe @('-Imerominia', $script:Imera, '-Topika', $topika)
    Prepei ($k -eq 0) "κωδικός $k"
    Prepei (Test-Path -LiteralPath (Join-Path $d.Stoxos '00_WIP\a.bin')) 'δεν αντιγράφηκε'
  }

  It 'μη έγκυρη ημερομηνία ⇒ κωδικός 1' {
    $d = NeaDokimi 'imerominia'
    $k = Trexe @('-Pigi', $d.Pigi, '-Proorismos', $d.Proorismos, '-Imerominia', '16-12-2026')
    Prepei ($k -eq 1) "κωδικός $k"
    Prepei (-not (Test-Path -LiteralPath $d.Stoxos)) 'φτιάχτηκε φάκελος'
  }
}
