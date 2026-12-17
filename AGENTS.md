# Κανόνες για κάθε βοηθό (Claude, βοηθός του VS Code, οποιοσδήποτε άλλος)

Απαντάς πάντα στα ελληνικά. Το repository είναι ιδιωτικό (`YorgosPag/pagonis-bim`) και δεν έχει καμία σχέση με το Nestor.
Πηγή: `_CLAUDE\ΠΡΟΣ_VSCODE_BLENDER_2026-12-16.md` §3–§4 (μετάβαση στο Blender / Bonsai, IFC 4.3).

## Ροή εργασίας (ΡΟΗ-01, ίδια με το pagonis-elegxoi)

**Εισιτήριο → κλάδος → PR → έλεγχοι → έγκριση → merge.**

1. Κάθε εργασία = **εισιτήριο** (issue) με κωδικό (π.χ. BLD-03), από το πρότυπο «Εργασία».
2. Δουλειά σε **κλάδο**, ποτέ κατευθείαν στο `main`.
3. **PR** με το πρότυπο: `Closes #n`, «Τι άλλαξε» (φτάνει ως περίληψη στο Telegram), δοκιμές, λίστα ελέγχου.
4. **Έλεγχοι** (`.github/workflows/elegxoi-pr.yml`): **gitleaks**, **montela** (απαγόρευση αρχείων μοντέλου), **ruff** (+ αναπαραγωγή του lock), **pytest** (με όριο κάλυψης), **typoi** (mypy strict), **pester** (Windows), **syntaxi**. Κάθε action καρφωμένο σε SHA 40 ψηφίων με σχόλιο έκδοσης· η ειδοποίηση Telegram από το κοινό action του pagonis-elegxoi, επίσης σε SHA.
5. **Έγκριση** μόνο από τον Γιώργο: κουμπί στο προσωπικό του Telegram (το bot του pagonis-elegxoi εξυπηρετεί και αυτό το repository) ή merge από το GitHub Mobile. Ο βοηθός **δεν** κάνει merge.
6. **Merge** μόνο με πράσινους ελέγχους.
   **Πύλη ελέγχου (ΠΥΛΗ-01):** merge **μόνο** με την ετικέτα `elegxthike-claude`, που τη βάζει ο Claude όταν ο έλεγχός του είναι «δεκτό» (εκτός από κλάδους `kanonas/…`)· χωρίς αυτήν το «Εγκρίνω» απαντά «⏳ περιμένει τον έλεγχο του Claude». Νέο commit στο PR ⇒ η ετικέτα φεύγει (`akyrosi-elegxou.yml`).
   **Εξαίρεση κατά διαδρομή (ΠΥΛΗ-02):** η εξαίρεση `kanonas/…` ισχύει **μόνο** αν όλα τα αρχεία του PR (και τα παλιά ονόματα στις μετονομασίες) είναι κάτω από `mitroo/`· οτιδήποτε άλλο, ή άγνωστη λίστα αρχείων ⇒ χρειάζεται `elegxthike-claude`.
   **Νέο repository → πρώτα τα 2 Secrets** `TELEGRAM_EGKRISI_TOKEN` / `TELEGRAM_EGKRISI_CHAT_ID` (και η ετικέτα `elegxthike-claude`), αλλιώς η εργασία `eidopoiisi-telegram` βγαίνει **κόκκινη** («ΔΕΝ στάλθηκε ειδοποίηση — λείπει …»)· ποτέ σιωπηλή παράλειψη.

## Ροή pull και συνεδρία (ΡΟΗ-02, μητρώο Κ-103)

**Πηγή (το ΕΝΑ κείμενο):** `C:\pagonis-elegxoi\AGENTS.md`, ενότητα «Ροή pull και συνεδρία (ΡΟΗ-02)» ([GitHub](https://github.com/YorgosPag/pagonis-elegxoi/blob/main/AGENTS.md)). Εδώ δεν αντιγράφεται. Η σύνοψη του μητρώου (`mitroo/K-103.json`) παραπέμπει επίσης εκεί.

- Αυτό το repository = **λωρίδα Α**: το παράθυρο του VS Code ανοίγει στο `C:\pagonis-bim`. Το `.claude/settings.json` (σύμπτυξη στα 200K + hook `SessionStart`) τρέχει `node C:\pagonis-elegxoi\scripts\synexeia_loridas.mjs A`. Ο κοινός κώδικας ζει σε **ένα** μέρος, στο pagonis-elegxoi.
- Αναμονή απόφασης για PR αυτού του repository: `node C:\pagonis-elegxoi\scripts\anamoni_apofasis.mjs pagonis-bim <PR> Α`.

## Ποιος γράφει πού — ΠΟΤΕ τα ίδια αρχεία ταυτόχρονα

| Χώρος | Γράφει | Διαβάζει |
|---|---|---|
| `F:\…\ΦΩΤΟΡΕΑΛΙΣΜΟΙ\_CLAUDE\` (όλα) | **μόνο ο Claude** — εκτός από τα παραγόμενα του μητρώου (γραμμή παρακάτω) | και οι δύο |
| Παραγόμενα του μητρώου στο `_CLAUDE`: `ΕΓΧΕΙΡΙΔΙΟ_ΚΤΙΡΙΟΥ.md` · μπλοκ «ΠΑΓΙΟΙ ΚΑΝΟΝΕΣ» του `ΣΥΝΕΧΕΙΑ` · `scripts\kanones_mitroo.json` · μπλοκ `NK_PLAN` του `scripts\neo_ktirio.py` · γραμμές `kanonas(Κ-nnn)` στο ΙΣΤΟΡΙΚΟ / ημερολόγιο | **κανείς με το χέρι**: μόνο `mitroo syngxronismos` (βοηθός VS Code, μετά από merge) | και οι δύο |
| `_CLAUDE\ΑΠΟ_VSCODE\` | **μόνο ο βοηθός του VS Code, μόνο ΝΕΑ αρχεία** (αναφορές) | και οι δύο |
| `C:\pagonis-bim\` (αυτό το repository) | **μόνο ο βοηθός του VS Code** | και οι δύο |
| `C:\PAGONIS_BIM\` (εργαλεία + ενεργό έργο) | **μόνο ο βοηθός του VS Code** ως το τέλος του πιλότου· μετά, ό,τι ορίσει νέο εισιτήριο | και οι δύο |
| `ΚΟΛΟΚΥΘΑ_*.c4d`, DWG / DXF, σελίδα 45.x | **κανείς εκτός από τον Claude** | — |
| `mitroo/` (μητρώο κανόνων, ΣΥΜΠ-03) | **Φάση Α: μόνο ο βοηθός του VS Code** (μεταφορά)· **από τη Φάση Β: ο Claude και κάθε βοηθός, μόνο με PR** (`kanonas neos` ή αλλαγή αρχείου στο GitHub), ποτέ στο `main` — ροή στο README «Πώς γράφει ο Claude κανόνα» | και οι δύο |
| `vendor/claude_bim/` (κώδικας του Claude, BLD-05) | **κανείς επί τόπου**: μόνο νέο αντίγραφο από το `_CLAUDE\scripts\bim\` με νέα md5 | και οι δύο |

- **DWG / DXF (Κ-097):** τα αλλάζει **μόνο ο Claude**. Ο βοηθός του VS Code τρέχει `accoreconsole.exe` **ΜΟΝΟ** με έτοιμο
  σενάριο `.scr` που του δίνει ο Claude, και **πάντα** με έλεγχο `.dwl` πριν (αν υπάρχει → στοπ και ερώτηση στον Γιώργο).
  Ποτέ δικό του σενάριο, ποτέ αλλαγή σεναρίου.
- **Κώδικας του Claude:** μένει στο `vendor/claude_bim/` όπως ήρθε (md5 στο `MD5SUMS`, έλεγχος στο CI από το
  `tests/test_metatropi.py`), χωρίς εξαιρέσεις ruff / mypy μέσα στο `src/`. Ό,τι βρεθεί → αναφορά· τη διόρθωση την κάνει
  ο Claude στην πηγή. Η μεταφορά στο `src/` με πλήρες ruff / mypy γίνεται όταν ο Claude δουλεύει με PR (μετά το ΣΥΜΠ-03).

- Ό,τι χρειάζεται από το `_CLAUDE` **αντιγράφεται** στο `vendor/` (π.χ. `vendor/c4d_snapshot/`) με τα md5 στο `vendor/*/MD5SUMS` και στο PR. Ποτέ αλλαγή επί τόπου.
- **Παράδοση κώδικα του Claude:** ο Claude γράφει στο `_CLAUDE\scripts\bim\` + σημείωμα `ΠΡΟΣ_VSCODE_BIM_ΠΑΡΑΔΟΣΗ_nn_<ημερομηνία>.md` (αρχεία + md5)· ο βοηθός του VS Code τον περνά εδώ με PR, ελέγχοντας τα md5.

## Γενικοί κανόνες

- Commit και push **από τα Windows** (τον υπολογιστή του γραφείου), με ρητή λίστα αρχείων. Το hook `.githooks/pre-commit` τρέχει gitleaks· **ποτέ** `--no-verify`.
- **Λήψεις μόνο μετά από ρητή έγκριση του Γιώργου** (όνομα, πηγή, μέγεθος). Μόνο επίσημες πηγές: download.blender.org, extensions.blender.org, python.org, pypi.org. Έλεγχος sha256 όπου δίνεται.
- **Κλειδωμένες εκδόσεις** (`C:\PAGONIS_BIM\_TOOLS\README.md`, `requirements.lock` με hashes, Python 3.13.17). Καμία αυτόματη ενημέρωση. Αλλαγή έκδοσης = νέο εισιτήριο: αλλάζεις το `pyproject.toml` και ξαναβγάζεις το lock **μόνο** με την εντολή του README (το CI ελέγχει ότι βγαίνει ίδιο byte προς byte). Ποτέ `.pth` ή `PYTHONPATH`: το πακέτο μπαίνει με `pip install -e .`.
- **Πριν από το PR:** `ruff check` · `ruff format --check` · `mypy` · `pytest --cov` · Pester (`tests\powershell\trexe_pester.ps1`) — οι ίδιοι έλεγχοι με το CI.
- **Κανένα κλειδί** σε αρχεία ή συνομιλία (gitleaks σε κάθε commit και PR). Τα κλειδιά τα βάζει ο ίδιος ο Γιώργος (GitHub Secrets).
- **Κανένα αρχείο μοντέλου στο git**: `.ifc .ifczip .blend .blend1 .c4d .glb .gltf .bin .dwg .dxf` — το ελέγχει το CI (`tools/elegxos_montelon.py`).
- Τίποτα από τα `C:\pagonis-bim` / `C:\PAGONIS_BIM` σε φάκελο συγχρονισμού (Google Drive / OneDrive). Αντίγραφα: GitHub για τον κώδικα, `tools/antigrafo_bim.ps1` → F: για τα δεδομένα (manifest sha256 + επανέλεγχος). **Τίποτα δεν σβήνεται αυτόματα** από αντίγραφα· πολιτική διατήρησης μόνο ως πρόταση (README).
- Ονόματα φακέλων / αρχείων στον C: **μόνο λατινικά ASCII**. Τα ελληνικά μένουν στο περιεχόμενο (UTF-8).
- Καμία αλλαγή σε οδηγούς, BIOS, μητρώο ή ρυθμίσεις των Windows, καμία αγορά — μόνο αναφορά.
- Η κάρτα γραφικών του γραφείου δεν υποστηρίζεται από το Blender 5.x: **μόνο `blender -b`** (`pagonis_bim.blender.runner`). Καμία παράκαμψη.
- **Κ-097 — Blender και AutoCAD ΜΟΝΟ χωρίς οθόνη** (απόφαση Γιώργου 16/12/2026· εγχ. §97, μητρώο Κ-097):
  - Blender: μόνο `blender -b` (Bonsai / IfcOpenShell).
  - AutoCAD 2021 (πλήρες, όχι LT): μόνο `accoreconsole.exe` + σενάρια `.scr`.
  - Πριν από κάθε αλλαγή σε DWG: έλεγχος για `.dwl` (ανοιχτό σχέδιο). Αν υπάρχει → στοπ και ερώτηση στον Γιώργο.
  - Την οθόνη (γραφικό περιβάλλον) την ανοίγει **μόνο ο Γιώργος**. Ό,τι πρέπει να δει βγαίνει ως PDF / PNG (ή 3D της σελίδας).
  - Εξαίρεση: το Cinema 4D R15, ως την απόσυρσή του.
- Προς τον Γιώργο: ελληνικά, απλά, ένα βήμα τη φορά.

Ετικέτες: `apo-claude`, `anamoni-egkrisis`, `egkrithike`, `aporrifthike`.
