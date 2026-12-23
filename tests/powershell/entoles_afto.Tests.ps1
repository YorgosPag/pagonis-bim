# Pester (ΕΝΤ-ΑΥΤΟ-01, #311) για το tools\entoles_afto.ps1. Ίδιο ύφος με το aitimata_dwg.Tests.ps1: απλά throw (Pester 3.4
# και 5), κάθε εκτέλεση σε ΧΩΡΙΣΤΗ διεργασία powershell.exe. Το python είναι ψεύτικο (.cmd)· τα μηνύματα πάνε σε αρχείο,
# ποτέ στο Telegram.

Describe 'entoles_afto.ps1' {
  BeforeAll {
    $script:Script = Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) 'tools\entoles_afto.ps1'
    $script:Utf8 = New-Object System.Text.UTF8Encoding($false)

    function Prepei([bool]$sinthiki, [string]$minima) { if (-not $sinthiki) { throw $minima } }

    function NeaDokimi([string]$onoma, [int]$kodikos = 0) {
      $riza = Join-Path $TestDrive $onoma
      $d = [pscustomobject]@{
        Riza = $riza; Oura = Join-Path $riza 'exerxomena\telegram'; Eidopoiisi = Join-Path $TestDrive "$onoma.txt"
        Python = Join-Path $TestDrive "$onoma.cmd"; Kliseis = Join-Path $TestDrive "$onoma.kliseis.txt"
      }
      New-Item -ItemType Directory -Force -Path $d.Oura | Out-Null
      $grammes = @('@echo off', "echo %*>>`"$($d.Kliseis)`"", 'echo d1: anamoni', "exit /b $kodikos")
      [IO.File]::WriteAllLines($d.Python, $grammes, (New-Object System.Text.ASCIIEncoding))
      return $d
    }

    function Minima($d, [string]$onoma, [string]$keimeno, [bool]$koumpia = $false) {
      $m = [ordered]@{ text = $keimeno }
      if ($koumpia) {
        $m.reply_markup = @{ inline_keyboard = @(, @(@{ text = 'Εγκρίνω'; callback_data = 'afto:d1:egkrisi' })) }
      }
      [IO.File]::WriteAllText((Join-Path $d.Oura $onoma), ($m | ConvertTo-Json -Depth 8), $script:Utf8)
    }

    function Trexe($d) {
      $ErrorActionPreference = 'Continue'
      & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script:Script -Riza $d.Riza -Python $d.Python `
        -EidopoiisiDokimis $d.Eidopoiisi *> $null
      return $LASTEXITCODE
    }

    function Stalthikan($d) {
      if (-not (Test-Path -LiteralPath $d.Eidopoiisi)) { return @() }
      return @([IO.File]::ReadAllLines($d.Eidopoiisi, $script:Utf8) | Where-Object { $_ } | ForEach-Object { $_ | ConvertFrom-Json })
    }
  }

  It 'γύρος + αποστολή της ουράς με τη σειρά, με τα κουμπιά, και μεταφορά στο stalthikan' {
    $d = NeaDokimi 'kanoniko'
    Minima $d '000001.json' 'πρώτο μήνυμα' $true
    Minima $d '000002.json' 'δεύτερο μήνυμα'
    $k = Trexe $d
    Prepei ($k -eq 0) "κωδικός $k"
    $kl = [IO.File]::ReadAllText($d.Kliseis)
    Prepei ($kl -match '-m pagonis_bim entoles-afto gyros --riza') "κλήση: $kl"
    $s = @(Stalthikan $d)
    Prepei ($s.Count -eq 2) "μηνύματα $($s.Count)"
    Prepei ($s[0].text -eq 'πρώτο μήνυμα' -and $s[1].text -eq 'δεύτερο μήνυμα') 'σειρά / κείμενο'
    Prepei ($s[0].reply_markup.inline_keyboard[0][0].callback_data -eq 'afto:d1:egkrisi') 'κουμπιά'
    Prepei (-not @(Get-ChildItem -LiteralPath $d.Oura -Filter '*.json' -File).Count) 'έμειναν στην ουρά'
    Prepei (Test-Path -LiteralPath (Join-Path $d.Oura 'stalthikan\000002.json')) 'δεν μετακινήθηκε'
    Prepei (-not (Test-Path -LiteralPath (Join-Path $d.Riza '.kleidoma'))) 'έμεινε το κλείδωμα'
  }

  It 'σφάλμα του worker ⇒ ειδοποίηση και κωδικός 1' {
    $d = NeaDokimi 'sfalma' 3
    $k = Trexe $d
    Prepei ($k -eq 1) "κωδικός $k"
    $s = @(Stalthikan $d)
    Prepei ($s.Count -eq 1 -and $s[0].text -match 'κωδικός 3') "μηνύματα: $($s | ConvertTo-Json -Compress)"
  }

  It 'κλειδωμένη ρίζα (τρέχει άλλη εκτέλεση) ⇒ τίποτα, κωδικός 0' {
    $d = NeaDokimi 'kleidoma'
    Minima $d '000001.json' 'μήνυμα'
    $p = Join-Path $d.Riza '.kleidoma'
    $rei = [IO.File]::Open($p, 'OpenOrCreate', 'ReadWrite', 'None')
    try { $k = Trexe $d } finally { $rei.Dispose() }
    Prepei ($k -eq 0) "κωδικός $k"
    Prepei (-not (Test-Path -LiteralPath $d.Kliseis)) 'έτρεξε ο worker'
    Prepei (-not @(Stalthikan $d).Count) 'στάλθηκε μήνυμα'
  }

  It 'χωρίς -Riza ⇒ κωδικός 2' {
    $ErrorActionPreference = 'Continue'
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script:Script *> $null
    Prepei ($LASTEXITCODE -eq 2) "κωδικός $LASTEXITCODE"
  }
}
