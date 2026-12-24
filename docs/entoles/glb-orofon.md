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

- `montelo_3d_glb.py` **1.9** (md5 `f2cb564d…`, #393 βήμα 2): με τη συμπίεση ενεργή και το `_FEATURE_ID_0`
  συμπιέζεται (EXT_meshopt_compression, mode ATTRIBUTES, χωρίς απώλεια): uint16 + 2 μηδενικά bytes, `byteStride` 4
  (η επέκταση θέλει πολλαπλάσιο του 4· glTF 2.0 §3.6.2.4). Χωρίς συμπίεση όπως η 1.8. Τεστ:
  `test_feature_id_sympiesmeno_byte_pros_byte` (ίδιο byte προς byte μετά την αποκωδικοποίηση).
- `montelo_3d_glb.py` **1.8** (md5 `0c567591…`, 3D-ΟΠΗ-01 #84):
  - **Κλείδωμα ακμών αιχμής:** η απλοποίηση δεν κινεί τις κορυφές των ακμών αιχμής: ανοιχτό όριο, ακμή με > 2
    τρίγωνα, δίεδρη γωνία ≥ `GONIA_AIXMIS_MOIRES` (30°, ίδια με το εργαλείο `akmes` του #153). Χρησιμοποιεί το
    `vertex_lock` του `meshopt_simplifyWithAttributes`. Σε κλειστό στερεό οι ακμές των οπών δεν είναι «όριο», οπότε
    το `LOCK_BORDER` δεν τις κρατούσε. Με σφάλμα έως 2,5 χιλ. (πλακάκι 1 εκ.) έκλειναν μικρές εσοχές και τα στρώματα
    δεν ευθυγραμμίζονταν.
  - `KLEIDOMA_AIXMIS` = `False` → όπως η 1.7.
  - Τύποι C: το binding του meshoptimizer (0.2.30a0) δεν δηλώνει `argtypes` για το `meshopt_simplifyWithAttributes`·
    τα δηλώνει ρητά το `ypografi_simplify_attrs` (`size_t` για counts / strides), αλλιώς segfault στο Linux.
  - Τεστ: `tests/test_opi01_kleidoma.py` (workflow `apl01.yml`). Συνθετικά στρώματα πλάκα / ενδοδαπέδια / πλακάκι με
    οπή 14x8 και εσοχή 2 χιλ.: απόκλιση ακμών 0 (κριτήριο ≤ 0,5 χιλ.). Χωρίς κλείδωμα: > 0,5 χιλ.
  - **Λύνει και το #107 (3D-ΕΠΙΚ-01, ρίγες στο μέτωπο εξώστη):** το ανοιχτό κέλυφος χρώματος 5 χιλ. δεν κλείνει
    πια πάνω στην πλάκα. Χωρίς κλείδωμα: 360 → 12 τρίγωνα, Hausdorff 4,98 χιλ. (κάτω από το όριο των 5 χιλ., άρα
    γινόταν δεκτό), ακμές μετακινημένες 50 χιλ. Με κλείδωμα: 360 → 180, απόκλιση 0, και οι δύο όψεις ολόκληρες.
    Τεστ: `tests/test_epik01_kelyfos.py`. Το `thin` (μικρότερη διάσταση του κουτιού) μένει όπως ήταν: δεν
    χρειάζεται το πάχος της στρώσης (`opseis.paxos`), γιατί οι ακμές δεν κινούνται.
- `montelo_3d_glb.py` **1.7** (md5 `a6215f77…`, 3D-ΚΟΥΦ-02 #105, απόφαση συντονιστή 24/12):
  - **Κουφώματα χωρίς sloppy:** `SLOPPY_LAYERS` = `[]`. Το `simplify_sloppy` δεν κρατά την τοπολογία των προφίλ.
    Το «κούφωμα» για το όριο Hausdorff ορίζεται πλέον από το `KOUF_LAYERS`.
  - **Συμπίεση χωρίς απώλειες:** `MESHOPT_SYMPIESI` = `True`. Το GLB γράφεται με `EXT_meshopt_compression`
    (Khronos, κωδικοποιητής meshoptimizer, MIT) χωρίς κβάντιση: θέσεις float32 και δείκτες βγαίνουν ίδια μετά την
    αποκωδικοποίηση. Με τη συμπίεση ενεργή το `--gltf-transform` δεν τρέχει, γιατί κβαντίζει.
  - Η σελίδα το διαβάζει με τον `MeshoptDecoder` του three.js. Ο έλεγχος `fora` στο GLB το αποσυμπιέζει, αν υπάρχει
    meshoptimizer.
  - Τεστ με συνθετικό φύλλο: `tests/test_apl01_kouf02.py` (workflow `apl01.yml`).
- `montelo_3d_glb.py` **1.6** (md5 `a2daf7be…`, ΑΠΛ-02 #214, απόφαση συντονιστή): ίδιος έλεγχος Hausdorff με την 1.5
  σε **όλα** τα στοιχεία (ίδια όρια, δοκιμές, δείγματα)· η μέτρηση χρησιμοποιεί κελιά 1 εκ. (`APOKLISI_KELLI_CM`, αντί για 5): ίδιο
  ακριβώς αποτέλεσμα, ~2,6× ταχύτερη στα κουφώματα.
- `montelo_3d_glb.py` **1.5** (md5 `5b1e46aa…`, ΑΠΛ-01 #214, ΠΡΟΤ-01): κάθε απλοποίηση γίνεται δεκτή μόνο αν η
  απόκλιση Hausdorff από το αρχικό πλέγμα είναι ≤ **1 mm στα κουφώματα** και ≤ **5 mm στο κέλυφος**
  (`APOKLISI_KOUF_CM` / `APOKLISI_KELYFOS_CM`, μέτρηση `apoklisi_cm`: κορυφές + 4 × 4 δείγματα ανά τρίγωνο, ακριβής
  απόσταση σημείου-τριγώνου). Το σφάλμα-στόχος του meshoptimizer δεν είναι όριο Hausdorff (στο τοξωτό fixture βγήκε
  ~6× του στόχου), γι' αυτό η απλοποίηση ξαναδοκιμάζεται με όριο/2, /4, /8, /16 και στο τέλος με `LOCK_BORDER`· αν
  καμία δεν χωρά, μένει το αρχικό. Η αναφορά γράφει απορρίψεις και μέγιστη απόκλιση. Τεστ σε fixtures:
  `tests/test_apl01_aplopoiisi.py` (workflow `apl01.yml`).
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

## Γονείς χωρίς γεωμετρία στο `glb-klasi` (ΚΟΥΦ-GLB-01, #355 · pagonis-elegxoi #550 / #561)

- Τα «σύνολα» του `c4d_se_ifc.py` (IfcWindow / IfcDoor / IfcStair χωρίς δική τους γεωμετρία) δεν είναι features·
  τα μέρη τους έχουν μόνο `goneas`. Για κάθε γονέα με μέρη σε GLB, το index (`goneis`) και το `glb_klasi.json`
  γράφουν `{gid, ifc, onoma, tag, operationType, meri, glb}`: το παράθυρο / η πόρτα ως μονάδα.
- `operationType` = `OperationType` (IfcDoor) / `PartitioningType` (IfcWindow) του γονέα ή του τύπου του, όπως είναι
  στο IFC, αλλιώς null. Στα features το ίδιο πεδίο το γράφει το `glb-arthroseis` (ΚΙΝ-01-Α, #338)· στο IFC του
  έργου μπαίνει με το #350.
- Η ρίζα και το BIN του GLB δεν αλλάζουν (`sygkrisi_glb.py --epitrepetai ifc,typos,goneas` περνά).

## Κούφωμα ↔ οπή ↔ φορέας στο `glb-klasi` (ΚΟΥΦ-ΟΠΗ-01, #357)

- Για κάθε κούφωμα («σύνολο» IfcDoor / IfcWindow, όχι τα μέρη του) που υπάρχει σε GLB ως feature ή ως γονέας, το
  index και το `glb_klasi.json` γράφουν `koufomata`: `{gid, opi, foreas}`. `opi` = GlobalId της IfcOpeningElement
  (IfcRelFillsElement), `foreas` = GlobalId του τοίχου / πλάκας (IfcRelVoidsElement)· null όπου λείπει. Πλήθη στο
  `synolo.koufomata` / `synolo.koufomata_xoris_opi`. Ο πλήρης έλεγχος (και όρια): `koufomata-opes`.

## Μόνιμη λύση (πρόταση)

Ο Claude κάνει το `DROP` παράμετρο στην πηγή (`_CLAUDE\scripts\montelo_3d_glb.py`) και ξεχωρίζει το «δεν
σχεδιάζεται στα 2D» από το «δεν μπαίνει στο 3D». Μετά τη νέα παράδοση (νέα md5) η εντολή αυτή απλοποιείται ή αποσύρεται.

- Κωδικός εξόδου: 0 επιτυχία · 2 σφάλμα εισόδου / εξόδου / παραγωγού.
- Κώδικας: `src/pagonis_bim/entoles/glb_orofon.py` (λογική στο `src/pagonis_bim/glb_orofon/`).
