# `entoles-afto` — αυτόματη εφαρμογή εντολών σε WIP, δημοσίευση μόνο με «Εγκρίνω» (ΕΝΤ-ΑΥΤΟ-01, #311)

Worker που εφαρμόζει τις εντολές μοντέλου της σελίδας (θέματα-εντολές «Ανοιχτό»: Διαγραφή, Μετακίνηση) σε **νέα
αναθεώρηση WIP**, τρέχει τους ελέγχους και ζητά έγκριση στο Telegram. Το δημοσιευμένο μοντέλο (SHARED) και η σελίδα
αλλάζουν **μόνο μετά από «Εγκρίνω»**. Η ροή ακολουθεί το ISO 19650: WIP → έλεγχος → SHARED, όπως στο ACC και στο
BIMcollab (απόφαση Γιώργου, 23/12/2026).

Την εφαρμογή την κάνουν τα κοινά modules του ΔΙΑΓ-01 (`diagrafi`) και του ΜΕΤ-01 (`metakinisi`). Ό,τι είναι φέρον,
αμφίβολο ή αποτυχημένο **δεν εφαρμόζεται**: το θέμα γίνεται «Κρίσιμο», υπεύθυνη η «Στατική», και πηγαίνει ειδοποίηση στο
Telegram. Ο worker δεν κλείνει ποτέ θέμα και δεν αλλάζει ποτέ το πρωτότυπο IFC.

## Εντολές

```
python -m pagonis_bim entoles-afto arxikopoiisi --riza <φάκελος> --ifc <μοντέλο.ifc> --anatheorisi P1
python -m pagonis_bim entoles-afto gyros        --riza <φάκελος>
python -m pagonis_bim entoles-afto apofasi      --riza <φάκελος> --id <id> --apofasi egkrisi|aporripsi
python -m pagonis_bim entoles-afto epistrofi    --riza <φάκελος>
```

- `arxikopoiisi`: αντιγράφει το μοντέλο στο `SHARED\<όνομα>_P1.ifc`. Είναι η πρώτη δημοσιευμένη αναθεώρηση. Το
  πρωτότυπο δεν αγγίζεται. Γίνεται μία φορά.
- `gyros`: ένας γύρος του worker. Πρώτα χειρίζεται τις αποφάσεις, μετά εφαρμόζει **μία** νέα εντολή, αν δεν περιμένει
  καμία άλλη.
- `apofasi`: γράφει χειροκίνητα την απόφαση. Χρησιμεύει όταν δεν υπάρχει bot, και στις δοκιμές.
- `epistrofi`: γυρίζει τον δείκτη στην προηγούμενη δημοσιευμένη αναθεώρηση. Δεν σβήνει κανένα αρχείο και γράφει
  εγγραφή στο ιστορικό.

Κωδικοί εξόδου: 0 = εντάξει · 2 = σφάλμα εισόδου (π.χ. χωρίς αρχικοποίηση).

## Ροή

0. **Τροφοδότης (ΕΝΤ-ΑΥΤΟ-02):** το `entoles-trofodotis` φέρνει τα ανοιχτά θέματα «Διαγραφή» / «Μετακίνηση» της
   σελίδας από τη βάση στο `eiserxomena\` (βλ. [`entoles-trofodotis.md`](entoles-trofodotis.md)). Τρέχει πρώτο σε κάθε
   γύρο του `tools\entoles_afto.ps1`.
1. **Είσοδος:** `eiserxomena\<id>.bcfzip`, με θέματα **ενός** είδους (TopicType ή Label «Διαγραφή» / «Μετακίνηση»).
   - Η μετακίνηση θέλει και `eiserxomena\<id>.json`, με τα αιτήματα `{entoli, guid, parametroi: {dx, dy, dz}, themaId}` (σχήμα του ΜΕΤ-01· το `themaId` είναι υποχρεωτικό).
   - `id`: μόνο λατινικά γράμματα, ψηφία, `_` και `-`, ως 40 χαρακτήρες.
2. **Εφαρμογή σε `WIP\Pn\`** (n = μετά από τη δημοσιευμένη και από κάθε WIP):
   - `model.ifc`, `themata.bcfzip`, `anafora.json`·
   - validate (σχήμα + EXPRESS)·
   - IDS: οι ελλείψεις πριν και μετά· αποτυχία μόνο αν **αυξηθούν**·
   - διαφορές GlobalId·
   - εμβαδά χώρων (`Qto_SpaceBaseQuantities.NetFloorArea`)·
   - χρόνοι ανά βήμα.
   Όλα γράφονται στο `elegxoi.json`.
3. **Αποτέλεσμα:**
   - **Επιτυχία:** `anamoni\<id>.json` + μήνυμα Telegram. Το μήνυμα δείχνει διαφορές, εμβαδά και ελέγχους, με κουμπιά
     **Εγκρίνω** / **Απόρριψη**. Όσο υπάρχει εντολή σε αναμονή, **καμία νέα δεν εφαρμόζεται** (ουρά μίας εντολής).
   - **Φέρον / αποτυχία:** ενημέρωση θέματος (Κρίσιμο, Στατική, λόγοι) + μήνυμα χωρίς κουμπιά.
4. **«Εγκρίνω»:**
   - η WIP αντιγράφεται στο `SHARED\<όνομα>_Pn.ifc`, ποτέ πάνω σε υπάρχον, και μόνο αν το sha256 είναι ίδιο με των
     ελέγχων και η βάση δεν άλλαξε·
   - ενημερώνεται ο δείκτης `SHARED\trexousa.json`·
   - τρέχουν οι `entoles_dimosieusis` (εξαγωγή 3D / ανέβασμα στη σελίδα)·
   - το θέμα γίνεται «Προς έλεγχο», με σχόλιο «Εφαρμόστηκε στην αναθεώρηση Pn».
5. **«Απόρριψη»:** το θέμα ξανανοίγει («Ανοιχτό») και η WIP μένει. Ο αριθμός Pn δεν ξαναχρησιμοποιείται.

Οι είσοδοι μετά την επεξεργασία μετακινούνται στο `epexergasmena\`. Δεν σβήνεται τίποτα.

## Σύμβαση αρχείων (κάτω από `--riza`)

| Φάκελος / αρχείο | Ποιος γράφει | Περιεχόμενο |
|---|---|---|
| `SHARED\trexousa.json` | worker | `{"anatheorisi": "P2", "ifc": "<όνομα>_P2.ifc", "sha256": "…"}` |
| `eiserxomena\<id>.bcfzip` (+ `.json`) | γέφυρα θεμάτων | θέματα-εντολές «Ανοιχτό» |
| `anamoni\<id>.json` | worker | η εντολή που περιμένει απόφαση |
| `apantiseis\<id>.json` | bot εγκρίσεων ή `apofasi` | `{"apofasi": "egkrisi" \| "aporripsi", "apo": "…", "ora": "…"}` |
| `exerxomena\telegram\NNNNNN.json` | worker | `{"text": "…", "reply_markup": {…}}`· τα στέλνει το `tools\entoles_afto.ps1` |
| `exerxomena\themata\NNNNNN.json` | worker | `{"guid": "<θέμα>", "katastasi" \| "sovarotita" \| "ypefthynos" \| "sxolio": …}` για τη γέφυρα |
| `istoriko.jsonl` | worker | ένα γεγονός ανά γραμμή, με χρόνους ανά βήμα |

**Κουμπιά:** `callback_data` = `afto:<id>:egkrisi` ή `afto:<id>:aporripsi` (≤ 64 bytes).
- Ο worker **δεν** κάνει getUpdates, για να μη συγκρουστεί με το bot των εγκρίσεων του pagonis-elegxoi.
- Το bot, όταν πατηθεί κουμπί `afto:…`, γράφει το `apantiseis\<id>.json`. Αυτό είναι ξεχωριστό PR εκεί.

## Παράμετροι (ΠΑΡ-01)

Στο `src/pagonis_bim/entoles_afto/parametroi.json`, καθεμία με πηγή ή με τη σημείωση «χωρίς πηγή»:

- πρόθεμα αναθεώρησης (`P`, όπως το «Εφαρμόστηκε στην αναθεώρηση P10» της γέφυρας)·
- κείμενο εφαρμογής·
- καταστάσεις μετά τη δημοσίευση και μετά την απόρριψη·
- σοβαρότητα και υπεύθυνος αποτυχίας·
- κανόνες IDS (διαδρομή σχετική με τη ρίζα· `null` = δεν ορίστηκε)·
- κανόνες EXPRESS στο validate·
- εντολές δημοσίευσης: λίστα από argv με `{ifc}`, `{anatheorisi}`, `{fakelos}`, ποτέ shell·
- όριο χρόνου.

## Telegram και εγκατάσταση

Το `tools\entoles_afto.ps1` τρέχει έναν γύρο και στέλνει την ουρά `exerxomena\telegram`.
- Το κλειδί και το chat id διαβάζονται **μόνο** από το `%LOCALAPPDATA%\Pagonis\egkriseis_telegram.xml` (DPAPI) και το
  `.json`, όπως στις εγκρίσεις. Ποτέ σε αρχείο του git.
- `-EidopoiisiDokimis <αρχείο>`: τα μηνύματα γράφονται σε αρχείο, για δοκιμές.

Σειρά σε κάθε γύρο του `tools\entoles_afto.ps1`:

1. τροφοδότης (`entoles-trofodotis`)· αν αποτύχει, π.χ. όταν το Firebase CLI δεν έχει σύνδεση, ο γύρος **συνεχίζει**
   και πάει **μία** ειδοποίηση ⚠️ ως την επόμενη επιτυχία (σημάδι `<Riza>\.trofodotis_sfalma`)· `-XorisTrofodoti` τον παραλείπει·
2. γύρος του worker (`entoles-afto gyros`)·
3. αποστολή της ουράς Telegram.

**Εγκατάσταση της εργασίας των Windows (ΕΝΤ-ΑΥΤΟ-02):** μόνο μετά το merge, από το `C:\pagonis-bim` (main), αφού
αρχικοποιηθεί η ρίζα (`entoles-afto arxikopoiisi`). Τη στήνει ο συντονιστής ή ο Γιώργος, ως ο συνδεδεμένος χρήστης (το
Firebase CLI και το DPAPI είναι δικά του):

```
powershell -NoProfile -ExecutionPolicy Bypass -File tools\entoles_afto_egkatastasi.ps1 -Riza <φάκελος>
```

Γράφει την `\Pagonis\Entoles afto`: κάθε 1′ από τη σύνδεση, αόριστα, μία εκτέλεση τη φορά, κρυφά μέσω
`tools\entoles_afto.vbs`. Δοκιμαστική καταχώριση χωρίς εκτέλεση: `-TaskPath '\Pagonis\_DOKIMI\' -Apenergopoiimeni`.
Ένας γύρος με το χέρι:

```
powershell -NoProfile -ExecutionPolicy Bypass -File tools\entoles_afto.ps1 -Riza <φάκελος>
```
