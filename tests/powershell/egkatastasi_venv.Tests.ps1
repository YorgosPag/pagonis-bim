# Pester (BLD-07) για το tools\egkatastasi_venv.ps1: οι έλεγχοι πριν από κάθε εγκατάσταση, με ΨΕΥΤΙΚΟΥΣ διερμηνείς
# (.cmd που τυπώνουν μια έκδοση), χωρίς λήψεις και χωρίς να αγγίζεται το πραγματικό .venv. Η πλήρης διαδρομή
# (venv + lock + pip install -e .) δοκιμάζεται με την πραγματική ανακατασκευή του .venv (αναφορά BLD-07).
# Ίδιοι κανόνες με το antigrafo_bim.Tests.ps1: απλά throw, χωριστή διεργασία, Pester 3.4 ή 5.

Describe 'egkatastasi_venv.ps1' {
  BeforeAll {
    $script:Script = Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) 'tools\egkatastasi_venv.ps1'

    function Prepei([bool]$sinthiki, [string]$minima) { if (-not $sinthiki) { throw $minima } }

    # Ψεύτικος διερμηνέας: τυπώνει την έκδοση (ή τίποτα, με κωδικό 1, αν δοθεί κενή).
    function PseytikiPython([string]$fakelos, [string]$ekdosi) {
      New-Item -ItemType Directory -Force -Path $fakelos | Out-Null
      $p = Join-Path $fakelos 'python.cmd'
      $periexomeno = if ($ekdosi) { "@echo $ekdosi" } else { '@exit /b 1' }
      [IO.File]::WriteAllText($p, $periexomeno + "`r`n", [Text.Encoding]::ASCII)
      return $p
    }

    # Ρίζα repository-δοκιμής: με ή χωρίς lock / pyproject.
    function NeaRiza([string]$onoma, [bool]$lock = $true, [bool]$pyproject = $true) {
      $r = Join-Path $TestDrive $onoma
      New-Item -ItemType Directory -Force -Path $r | Out-Null
      if ($lock) { [IO.File]::WriteAllText((Join-Path $r 'requirements.lock'), "# κενό`n") }
      if ($pyproject) { [IO.File]::WriteAllText((Join-Path $r 'pyproject.toml'), "[project]`nname = 'x'`n") }
      return $r
    }

    function Trexe([string[]]$orismata) {
      # PowerShell 5.1: με Stop, κάθε γραμμή stderr της παιδικής διεργασίας θα γινόταν τερματικό σφάλμα
      $ErrorActionPreference = 'Continue'
      $exodos = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script:Script @orismata 2>&1 | Out-String
      return [pscustomobject]@{ Kodikos = $LASTEXITCODE; Exodos = $exodos }
    }
  }

  It 'Python που δεν υπάρχει ⇒ κωδικός 1' {
    $r = Trexe @('-Riza', (NeaRiza 'xoris_python'), '-Python', (Join-Path $TestDrive 'den_yparxei\python.exe'))
    Prepei ($r.Kodikos -eq 1) "κωδικός $($r.Kodikos)"
  }

  It 'άλλη έκδοση Python (3.13.14 αντί για 3.13.17) ⇒ κωδικός 1, κανένα .venv' {
    $riza = NeaRiza 'lathos_ekdosi'
    $r = Trexe @('-Riza', $riza, '-Python', (PseytikiPython (Join-Path $TestDrive 'py31314') '3.13.14'))
    Prepei ($r.Kodikos -eq 1) "κωδικός $($r.Kodikos)"
    Prepei ($r.Exodos -match '3\.13\.14' -and $r.Exodos -match '3\.13\.17') "μήνυμα: $($r.Exodos)"
    Prepei (-not (Test-Path -LiteralPath (Join-Path $riza '.venv'))) 'φτιάχτηκε .venv'
  }

  It 'Python που δεν απαντά ⇒ κωδικός 1' {
    $r = Trexe @('-Riza', (NeaRiza 'siopi'), '-Python', (PseytikiPython (Join-Path $TestDrive 'siopi') ''))
    Prepei ($r.Kodikos -eq 1) "κωδικός $($r.Kodikos)"
  }

  It 'χωρίς requirements.lock ⇒ κωδικός 1' {
    $riza = NeaRiza 'xoris_lock' $false $true
    $r = Trexe @('-Riza', $riza, '-Python', (PseytikiPython (Join-Path $TestDrive 'py1') '3.13.17'))
    Prepei ($r.Kodikos -eq 1) "κωδικός $($r.Kodikos)"
    Prepei ($r.Exodos -match 'requirements\.lock') "μήνυμα: $($r.Exodos)"
  }

  It 'χωρίς pyproject.toml ⇒ κωδικός 1' {
    $riza = NeaRiza 'xoris_pyproject' $true $false
    $r = Trexe @('-Riza', $riza, '-Python', (PseytikiPython (Join-Path $TestDrive 'py2') '3.13.17'))
    Prepei ($r.Kodikos -eq 1) "κωδικός $($r.Kodikos)"
    Prepei ($r.Exodos -match 'pyproject\.toml') "μήνυμα: $($r.Exodos)"
  }

  It 'υπάρχον .venv άλλης έκδοσης χωρίς -Xanaftiaxe ⇒ κωδικός 1 και το .venv μένει ανέγγιχτο' {
    $riza = NeaRiza 'palio_venv'
    $venv = Join-Path $riza '.venv'
    New-Item -ItemType Directory -Force -Path $venv | Out-Null
    [IO.File]::WriteAllText((Join-Path $venv 'simadi.txt'), 'palio')
    $r = Trexe @('-Riza', $riza, '-Python', (PseytikiPython (Join-Path $TestDrive 'py3') '3.13.17'))
    Prepei ($r.Kodikos -eq 1) "κωδικός $($r.Kodikos)"
    Prepei ($r.Exodos -match 'Xanaftiaxe') "μήνυμα: $($r.Exodos)"
    Prepei (Test-Path -LiteralPath (Join-Path $venv 'simadi.txt')) 'το .venv άλλαξε'
  }

  It '-Xanaftiaxe: το παλιό .venv ΜΕΤΟΝΟΜΑΖΕΤΑΙ (δεν σβήνεται)' {
    $riza = NeaRiza 'xanaftiaxe'
    $venv = Join-Path $riza '.venv'
    New-Item -ItemType Directory -Force -Path $venv | Out-Null
    [IO.File]::WriteAllText((Join-Path $venv 'simadi.txt'), 'palio')
    # ο ψεύτικος διερμηνέας δεν φτιάχνει venv, άρα το script σταματά αμέσως μετά τη μετονομασία (κωδικός 1)
    $r = Trexe @('-Riza', $riza, '-Python', (PseytikiPython (Join-Path $TestDrive 'py4') '3.13.17'), '-Xanaftiaxe')
    Prepei ($r.Kodikos -eq 1) "κωδικός $($r.Kodikos)"
    $palia = @(Get-ChildItem -LiteralPath $riza -Directory -Filter '.venv.palio-*')
    Prepei ($palia.Count -eq 1) "παλιά .venv: $($palia.Count)"
    Prepei (Test-Path -LiteralPath (Join-Path $palia[0].FullName 'simadi.txt')) 'χάθηκε το περιεχόμενο του παλιού .venv'
  }

  It 'το script δεν σβήνει τίποτα και δεν κατεβάζει χωρίς hashes' {
    $kodikas = Get-Content -LiteralPath $script:Script -Encoding UTF8 | Where-Object { $_ -notmatch '^\s*#' }
    $kodikas = $kodikas -join "`n"
    Prepei (-not ($kodikas -match 'Remove-Item|rmdir|\brd\b|del\s')) 'βρέθηκε εντολή διαγραφής'
    Prepei ($kodikas -match '--require-hashes') 'λείπει το --require-hashes'
    Prepei ($kodikas -match '--no-build-isolation') 'το pip install -e . πρέπει να μην κατεβάζει build backend'
  }
}
