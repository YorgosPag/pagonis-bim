<#
.SYNOPSIS
  Εγκαθιστά (ή ξαναγράφει) την εργασία `\Pagonis\Entoles afto` του Task Scheduler (ΕΝΤ-ΑΥΤΟ-02· worker του #311).
.DESCRIPTION
  Κάθε 1′ από τη σύνδεση του χρήστη: `wscript.exe tools\entoles_afto.vbs <Riza>` ⇒ `tools\entoles_afto.ps1` κρυφά (χωρίς
  παράθυρο): τροφοδότης (θέματα «Διαγραφή» / «Μετακίνηση» της σελίδας ⇒ eiserxomena) → γύρος του worker → ουρά Telegram.
  Μία εκτέλεση τη φορά (IgnoreNew· και κλείδωμα `<Riza>\.kleidoma`). Τρέχει ως ο συνδεδεμένος χρήστης: το Firebase CLI
  διαβάζει με τη ΔΙΚΗ του σύνδεση και το κλειδί του Telegram είναι DPAPI του ίδιου χρήστη· κανένα νέο κλειδί.
  Ο χρήστης από την ταυτότητα των Windows, όπως στο `aitimata_dwg_egkatastasi.ps1`: principal και trigger σύνδεσης με το
  πλήρες όνομα `ΥΠΟΛΟΓΙΣΤΗΣ\χρήστης`, επαλήθευση του SID μετά την καταχώριση· ποτέ σκέτο όνομα χρήστη (0x80070057, 17/12/2026).
  Προϋπόθεση: η ρίζα έχει αρχικοποιηθεί (`entoles-afto arxikopoiisi`)· αλλιώς στοπ χωρίς καταχώριση.
  Τρέχει ΜΟΝΟ μετά το merge, από το `C:\pagonis-bim` (main).
.PARAMETER Riza
  Ο φάκελος του worker (SHARED, WIP, eiserxomena, …).
.PARAMETER TaskPath
  Φάκελος της εργασίας (προεπιλογή `\Pagonis\`). Για δοκιμαστική καταχώριση: `\Pagonis\_DOKIMI\`.
.PARAMETER Apenergopoiimeni
  Καταχώριση ΑΠΕΝΕΡΓΟΠΟΙΗΜΕΝΗ, χωρίς εκκίνηση (δοκιμαστική καταχώριση: καμία εκτέλεση).
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File tools\entoles_afto_egkatastasi.ps1 -Riza C:\PAGONIS_BIM\entoles_afto
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File tools\entoles_afto_egkatastasi.ps1 -TaskPath '\Pagonis\_DOKIMI\' -Apenergopoiimeni
#>
[CmdletBinding()]
param(
  [string]$Riza = 'C:\PAGONIS_BIM\entoles_afto',
  [string]$TaskPath = '\Pagonis\',
  [string]$TaskName = 'Entoles afto',
  [switch]$Apenergopoiimeni
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Ο χρήστης της εργασίας: πλήρες όνομα ΥΠΟΛΟΓΙΣΤΗΣ\χρήστης (principal + trigger)· το SID για την επαλήθευση.
$taftotita = [Security.Principal.WindowsIdentity]::GetCurrent()
$sid = $taftotita.User.Value
$logariasmos = $taftotita.Name
function SidTou([string]$xristis) {
  if ($xristis -match '^S-1-') { return $xristis }
  return (New-Object Security.Principal.NTAccount($xristis)).Translate([Security.Principal.SecurityIdentifier]).Value
}

$vbs = Join-Path $PSScriptRoot 'entoles_afto.vbs'
if (-not (Test-Path -LiteralPath $vbs)) { throw "λείπει το $vbs" }
if (-not (Test-Path -LiteralPath (Join-Path $Riza 'SHARED\trexousa.json'))) {
  throw "η ρίζα $Riza δεν έχει αρχικοποιηθεί: πρώτα `python -m pagonis_bim entoles-afto arxikopoiisi --riza $Riza --ifc <αντίγραφο IFC> --anatheorisi P1`"
}
$energeia = New-ScheduledTaskAction -Execute 'wscript.exe' -Argument "`"$vbs`" `"$Riza`"" `
  -WorkingDirectory (Split-Path -Parent $PSScriptRoot)
$enausma = New-ScheduledTaskTrigger -AtLogOn -User $logariasmos
$enausma.Repetition = (New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 1)).Repetition
# Επανάληψη ΑΟΡΙΣΤΑ, ρητά: Duration = '' είναι το «Indefinitely» του Task Scheduler (ώστε να μη λήγει μετά από 1 ημέρα).
# Επαληθεύεται μετά την καταχώριση (παρακάτω). ([TimeSpan]::MaxValue δίνει P99999999DT23H59M59S — δεν χρησιμοποιείται.)
$enausma.Repetition.Duration = ''
$rythmiseis = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 1) `
  -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -Disable:$Apenergopoiimeni
$xristis = New-ScheduledTaskPrincipal -UserId $logariasmos -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskPath $TaskPath -TaskName $TaskName -Action $energeia -Trigger $enausma `
  -Settings $rythmiseis -Principal $xristis -Description 'ΕΝΤ-ΑΥΤΟ-02: θέματα-εντολές της σελίδας → worker WIP → έγκριση στο Telegram (pagonis-bim tools\entoles_afto.ps1)' -Force |
  Out-Null

# Επαλήθευση μετά την καταχώριση: επανάληψη ΚΑΙ χρήστης (από το XML της εργασίας, όπως το βλέπει ο Task Scheduler).
$ergasia = Get-ScheduledTask -TaskPath $TaskPath -TaskName $TaskName
$epanalipsi = @($ergasia.Triggers)[0].Repetition
if ($epanalipsi.Interval -ne 'PT1M' -or $epanalipsi.Duration) {
  throw "η επανάληψη δεν είναι κάθε 1′ αόριστα: Interval=$($epanalipsi.Interval) Duration=$($epanalipsi.Duration)"
}
[xml]$xml = Export-ScheduledTask -TaskPath $TaskPath -TaskName $TaskName
$principal = [string]$xml.Task.Principals.Principal.UserId
$trigger = [string]$xml.Task.Triggers.LogonTrigger.UserId
if ($principal -ne $sid) { throw "ο principal δεν είναι το SID του τρέχοντος χρήστη: '$principal' ≠ '$sid'" }
if (-not $trigger -or (SidTou $trigger) -ne $sid) {
  throw "ο trigger σύνδεσης δεν είναι ο τρέχων χρήστης: '$trigger' ≠ '$logariasmos' ($sid)"
}
if ($Apenergopoiimeni) {
  if ($ergasia.State -ne 'Disabled') { throw "η δοκιμαστική καταχώριση δεν είναι απενεργοποιημένη: $($ergasia.State)" }
} else {
  Start-ScheduledTask -TaskPath $TaskPath -TaskName $TaskName
}
Write-Host "[entoles_afto] εργασία $TaskPath$TaskName`: κάθε 1′ · χρήστης $trigger ($principal) · ρίζα $Riza"
