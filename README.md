# pagonis-bim — ροή BIM του γραφείου (IFC 4.3, Blender χωρίς οθόνη)

Ιδιωτικό repository. Δεν έχει καμία σχέση με το Nestor. Κανόνες για κάθε βοηθό: **`AGENTS.md`**.
Πηγή: `_CLAUDE\ΠΡΟΣ_VSCODE_BLENDER_2026-12-16.md` (εισιτήρια BLD-00…06).

## Αρχιτεκτονική (απόφαση Claude, §2 του κειμένου)
- **Μία πηγή:** μοντέλο IFC 4.3 (`IFC4X3_ADD2`), χιλιοστά, γεωαναφορά `IfcMapConversion` → ΕΓΣΑ 87 (EPSG:2100).
- **Έλεγχοι πάνω στο IFC, έξω από το εργαλείο σχεδίασης:** καθαρή Python 3.13 + IfcOpenShell — δοκιμάζονται στο CI.
- **Blender 5.2 LTS + Bonsai** για σχεδίαση, σχέδια, αποδόσεις — **μόνο `blender -b`** (η κάρτα γραφικών του γραφείου δεν υποστηρίζεται).
- **Κλειδωμένες εκδόσεις:** `C:\PAGONIS_BIM\_TOOLS\README.md` + `requirements.lock` (με hashes).

## Δομή
```
src/pagonis_bim/
  cli.py                 python -m pagonis_bim <εντολή>
  roi/                   Κ-094 Φ1: εξαγωγή → έλεγχοι → σύγκριση → πρόχειρο σελίδας (σήμερα μόνο ψεύτικα στάδια)
  kanones/               BLD-04: μητρώο / παράμετροι / NK_PLAN, στατική ανάγνωση, διασταύρωση
  blender/runner.py      script μέσα σε blender -b, με όριο χρόνου, log, κωδικό εξόδου
  dokimes_ergaleion/     BLD-02: μικρό IFC 4.3 για τη δοκιμή εγκατάστασης
vendor/c4d_snapshot/     αντίγραφο από το _CLAUDE\scripts (ΠΟΤΕ αλλαγή εδώ· md5 στο MD5SUMS)
tests/                   pytest
tools/
  antigrafo_bim.ps1      αντίγραφο ασφαλείας C:\PAGONIS_BIM\KOLEVO → F:\…\_BIM_ANTIGRAFA\<ημερομηνία>\
  elegxos_montelon.py    έλεγχος CI: κανένα αρχείο μοντέλου στο git
  egkatastasi_venv.ps1   .venv με Python 3.13 και πακέτα από το lock (με hashes)
```

## Εγκατάσταση (μία φορά, στον υπολογιστή του γραφείου)
```
powershell -NoProfile -ExecutionPolicy Bypass -File tools\egkatastasi_venv.ps1
git config core.hooksPath .githooks        # gitleaks πριν από κάθε commit
```

## Χρήση
```
.venv\Scripts\python -m pagonis_bim roi --ergo KOLEVO --dokimi           # αναφορά στο C:\PAGONIS_BIM\KOLEVO\LOGS\
.venv\Scripts\python -m pagonis_bim kanones --md anafora.md              # διασταύρωση κανόνων (BLD-04)
.venv\Scripts\python -m pytest                                          # δοκιμές (όσες θέλουν Blender παραλείπονται όπου λείπει)
.venv\Scripts\python -m ruff check . ; .venv\Scripts\python -m ruff format --check .
```

## Αντίγραφα ασφαλείας
```
powershell -NoProfile -ExecutionPolicy Bypass -File tools\antigrafo_bim.ps1
```
Χωρίς διαγραφές στον προορισμό. Ο F: είναι **FAT32**: αρχεία > 4 GB παραλείπονται ρητά και αναφέρονται (κωδικός εξόδου 2).
**Πρόταση (δεν έχει εγκατασταθεί):** καθημερινή εκτέλεση από το Task Scheduler, π.χ.
`schtasks /Create /TN "Pagonis\Antigrafo BIM" /SC DAILY /ST 21:00 /TR "powershell -NoProfile -ExecutionPolicy Bypass -File C:\pagonis-bim\tools\antigrafo_bim.ps1"`
— μόνο μετά από έγκριση του Γιώργου.
