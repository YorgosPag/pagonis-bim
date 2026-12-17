<#
.SYNOPSIS
  Εγκαθιστά (ή ξαναγράφει) την εργασία `\Pagonis\Aitimata DWG` του Task Scheduler (ΣΥΜΠ-07 σημ. 2).
.DESCRIPTION
  Κάθε 1′ από τη σύνδεση του χρήστη: `wscript.exe tools\aitimata_dwg.vbs` (ελαφρύς έλεγχος ύπαρξης αιτήματος, χωρίς
  παράθυρο)· μόνο όταν υπάρχει αίτημα χωρίς απάντηση τρέχει το `tools\aitimata_dwg.ps1`. Μία εκτέλεση τη φορά
  (IgnoreNew). Τρέχει ως ο συνδεδεμένος χρήστης (το accoreconsole θέλει το προφίλ του AutoCAD του)· καμία άλλη ρύθμιση.
  Τρέχει ΜΟΝΟ μετά το merge, από το `C:\pagonis-bim` (main).
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File tools\aitimata_dwg_egkatastasi.ps1
#>
[CmdletBinding()]
param(
  [string]$Aitimata = 'F:\Shared\Pagonis - Ecobuild\ΕΡΓΑ\ΖΕΡΒΑ_ΚΟΛΟΚΥΘΑ_ΣΜΥΡΝΗΣ_ΕΥΟΣΜΟΣ\015_ΠΡΟΜΕΛΕΤΕΣ\ΣΧΕΔΙΟ_ΓΡΗΓΟΡΗ\ΦΩΤΟΡΕΑΛΙΣΜΟΙ\_CLAUDE\AUTOCAD\_ΑΙΤΗΜΑΤΑ_DWG'
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$vbs = Join-Path $PSScriptRoot 'aitimata_dwg.vbs'
if (-not (Test-Path -LiteralPath $vbs)) { throw "λείπει το $vbs" }
$energeia = New-ScheduledTaskAction -Execute 'wscript.exe' -Argument "`"$vbs`" `"$Aitimata`" `"_ΑΠΑΝΤΗΣΗ`"" `
  -WorkingDirectory (Split-Path -Parent $PSScriptRoot)
$enausma = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$enausma.Repetition = (New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 1)).Repetition
$rythmiseis = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 3) `
  -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$xristis = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskPath '\Pagonis\' -TaskName 'Aitimata DWG' -Action $energeia -Trigger $enausma `
  -Settings $rythmiseis -Principal $xristis -Description 'ΣΥΜΠ-07 σημ. 2: αιτήματα DXF → DWG του Claude (pagonis-bim tools\aitimata_dwg.ps1)' -Force |
  Out-Null
Start-ScheduledTask -TaskPath '\Pagonis\' -TaskName 'Aitimata DWG'
Write-Host "[aitimata_dwg] εργασία \Pagonis\Aitimata DWG: κάθε 1′ · φάκελος $Aitimata"
