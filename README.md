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
mitroo/                  ΣΥΜΠ-03: ένα αρχείο ανά κανόνα (K-nnn.json + K-nnn.md) — ΦΑΣΗ Α (δοκιμή, βλ. παρακάτω)
vendor/c4d_snapshot/     αντίγραφο από το _CLAUDE\scripts (ΠΟΤΕ αλλαγή εδώ· md5 στο MD5SUMS)
tests/                   pytest · tests/powershell/ = Pester
tools/
  antigrafo_bim.ps1      αντίγραφο ασφαλείας C:\PAGONIS_BIM\KOLEVO → F:\…\_BIM_ANTIGRAFA\<ημερομηνία>\ + manifest sha256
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
.venv\Scripts\python -m pytest --cov                                    # δοκιμές + κάλυψη (όσες θέλουν Blender παραλείπονται όπου λείπει)
.venv\Scripts\python -m mypy                                            # τύποι (strict)
.venv\Scripts\python -m ruff check . ; .venv\Scripts\python -m ruff format --check .
powershell -NoProfile -ExecutionPolicy Bypass -File tests\powershell\trexe_pester.ps1   # Pester (Windows PowerShell 5.1)
```

## Μητρώο κανόνων — μία πηγή (ΣΥΜΠ-03, docs-as-code)
- **Πηγή:** `mitroo/` — ένας κανόνας = `K-nnn.json` (πεδία, JSON Schema `src/pagonis_bim/mitroo/sxhmata/kanonas.schema.json`)
  + προαιρετικό `K-nnn.md` (το σώμα της ενότητας του εγχειριδίου, αυτούσιο). Πεδία με «_» = μόνο για την παραγωγή.
- **Παραγόμενα** (σήμανση «ΠΑΡΑΓΟΜΕΝΟ — αλλαγή μόνο στο μητρώο»): `ΕΓΧΕΙΡΙΔΙΟ_ΚΤΙΡΙΟΥ.md`, η λίστα «ΠΑΓΙΟΙ ΚΑΝΟΝΕΣ» του
  `ΣΥΝΕΧΕΙΑ_ΝΕΑ_ΣΥΝΕΔΡΙΑ.md`, το `NK_PLAN` του `neo_ktirio.py` (ASCII), το `kanones_mitroo.json`· γραμμές ΙΣΤΟΡΙΚΟΥ /
  ημερολογίου από τα πεδία. Το `kanones_parametroi.json` μένει πίνακας τιμών (κλειδί `MITROO` = Κ-xxx).
- **Ιστορικό = Git:** ένα commit ανά αλλαγή, μήνυμα `kanonas(Κ-xxx): …`, κλάδος `kanonas/k-xxx`, PR με έγκριση στο Telegram.
- ⚠️ **ΦΑΣΗ Α (δοκιμή):** το `mitroo/` είναι στιγμιότυπο της μεταφοράς· **η πηγή μένει το `_CLAUDE` ως την έγκριση της
  Φάσης Β** (κλείδωμα `ΣΥΜΠ-03_ΚΛΕΙΔΩΜΑ.md`, νέα μεταφορά από τα τότε αρχεία, μετά μόνο το μητρώο).

## Έλεγχοι σε κάθε PR (`.github/workflows/elegxoi-pr.yml`)
`gitleaks` · `montela` · `ruff` (+ αναπαραγωγή του lock) · `pytest` (με κάλυψη) · `typoi` (mypy strict) · `pester`
(Windows) · `syntaxi`. Κάθε action **καρφωμένο σε SHA 40 ψηφίων** με σχόλιο έκδοσης· τιμές του GitHub μόνο μέσω `env`.
- **Όριο κάλυψης 85%** (`pyproject.toml`): μετρημένο **90,4%** στο CI χωρίς Blender (16/12/2026). Τα ~5 μονάδες περιθώριο
  καλύπτουν τον κώδικα που τρέχει μόνο μέσα στο `blender -b` και τις διαφορές Windows/Linux· ένα νέο αδοκίμαστο module
  ~40 εντολών αρκεί για να ρίξει την κάλυψη κάτω από το όριο. Ανεβαίνει (ποτέ δεν κατεβαίνει) όταν κλείσουν τα κενά.
- **Ειδοποίηση Telegram:** το κοινό action του `pagonis-elegxoi` (`.github/actions/telegram-egkrisi`) καρφωμένο σε SHA —
  καμία πια αντιγραφή scripts με md5 εδώ. Προϋπόθεση: στο `pagonis-elegxoi`, Settings → Actions → General → Access →
  «Accessible from repositories owned by the user».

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

## Blender χωρίς online πρόσβαση (BLD-07)
Το φορητό Blender (`C:\PAGONIS_BIM\_TOOLS\blender-5.2.6`): «Allow Online Access» κλειστό, το `extensions.blender.org`
**απενεργοποιημένο** και χωρίς συγχρονισμό στην εκκίνηση (καμία αυτόματη ενημέρωση)· τα τοπικά αποθετήρια (Bonsai) μένουν.
Ξαναεφαρμογή / έλεγχος (χωρίς `--factory-startup`, ώστε να διαβάζονται οι πραγματικές ρυθμίσεις):
```
.venv\Scripts\python -c "import importlib.util as u, pathlib as p; from pagonis_bim.blender import runner as r; s=p.Path(u.find_spec('pagonis_bim.blender.xoris_online').origin); print(r.trexe_script(s, ['--elegxos'], log=p.Path('xo.log'), factory_startup=False))"
```
(χωρίς `--elegxos` εφαρμόζει και αποθηκεύει)· δοκιμή: `tests/test_blender_xoris_online.py`.
