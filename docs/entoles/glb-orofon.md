# Εντολή `glb-orofon` (GLB-ΜΕΝΤ-01, #341)

Παράγει τα GLB ορόφων (`montelo_3d_*.glb` + `montelo_3d_index.json/.js`) από το `montelo_3d.json/.bin` (που βγαίνει από
το IFC με το `ifc_se_montelo3d.py`). Χρησιμοποιεί τον παραγωγό του Claude `vendor/claude_bim/montelo_3d_glb.py` **όπως
είναι**, αλλά **κρατά** κάποια εξαρτήματα που εκείνος πετά. Τα κρατημένα εξαρτήματα έχουν κανονική γεωμετρία, `gid`
(GlobalId), όνομα και κωδικό, όπως κάθε άλλο feature.

```bash
python -m pagonis_bim glb-orofon <φάκελος με montelo_3d.json/.bin> <νέος φάκελος εξόδου> [--kratise ΜΕΝΤΕΣΕΣ …]
python -m pagonis_bim glb-klasi  <φάκελος εξόδου> <μοντέλο.ifc> <φάκελος με κλάση IFC>
```

## Γιατί

Ο παραγωγός έχει `SETTINGS['DROP'] = ['ΧΕΡΟΥΛΙ', 'ΜΕΝΤΕΣΕΣ', 'ΠΗΧΑΚΙ', 'ΛΑΣΤΙΧ', 'ΒΙΔ']` (εγχ. §82.6: τα μικρά
εξαρτήματα δεν σχεδιάζονται κάτω από 1:20). Γι' αυτό το `ΜΕΝΤΕΣΕΣ_ΕΠΑΝΩ` / `ΜΕΝΤΕΣΕΣ_ΚΑΤΩ` (IfcDiscreteAccessory)
λείπουν από κάθε GLB. Η σελίδα 3D όμως τα χρειάζεται: το `public/v3/fylla_ifc.js` (pagonis-elegxoi#511) βρίσκει από
αυτά τον άξονα περιστροφής του φύλλου.

## Πώς

- Φορτώνει τον παραγωγό με `importlib` και αφαιρεί **προσωρινά** από το `DROP` τα προθέματα του `--kratise`
  (προεπιλογή `ΜΕΝΤΕΣΕΣ`). Μετά επαναφέρει `DROP` και `sys.argv`. Το `vendor/` δεν αλλάζει (md5 στο `MD5SUMS`).
- **Παράμετρος (ΠΑΡ-01):** `--kratise`, με προεπιλογή `ΜΕΝΤΕΣΕΣ`. Πηγή: απόφαση #341 (η σελίδα 3D χρειάζεται τον άξονα
  του φύλλου). Το §82.6 αφορά τα σχέδια και όχι το 3D. Με `--kratise` χωρίς τιμή η εντολή κάνει ακριβώς ό,τι ο
  παραγωγός. Άγνωστο πρόθεμα (που δεν υπάρχει στο `DROP`) ⇒ σφάλμα.
- Η είσοδος δεν αλλάζει: το sha256 της ελέγχεται πριν και μετά. Η έξοδος δεν μπορεί να είναι μέσα στην είσοδο ή
  κάτω από `public`.
- Γράφει το `glb_orofon.json` με:
  - τον παραγωγό (αρχείο και έκδοση),
  - το sha256 της εισόδου,
  - το `kratise` και το `DROP` που ίσχυσε,
  - το πλήθος των features και των κρατημένων εξαρτημάτων (και πόσα έχουν `gid`) ανά GLB.
- Η κλάση IFC, ο `typos`, ο `goneas` και το `pigi.sha256` του IFC μπαίνουν μετά, με το `glb-klasi` (Κ-099).
- Χρειάζεται `numpy` και `meshoptimizer`, όπως ο παραγωγός (περιβάλλον `C:\PAGONIS_BIM\_TOOLS\venv-glb`).

## Σημείωση για την επαφή μεντεσέ – φύλλου

Στο `montelo_3d.json` (cm) το κουτί κάθε μεντεσέ αγγίζει το κουτί του φύλλου του, με κενό 0. Στο GLB το φύλλο
απλοποιείται (`SIMPL_ERR_CM` 0,5 cm, π.χ. 2.760 → ~220 τρίγωνα) και το κουτί του μικραίνει κατά 1–2 mm. Ο μεντεσές
(152 τρίγωνα < `SIMPL_MIN_TRIS` 200) μένει ίδιος. Όποιος ελέγχει την επαφή στο GLB χρειάζεται ανοχή ≥ 5 mm
(= `SIMPL_ERR_CM`).

## Εκδόσεις του vendor (GLB-ΜΕΝΤ-02, pagonis-elegxoi#528)

- `montelo_3d_glb.py` **1.4** (md5 `29660c47…`): + στρώση Δωμάτια (`montelo_3d_domatia.glb`, κλειδί `domatia` στο index)
  και όγκοι ανά κομμάτι.
- `ifc_se_montelo3d.py` **1.3** (md5 `bf304788…`, ΟΠΗ-GLB-01 #335): οι οπές αφαιρούνται από τους φορείς.
- Το τεστ `test_ekdoseis_vendor_oxi_piso` κρατά τα ελάχιστα (Κ-108: όχι οπισθοδρόμηση)· το `test_claude_bim_md5`
  ελέγχει το `MD5SUMS`. Η παραγωγή τρέχει από το repository, όχι από το `_CLAUDE`.

Πλήρης ροή από το IFC (όλα σε φάκελο εκτός `public/`):

```bash
python vendor/claude_bim/ifc_se_montelo3d.py <μοντέλο.ifc> <φάκελος montelo> --anatheorisi <Pxx>
python -m pagonis_bim glb-orofon <φάκελος montelo> <φάκελος glb> --gltf-transform gltf-transform.cmd
python -m pagonis_bim glb-klasi <φάκελος glb> <μοντέλο.ifc> <τελικός φάκελος>
```

## Κουφώματα στο `glb-klasi` (ΚΟΥΦ-GLB-01, #355 · pagonis-elegxoi #550 / #561)

- Κάθε feature παίρνει και `leitourgia`: `OperationType` (IfcDoor) / `PartitioningType` (IfcWindow) του στοιχείου ή
  του τύπου του, όπως είναι στο IFC· null αλλιώς.
- Τα «σύνολα» του `c4d_se_ifc.py` (IfcWindow / IfcDoor / IfcStair χωρίς δική τους γεωμετρία) δεν είναι features.
  Για κάθε γονέα με μέρη σε GLB, το index (`goneis`) και το `glb_klasi.json` γράφουν
  `{gid, ifc, onoma, tag, leitourgia, meri, glb}`. Η ρίζα του GLB δεν αλλάζει, άρα το `sygkrisi_glb.py` περνά με
  `--epitrepetai ifc,typos,goneas,leitourgia`.
- Η αναφορά μετρά τα κουφώματα χωρίς λειτουργία στο IFC (`synolo.koufomata_xoris_leitourgia`). Η λειτουργία των
  πορτών μπαίνει στο IFC με το ΚΟΥΦ-ΛΕΙΤ-01 (#356).

## Μόνιμη λύση (πρόταση)

Ο Claude κάνει το `DROP` παράμετρο στην πηγή (`_CLAUDE\scripts\montelo_3d_glb.py`) και ξεχωρίζει το «δεν
σχεδιάζεται στα 2D» από το «δεν μπαίνει στο 3D». Μετά τη νέα παράδοση (νέα md5) η εντολή αυτή απλοποιείται ή αποσύρεται.

- Κωδικός εξόδου: 0 επιτυχία · 2 σφάλμα εισόδου / εξόδου / παραγωγού.
- Κώδικας: `src/pagonis_bim/entoles/glb_orofon.py` (λογική στο `src/pagonis_bim/glb_orofon/`).
