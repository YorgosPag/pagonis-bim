# pagonis-bim — ροή BIM του γραφείου (IFC 4.3, Blender χωρίς οθόνη)

Ιδιωτικό repository. Δεν έχει καμία σχέση με το Nestor. Κανόνες για κάθε βοηθό: **`AGENTS.md`**.
Πηγή: `_CLAUDE\ΠΡΟΣ_VSCODE_BLENDER_2026-12-16.md` (εισιτήρια BLD-00…06) · βελτιώσεις BLD-07.

## Αρχιτεκτονική (απόφαση Claude, §2 του κειμένου)
- **Μία πηγή:** μοντέλο IFC 4.3 (`IFC4X3_ADD2`), χιλιοστά, γεωαναφορά `IfcMapConversion` → ΕΓΣΑ 87 (EPSG:2100).
- **Έλεγχοι πάνω στο IFC, έξω από το εργαλείο σχεδίασης:** καθαρή Python 3.13 + IfcOpenShell — δοκιμάζονται στο CI.
- **Blender 5.2 LTS + Bonsai** για σχεδίαση, σχέδια, αποδόσεις — **μόνο `blender -b`** (η κάρτα γραφικών του γραφείου δεν υποστηρίζεται).
- **Κ-097 — χωρίς οθόνη:** Blender μόνο `blender -b`· AutoCAD 2021 μόνο `accoreconsole.exe` + `.scr`, με έλεγχο `.dwl`
  πριν από κάθε αλλαγή σε DWG· την οθόνη την ανοίγει μόνο ο Γιώργος, τα αποτελέσματα βγαίνουν ως PDF / PNG. Λεπτομέρειες: `AGENTS.md`.
- **Κλειδωμένες εκδόσεις:** `C:\PAGONIS_BIM\_TOOLS\README.md` + `requirements.lock` (με hashes) + Python **3.13.17**.

## Δομή
```
src/pagonis_bim/
  cli.py                 python -m pagonis_bim <εντολή>   (ή: pagonis-bim <εντολή>)
  roi/                   Κ-094 Φ1: εξαγωγή → έλεγχοι → σύγκριση → πρόχειρο σελίδας (σήμερα μόνο ψεύτικα στάδια)
  kanones/               BLD-04: μητρώο / παράμετροι / NK_PLAN, στατική ανάγνωση, διασταύρωση
    sxhmata/             BLD-07: JSON Schema (Draft 2020-12) για μητρώο και παραμέτρους
  mitroo/                ΣΥΜΠ-03: μητρώο ως μόνη πηγή — μεταφορά, παραγωγή, νέος κανόνας, git / PR
    sxhmata/             ΣΥΜΠ-03: JSON Schema ενός κανόνα (mitroo/K-nnn.json)
  blender/runner.py      script μέσα σε blender -b, με όριο χρόνου, log, κωδικό εξόδου
  blender/xoris_online.py  BLD-07: κλείνει online πρόσβαση και απομακρυσμένα αποθετήρια extensions του Blender
  dokimes_ergaleion/     BLD-02: μικρό IFC 4.3 για τη δοκιμή εγκατάστασης
  dedomena3d/            ΣΥΓ-Δ: δεδομένα IFC για το 3D (Pset / Qto ανά GlobalId, κάναβος, έγγραφα, βορράς), ανά όροφο
    sxhmata/             ΣΥΓ-Δ: JSON Schema για το αρχείο ορόφου και για το index
  ids/                   ΣΥΓ-09: έλεγχος πληρότητας κατά buildingSMART IDS 1.0 (ifctester) → αποτέλεσμα ανά GlobalId
    sxhmata/             ΣΥΓ-09: JSON Schema του αποτελέσματος
mitroo/                  ΣΥΜΠ-03: ένα αρχείο ανά κανόνα (K-nnn.json + K-nnn.md) — ΦΑΣΗ Α (δοκιμή, βλ. παρακάτω)
vendor/c4d_snapshot/     αντίγραφο από το _CLAUDE\scripts (ΠΟΤΕ αλλαγή εδώ· md5 στο MD5SUMS)
tests/                   pytest · tests/powershell/ = Pester
tools/
  antigrafo_bim.ps1      αντίγραφο ασφαλείας C:\PAGONIS_BIM\KOLEVO → F:\…\_BIM_ANTIGRAFA\<ημερομηνία>\ + manifest sha256
  aitimata_dwg.ps1       αιτήματα DXF → DWG του Claude (accoreconsole) · .vbs = ελαφρύς έλεγχος κάθε 1′ · _egkatastasi = Task Scheduler
  elegxos_montelon.py    έλεγχος CI: κανένα αρχείο μοντέλου στο git
  egkatastasi_venv.ps1   .venv με Python 3.13.17, πακέτα από το lock (με hashes) και pip install -e .
```

## Εγκατάσταση (μία φορά, στον υπολογιστή του γραφείου)
```
powershell -NoProfile -ExecutionPolicy Bypass -File tools\egkatastasi_venv.ps1              # ή -Xanaftiaxe για νέο .venv
git config core.hooksPath .githooks        # gitleaks πριν από κάθε commit
```
- **Python 3.13.17** στο `C:\PAGONIS_BIM\_TOOLS\python-3.13.17\` (BLD-07): από τα επίσημα MSI του python.org
  (`core`, `exe`, `lib`· υπογραφή Authenticode «Python Software Foundation» ελεγμένη· installer με sha256 ίδιο με τη
  σελίδα της έκδοσης), εξαγμένα με `msiexec /a` — **χωρίς** εγκατάσταση στο σύστημα και χωρίς εγγραφή στο μητρώο. Η 3.13.14
  και η 3.11 του χρήστη μένουν όπως είναι.
- Το πακέτο εγκαθίσταται **κανονικά** (`pip install --no-deps --no-build-isolation -e .`, build backend hatchling από το
  lock· καμία λήψη χωρίς hash). Το παλιό `.venv` με `-Xanaftiaxe` **μετονομάζεται** σε `.venv.palio-<ημερομηνία>` (δεν σβήνεται).

## Lock (αναπαραγώγιμο)
```
uv pip compile pyproject.toml --extra dev --universal --python-version 3.13 --generate-hashes --exclude-newer 2026-12-16T19:00:00Z -o requirements.lock
```
**Γιατί `uv` και όχι `pip-compile`:** το `uv --universal` λύνει **μία φορά για όλες τις πλατφόρμες** (δείκτες `sys_platform`)
με hashes Windows + Linux, ενώ το `pip-compile` λύνει μόνο για την πλατφόρμα όπου τρέχει. Το `--exclude-newer` κάνει το
αποτέλεσμα ίδιο byte προς byte σε κάθε εκτέλεση (το ελέγχει το CI, εργασία `ruff`). Το ίδιο το `uv` είναι στο lock.
Αλλαγή έκδοσης = νέο εισιτήριο: αλλάζεις το `pyproject.toml` (και την ημερομηνία του `--exclude-newer`), ξανατρέχεις την εντολή.

## Χρήση
```
.venv\Scripts\python -m pagonis_bim roi --ergo KOLEVO --dokimi           # αναφορά στο C:\PAGONIS_BIM\KOLEVO\LOGS\
.venv\Scripts\python -m pagonis_bim kanones --md anafora.md              # διασταύρωση κανόνων (BLD-04) + JSON Schema (BLD-07)
.venv\Scripts\python -m pagonis_bim mitroo paragogi --claude <_CLAUDE> --exodos <φάκελος>   # ΣΥΜΠ-03: παραγόμενα σε ΑΛΛΟ φάκελο
.venv\Scripts\python -m pagonis_bim kanonas neos --prosxedio <πρόχειρο.json>                   # ΣΥΜΠ-03: νέος κανόνας → PR
.venv\Scripts\python -m pagonis_bim mitroo syngxronismos --claude <_CLAUDE> [--efarmogi]      # ΣΥΜΠ-03: μητρώο → _CLAUDE
.venv\Scripts\python -m pagonis_bim dedomena3d <μοντέλο.ifc> <φάκελος> [--anatheorisi P03]     # ΣΥΓ-Δ: δεδομένα IFC για το 3D
.venv\Scripts\python -m pagonis_bim ids <μοντέλο.ifc> <κανόνες.ids> <φάκελος> [--anatheorisi P03]  # ΣΥΓ-09: πληρότητα κατά IDS
.venv\Scripts\python -m pytest --cov                                    # δοκιμές + κάλυψη (όσες θέλουν Blender παραλείπονται όπου λείπει)
.venv\Scripts\python -m mypy                                            # τύποι (strict)
.venv\Scripts\python -m ruff check . ; .venv\Scripts\python -m ruff format --check .
powershell -NoProfile -ExecutionPolicy Bypass -File tests\powershell\trexe_pester.ps1   # Pester (Windows PowerShell 5.1)
```

## Δεδομένα IFC για το 3D (ΣΥΓ-Δ)
Η εντολή `dedomena3d` διαβάζει το IFC και γράφει, **ανά όροφο και με sha256 όπως τα GLB**:
- `dedomena_3d_<όροφος>.json` — ιδιότητες (Pset / Qto) και έγγραφα ανά GlobalId, για στοιχεία και χώρους. Τα κλειδιά των
  ορόφων είναι ίδια με των GLB (`0…6`, `st`)· `xo` = στοιχεία χωρίς όροφο (μόνο αν υπάρχουν).
- `dedomena_3d_index.json` — πηγή (md5 / sha256 του IFC), όροφοι με `bytes` / `sha256`, κάναβος (IfcGrid), έγγραφα
  (IfcDocumentReference / IfcDocumentInformation), βορράς (`voras`), γεωαναφορά (IfcMapConversion), οικόπεδο
  (`RefElevation`, γεωγραφικό πλάτος / μήκος).

Η μορφή ορίζεται **μία φορά**, στα δύο σχήματα του `src/pagonis_bim/dedomena3d/sxhmata/`· η έξοδος επικυρώνεται πριν
γραφτεί. Συντεταγμένες της σελίδας σε μέτρα (x = x_ifc, y = z_ifc, z = −y_ifc). Ίδιο IFC ⇒ ίδια bytes. Ό,τι λείπει από
το IFC βγαίνει ως κενή λίστα ή `null`. Ο βορράς παίρνεται με τη σειρά: `TrueNorth` · `IfcMapConversion` (βορράς κανάβου
του χάρτη, **χωρίς** τη σύγκλιση των μεσημβρινών) · άξονας +Y — το πεδίο `voras.pigi` λέει ποιο ίσχυσε.
Τα αρχεία πηγαίνουν στη βάση, **όχι** στο `public/`: η εντολή αρνείται φάκελο εξόδου κάτω από `public`.

## Δεδομένα υλικών και ποσοτήτων (ΔΕΔ-02)

Η `dedomena3d` γράφει επιπλέον, με τον ίδιο ντετερμινισμό (ίδιο IFC ⇒ ίδια bytes, sha256 στο index): στα αρχεία ορόφου τα πεδία
`ylika`, `posotites`, `taxinomisi` ανά GlobalId, και στο `ylika_synolo.json` το συγκεντρωτικό του κτιρίου. Μορφή: JSON Schema
Draft 2020-12 (`sxhmata/`), έκδοση **`ekdosi_ylikon`** κατά Semantic Versioning (Κ-089, τώρα `1.0.0`) σε κάθε αρχείο· αλλαγή που
σπάει αναγνώστες = νέα μείζων έκδοση. Μονάδες πάντα SI (`m`, `m2`, `m3`, `kg`), δεκαδικά με τελεία. Κώδικας: `dedomena3d/ylika.py`.

| Πεδίο | Περιεχόμενο |
|---|---|
| `ylika.eidos` | `layer_set_usage` · `layer_set` · `constituent_set` · `profile_set` · `material_list` · `material` · `null` (χωρίς υλικό ⇒ κενή λίστα) |
| `ylika.strosis[]` | `seira`, `onoma`, `yliko {onoma, kategoria (IfcMaterial.Category), idiotites (Pset_MaterialCommon)}`, `pachos_m`, `eksaeromenos` (IsVentilated), `ogkos_m3`, `emvado_m2` |
| `ylika.usage` | `dieythynsi` (LayerSetDirection), `foros` (DirectionSense), `metatopisi_m` (OffsetFromReferenceLine) |
| `ylika.synolo_pachous_m` · `pachos_geometrias_m` · `diafora_pachous_m` | άθροισμα στρώσεων · πάχος από το `Qto Width` ή τη γεωμετρία (AXIS2 → τοπικό y, AXIS3 → τοπικό z) · διαφορά (> 2 mm ⇒ `YLIKA-PACHOS-DIAFORA` στο `anafores_ylikon`, όχι σφάλμα) |
| `posotites.<Qto_*BaseQuantities>.<ποσότητα>` | `timi`, `monada`, `pigi` = `ifc` (υπάρχει στο μοντέλο) ή `ypologismos` (βγήκε από τη γεωμετρία / τα χαρακτηριστικά), `methodos` (πώς) |
| `taxinomisi[]` | `systima`, `ekdosi`, `kodikos`, `titlos` — κάθε `IfcClassificationReference` του στοιχείου, του τύπου και των υλικών του· **οποιοδήποτε** σύστημα |

Τυπικά σύνολα: Wall, Slab, Column, Beam, Door, Window, Covering, Space, StairFlight, Railing. Ό,τι δεν υπάρχει στο IFC και δεν
ορίζεται καθαρά από τη γεωμετρία **λείπει** (ποτέ σιωπηλή εκτίμηση). Έκδοση 1.2.0 (από 1.1.0: όγκος συστατικού = όγκος στοιχείου × `Fraction` (`kmima`)· κάθε ταξινόμηση δείχνει από πού δένεται (`apo`: στοιχείο / τύπος / υλικό / σύνολο υλικών· κωδικός σε σύνολο υλικών = όγκος όλου του στοιχείου, μία φορά)· κωδικός **υλικού** αθροίζει μόνο τον όγκο των στρώσεων με αυτό το υλικό· κλίμακα και για τον χρόνο (`s`). Μονάδες: κλίμακα **ανά μέγεθος** (μήκος, εμβαδό, όγκος, μάζα) από το `IfcUnitAssignment`· ο όγκος της γεωμετρίας (ανοίγματα αφαιρεμένα) γράφεται ως `NetVolume`, όχι `GrossVolume`. Όγκος στρώσης = όγκος στοιχείου (`NetVolume` ή γεωμετρία) ×
πάχος / άθροισμα πάχους· σκέτο υλικό παίρνει όλο τον όγκο. Όγκος γεωμετρίας μεγαλύτερος από το περιβάλλον ορθογώνιο (ανοιχτό πλέγμα)
απορρίπτεται με `POSOTITA-OGKOS-ASYMFONOS`.

`ylika_synolo.json`: `ana_yliko[]` (υλικό, κατηγορία, `ogkos_m3`, `emvado_m2`, `stoixeia`), `ana_taxinomisi[]` (σύστημα / κωδικός, όγκος)
και `ana_posotita[]` (κλάση · Qto · ποσότητα · μονάδα · άθροισμα) — κάθε αριθμός ανιχνεύεται στα GlobalId του. Παράδειγμα:
`{"yliko": "Σκυρόδεμα", "kategoria": "concrete", "ogkos_m3": 4.2, "emvado_m2": 12.0, "stoixeia": ["…", "…"]}`.
Ο προϋπολογισμός ζει αλλού (NestorApp) και διαβάζει αυτή τη μορφή· εδώ δεν υπάρχει τιμή ή κόστος.

## Στάθμες ορόφων (ΣΤΑΘ-01)

Μία πηγή για 3D, τομές και αναπτύγματα: `src/pagonis_bim/dedomena3d/stathmes.py`. Ανά `IfcBuildingStorey`, σε μέτρα (κόσμος), ±0,00 = δάπεδο ισογείου:

- **FFL** = `Elevation` + κατακόρυφη θέση του `IfcBuilding`· **SSL** = άνω παρειά της πλάκας του ορόφου από τη γεωμετρία (`IfcSlab` εκτός ROOF, έως 5 cm πάνω από το FFL), με την πηγή (GlobalId πλάκας) στο `pigi_ssl`.
- Μπαίνουν στο `dedomena_3d_index.json` (προαιρετικό πεδίο `stathmes`) και τις χρησιμοποιεί το `tomi` για το `A-ANNO-ELEV`.
- Όροφος χωρίς πλάκα ⇒ `STATHMI-XORIS-PLAKA`· FFL − SSL εκτός 0,00–0,25 μ. ⇒ `STATHMI-DIAFORA` (γραμμές αναφοράς, όχι σφάλματα).

## Πληρότητα κατά IDS (ΣΥΓ-09)
Η εντολή `ids` ελέγχει το IFC με ένα αρχείο απαιτήσεων πληροφορίας **buildingSMART IDS 1.0** (`.ids`, XML) με το
**ifctester** του IfcOpenShell, και γράφει:
- `ids_apotelesma.json` — πηγές (md5 / sha256 του IFC και του IDS), σύνοψη, κάθε προδιαγραφή με τις απαιτήσεις της
  (κωδικοί `S001`, `S001-A01`…, κατάσταση `epityxia` / `apotyxia` / `den_efarmozetai`), και **ανά GlobalId** κατάσταση και
  ελλείψεις (προδιαγραφή, απαίτηση, αιτία), για τον χρωματισμό στο 3D. Οντότητες χωρίς GlobalId (π.χ. υλικά): κλειδί `#<γραμμή STEP>`.
- `ids_apotelesma.json.sha256` — το sha256 του αρχείου (μορφή `sha256sum`).

Η μορφή ορίζεται **μία φορά**, στο `src/pagonis_bim/ids/sxhmata/ids_apotelesma.schema.json`· η έξοδος επικυρώνεται πριν
γραφτεί. Ίδια IFC + IDS ⇒ ίδια bytes. Το IDS επικυρώνεται πρώτα με το XSD του IDS 1.0· προδιαγραφή για άλλη έκδοση IFC
δεν εφαρμόζεται (`den_efarmozetai`). Η έξοδος δεν γράφεται κάτω από `public`.
Ποιες πληροφορίες απαιτεί το IDS του έργου: τις προτείνει ο Claude κατά τα πρότυπα και τις εγκρίνει ο Γιώργος.

**Άδειες:** `ifctester` 0.9.0 = LGPL-3.0-or-later, χωρίς κόστος· η εξάρτησή του `bcf-client` = **GPL-3.0**, δεκτή από τον
Γιώργο (18/12/2026) **μόνο για χρήση μέσα στο γραφείο**. Το ifctester και οι εξαρτήσεις του δεν μπαίνουν σε ό,τι ανεβαίνει
στην ιστοσελίδα ή δίνεται σε τρίτους· στη σελίδα πηγαίνει μόνο το JSON του αποτελέσματος (δεδομένα).

## IDS του έργου (ΔΕΔ-01)
Το `ids/KOLEVO.ids` (buildingSMART IDS 1.0, IFC4X3_ADD2) λέει **τι πληροφορία πρέπει να έχει το IFC** για να βγουν 3D,
τομές, αναπτύγματα, πίνακες και ποσότητες· επίπεδο πληροφορίας κατά EN ISO 7817-1:2024 (ό,τι χρειάζεται, όχι περισσότερο).
Οκτώ προδιαγραφές: D01 τοίχοι, D02 πλάκες, D03 πόρτες, D04 παράθυρα, D05 χώροι, D06 όροφοι, D07 κάγκελα (`Pset_RailingCommon.Height`, ΚΑΓ-01), D08 φωτιστικά (`Pset_LightFixtureTypeCommon.TotalWattage`, `Pset_ElectricalDeviceCommon.IP_Code`, ΦΩΤ-02· στο στοιχείο ή στον τύπο του). Κάθε απαίτηση έχει στο
`instructions` το **γιατί** (ποια έξοδος τη χρειάζεται). Τρέξιμο: `pagonis-bim ids <μοντέλο.ifc> ids/KOLEVO.ids <φάκελος εξόδου>`.
Δεν μπαίνουν στο IDS (το IDS 1.0 δεν τα εκφράζει): κλάση της συσχέτισης υλικού (στρώσεις ή σκέτο υλικό) και
`IfcDoor/WindowLiningProperties`· τα καλύπτει η αναφορά του ΔΕΔ-02 (`ylika`).
**Αλλαγή μόνο με PR** (το `.ids` δεν αλλάζει με το χέρι εκτός PR)· τεστ: `tests/test_ids_ergou.py`.

## Πίνακας κουφωμάτων (ΣΧΕ-02, φάση 1)

`python -m pagonis_bim koufomata <μοντέλο.ifc> <φάκελος> [--anatheorisi P03]` → `koufomata.json` (σχήμα, sha256), `.csv` (UTF-8 με BOM), `.dxf` (πίνακας, στυλ GR-ARIAL) και `.svg` προεπισκόπηση. Μία γραμμή ανά `IfcDoor` / `IfcWindow`: κωδικός (Tag / Name), τύπος, όροφος, χώρος (από `IfcRelSpaceBoundary`), πλάτος × ύψος, ποδιά / πρέκι από τη στάθμη του ορόφου, φύλλα, `OperationType` / `PartitioningType`, φορά, υλικό πλαισίου, υαλοπίνακας, GlobalId. Ό,τι λείπει από το IFC μένει κενό και γράφεται στις `anafores` (`KOUFOMA-LEIPEI`)· ποτέ εικασία. Σύμβολα ανά κλίμακα (Κ-082) και PDF: επόμενη φάση.

## Ένας τοίχος = ένα IfcWall (ΤΟΙΧ-01, φάσεις 1–2)

`python -m pagonis_bim toixoi <μοντέλο.ifc> <νέο.ifc>` → νέο IFC + `<νέο.ifc>.toixoi.json` (η είσοδος μόνο διαβάζεται). Κάθε `IfcWall` με ένα `IfcTriangulatedFaceSet` χωρίζεται σε συνεκτικά κομμάτια· με ≥ 2 κομμάτια, το αρχικό `IfcWall` μένει ομάδα (ίδιο GlobalId, όνομα, ιδιότητες, όροφος, χωρίς γεωμετρία) και αποτελείται (`IfcRelAggregates`) από ένα `IfcWall` ανά κομμάτι, όπως οι «stacked walls» του Revit: ίδιο PredefinedType, υλικό, ιδιότητες, layer και στυλ, GlobalId σταθερό από το αρχικό και το κέντρο του κομματιού (εκατοστό). Τοίχοι με ανοίγματα ή άλλη γεωμετρία δεν αγγίζονται (`parakampsi`). Αναφορά ανά όροφο: τοίχοι και όγκος πριν / μετά, πλήθος κομματιών σε σχήμα Γ / Τ που έμειναν ακέραια (`mi_eythygramma`). **Φάση 2 (γωνίες):** κομμάτι σε σχήμα Γ / Τ / σταυρού χωρίζεται σε ευθύγραμμους τοίχους: η κάτοψη (ένωση των τριγώνων) στρέφεται στη μεγαλύτερη ακμή, και αν είναι ορθογωνική χωρίζεται άπληστα σε λωρίδες, πρώτα η μακρύτερη (ο ένας τοίχος περνά από τη γωνία, ο άλλος κουμπώνει, όπως στο Revit / ArchiCAD)· κάθε λωρίδα γίνεται πρίσμα στο ύψος των τριγώνων της. Αν ο όγκος των λωρίδων διαφέρει > 0,5 % (μεταβλητό ύψος, τρύπες στο mesh) ή η κάτοψη είναι λοξή / καμπύλη, το κομμάτι μένει ακέραιο και γράφεται στο `goneies_parakampsi` με την αιτία· όσα χωρίστηκαν, στο `goneies`.

## Υδρορροές κάτω από εξώστες: διόρθωση στο IFC (ΔΙΚ-01)

`python -m pagonis_bim ydrorroes <μοντέλο.ifc> <νέο.ifc> [--klisi 0.02] [--perithorio 0.01]` → νέο IFC + `<νέο.ifc>.ydrorroes.json` (η είσοδος μόνο διαβάζεται· ίδια είσοδος ⇒ ίδια bytes). Για κάθε αλυσίδα κουτιών `IfcPipeSegment` που ακουμπούν και καταλήγει σε κατακόρυφη, με εντολές `ifcopenshell.api` (όπως το Bonsai): σύνδεση με τη σχάρα (`IfcWasteTerminal`, ≤ 10 εκ. σε κάτοψη) με νέα κάθοδο ή επέκταση της κατακόρυφης, **άνοιγμα στην πλάκα** που διαπερνά (`IfcOpeningElement`, διατομή + 1 εκ.), **κλίση** των οριζοντίων προς την κατακόρυφη (ελάχιστο 2 %, Κ-105· EN 12056-3 ≥ 1 %· εγγραφή μητρώου ειδικά για σωλήνες εκκρεμεί, #87), σε κάθε αλλαγή διεύθυνσης **`IfcPipeFitting` BEND με μούφες** (εξωτερική διατομή + 2 × 4 χιλ., βάθος εισχώρησης 5 εκ.), σωλήνες ξανά παραμετρικοί (`IfcExtrudedAreaSolid`), **θύρες** `IfcDistributionPort` συνδεδεμένες κατά τη ροή (σχάρα → … → έξοδος) και σύστημα `IfcDistributionSystem` STORMWATER. Ό,τι δεν είναι καθαρή αλυσίδα (διακλάδωση, λοξό, όχι κουτί, συνεχόμενα κομμάτια, χωρίς κατακόρυφη, ήδη με θύρες, κατακόρυφη πολύ κοντή μετά την κλίση) δεν αγγίζεται και γράφεται στο `parakampsi` με την αιτία. Αναφορά ανά κομμάτι: GlobalId, πριν / μετά (άκρα, μήκος, κλίση %), γωνίες, ανοίγματα, θύρες, σχάρες χωρίς σύνδεση.

## Έλεγχος κάγκελων (ΚΑΓ-01, φάση 1)

`python -m pagonis_bim kagkela <μοντέλο.ifc> <φάκελος> [--anatheorisi P04]` → `kagkela.json` (σχήμα, sha256) και `kagkela.md` (πίνακας για το PR). Για κάθε `IfcRailing` (και τα μέρη του `IfcMember`, αν υπάρχουν) η γεωμετρία χωρίζεται σε κομμάτια (κουπαστή, κάτω ράβδος, ράβδοι, ορθοστάτες, γυαλί) και η επιφάνεια που πατά (δάπεδο ή μάρμαρο) βρίσκεται με κατακόρυφη ακτίνα κάτω από την κάτω ράβδο (±10 εκ. στο πλάι, για στήριξη στο μέτωπο πλάκας). Σφάλματα: ύψος < 1,00 (`KAG-YPSOS`), κάτω ράβδος που ακουμπά (`KAG-KATO-AKOUMPA`) ή κενό > 10 εκ. (`KAG-KATO-MEGALO`), καθαρό κενό πλήρωσης > 10 εκ. (`KAG-KENO-RAVDON`, μέγιστη ακμή ελάχιστου γεννητικού δέντρου), οριζόντιο που πατιέται στα +0,10–0,60 (`KAG-SKALI`), γωνία με επικάλυψη ή σκαλοπάτι (`KAG-GONIA`, Κ-056). Προειδοποιήσεις: κάτω κενό εκτός σύστασης 3–5 εκ., ενιαίο σώμα χωρίς ξεχωριστά μέρη, χωρίς επιφάνεια, και δομή IFC που λείπει (`KAG-DOMI-*`: `IfcMember`, `IfcRailingType`, `Pset_RailingCommon.Height`). Κ-060 / Κτιριοδομικός άρθρο 13, BS 6180. Δεν ελέγχονται ακόμα: κενό στα άκρα προς τον τοίχο, στατικός έλεγχος, πίνακας για το συνεργείο (επόμενες φάσεις του #110). Κουπαστή σκάλας (`PredefinedType = HANDRAIL`): μόνο αναφορά `KAG-KOUPASTI`, όχι τα όρια ύψους / κενών κάγκελου ασφαλείας (και το D07 του IDS δεν την αφορά)· κάγκελο με πολλά τμήματα: ακμή ελάχιστου γεννητικού δέντρου πάνω από 0,50 μ. θεωρείται χωριστό τμήμα και όχι κενό πλήρωσης, αλλά βγάζει προειδοποίηση `KAG-TMIMA` (έλεγξε αν είναι πράγματι χωριστά τμήματα ή λείπουν ράβδοι).

## Στατικός έλεγχος κάγκελων (ΚΑΓ-01, μέρος του #110)

`python -m pagonis_bim kagkela-statiki <μοντέλο.ifc> <φάκελος> [--katigoria A] [--anatheorisi P04]` → `kagkela_statiki.json` (σχήμα, sha256), `kagkela_statiki.md` και `.sha256`. Μόνο ανάγνωση του IFC. Έλεγχος **προκαταρκτικός**: δεν αντικαθιστά τη στατική μελέτη του αρμόδιου μηχανικού. Φορτίο κουπαστής q = max(0,74 kN/μ του Κτιριοδομικού, άρθρο 13 §5, ΦΕΚ 3985/Β/22-6-2023 · EN 1991-1-1 Πίν. 6.12 ανά κατηγορία χρήσης, ΦΕΚ 2692/Β/2008: A, B, C1 0,5 · C2–C4, D 1,0 · C5 3,0 · E 2,0)· κατηγορία από `PGH_Κάγκελο.ΚατηγορίαΧρήσης`, αλλιώς `--katigoria` (προεπιλογή A)· η έκθεση λέει ποια τιμή κυβερνά. γQ = 1,5, γM0 = 1,0. Ορθοστάτης ως πρόβολος: M_Ed = γQ·q·a·H ≤ W_el·fy (διατομή από την `IfcExtrudedAreaSolid` των `IfcMember.POST`, η ασθενέστερη, μικρότερος άξονας). Αγκύρια `IfcMechanicalFastener.ANCHORBOLT`, το μικρότερο πλήθος ανά ορθοστάτη (άνισα ή εκτός ορθοστάτη → `STAT-AGKYRIA-ANISA`), στο PLAI με πρόσθετο εφελκυσμό q·a/n: εφελκυσμός, διάτμηση και αλληλεπίδραση (EN 1992-4, εκθέτης 1,5). Για κάθε κάγκελο: λόγοι η, «ναι / όχι» και περιθώριο 1 − max η. Δεδομένα στο `IfcRailingType` (το στοιχείο υπερισχύει): `Pset_RailingCommon.Height` και `PGH_Κάγκελο` = `ΤρόποςΣτήριξης` (PLAI · PANW · TOIXIO · GYALI_U · PAKTOSI), `ΑπόστασηΟρθοστατών` (ή `ΑπόστασηΑγκυρίων` στο γυαλί), `ΜοχλοβραχίοναςΦορτίου` (στήριξη στο πλάι), `ΜοχλοβραχίοναςΑγκυρίων`, `ΑντοχήΕφελκυσμούΑγκυρίου` / `ΑντοχήΔιάτμησηςΑγκυρίου` (από το ETA), `ΡοπήΑντοχήςΠροφίλ` (προφίλ U, ανά μέτρο), `Θερμοδιακοπή` (μόνο αναφορά). Χάλυβας από `Pset_MaterialSteel.YieldStress` ή το όνομα του υλικού (S235 / S275 / S355)· αλλιώς σφάλμα `STAT-YLIKO` και «δεν ελέγχθηκε». Μονάδες: δεκτές μόνο τυποποιημένες τιμές (`IfcLengthMeasure`, `IfcForceMeasure`, `IfcLinearMomentMeasure`) στις μονάδες του έργου· άλλος τύπος (π.χ. `IfcReal`) ή τιμή εκτός λογικών ορίων (a 0,3–3,0 μ, H 0,5–1,6 μ, e 0,02–0,5 μ) → `STAT-MONADA` και «δεν ελέγχθηκε». Ό,τι λείπει δεν μαντεύεται: «δεν ελέγχθηκε» με εύρημα `STAT-*` που λέει τι να μπει στο IFC. Το γυαλί και η πάκτωση σε φωλιά ελέγχονται από τη στατική μελέτη (προειδοποίηση). Η εφαρμογή στο IFC του έργου γίνεται στο γραφείο, μόνο με έγκριση του Γιώργου.

## Πίνακας φωτιστικών (ΦΩΤ-02, φάση 1)

`python -m pagonis_bim fotistika <μοντέλο.ifc> <φάκελος> [--anatheorisi P04]` → `fotistika.json` (σχήμα, sha256), `.csv` (UTF-8 με BOM), `.md` (σύνοψη ανά όροφο και τύπο + πλήρης πίνακας) και `.html` (σελίδα εκτύπωσης A4 οριζόντια: σύνοψη και ένας πίνακας ανά όροφο σε νέα σελίδα, για το PDF). Ανά `IfcLightFixture`: κωδικός, τύπος, όροφος, χώρος, ισχύς (`Pset_LightFixtureTypeCommon.TotalWattage`), λαμπτήρες, φωτεινή ροή και θερμοκρασία χρώματος (`IfcLightSourceGoniometric` του στοιχείου ή του τύπου), IP / IK (`Pset_ElectricalDeviceCommon`). Το στοιχείο υπερισχύει του τύπου. Ό,τι λείπει μένει κενό και γράφεται στις αναφορές (`FOT-LEIPEI` για ισχύ, ροή, IP)· ποτέ εικασία. Ο υπολογισμός φωτισμού εξωτερικών χώρων (EN 12464-2) είναι η φάση 2 (παρακάτω).

PDF (κριτήριο του #109 «CSV + PDF ανά όροφο»), χωρίς οθόνη και χωρίς νέα εξάρτηση, με τον Edge που έχουν ήδη τα Windows (PowerShell· οι διαδρομές πάντα πλήρεις):

```powershell
& "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --headless --disable-gpu --no-pdf-header-footer --print-to-pdf="C:\<φάκελος>\fotistika.pdf" "C:\<φάκελος>\fotistika.html"
```

Το μέγεθος (A4 οριζόντια), τα περιθώρια και η αλλαγή σελίδας ανά όροφο ορίζονται στο ίδιο το `.html` (`@page`), άρα το PDF βγαίνει ίδιο κάθε φορά.

### Φωτισμός εξωστών (ΦΩΤ-02, φάση 2, EN 12464-2)

`python -m pagonis_bim fotismos <μοντέλο.ifc> <φάκελος> [--fotometria <φάκελος .ldt/.ies>] [--katigoria 5.1.1] [--mf 0.8] [--anatheorisi P04]` → `fotismos.json` (σχήμα, sha256 του IFC και κάθε αρχείου φωτομετρίας), `fotismos.md` και `fotismos.json.sha256`. Υπολογισμός σημείο προς σημείο στον κώδικα, χωρίς οθόνη (Κ-097), χωρίς DIALux. Επιφάνειες = `IfcSlab` με `IsExternal = TRUE`· σημεία στα πάνω τρίγωνα σε κάναβο p = 0,2 × 5^log10(d) (EN 12464-1 §5.2.3). Φωτιστικά = `IfcLightFixture` με `IfcLightSourceGoniometric` (στοιχείου ή τύπου): φωτομετρία από `IfcLightIntensityDistribution` (TYPE_C, cd/lm × `LuminousFlux`) ή από το αρχείο EULUMDAT / IES LM-63 που ονομάζει το `LightDistributionDataSource`, μέσα στον φάκελο `--fotometria`. Θέση = `ObjectPlacement` × (για πηγή τύπου: `MappingTarget` × αντίστροφο `MappingOrigin` του `IfcMappedItem`) × `Position`· γ = 0 προς το −Z της πηγής, C0 κατά +X. Ανά επιφάνεια: Ēm, Emin, Emax, Uo, έναντι EN 12464-2 Πίν. 5.1 (5.1.1 πεζόδρομοι 5 lx / 0,25 · 5.1.2 οχήματα ≤ 10 km/h 10 lx / 0,40 · 5.1.4 50 lx / 0,40· τιμές από δευτερογενή πηγή, επαλήθευση στο ΠΗΓ-01). MF 0,8 = παραδοχή (CIE 154). Αναφορές: `FOT-XORIS-PIGI`, `FOT-XORIS-THESI` (φωτιστικό χωρίς `ObjectPlacement`), `FOT-XORIS-FOTOMETRIA`, `FOT-ROI-DIAFORA` (ροή IFC ≠ αρχείου > 5 %), `FOT-XORIS-FOS` (μία ανά `GlobalId` σκοτεινής πλάκας), `FOT-MAPPING-2D` (`MappingTarget` που δεν είναι 3D: δεν εφαρμόζεται, αντί για σιωπή). Πολλά `IfcMappedItem` στο ίδιο map του τύπου δίνουν μία πηγή το καθένα. Όρια: μόνο άμεσο φως, χωρίς σκιές (κάγκελα, στηθαία) και ανακλάσεις· μόνο φωτομετρία τύπου C και `TILT=NONE`· αναφορά PDF σε επόμενη φάση. Το πραγματικό τρέξιμο θέλει στο P04 φωτιστικά με πηγή φωτός και τα αρχεία του κατασκευαστή.

### Σύγκριση εκδόσεων IFC (ΕΚΔ-01)

`python -m pagonis_bim sygkrisi <παλιό.ifc> <νέο.ifc> <φάκελος>` → `sygkrisi.json` (σχήμα, sha256). Ανά `IfcElement` κατά GlobalId: `neo` / `diagrafike` / `allaxe`, με είδος αλλαγής `geometria` (τοπικά τρίγωνα, χιλιοστά), `topothetisi` (πίνακας θέσης), `idiotites` (Pset/Qto + βασικά γνωρίσματα), `ylika` (υλικό / στρώσεις) και sha256 πριν / μετά. Σύνοψη ανά όροφο και κλάση. Ίδιο IFC ⇒ μηδέν αλλαγές· ίδια είσοδος ⇒ ίδια bytes. Συγκρίνονται τα `IfcElement` (όχι τα ανοίγματα `IfcFeatureElement`: η αλλαγή τους φαίνεται στον τοίχο-φορέα) και οι `IfcSpace`. Γνωστός περιορισμός: η γεωμετρία συγκρίνει τριγωνισμό· επανεξαγωγή που τριγωνίζει αλλιώς το ίδιο σχήμα δείχνει «geometria» χωρίς πραγματική αλλαγή. Τα IFC μένουν μόνο για ανάγνωση· η έξοδος δεν γράφεται κάτω από `public`.

### Κλίσεις και λιμνάσματα (ΛΙΜ-01)

`python -m pagonis_bim limnasmata <μοντέλο.ifc> <φάκελος> [--elaxisti-klisi 2] [--anatheorisi P03]` → `limnasmata.json` (σχήμα, sha256). Ελέγχονται τα στοιχεία με `IsExternal = TRUE`: τρίγωνα πάνω επιφάνειας (κλίση < 45°) με κλίση κάτω από το ελάχιστο ⇒ εύρημα `klisi` (εμβαδό, μέση κλίση)· περιοχή απ' όπου το νερό δεν βρίσκει έξοδο (χαμηλότερο γειτονικό τρίγωνο, ελεύθερη ακμή ή `IfcWasteTerminal` στο ίδιο ύψος και πάνω στην περιοχή) ⇒ `limnasma` (εμβαδό, βάθος = άνω όριο ως την κορυφή του στηθαίου, θέση· `klisi_pct` null). Στοιχεία χωρίς `IsExternal` δεν ελέγχονται και γράφονται στις `anafores`. Όριο: στηθαίο που είναι ξεχωριστό στοιχείο δεν φαίνεται από την πλάκα. Ελάχιστη κλίση 2 % από τον κανόνα Κ-105 (DIN 18531, Flachdachrichtlinie §2.2: ρύσεις ≥ 2 % στη μελέτη, ώστε στο έργο να μη μένει κλίση κάτω από 1:80 = 1,25 % κατά BS 6229). Δεν αναγνωρίζεται ακόμα υπερχειλιστής (μόνο `IfcWasteTerminal`). Ύψος σχάρας = το πάνω όριο της γεωμετρίας της· χωρίς γεωμετρία, η αρχή του `ObjectPlacement`.

### Συνέχεια θερμομόνωσης στο κέλυφος (ΘΚΕ-01, φάση 1)

`python -m pagonis_bim keluphos <μοντέλο.ifc> <φάκελος> [--anatheorisi P04]` → `keluphos.json` (σχήμα, sha256 της πηγής), `keluphos.md` (πίνακας ευρημάτων) και `keluphos.json.sha256`. Γεωμετρία του IFC σε συντεταγμένες κόσμου (μέτρα), numpy με προφιλτράρισμα ανά περιβάλλον κουτί / πλακίδιο χώρου. **Μόνωση** = `IfcCovering` `INSULATION`, ή στοιχείο με λέξη μόνωσης (ΘΕΡΜΟΠΡΟΣΟΨ, ΘΕΡΜΟΜΟΝΩΣ, ΜΟΝΩΣ, ΠΕΤΡΟΒΑΜΒΑΚ, INSULATION, ETICS, EPS, XPS — αρχή λέξης, χωρίς τόνους· όχι ΥΓΡΟΜΟΝΩΣΗ / ΗΧΟΜΟΝΩΣΗ) στο όνομα, στο `ObjectType`, στο υλικό ή στο `PGH_C4D.Layer_C4D`.
- `THKE-KENO` (σφάλμα): **πλάκα κελύφους** = `IfcSlab` χωρίς `IsExternal = TRUE` με μόνωση κάτω από μέρος της. Οι όψεις των `IfcBeam` / `IfcColumn` / `IfcSlab` με κάθετη προς τα κάτω ή στο πλάι, σε ζώνη 0,60 m κάτω από την πλάκα κελύφους (PHI «flanking insulation» / ΤΟΤΕΕ 20701-2), δειγματοληπτούνται ανά 0,10 m· σημείο σε επαφή με άλλο στερεό παραλείπεται, αλλιώς χρειάζεται μόνωση σε ≤ 0,30 m κατά την κάθετη. Γυμνή συνεκτική περιοχή > 0,01 m² ⇒ εύρημα (θέση, εμβαδό, GlobalId).
- `THKE-EPIKALYPSI` (σφάλμα): δύο στερεά μόνωσης με κοινό όγκο > 10 cm³ (πλέγμα 2 εκ. στην τομή των κουτιών)· πιάνει και τα διπλά αντίγραφα.
- `THKE-SYMPIPTOUSA` (προειδοποίηση): όψη μόνωσης στο ίδιο επίπεδο (≤ 1 χιλ.) και με ίδια φορά με όψη άλλου στοιχείου, κοινό εμβαδό > 0,01 m² (z-fighting). Αντίθετες κάθετες = κανονική επαφή.

Όρια φάσης 1: πλάκα κελύφους **χωρίς καμία** μόνωση από κάτω δεν αναγνωρίζεται (θέλει θερμαινόμενα `IfcSpace`)· εξώστης χωρίς `IsExternal = TRUE` με λωρίδα μόνωσης μετρά ως πλάκα κελύφους· μέτωπα πλακών, τοίχοι, επιπεδότητα ETICS, φέτες, κενά ενώσεων, πρόβολοι και στεγανότητα δεν ελέγχονται ακόμη· τα στερεά πρέπει να είναι κλειστά. Μήκος συνέχειας 1,00 m από τον κανόνα Κ-104 (PHI, μοντέλο αναφοράς flank insulation)· το πάχος (≥ 10 εκ.) δεν ελέγχεται ακόμη. Το πραγματικό τρέξιμο στο P04 είναι το επόμενο βήμα.

## Εμβαδά με ρητό ορισμό (ΕΜΒ-01)
`python -m pagonis_bim emvada <μοντέλο.ifc> <φάκελος>` γράφει `emvada.json` (+ `.sha256`, σχήμα Draft 2020-12 στο
`src/pagonis_bim/emvada/sxhmata/`, ίδιο IFC ⇒ ίδια bytes). Κάθε τιμή φέρει ένα πεδίο `orismos` από **κλειστή λίστα**:
- `nok_domisi` — οι ελέγχοι ΝΟΚ έχουν ήδη πηγή· **δεν ξαναϋπολογίζεται εδώ** (τιμή `null` + αναφορά).
- `emporiko_k083` — περίγραμμα τελειωμένου κελύφους (Κ-083)· χρειάζεται το αποτύπωμα της θερμοπρόσοψης και τα όρια
  ιδιοκτησίας, δεν βγαίνει από τον χώρο μόνο του ⇒ προς το παρόν `null` + αναφορά `EMVADA-EMPORIKO-LEIPEI`.
- `katharo_xorou_din277` — NRF: `Qto_SpaceBaseQuantities.NetFloorArea` του `IfcSpace`, αλλιώς η κάτω όψη της γεωμετρίας
  του `IfcSpace`· στο εκατοστό του τ.μ., με `pigi` (`qto` / `ypologismos` / `leipei`).

**Το DIN 277 είναι εσωτερική μέθοδος μέτρησης του γραφείου· δεν αντικαθιστά τον ΝΟΚ.** Ανά ακίνητο: το όνομα του
`IfcZone` στο οποίο ανήκει ο χώρος (αλλιώς `null`)· άθροισμα ανά ορισμό και πλήθος χώρων χωρίς τιμή. Οι χώροι διαβάζονται
από `IfcSpace`: αν το IFC δεν έχει, η αναφορά το λέει (`EMVADA-XOROI-LEIPOUN`).

## Τομές (ΤΟΜ-02, Φάση 1)

`python -m pagonis_bim tomi <αρχείο.ifc> [ορισμός.json] <φάκελος-εξόδου> [--axonas x|y --thesi Θ --fora +|- --vathos Β --onoma ΟΝΟΜΑ --klimaka Ν]`

- **Είσοδος:** IFC (μόνο ανάγνωση) και ορισμός τομής: αρχείο JSON (`sxhmata/tomi_orismos.schema.json`), αρχείο όψης ΤΟΜ-01 (ένα κατακόρυφο επίπεδο) ή παράμετροι γραμμής εντολών. Το βάθος καταγράφεται μόνο· στη Φάση 1 δεν επηρεάζει την τομή (Φάση 2).
- **Έξοδος (εκτός repository):** `.dxf` (R2018, κλειστές LWPOLYLINE ByLayer, HATCH solid πίσω από τις γραμμές, στάθμες ορόφων στο `A-ANNO-ELEV`), `.svg` (mm χαρτιού), `.json` (αποτέλεσμα με sha256 εισόδου/εξόδου, layers, στοιχεία ανά GlobalId, άγνωστα, παραλείψεις, αναφορές) και `.json.sha256`. Ίδια είσοδος ⇒ ίδια bytes (σταθερά μεταδεδομένα).
- **Πίνακας κλάσης IFC → layer:** `src/pagonis_bim/tomi/pinakas.py`. Υλικό: μαύρο γέμισμα (σκυρόδεμα / χάλυβας), γκρι (τοιχοποιία), καθόλου (άλλα)· ό,τι δεν αναγνωρίζεται πάει σε `A-ANNO-UNKN-<κλάση>` και μετράται στην αναφορά. Δάπεδα (`IfcCovering` `FLOORING`) ⇒ `A-FLOR-OTLN`. Χάλυβας ⇒ μαύρο γέμισμα (ISO 128-3). Τοίχοι: `IsExternal=True` ⇒ `A-WALL-EXTR`· αλλιώς πάχος ≤ 0,15 m ⇒ `A-WALL-INTR`, αλλιώς `A-WALL-PRTY`.
- **Πάχη γραμμών (ISO 128-2):** κλάση ανά layer (Narrow / Wide / Extra wide)· στο 1:100 0,18 · 0,35 · 0,70, στο 1:50 0,25 · 0,50 · 1,00 mm. Άλλη κλίμακα ⇒ σφάλμα. Οι στάθμες ορόφων μετρούν και τη θέση Z του `IfcBuilding`.
- **Παραλείπονται (καταγράφονται):** μικροεξαρτήματα, εγκαταστάσεις, εικονικά στοιχεία· τα IfcOpeningElement / IfcFeatureElement δεν περνούν.
- **Βιβλιοθήκες:** `shapely` (BSD-3), `ezdxf` (MIT), `ifcopenshell` (LGPL) — δωρεάν άδειες, χρήση μόνο στο γραφείο.

## Μητρώο κανόνων — μία πηγή (ΣΥΜΠ-03, docs-as-code)
- **Πηγή:** `mitroo/` — ένας κανόνας = `K-nnn.json` (πεδία, JSON Schema `src/pagonis_bim/mitroo/sxhmata/kanonas.schema.json`)
  + προαιρετικό `K-nnn.md` (το σώμα της ενότητας του εγχειριδίου, αυτούσιο). Πεδία με «_» = μόνο για την παραγωγή.
- **Παραγόμενα** (σήμανση «ΠΑΡΑΓΟΜΕΝΟ — αλλαγή μόνο στο μητρώο»): `ΕΓΧΕΙΡΙΔΙΟ_ΚΤΙΡΙΟΥ.md`, η λίστα «ΠΑΓΙΟΙ ΚΑΝΟΝΕΣ» του
  `ΣΥΝΕΧΕΙΑ_ΝΕΑ_ΣΥΝΕΔΡΙΑ.md`, το `NK_PLAN` του `neo_ktirio.py` (ASCII), το `kanones_mitroo.json`· γραμμές ΙΣΤΟΡΙΚΟΥ /
  ημερολογίου από τα πεδία. Το `kanones_parametroi.json` μένει πίνακας τιμών (κλειδί `MITROO` = Κ-xxx).
- **Ιστορικό = Git:** ένα commit ανά αλλαγή, μήνυμα `kanonas(Κ-xxx): …`, κλάδος `kanonas/k-xxx`, PR με έγκριση στο Telegram.
- **Από τη Φάση Β (16/12/2026): το `mitroo/` είναι η ΜΟΝΗ πηγή.** Τα 4 παραγόμενα του `_CLAUDE` δεν αλλάζουν με το χέρι.

### Πώς γράφει ο Claude κανόνα (GitOps — και με κλειστό υπολογιστή)
Ο Claude δεν φτάνει στο `C:\pagonis-bim`. Ανοίγει **PR στο GitHub** (`YorgosPag/pagonis-bim`), κλάδος `kanonas/k-nnn`,
μήνυμα commit `kanonas(Κ-nnn): <τίτλος>`:
1. **Νέος κανόνας:** νέο `mitroo/K-nnn.json` (πρότυπο: `K-097.json` / `K-098.json`, μορφή `domimeno`) + μία γραμμή
   `{"kanonas": "Κ-nnn"}` στο `mitroo/_nk_plan.json` (και στο `_synexeia.json`, αν μπαίνει στους ΠΑΓΙΟΥΣ ΚΑΝΟΝΕΣ).
   Εναλλακτικά, όπου τρέχει Python: `kanonas neos --prosxedio <πρόχειρο.json>` κάνει όλα τα παραπάνω + PR.
   **Σε worktree, το `kanonas neos` καλείται πάντα με `--mitroo <worktree>\mitroo`:** χωρίς αυτό, η προεπιλογή είναι το
   `mitroo/` του εγκατεστημένου πακέτου (`C:\pagonis-bim\mitroo`) και ο κανόνας γράφεται στον κύριο φάκελο (ΡΟΗ-02 β).
2. **Αφηγηματική προσθήκη σε ενότητα με `_egx.morfi: keimeno`** (π.χ. το ημερολόγιο έργου της §85): αλλαγή στο
   `mitroo/K-nnn.md`, **όχι** στο εγχειρίδιο. Στους Κ-077…Κ-096 ισχύει το ΚΕΙΜΕΝΟ (`K-nnn.md`)· τα δομημένα πεδία του
   `K-nnn.json` είναι μεταδεδομένα για τα scripts και δεν παράγουν κείμενο (δόμηση σταδιακά, ένα PR ανά κανόνα).
3. CI (σχήμα + `tests/test_mitroo.py`) → έγκριση Γιώργου → merge (`--match-head-commit`).
- **ΣΥΝΕΧΕΙΑ:** παραγόμενο είναι **μόνο** το μπλοκ «ΠΑΓΙΟΙ ΚΑΝΟΝΕΣ» (ανάμεσα στις σημάνσεις). Τα αριθμημένα σημεία, το
  ΙΣΤΟΡΙΚΟ, το ημερολόγιο, η ΚΑΤΑΣΤΑΣΗ και τα αρχεία συνέχειας τα γράφει ο Claude όπως πριν.

### Συγχρονισμός μητρώο → `_CLAUDE` (μετά από κάθε merge κανόνα)
```
.venv\Scripts\python -X utf8 -m pagonis_bim mitroo syngxronismos --claude <_CLAUDE>             # δοκιμή: τι θα άλλαζε
.venv\Scripts\python -X utf8 -m pagonis_bim mitroo syngxronismos --claude <_CLAUDE> --efarmogi  # εγγραφή
```
- Μόνο από το `main`, με το `mitroo/` δεσμευμένο (`--apo-klado` μόνο για μετάβαση / δοκιμή).
- **Φράχτης χειροκίνητης αλλαγής:** το παραγόμενο μέρος κάθε αρχείου πρέπει να βγαίνει από κάποια έκδοση του μητρώου στο
  Git· αλλιώς **ΣΤΟΠ με αναφορά**, τίποτα δεν γράφεται (ποτέ αντικατάσταση).
- Πριν από κάθε εγγραφή: αντίγραφο `_CLAUDE\scripts\_backup\<όνομα>_ΗΗΗΗ-ΜΜ-ΗΗ_ΩΩΛΛ.<ext>` και νέα μέτρηση md5 (αν το
  αρχείο άλλαξε στο μεταξύ → ΣΤΟΠ).
- **ΙΣΤΟΡΙΚΟ / ημερολόγιο από το `git log`:** για κάθε commit `kanonas(Κ-nnn): …` μία γραμμή στο `ΙΣΤΟΡΙΚΟ_CLAUDE.md`
  (κλειδί: το σύντομο SHA — ποτέ διπλή) και, για νέο κανόνα, εγγραφή στο `_ΗΜΕΡΟΛΟΓΙΟ\ΗΗΗΗ-ΜΜ.md`.
- Εκτέλεση: **χειροκίνητα από τον βοηθό του VS Code** μετά από κάθε merge κανόνα· αυτόματη (Task Scheduler) μόνο με απόφαση
  του Γιώργου.

## Έλεγχοι σε κάθε PR (`.github/workflows/elegxoi-pr.yml`)
`gitleaks` · `montela` · `ruff` (+ αναπαραγωγή του lock) · `pytest` (με κάλυψη) · `typoi` (mypy strict) · `pester`
(Windows) · `syntaxi`. Κάθε action **καρφωμένο σε SHA 40 ψηφίων** με σχόλιο έκδοσης· τιμές του GitHub μόνο μέσω `env`.
- **Όριο κάλυψης 85%** (`pyproject.toml`): μετρημένο **90,4%** στο CI χωρίς Blender (16/12/2026). Τα ~5 μονάδες περιθώριο
  καλύπτουν τον κώδικα που τρέχει μόνο μέσα στο `blender -b` και τις διαφορές Windows/Linux· ένα νέο αδοκίμαστο module
  ~40 εντολών αρκεί για να ρίξει την κάλυψη κάτω από το όριο. Ανεβαίνει (ποτέ δεν κατεβαίνει) όταν κλείσουν τα κενά.
- **Ειδοποίηση Telegram:** το κοινό action του `pagonis-elegxoi` (`.github/actions/telegram-egkrisi`) καρφωμένο σε SHA —
  καμία πια αντιγραφή scripts με md5 εδώ. Προϋπόθεση: στο `pagonis-elegxoi`, Settings → Actions → General → Access →
  «Accessible from repositories owned by the user».
- **Πύλη ελέγχου (ΠΥΛΗ-01):** merge μόνο με την ετικέτα `elegxthike-claude` (εκτός `kanonas/…`)· νέο commit ⇒ η ετικέτα
  φεύγει (`akyrosi-elegxou.yml`). **Νέο repository → πρώτα τα 2 Secrets** (`TELEGRAM_EGKRISI_TOKEN` /
  `TELEGRAM_EGKRISI_CHAT_ID`), αλλιώς η `eidopoiisi-telegram` βγαίνει κόκκινη — ποτέ σιωπηλή παράλειψη.
- **Εξαίρεση κατά διαδρομή (ΠΥΛΗ-02):** χωρίς έλεγχο Claude μόνο κλάδος `kanonas/…` **ΚΑΙ** όλα τα αρχεία του PR (και τα παλιά ονόματα στις μετονομασίες) κάτω από `mitroo/`· άγνωστη / ελλιπής λίστα ⇒ έλεγχος.

## Προστασία του `main` (ΠΡΟΤΑΣΗ — δεν εφαρμόζεται)
Το GitHub **δεν** επιτρέπει προστασία κλάδου ούτε rulesets σε ιδιωτικό repository χωρίς **GitHub Pro** (απάντηση API 403,
16/12/2026). Έτοιμο ruleset στο `.github/ruleset-main.json` (απαιτούμενοι έλεγχοι gitleaks, montela, ruff, pytest, syntaxi·
χωρίς force push, χωρίς διαγραφή). Αν αποφασιστεί Pro:
`gh api --method POST repos/YorgosPag/pagonis-bim/rulesets --input .github/ruleset-main.json`.
Ως τότε φυλάει μόνο το bot: merge **μόνο** με πράσινους ελέγχους και μόνο του sha που είδε ο Γιώργος (`--match-head-commit`).

## Αντίγραφα ασφαλείας (3-2-1)
```
powershell -NoProfile -ExecutionPolicy Bypass -File tools\antigrafo_bim.ps1
```
- Χωρίς διαγραφές στον προορισμό. Ο F: είναι **FAT32**: αρχεία > 4 GB παραλείπονται ρητά και αναφέρονται (κωδικός 2).
- **Μετά την αντιγραφή:** `_antigrafo_manifest_<ημερομηνία_ώρα>.sha256` στον φάκελο της ημέρας (μορφή `sha256sum`) και
  **επανέλεγχος** κάθε αρχείου του προορισμού· διαφορά ή απουσία = κωδικός 1. Έλεγχος με το χέρι, π.χ. σε Linux:
  `sha256sum -c _antigrafo_manifest_….sha256`.
- Κωδικοί εξόδου: **0** εντάξει · **1** αποτυχία (και αποτυχία επανελέγχου) · **2** εντάξει, αλλά παραλείφθηκαν μεγάλα αρχεία.

**Σήμερα:** 1 πρωτότυπο (C:) + 1 αντίγραφο σε άλλο μέσο (F:) + ο κώδικας στο GitHub. **Λείπει το «1 εκτός γραφείου» για τα δεδομένα.**

**Πρόταση πολιτικής διατήρησης (ΔΕΝ εφαρμόζεται — τίποτα δεν σβήνεται αυτόματα):**
- ημερήσιοι φάκελοι 14 ημερών · ο τελευταίος της κάθε εβδομάδας για 8 εβδομάδες · ο τελευταίος του κάθε μήνα για 12 μήνες ·
  ο τελευταίος κάθε φάσης ISO 19650 (PUBLISHED) για πάντα.
- Διαγραφή ΜΟΝΟ με το χέρι από τον Γιώργο, μετά από λίστα που ετοιμάζει script «μόνο ανάγνωση».

**Πρόταση για αντίγραφο εκτός γραφείου (μία από τις δύο, απόφαση Γιώργου):**
1. **Εξωτερικός δίσκος USB σε εναλλαγή** (δύο δίσκοι, ο ένας πάντα εκτός γραφείου, αλλαγή κάθε εβδομάδα), NTFS ώστε να
   χωρούν αρχεία > 4 GB, με το ίδιο `antigrafo_bim.ps1 -Proorismos <δίσκος>` (manifest + επανέλεγχος ήδη μέσα).
2. **Αποθήκευση αντικειμένων στο cloud με κρυπτογράφηση από την πλευρά μας** (π.χ. restic ή rclone crypt προς S3-συμβατό
   χώρο με object lock). **Ποτέ** στο Google Drive (G:) χωρίς ρητή έγκριση — κανένα αρχείο του `C:\PAGONIS_BIM` ή του
   `C:\pagonis-bim` δεν μπαίνει σε φάκελο συγχρονισμού.

**Πρόταση (δεν έχει εγκατασταθεί):** καθημερινή εκτέλεση από το Task Scheduler, π.χ.
`schtasks /Create /TN "Pagonis\Antigrafo BIM" /SC DAILY /ST 21:00 /TR "powershell -NoProfile -ExecutionPolicy Bypass -File C:\pagonis-bim\tools\antigrafo_bim.ps1"`
— μόνο μετά από έγκριση του Γιώργου.

## Αιτήματα DWG (ΣΥΜΠ-07 σημ. 2 · Κ-097)
Σειρά DXF → DWG **χωρίς παράδοση από τη συνομιλία**:
1. Ο Claude γράφει αίτημα `_CLAUDE\AUTOCAD\_ΑΙΤΗΜΑΤΑ_DWG\<ΗΗΗΗ-ΜΜ-ΗΗ_ΩΩΛΛ>.json`:
   `{ "senario": "<.scr>", "senario_md5": "…", "fakelos_exodou": "<φάκελος>", "arxeia": [ { "dxf": "<διαδρομή>", "md5": "…" } ] }`.
   Το σενάριο (μόνο του Claude) ανοίγει `C:\tmp\pgh_dwg\in.dxf` και γράφει `C:\tmp\pgh_dwg\out.dwg` + `out_rt.dxf`.
2. Η εργασία `\Pagonis\Aitimata DWG` (κάθε 1′· το `.vbs` κοιτά μόνο αν υπάρχει αίτημα χωρίς απάντηση) τρέχει το
   `tools\aitimata_dwg.ps1`: κλείδωμα · έλεγχος τύπων του JSON, σεναρίου, md5 και `.dwl` **πριν** από κάθε εκτέλεση · accoreconsole ανά
   όροφο · `DWG\`, `RT\`, `LOG\` στον φάκελο εξόδου (όνομα = όνομα του DXF) · απάντηση `<ίδιο όνομα>_ΑΠΑΝΤΗΣΗ.json`.
   - **Λευκή λίστα** `tools\aitimata_dwg_senaria.json` (αλλαγή **μόνο με PR**: έλεγχος Claude + «Εγκρίνω» Γιώργου):
     σενάρια κατά md5 και ρίζες διαδρομών (`_CLAUDE\BIM\`, `_CLAUDE\AUTOCAD\`). Σενάριο εκτός λίστας, DXF / έξοδος
     εκτός ρίζας ή `..` στη διαδρομή ⇒ ΣΤΟΠ — όποιο md5 κι αν γράφει το αίτημα.
   - **md5 των αντιγράφων** (`in.dxf`, `senario.scr`) αμέσως πριν από το accoreconsole· ό,τι άλλαξε μετά τον έλεγχο ⇒ ΣΤΟΠ.
     Το `md5_eisodou` της απάντησης είναι του `in.dxf` που μετατράπηκε.
   - **Φύλακας προφίλ AutoCAD**: `FileDialog` / `CommandDialogs` του προφίλ (FILEDIA / CMDDIA στο AutoCAD 2021) διαβάζονται πριν· μετά, σε `finally` (και μετά από
     λήξη χρόνου / `taskkill`), ό,τι άλλαξε επανέρχεται, γράφεται στο `profil_allagi` και πάει ειδοποίηση Telegram.
3. Σφάλμα ⇒ `"katastasi": "ΣΤΟΠ"` + ειδοποίηση Telegram (bot των εγκρίσεων)· ποτέ σιωπηλά. Τα κύρια DWG **ποτέ**: φάκελος
   εξόδου = φάκελος πηγής ⇒ ΣΤΟΠ· τα αντικαθιστά ο Claude μετά τη σύγκριση.

Εγκατάσταση της εργασίας (μία φορά, μετά το merge, από το `C:\pagonis-bim`):
`powershell -NoProfile -ExecutionPolicy Bypass -File tools\aitimata_dwg_egkatastasi.ps1`

## Blender χωρίς online πρόσβαση (BLD-07)
Το φορητό Blender (`C:\PAGONIS_BIM\_TOOLS\blender-5.2.6`): «Allow Online Access» κλειστό, το `extensions.blender.org`
**απενεργοποιημένο** και χωρίς συγχρονισμό στην εκκίνηση (καμία αυτόματη ενημέρωση)· τα τοπικά αποθετήρια (Bonsai) μένουν.
Ξαναεφαρμογή / έλεγχος (χωρίς `--factory-startup`, ώστε να διαβάζονται οι πραγματικές ρυθμίσεις):
```
.venv\Scripts\python -c "import importlib.util as u, pathlib as p; from pagonis_bim.blender import runner as r; s=p.Path(u.find_spec('pagonis_bim.blender.xoris_online').origin); print(r.trexe_script(s, ['--elegxos'], log=p.Path('xo.log'), factory_startup=False))"
```
(χωρίς `--elegxos` εφαρμόζει και αποθηκεύει)· δοκιμή: `tests/test_blender_xoris_online.py`.
