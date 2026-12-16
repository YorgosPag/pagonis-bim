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

## Ποιος γράφει πού — ΠΟΤΕ τα ίδια αρχεία ταυτόχρονα

| Χώρος | Γράφει | Διαβάζει |
|---|---|---|
| `F:\…\ΦΩΤΟΡΕΑΛΙΣΜΟΙ\_CLAUDE\` (όλα) | **μόνο ο Claude** | και οι δύο |
| `_CLAUDE\ΑΠΟ_VSCODE\` | **μόνο ο βοηθός του VS Code, μόνο ΝΕΑ αρχεία** (αναφορές) | και οι δύο |
| `C:\pagonis-bim\` (αυτό το repository) | **μόνο ο βοηθός του VS Code** | και οι δύο |
| `C:\PAGONIS_BIM\` (εργαλεία + ενεργό έργο) | **μόνο ο βοηθός του VS Code** ως το τέλος του πιλότου· μετά, ό,τι ορίσει νέο εισιτήριο | και οι δύο |
| `ΚΟΛΟΚΥΘΑ_*.c4d`, DWG / DXF, σελίδα 45.x | **κανείς εκτός από τον Claude** | — |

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
- Προς τον Γιώργο: ελληνικά, απλά, ένα βήμα τη φορά.

Ετικέτες: `apo-claude`, `anamoni-egkrisis`, `egkrithike`, `aporrifthike`.
