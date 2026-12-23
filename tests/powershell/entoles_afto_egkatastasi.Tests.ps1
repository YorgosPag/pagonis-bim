# Pester (ΕΝΤ-ΑΥΤΟ-02, ίδιοι έλεγχοι με το aitimata_dwg_egkatastasi.Tests.ps1) για το tools\entoles_afto_egkatastasi.ps1 — ΣΤΑΤΙΚΟ: η εγκατάσταση δεν τρέχει στο CI (θα έγραφε
# στον Task Scheduler). Ο χρήστης της εργασίας ΠΟΤΕ σκέτο $env:USERNAME: όταν ο χρήστης έχει το ίδιο όνομα με τον υπολογιστή
# (GIORGIO-PC\giorgio-pc) ο Task Scheduler απορρίπτει το `-User giorgio-pc` (0x80070057, εγκατάσταση 17/12/2026).
# Ίδιο ύφος με τα υπόλοιπα: απλά throw (Pester 3.4 και 5).

Describe 'entoles_afto_egkatastasi.ps1' {
  BeforeAll {
    $script:Script = Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) 'tools\entoles_afto_egkatastasi.ps1'
    function Prepei([bool]$sinthiki, [string]$minima) { if (-not $sinthiki) { throw $minima } }
    # Μόνο κώδικας: χωρίς σχόλια (και το μπλοκ βοήθειας <# … #>), ώστε η εξήγηση του σφάλματος να μη μετρά.
    $script:Kodikas = @([System.Management.Automation.PSParser]::Tokenize((Get-Content -LiteralPath $script:Script -Raw), [ref]$null) |
        Where-Object { $_.Type -ne 'Comment' -and $_.Type -ne 'NewLine' } | ForEach-Object { $_.Content }) -join ' '
  }

  It 'κανένα σκέτο $env:USERNAME σε -User / -UserId' {
    $kakes = @([regex]::Matches((Get-Content -LiteralPath $script:Script -Raw), '(?im)^(?!\s*#).*-User(Id)?\s+[''"]?\$env:USERNAME'))
    Prepei ($kakes.Count -eq 0) "σκέτο `$env:USERNAME: $(($kakes | ForEach-Object { $_.Value.Trim() }) -join ' | ')"
    Prepei ($script:Kodikas -notmatch 'USERNAME') 'το script διαβάζει ακόμη το USERNAME'
  }

  # Principal με το πλήρες όνομα, όχι με το SID: το New-ScheduledTaskPrincipal μεταφράζει το SID σε σκέτο `giorgio-pc`
  # (δοκιμαστική καταχώριση 17/12/2026). Ότι αποθηκεύεται ως SID το ελέγχει το ίδιο το script μετά το Register.
  It 'ο χρήστης από την ταυτότητα των Windows: principal και trigger σύνδεσης με το πλήρες όνομα' {
    $k = Get-Content -LiteralPath $script:Script -Raw
    Prepei ($k -match '\[Security\.Principal\.WindowsIdentity\]::GetCurrent\(\)') 'λείπει το WindowsIdentity::GetCurrent()'
    Prepei ($k -match '\$sid\s*=\s*\$taftotita\.User\.Value') 'το SID δεν έρχεται από την ταυτότητα'
    Prepei ($k -match '\$logariasmos\s*=\s*\$taftotita\.Name') 'το πλήρες όνομα δεν έρχεται από την ταυτότητα'
    Prepei ($k -match 'New-ScheduledTaskPrincipal\s+-UserId\s+\$logariasmos\b') 'ο principal δεν παίρνει το πλήρες όνομα'
    Prepei ($k -match 'New-ScheduledTaskTrigger\s+-AtLogOn\s+-User\s+\$logariasmos\b') 'ο trigger δεν παίρνει το πλήρες όνομα'
  }

  It 'η επαλήθευση μετά την καταχώριση ελέγχει ΚΑΙ τον χρήστη (principal = SID · trigger = ίδιος λογαριασμός)' {
    $k = Get-Content -LiteralPath $script:Script -Raw
    $register = $k.IndexOf('Register-ScheduledTask')
    Prepei ($register -ge 0) 'λείπει το Register-ScheduledTask'
    $meta = $k.Substring($register)
    Prepei ($meta -match 'Export-ScheduledTask') 'καμία ανάγνωση του XML μετά την καταχώριση'
    Prepei ($meta -match '\$principal\s+-ne\s+\$sid') 'δεν ελέγχεται ο principal'
    Prepei ($meta -match '\(SidTou\s+\$trigger\)\s+-ne\s+\$sid') 'δεν ελέγχεται ο trigger'
    Prepei ($meta -match "Interval\s+-ne\s+'PT1M'") 'χάθηκε ο έλεγχος PT1M'
  }

  It 'δοκιμαστική καταχώριση: απενεργοποιημένη και χωρίς εκκίνηση' {
    $k = Get-Content -LiteralPath $script:Script -Raw
    Prepei ($k -match '-Disable:\$Apenergopoiimeni') 'η -Apenergopoiimeni δεν φτάνει στις ρυθμίσεις'
    Prepei ([regex]::Matches($k, 'Start-ScheduledTask').Count -eq 1) 'περισσότερα από ένα Start-ScheduledTask'
    Prepei ($k -match "(?s)if\s*\(\`$Apenergopoiimeni\)\s*\{\s*if\s*\([^\r\n]*-ne\s+'Disabled'\)[^\r\n]*\}\s*\}\s*else\s*\{\s*Start-ScheduledTask") `
      'το Start-ScheduledTask δεν είναι μόνο στον κλάδο της κανονικής εγκατάστασης'
  }

  It 'τρέχει το entoles_afto.vbs με τη ρίζα και σταματά αν η ρίζα δεν έχει αρχικοποιηθεί' {
    $k = Get-Content -LiteralPath $script:Script -Raw
    Prepei ($k -match 'Join-Path \$PSScriptRoot ''entoles_afto\.vbs''') 'δεν τρέχει το entoles_afto.vbs'
    Prepei ($k -match "-Execute 'wscript\.exe'") 'όχι μέσω wscript (θα άνοιγε παράθυρο)'
    $elegxos = $k.IndexOf("SHARED\trexousa.json")
    Prepei ($elegxos -ge 0 -and $elegxos -lt $k.IndexOf('Register-ScheduledTask')) 'κανένας έλεγχος αρχικοποίησης πριν από την καταχώριση'
    $vbs = Get-Content -LiteralPath (Join-Path (Split-Path -Parent $script:Script) 'entoles_afto.vbs') -Raw
    Prepei ($vbs -match 'entoles_afto\.ps1"" -Riza') 'το vbs δεν περνά τη ρίζα στο entoles_afto.ps1'
    Prepei ($vbs -match ', 0, True\)') 'το vbs δεν τρέχει κρυφά και με αναμονή'
  }
}
