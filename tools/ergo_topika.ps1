<#
.SYNOPSIS
  Τοπικές ρυθμίσεις του έργου (ADR-0015): φάκελοι και στοιχεία του γραφείου που δεν γράφονται ποτέ στο git.
.DESCRIPTION
  Dot-source από τα script του `tools\`. Αρχείο: `%LOCALAPPDATA%\Pagonis\ergo.json` (UTF-8), ένα αντικείμενο με κλειδιά:
    antigrafo_pigi, antigrafo_proorismos      φάκελος του έργου και προορισμός (antigrafo_bim.ps1)
    aitimata_dwg                              φάκελος αιτημάτων (aitimata_dwg.ps1, aitimata_dwg_egkatastasi.ps1)
    aitimata_dwg_rizes, aitimata_dwg_alati    ρίζες διαδρομών και τυχαίο κείμενο· δεκτές ΜΟΝΟ όσες έχουν το αποτύπωμά τους
                                              στη λευκή λίστα του repository (tools\aitimata_dwg_senaria.json)
    mitroo_times, grafeio                     τιμές των συμβόλων του mitroo/ και στοιχεία του γραφείου (README)
  Όρισμα της εντολής υπερισχύει. Κλειδί που λείπει ⇒ σφάλμα με το όνομά του, ποτέ σιωπηλή προεπιλογή.
#>
function TopikoArxeio { Join-Path $env:LOCALAPPDATA 'Pagonis\ergo.json' }

function TopikiRythmisi([string]$kleidi, [string]$arxeio) {
  if (-not (Test-Path -LiteralPath $arxeio -PathType Leaf)) { throw "λείπει η τοπική ρύθμιση «$kleidi»: δεν υπάρχει το $arxeio" }
  $p = ([IO.File]::ReadAllText($arxeio, [Text.Encoding]::UTF8) | ConvertFrom-Json).PSObject.Properties[$kleidi]
  if (-not $p -or -not $p.Value) { throw "λείπει η τοπική ρύθμιση «$kleidi» από το $arxeio" }
  return $p.Value
}

# sha256 του «αλάτι|πλήρης διαδρομή με πεζά»: το repository εγκρίνει τη ρίζα χωρίς να γράφει τη διαδρομή. Το αλάτι
# (τυχαίο, μόνο στο τοπικό αρχείο) δεν αφήνει να βρεθεί η διαδρομή με δοκιμές. Βγαίνει ΜΟΝΟ με αυτή τη συνάρτηση: άλλη
# γλώσσα κάνει το τελικό Σ «ς» και δίνει άλλο αποτύπωμα.
function Apotypoma([string]$diadromi, [string]$alati) {
  $k = $alati + '|' + [IO.Path]::GetFullPath($diadromi).TrimEnd('\').ToLowerInvariant()
  $sha = [Security.Cryptography.SHA256]::Create()
  try { return -join ($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($k)) | ForEach-Object { $_.ToString('x2') }) }
  finally { $sha.Dispose() }
}
