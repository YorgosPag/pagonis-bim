<#
.SYNOPSIS
  Εγκαθιστά (ή ξαναγράφει) την εργασία `\Pagonis\Aitimata DWG` του Task Scheduler (ΣΥΜΠ-07 σημ. 2).
.DESCRIPTION
  Κάθε 1′ από τη σύνδεση του χρήστη: `wscript.exe tools\aitimata_dwg.vbs` (ελαφρύς έλεγχος ύπαρξης αιτήματος, χωρίς
  παράθυρο)· μόνο όταν υπάρχει αίτημα χωρίς απάντηση τρέχει το `tools\aitimata_dwg.ps1`. Μία εκτέλεση τη φορά
  (IgnoreNew). Τρέχει ως ο συνδεδεμένος χρήστης (το accoreconsole θέλει το προφίλ του AutoCAD του)· καμία άλλη ρύθμιση.
  Ο χρήστης από την ταυτότητα των Windows, ΧΩΡΙΣ αμφισημία: principal και trigger σύνδεσης με το πλήρες όνομα
  `ΥΠΟΛΟΓΙΣΤΗΣ\χρήστης` (όπως η `\Pagonis\Egkriseis Telegram`)· ο Task Scheduler αποθηκεύει τον principal ως SID, και αυτό
  επαληθεύεται μετά την καταχώριση. Ποτέ σκέτο `$env:USERNAME`: όταν ο χρήστης έχει το ίδιο όνομα με τον υπολογιστή
  (GIORGIO-PC\giorgio-pc) ο Task Scheduler το απορρίπτει (0x80070057, εγκατάσταση 17/12/2026). Ούτε `-UserId <SID>`: το
  New-ScheduledTaskPrincipal το μεταφράζει σε σκέτο `giorgio-pc` και η καταχώριση αποτυγχάνει ίδια (δοκιμαστική καταχώριση 17/12/2026).
  Τρέχει ΜΟΝΟ μετά το merge, από το `C:\pagonis-bim` (main).
.PARAMETER Aitimata
  Ο φάκελος των αιτημάτων που παίρνει το `.vbs`. Χωρίς όρισμα: `aitimata_dwg` της τοπικής ρύθμισης (tools\ergo_topika.ps1).
.PARAMETER Topika
  Άλλο αρχείο τοπικών ρυθμίσεων (προεπιλογή `%LOCALAPPDATA%\Pagonis\ergo.json`).
.PARAMETER TaskPath
  Φάκελος της εργασίας (προεπιλογή `\Pagonis\`). Για δοκιμαστική καταχώριση: `\Pagonis\_DOKIMI\`.
.PARAMETER Apenergopoiimeni
  Καταχώριση ΑΠΕΝΕΡΓΟΠΟΙΗΜΕΝΗ, χωρίς εκκίνηση (δοκιμαστική καταχώριση: καμία εκτέλεση).
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File tools\aitimata_dwg_egkatastasi.ps1
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File tools\aitimata_dwg_egkatastasi.ps1 -TaskPath '\Pagonis\_DOKIMI\' -Apenergopoiimeni
#>
[CmdletBinding()]
param(
  [string]$Aitimata = '',
  [string]$TaskPath = '\Pagonis\',
  [string]$TaskName = 'Aitimata DWG',
  [switch]$Apenergopoiimeni,
  [string]$Topika = ''
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
. (Join-Path $PSScriptRoot 'ergo_topika.ps1')
if (-not $Topika) { $Topika = TopikoArxeio }
if (-not $Aitimata) { $Aitimata = TopikiRythmisi 'aitimata_dwg' $Topika }

# Ο χρήστης της εργασίας: πλήρες όνομα ΥΠΟΛΟΓΙΣΤΗΣ\χρήστης (principal + trigger)· το SID για την επαλήθευση.
$taftotita = [Security.Principal.WindowsIdentity]::GetCurrent()
$sid = $taftotita.User.Value
$logariasmos = $taftotita.Name
function SidTou([string]$xristis) {
  if ($xristis -match '^S-1-') { return $xristis }
  return (New-Object Security.Principal.NTAccount($xristis)).Translate([Security.Principal.SecurityIdentifier]).Value
}

$vbs = Join-Path $PSScriptRoot 'aitimata_dwg.vbs'
if (-not (Test-Path -LiteralPath $vbs)) { throw "λείπει το $vbs" }
$energeia = New-ScheduledTaskAction -Execute 'wscript.exe' -Argument "`"$vbs`" `"$Aitimata`" `"_ΑΠΑΝΤΗΣΗ`"" `
  -WorkingDirectory (Split-Path -Parent $PSScriptRoot)
$enausma = New-ScheduledTaskTrigger -AtLogOn -User $logariasmos
$enausma.Repetition = (New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 1)).Repetition
# Επανάληψη ΑΟΡΙΣΤΑ, ρητά: Duration = '' είναι το «Indefinitely» του Task Scheduler (ώστε να μη λήγει μετά από 1 ημέρα).
# Επαληθεύεται μετά την καταχώριση (παρακάτω). ([TimeSpan]::MaxValue δίνει P99999999DT23H59M59S — δεν χρησιμοποιείται.)
$enausma.Repetition.Duration = ''
$rythmiseis = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 3) `
  -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -Disable:$Apenergopoiimeni
$xristis = New-ScheduledTaskPrincipal -UserId $logariasmos -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskPath $TaskPath -TaskName $TaskName -Action $energeia -Trigger $enausma `
  -Settings $rythmiseis -Principal $xristis -Description 'ΣΥΜΠ-07 σημ. 2: αιτήματα DXF → DWG του Claude (pagonis-bim tools\aitimata_dwg.ps1)' -Force |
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
Write-Host "[aitimata_dwg] εργασία $TaskPath$TaskName`: κάθε 1′ · χρήστης $trigger ($principal) · φάκελος $Aitimata"
