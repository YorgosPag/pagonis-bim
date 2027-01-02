#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""montelo_3d_glb.py: μοντέλο C4D → glTF 2.0 / GLB (ISO/IEC 12113:2022) ανά όροφο, για το 3D της σελίδας ελέγχων.

Καθολικό script (εγχ. §86, Κ-086). Είσοδος: η εξαγωγή του scripts\\eksagwgi_3d_c4d.py (μόνο ανάγνωση στο C4D):
    <ΜΟΝΤΕΛΟ_3D>/montelo_3d.json + montelo_3d.bin
Έξοδος, στον φάκελο εξόδου:
    montelo_3d_<όροφος>.glb      ένα ανά όροφο (0…6, st = στέγη), «μακρινό» επίπεδο λεπτομέρειας (§77.4, §82)
    montelo_3d_<όροφος>.js       το ίδιο GLB σε base64, για τη σελίδα που ανοίγει με διπλό κλικ (file://)
    montelo_3d_index.js / .json  όροφοι, στάθμες, layers, υλικά, όρια, αποτυπώματα sha256
    montelo_3d_anafora.txt       τι κόπηκε, τι απλοποιήθηκε, πολύγωνα ανά όροφο και ανά κούφωμα (όριο §77.11)

Χρήση:  python3 montelo_3d_glb.py <φάκελος ΜΟΝΤΕΛΟ_3D> <φάκελος εξόδου> [--gltf-transform <εντολή>]

Κανόνες (από το εγχειρίδιο, όχι «στον αέρα»):
  • §82.6 / EN ISO 7519:2025 §5.3: μικροεξαρτήματα (χερούλια, μεντεσέδες, πηχάκια, λάστιχα) δεν δείχνονται κάτω από 1:20.
  • §77.4: «μακρινό» = απλοί όγκοι + τζάμι· §77.11: μακρινό κούφωμα ≤ 5 % του κοντινού (≤ 1.000 τρίγωνα).
  • Συντεταγμένες της σελίδας (μέτρα): x = (X − TX0)/100, y = Y/100, z = −(Z − TX1)/100 (glTF: δεξιόστροφο, Y πάνω)·
    έτσι η κάτοψη από πάνω (−Z πάνω στην οθόνη) ταυτίζεται με την κάτοψη της σελίδας (ergo_kolokytha MODEL_TX).
  • Χρώμα κάθε primitive = το χρώμα του layer του C4D (όπως η τομή του μοντέλου στην κάτοψη)· το υλικό μένει στα extras.
  • Κάθε τρίγωνο κρατά τον αριθμό του στοιχείου του (_FEATURE_ID_0): κλικ → όνομα, κωδικός, layer, User Data.
  • 1.1 (17/12/2026, C-07 · Κ-099): όταν η είσοδος έρχεται από το IFC (scripts\\bim\\ifc_se_montelo3d.py), κάθε στοιχείο
    (features) κρατά και το GlobalId του IFC ('gid'· λίστα για τους όγκους από πολλά στοιχεία, π.χ. ρολά) — η ΜΙΑ ταυτότητα
    για θέματα BCF, σύγκριση αναθεωρήσεων και κάτοψη ↔ 3D. Γεωμετρία, υλικά και σειρά ίδια με την 1.0.
  • 1.2 (17/12/2026, C-07 σημ. 18 · Κ-099): αν η είσοδος έχει montelo_3d_xoroi.json (ifc_se_montelo3d.py 1.1 — οι χώροι
    IfcSpace των ακινήτων), γράφει ΧΩΡΙΣΤΟ montelo_3d_xoroi.glb / .js: ένα primitive ανά όροφο, ένα feature ανά χώρο
    (κωδικός ακινήτου, GlobalId, IfcZone, εμβαδό / ύψος / όγκος από το Qto_SpaceBaseQuantities), υλικό = το layer του IFC
    (διάφανο), «orato» = LayerOn του IFC (κρυφό από προεπιλογή). Στο index: νέο κλειδί «xoroi» (οι όροφοι ΔΕΝ αλλάζουν —
    η σημερινή σελίδα το αγνοεί· το διαβάζει η Φ4 των 3D θεμάτων).
  • 1.3 (23/12/2026, bim#315 σημ. 4 · απόφαση Γιώργου (β), όπως Revit / ArchiCAD): αν η είσοδος έχει montelo_3d_domatia.json
    (ifc_se_montelo3d.py 1.2 — τα δωμάτια, IfcSpace με ObjectType «ΔΩΜΑΤΙΟ»), γράφει ΧΩΡΙΣΤΗ στρώση «Δωμάτια»:
    montelo_3d_domatia.glb / .js (ELEGXOI3D.domatia), ίδια μορφή με τους χώρους, ΚΛΕΙΣΤΗ από προεπιλογή. Στο index: νέο
    κλειδί «domatia». Οι όροφοι και το montelo_3d_xoroi.glb: ίδια γεωμετρία, features και υλικά (αλλάζει μόνο το asset.generator).
  • 1.4 (23/12/2026, pagonis-elegxoi#467 · απόφαση Γιώργου): στοιχείο ΠΟΛΛΩΝ συνεκτικών κομματιών που η απλοποίηση το
    ρίχνει κάτω από έναν όγκο (< 12 τρίγωνα) γίνεται ΕΝΑ κουτί ανά κομμάτι (όχι ένα κουτί σε όλο το bbox). Αιτία: ο
    ΟΔΗΓΟΣ_2 του ρολού (2 οδηγοί, 8 λεπτά προφίλ 4–9 mm) γινόταν αδιαφανής πλάκα σε όλο το πλάτος μπροστά στο τζάμι
    («πέπλο»). Στοιχεία ενός κομματιού: ακριβώς όπως στην 1.3. Παράμετροι BOX_ANA_KOMMATI / BOX_KOMMATIA_MAX.
  • 1.5 (24/12/2026, pagonis-bim#214 ΑΠΛ-01 · απόφαση συντονιστή ΠΡΟΤ-01): κάθε απλοποίηση (απλή και sloppy) γίνεται
    δεκτή μόνο αν η απόκλιση Hausdorff από το αρχικό πλέγμα (apoklisi_cm) είναι ≤ APOKLISI_KOUF_CM = 0,1 εκ. (1 χιλ.)
    στα κουφώματα και ≤ APOKLISI_KELYFOS_CM = 0,5 εκ. (5 χιλ.) σε όλα τα άλλα (κέλυφος). Αλλιώς: δεύτερη δοκιμή με
    SIMPLIFY_LOCK_BORDER και σφάλμα = όριο· αν πάλι περνά το όριο, μένει το αρχικό πλέγμα. Αιτία: καμπύλες επιφάνειες
    με «λοξότητα» (ημικύκλιο νότιας όψης, ΕΠΙΣΤΡΩΣΗ_ΕΞΩΣΤΩΝ_6 8824 → 228 τρίγωνα). Η αναφορά γράφει πόσες απλοποιήσεις
    απορρίφθηκαν και τη μέγιστη απόκλιση που κρατήθηκε ανά κατηγορία. APOKLISI_ELEGXOS = False → συμπεριφορά 1.4.
  • 1.6 (24/12/2026, pagonis-bim#214 ΑΠΛ-02 · απόφαση συντονιστή): ίδιος έλεγχος Hausdorff με την 1.5 σε ΟΛΑ τα
    στοιχεία (ίδια όρια, δοκιμές και δείγματα), αλλά η μέτρηση χρησιμοποιεί κελιά 1 εκ. αντί για max(4·όριο, 5 εκ.).
    Η αποκοπή είναι ακριβής (bbox ± όριο), άρα ίδιο ακριβώς αποτέλεσμα (150 πλέγματα του P11, 0 διαφορές), ~2,6×
    ταχύτερη στα κουφώματα (λεπτά μακριά τρίγωνα). Αιτία: χρόνος glb-orofon στο P11 ~2 ώρες με την 1.5.
  • 1.7 (24/12/2026, pagonis-bim#105 3D-ΚΟΥΦ-02 · απόφαση συντονιστή 24/12): (α) καμία sloppy απλοποίηση στα κουφώματα
    (SLOPPY_LAYERS = []): το simplify_sloppy δεν κρατά την τοπολογία και έδινε «δόντι» στις τραβέρσες και μακριές
    διαγώνιες στα προφίλ. Το «κούφωμα» για το όριο Hausdorff ορίζεται πλέον από το KOUF_LAYERS (πριν: SLOPPY_LAYERS).
    (β) MESHOPT_SYMPIESI = True: το GLB γράφεται με EXT_meshopt_compression (Khronos) ΧΩΡΙΣ κβάντιση: θέσεις float32
    (κωδικοποίηση κορυφών, έκδοση 0) και δείκτες (κωδικοποίηση τριγώνων), byte-προς-byte ίδια γεωμετρία μετά την
    αποκωδικοποίηση (τα τρίγωνα μπορεί να «περιστραφούν», ίδια φορά). Το _FEATURE_ID_0 (uint16, βήμα 2) μένει ως έχει.
    Με τη συμπίεση ενεργή ΔΕΝ τρέχει το «gltf-transform meshopt» (κβαντίζει θέσεις = απώλεια). False → όπως η 1.6.
  • 1.8 (24/12/2026, pagonis-bim#84 3D-ΟΠΗ-01): η απλοποίηση κλειδώνει τις κορυφές των ακμών αιχμής (ανοιχτό όριο,
    ακμή με > 2 τρίγωνα, δίεδρη γωνία ≥ GONIA_AIXMIS_MOIRES) με το vertex_lock του meshopt_simplifyWithAttributes.
    Αιτία: σε κλειστό στερεό οι ακμές οπών / περιγράμματος δεν είναι «όριο», άρα το LOCK_BORDER δεν τις κρατά· με
    σφάλμα 1/4 του πάχους (πλακάκι 1 εκ. → 2,5 χιλ.) η απλοποίηση έκλεινε μικρές εσοχές στην ακμή μιας οπής και τα
    στρώματα δεν ευθυγραμμίζονταν (λεπτά τρίγωνα στις διελεύσεις υδρορροών, «Γ» στο πλακάκι). Συνθετική πλάκα με
    οπή 14x8 και εσοχή 2 χιλ.: απόκλιση ακμών 2,83 χιλ. → 0. KLEIDOMA_AIXMIS = False → όπως η 1.7.
  • 1.9 (24/12/2026, pagonis-bim#393 βήμα 2): με τη συμπίεση ενεργή το _FEATURE_ID_0 συμπιέζεται κι αυτό (mode
    ATTRIBUTES, χωρίς απώλεια): uint16 + 2 μηδενικά bytes, byteStride 4 (η προδιαγραφή του EXT_meshopt_compression
    θέλει byteStride πολλαπλάσιο του 4, και το glTF 2.0 §3.6.2.4 στοιχεία κορυφών ευθυγραμμισμένα στα 4 bytes).
    Χωρίς συμπίεση: όπως η 1.8 (uint16, βήμα 2).
  • 1.10 (29/12/2026): υαλοπίνακας με χωριστά τζάμια ('yal' του ifc_se_montelo3d.py 1.4) → κάθε τζάμι και κάθε αποστάτης με
    το δικό του κλειστό σώμα, σε ΕΝΑ feature. Τα τζάμια κρατούν το GLASS_MAT, με extras 'fylla' = πλήθος τζαμιών, ώστε
    όποιος τα δείχνει να μοιράσει τη διαφάνεια: α₁ = 1 − (1 − α)^(1/n). Ο αποστάτης είναι αδιαφανής με το δικό του
    υλικό. Χωρίς 'yal': byte προς byte όπως η 1.9 (εκτός από το asset.generator).
"""
EKDOSI = '1.10 (29/12/2026)'
# 1.3: τα είδη χωριστών GLB χώρων (ίδιος κώδικας, άλλη είσοδος / έξοδος). Το «xoroi» μένει ακριβώς όπως στην 1.2.
STROMATA_XORON = {
    'xoroi': {'json': 'montelo_3d_xoroi.json', 'eidos': 'xoroi_akiniton', 'js': 'xoroi', 'stroma': None, 'kleisto': False},
    'domatia': {'json': 'montelo_3d_domatia.json', 'eidos': 'domatia', 'js': 'domatia', 'stroma': 'Δωμάτια', 'kleisto': True},
}
import json, math, os, re, sys, hashlib, base64, struct, subprocess, shutil, ctypes
import numpy as np
import meshoptimizer as mo

SETTINGS = {
    'TX': (4817.6, 3677.4),          # ergo_kolokytha.py MODEL_TX: X = 100x + 4817.6, Z = 100y + 3677.4
    'L_OFS': -300.0, 'L_STEP': 300.0, 'FFL': 10.0, 'TOMI': 110.0,   # όπως tomi_montelou.py (H = L + 110 = +1,00)
    'OROFOI': 7,                     # 0 … 6· ό,τι είναι πάνω από τον 6ο → «st» (στέγη)
    'DROP': ['ΧΕΡΟΥΛΙ', 'ΜΕΝΤΕΣΕΣ', 'ΠΗΧΑΚΙ', 'ΛΑΣΤΙΧ', 'ΒΙΔ'],   # §82.6 μικροεξαρτήματα
    'KOUTI': 'ΚΟΥΤΙ_',               # §77.1 «μόνο ό,τι φαίνεται»: ό,τι είναι ολόκληρο μέσα σε αδελφό ΚΟΥΤΙ_* (άξονας, τύμπανο ρολού) φεύγει
    'KOUTI_TOL_CM': 1.0,
    'BOX_GROUP': ['ΦΥΛΛΑΡΑΚΙΑ'],     # ομάδα → ένας όγκος (η κουρτίνα του ρολού)
    'BOX_GLASS': ['ΣΥΣΤΗΜΑ_ΤΖΑΜΙΩΝ'],  # υαλοπίνακας με λάστιχα → ένας λεπτός όγκος «τζάμι»
    'GLASS_MAT': 'ΤΖΑΜΙ_ΚΟΥΦΩΜΑΤΟΣ',
    'WELD_CM': 0.01,
    'SIMPL_MIN_TRIS': 200, 'SIMPL_ERR_CM': 0.5,                    # απλοποίηση που κρατά την τοπολογία
    # 1.7 (#105): καμία sloppy απλοποίηση (σπάει την τοπολογία των προφίλ)· ['ΚΟΥΦΩΜΑΤΑ'] = συμπεριφορά 1.6.
    'SLOPPY_LAYERS': [], 'SLOPPY_MIN_TRIS': 300, 'SLOPPY_ERR_CM': 1.5,
    'KOUF_LAYERS': ['ΚΟΥΦΩΜΑΤΑ'],     # 1.7: layers «κουφώματα» για το όριο Hausdorff APOKLISI_KOUF_CM
    # 1.7 (#105): EXT_meshopt_compression χωρίς απώλειες (πηγή: Khronos glTF EXT_meshopt_compression)· False = 1.6.
    'MESHOPT_SYMPIESI': True,
    'KOUF_OMADA': re.compile(r'^(ΚΟΥΦΩΜΑ|ΘΥΡΑ|ΠΟΡΤΑ|ΕΞΩΠΟΡΤΑ)_'),     # «συναρμολόγημα» για το όριο §77.11
    'KOUF_ORIO': 1000,
    # 1.4 (#467): κουτί ανά συνεκτικό κομμάτι όταν η απλοποίηση αφήνει < 12 τρίγωνα (χωρίς πηγή· False = συμπεριφορά 1.3).
    # Πάνω από BOX_KOMMATIA_MAX κομμάτια → ένα κουτί σε όλο το bbox, όπως πριν (όριο τριγώνων, χωρίς πηγή).
    'BOX_ANA_KOMMATI': True, 'BOX_KOMMATIA_MAX': 64,
    # 1.5 (#214 ΑΠΛ-01, ΠΡΟΤ-01): μέγιστη απόκλιση Hausdorff της απλοποίησης (εκ.)· κούφωμα = layer KOUF_LAYERS ή
    # ομάδα KOUF_OMADA στη διαδρομή. APOKLISI_DEIGMATA: σημεία ανά ακμή τριγώνου για τη μέτρηση (βαρυκεντρικό πλέγμα).
    'APOKLISI_ELEGXOS': True, 'APOKLISI_KOUF_CM': 0.1, 'APOKLISI_KELYFOS_CM': 0.5, 'APOKLISI_DEIGMATA': 4,
    # 1.6 (ΑΠΛ-02): πλευρά κελιού (εκ.) του χωρικού καταμερισμού στη μέτρηση· η αποκοπή είναι ακριβής (bbox ± orio),
    # οπότε η τιμή αλλάζει μόνο τον χρόνο, όχι το αποτέλεσμα (χωρίς πηγή· 1.5: max(4·orio, 5 εκ.)).
    'APOKLISI_KELLI_CM': 1.0,
    # 1.8 (#84 3D-ΟΠΗ-01): κλείδωμα κορυφών σε ακμές αιχμής (όρια, οπές, γωνίες) κατά την απλοποίηση. Γωνία ίδια με
    # το εργαλείο μέτρησης akmes του #153 (χωρίς πηγή). False → συμπεριφορά 1.7.
    'KLEIDOMA_AIXMIS': True, 'GONIA_AIXMIS_MOIRES': 30.0,
}
KOD_RE = re.compile(r'(?<![0-9A-Za-zΑ-Ωα-ω])((?:[A-ZΑ-Ω]{1,4}\d{0,2})(?:-[A-ZΑ-Ω0-9]{1,4})*-\d{1,3}(?:\.\d{1,3})?[A-ZΑ-Ω]?)(?![0-9A-Za-zΑ-Ωα-ω])')
UD_KOD = ('ΚΩΔΙΚΟΣ_ΣΤΟΙΧΕΙΟΥ', 'KWDIKOS_STOIXEIOY')


def stem(n):
    return re.sub(r'[_\-\.\s]*\d.*$', '', n)


def kodikos(o):
    for k in UD_KOD:
        v = o['ud'].get(k)
        if v:
            return str(v)
    for part in reversed(o['p'].split('/')):
        m = KOD_RE.search(part)
        if m:
            return m.group(1)
    return ''


def orofos_key(o, S):
    if o['f'] is not None:
        return str(o['f'])
    parts = o['p'].split('/')
    if parts[0] == 'ΣΤΕΓΗ':
        return 'st'
    if len(parts) > 1:
        m = re.search(r'_(ΟΡΟΦΟΣ_(\d)|ΙΣΟΓΕΙΟ|ΣΤΕΓΗ)$', parts[1])
        if m:
            return m.group(2) if m.group(2) else ('0' if m.group(1) == 'ΙΣΟΓΕΙΟ' else 'st')
    b = o['bb']
    ym = (b[1] + b[4]) / 2.0
    f = int(math.floor((ym - S['L_OFS']) / S['L_STEP']))
    if f >= S['OROFOI']:
        return 'st'
    return str(max(0, f))


def weld(P, I, q):
    k = np.round(P / q).astype(np.int64)
    u, inv = np.unique(k, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    P2 = np.zeros((len(u), 3), np.float32)
    P2[inv] = P
    I2 = inv[I]
    ok = (I2[:, 0] != I2[:, 1]) & (I2[:, 1] != I2[:, 2]) & (I2[:, 0] != I2[:, 2])
    return P2, I2[ok].astype(np.uint32)


def compact(P, I):
    used, inv = np.unique(I.reshape(-1), return_inverse=True)
    return P[used], inv.reshape(-1, 3).astype(np.uint32)


def koryfes_aixmis(P, I, gonia):
    """1.8 (#84): σημαία ανά κορυφή (uint8) για τις κορυφές ακμών αιχμής: ακμή με ≠ 2 τρίγωνα ή με |συνημίτονο|
    δίεδρης ≤ cos(gonia). Ίδιος ορισμός με το akmes_aixmis του pagonis_bim.akmes (#153), πάνω στους δείκτες."""
    I = np.asarray(I, dtype=np.int64)
    c = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]])
    m = np.linalg.norm(c, axis=1)
    n = c / np.where(m > 0, m, 1.0)[:, None]
    e = np.sort(np.concatenate([I[:, [0, 1]], I[:, [1, 2]], I[:, [2, 0]]]), axis=1)
    t = np.tile(np.arange(len(I)), 3)
    u, inv, cn = np.unique(e, axis=0, return_inverse=True, return_counts=True)
    inv = inv.reshape(-1)
    aixmi = cn != 2
    d = np.nonzero(cn == 2)[0]
    if len(d):
        s = np.argsort(inv, kind='stable')
        arxi = np.concatenate([[0], np.cumsum(cn)[:-1]])
        t0, t1 = t[s[arxi[d]]], t[s[arxi[d] + 1]]
        aixmi[d] = np.abs((n[t0] * n[t1]).sum(1)) <= math.cos(math.radians(gonia)) + 1e-12
    kl = np.zeros(len(P), dtype=np.uint8)
    kl[u[aixmi].reshape(-1)] = 1
    return kl


def ypografi_simplify_attrs():
    """1.8 (#84): δηλώνει argtypes / restype στο meshopt_simplifyWithAttributes (C: size_t για counts και strides,
    float για το σφάλμα, size_t επιστροφή). Το binding του meshoptimizer (Python 0.2.30a0) δεν τα δηλώνει, άρα τα size_t
    περνούσαν ως int· στο Linux x86-64 τα πάνω 32 bit έμεναν σκουπίδια → segmentation fault (CI apl01). Μία φορά."""
    try:
        from meshoptimizer._loader import lib
    except ImportError:
        return False
    f = lib.meshopt_simplifyWithAttributes
    if not f.argtypes:
        P_, u, fl, sz = ctypes.POINTER, ctypes.c_uint, ctypes.c_float, ctypes.c_size_t
        f.argtypes = [P_(u), P_(u), sz, P_(fl), sz, sz, P_(fl), sz, P_(fl), sz, P_(ctypes.c_ubyte), sz, fl, u, P_(fl)]
        f.restype = sz
    return True


def simplify(P, I, err_cm, sloppy=False, lock_border=False, kleidoma=None):
    idx = np.ascontiguousarray(I.reshape(-1), dtype=np.uint32)
    dst = np.zeros_like(idx)
    Pc = np.ascontiguousarray(P, dtype=np.float32)
    if sloppy:
        ext = float((P.max(0) - P.min(0)).max()) or 1.0
        n = mo.simplify_sloppy(dst, idx, Pc, target_index_count=0, target_error=err_cm / ext)
    elif kleidoma is not None:
        # 1.8 (#84): κλειδωμένες κορυφές (vertex_lock). Χωρίς χαρακτηριστικά (ένα με βάρος 0)· οι τύποι C δηλώνονται
        # ρητά (ypografi_simplify_attrs), αλλιώς τα size_t περνούν ως int.
        ypografi_simplify_attrs()
        epiloges = mo.SIMPLIFY_ERROR_ABSOLUTE | (mo.SIMPLIFY_LOCK_BORDER if lock_border else 0)
        A, W = np.zeros((len(Pc), 1), dtype=np.float32), np.zeros(1, dtype=np.float32)
        n = mo.simplify_with_attributes(dst, idx, Pc, A, W, vertex_lock=np.ascontiguousarray(kleidoma, dtype=np.uint8),
                                        target_index_count=0, target_error=float(err_cm), options=epiloges)
    else:
        epiloges = mo.SIMPLIFY_ERROR_ABSOLUTE | (mo.SIMPLIFY_LOCK_BORDER if lock_border else 0)   # 1.5: LOCK_BORDER
        n = mo.simplify(dst, idx, Pc, target_index_count=0, target_error=err_cm, options=epiloges)
    if n < 3:
        return I
    return dst[:n].reshape(-1, 3)


def _deigmata(T, k):
    """1.5: κορυφές + βαρυκεντρικό πλέγμα k × k ανά τρίγωνο (T: τρίγωνα × 3 × 3)."""
    w = [(i / k, j / k) for i in range(k + 1) for j in range(k + 1 - i)]
    W = np.array([(1 - a - b, a, b) for a, b in w], dtype=np.float64)
    return np.einsum('wk,tkd->twd', W, T).reshape(-1, 3)


def _apostaseis2(p, T):
    """1.5: (σημεία, τρίγωνα) τετράγωνα αποστάσεων από το κοντινότερο σημείο τριγώνου (Ericson, RTCD §5.1.5)."""
    a, b, c = T[None, :, 0], T[None, :, 1], T[None, :, 2]
    pp = p[:, None, :]
    ab, ac, ap = b - a, c - a, pp - a
    d1, d2 = (ab * ap).sum(-1), (ac * ap).sum(-1)
    bp, cp = pp - b, pp - c
    d3, d4 = (ab * bp).sum(-1), (ac * bp).sum(-1)
    d5, d6 = (ab * cp).sum(-1), (ac * cp).sum(-1)
    va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    with np.errstate(divide='ignore', invalid='ignore'):
        den = va + vb + vc
        v = np.where(den != 0, vb / den, 0.0)
        w = np.where(den != 0, vc / den, 0.0)
        q = a + v[..., None] * ab + w[..., None] * ac
        t_ab = np.clip(d1 / np.where(d1 - d3 != 0, d1 - d3, 1.0), 0, 1)
        t_ac = np.clip(d2 / np.where(d2 - d6 != 0, d2 - d6, 1.0), 0, 1)
        e = (d4 - d3) + (d5 - d6)
        t_bc = np.clip((d4 - d3) / np.where(e != 0, e, 1.0), 0, 1)
    perioxes = [(d1 <= 0) & (d2 <= 0), (d3 >= 0) & (d4 <= d3), (d6 >= 0) & (d5 <= d6),
                (vc <= 0) & (d1 >= 0) & (d3 <= 0), (vb <= 0) & (d2 >= 0) & (d6 <= 0),
                (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0)]
    times = [a, b, c, a + t_ab[..., None] * ab, a + t_ac[..., None] * ac, b + t_bc[..., None] * (c - b)]
    for m, x in zip(reversed(perioxes), reversed(times)):      # η πρώτη περιοχή έχει προτεραιότητα
        q = np.where(m[..., None], x, q)
    d = pp - q
    return (d * d).sum(-1)


def _monopleuri(p, T, orio, kelli):
    """1.5: max απόσταση σημείων p από τα τρίγωνα T, ακριβής ως το orio (πάνω από αυτό: > orio ή inf).

    Τα σημεία μπαίνουν σε κελιά πλευράς kelli· για κάθε κελί μετρούν μόνο τα τρίγωνα που το bbox τους (± orio)
    τέμνει το κελί (± orio). Τρίγωνο πιο μακριά από orio δεν αλλάζει την απόφαση «≤ orio»."""
    lo_t, hi_t = T.min(1) - orio, T.max(1) + orio
    kl = np.floor(p / kelli).astype(np.int64)
    _, inv = np.unique(kl, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    seira = np.argsort(inv, kind='stable')
    oria = np.flatnonzero(np.diff(inv[seira])) + 1
    mx = 0.0
    for omada in np.split(seira, oria):
        q = p[omada]
        lo, hi = q.min(0), q.max(0)
        m = np.all(lo_t <= hi, axis=1) & np.all(hi_t >= lo, axis=1)
        if not m.any():
            return float('inf')
        Tm = T[m]
        vima = max(1, 200_000 // len(Tm))
        for i in range(0, len(q), vima):
            mx = max(mx, float(_apostaseis2(q[i:i + vima], Tm).min(1).max()))
        if mx > orio * orio:
            return math.sqrt(mx)
    return math.sqrt(mx)


def apoklisi_cm(P, I, In, orio, k=4, kelli=1.0):
    """1.5 (#214 ΑΠΛ-01): συμμετρική απόκλιση Hausdorff (εκ.) ανάμεσα στο αρχικό (P, I) και στο απλοποιημένο (P, In)
    πλέγμα, με δείγματα κορυφές + βαρυκεντρικό πλέγμα k × k ανά τρίγωνο και στις δύο επιφάνειες. Ακριβής ως το orio:
    πάνω από αυτό επιστρέφει τιμή > orio (ή inf), αρκετή για την απόφαση «δεκτή / όχι»."""
    if len(In) == 0:
        return float('inf')
    P = np.asarray(P, dtype=np.float64)
    T0, T1 = P[np.asarray(I, dtype=np.int64)], P[np.asarray(In, dtype=np.int64)]
    # 1.6 (ΑΠΛ-02): κελιά kelli εκ. (SETTINGS['APOKLISI_KELLI_CM']) αντί για max(4·orio, 5 εκ.)· η αποκοπή είναι
    # ακριβής (bbox ± orio), οπότε το αποτέλεσμα μένει ίδιο, αλλά κάθε κελί συγκρίνεται με λιγότερα τρίγωνα
    h = _monopleuri(_deigmata(T0, k), T1, orio, kelli)
    if h > orio:
        return h
    return max(h, _monopleuri(_deigmata(T1, k), T0, orio, kelli))


def aplopoiisi(P, I, S, cnt, orio, kouf=False, sloppy_layer=False):
    """Απλοποίηση ενός πλέγματος (P εκ., I τρίγωνα) όπως στην 1.4, με τον έλεγχο Hausdorff της 1.5 (#214 ΑΠΛ-01).

    Κάθε υποψήφιο πλέγμα γίνεται δεκτό μόνο αν (α) σε κλειστό στερεό ο όγκος δεν αλλάζει πρόσημο ούτε πάνω από ένα
    ποσοστό και (β) η απόκλιση Hausdorff από το ΑΡΧΙΚΟ πλέγμα είναι ≤ orio (εκ.). Αλλιώς μένει το προηγούμενο."""
    I_orig, t0 = I, len(I)
    # το σφάλμα απλοποίησης δεν ξεπερνά το 1/4 του λεπτότερου μεγέθους (π.χ. πλακάκι 1 εκ. → 0,25 εκ.),
    # αλλιώς οι δύο όψεις ενός λεπτού στοιχείου «κλείνουν» και τα τρίγωνα αναποδογυρίζουν
    thin = float((P.max(0) - P.min(0)).min())
    v0 = signed_volume(P, I_orig) if kleisto_kelyfos(I_orig) else 0.0   # όγκος έχει νόημα μόνο σε κλειστό κέλυφος

    def kratisi(Inew, max_rel):
        # έλεγχος (κλειστά στερεά): ο όγκος δεν αλλάζει πρόσημο ούτε πάνω από max_rel, αλλιώς μένει το προηγούμενο
        v1 = signed_volume(P, Inew)
        if abs(v0) > 1e-6 and (v1 * v0 < 0 or abs(v1 - v0) > max_rel * abs(v0)):
            cnt['apl_aporripsi'] = cnt.get('apl_aporripsi', 0) + 1
            return False
        return True

    def entos_oriou(Inew, eidos):
        # 1.5 (#214 ΑΠΛ-01): απόκλιση Hausdorff από το ΑΡΧΙΚΟ πλέγμα ≤ orio (κούφωμα 1 χιλ., κέλυφος 5 χιλ.)
        if not S['APOKLISI_ELEGXOS'] or len(Inew) == t0:
            return True
        h = apoklisi_cm(P, I_orig, Inew, orio, S['APOKLISI_DEIGMATA'], S['APOKLISI_KELLI_CM'])
        if h > orio:
            cnt['haus_' + eidos] = cnt.get('haus_' + eidos, 0) + 1
            return False
        kl = 'haus_max_' + ('kouf' if kouf else 'kelyfos')
        cnt[kl] = max(cnt.get(kl, 0.0), h)
        return True

    if t0 > S['SIMPL_MIN_TRIS']:
        e0 = min(S['SIMPL_ERR_CM'], 0.25 * thin)
        # 1.5: το σφάλμα-στόχος του meshoptimizer είναι εκτίμηση (quadric), όχι όριο Hausdorff· η μετρημένη απόκλιση
        # βγήκε ως ~6× του στόχου σε στρογγυλεμένες γωνίες (fixture τοξωτού τελάρου). Αν η πρώτη δοκιμή ξεπεράσει το
        # όριο, ξαναδοκιμάζει με όριο/2, /4, /8, /16 και στο τέλος με LOCK_BORDER (ανοιχτά άκρα, καμπύλες με ελεύθερο
        # σύνορο). Κρατά την πρώτη που μένει μέσα στο όριο· αν καμία, μένει το αρχικό πλέγμα.
        dokimes = [(e0, False, 'simpl')]
        if S['APOKLISI_ELEGXOS']:
            dokimes += [(min(e0, orio / f), False, 'mikr') for f in (2, 4, 8, 16)] + [(min(e0, orio / 8), True, 'lock')]
        cnt['simpl'] = cnt.get('simpl', 0) + 1
        kl = None
        if S.get('KLEIDOMA_AIXMIS') and hasattr(mo, 'simplify_with_attributes'):   # 1.8 (#84)
            kl = koryfes_aixmis(P, I_orig, S['GONIA_AIXMIS_MOIRES'])
            cnt['kleidoma'] = cnt.get('kleidoma', 0) + 1
        for err, lb, eidos in dokimes:
            In = simplify(P, I_orig, err, lock_border=lb, kleidoma=kl)
            if eidos != 'simpl':
                cnt['dokimi_' + eidos] = cnt.get('dokimi_' + eidos, 0) + 1
            if kratisi(In, 0.15) and entos_oriou(In, eidos):
                I = In
                break
    if sloppy_layer and len(I) > S['SLOPPY_MIN_TRIS']:
        In = simplify(P, I, min(S['SLOPPY_ERR_CM'], 0.3 * thin), sloppy=True); cnt['sloppy'] = cnt.get('sloppy', 0) + 1
        if kratisi(In, 0.6) and entos_oriou(In, 'sloppy'):
            I = In
    return I


def box(bb):
    x0, y0, z0, x1, y1, z1 = bb
    P = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
                  [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], np.float32)
    I = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4],
                  [3, 7, 6], [3, 6, 2], [0, 4, 7], [0, 7, 3], [1, 2, 6], [1, 6, 5]], np.uint32)
    return P, I


def kommatia(I):
    """1.4 (#467): οι κορυφές κάθε συνεκτικού κομματιού του πλέγματος (κοινές κορυφές μετά το weld), κατά σειρά πρώτης κορυφής."""
    par = np.arange(int(I.max()) + 1 if len(I) else 0)

    def riza(x):
        while par[x] != x:
            par[x] = par[par[x]]; x = par[x]
        return x
    for a, b, c in I.tolist():
        ra = riza(a)
        par[riza(b)] = ra; par[riza(c)] = ra
    used = np.unique(I.reshape(-1))
    kom = {}
    for v in used.tolist():
        kom.setdefault(riza(v), []).append(v)
    return [np.array(v) for v in sorted(kom.values(), key=lambda v: v[0])]


def koutia(Pa, P, I, S):
    """Ένας όγκος (§77.4) για στοιχείο που η απλοποίηση έριξε κάτω από 12 τρίγωνα: 1.3 = ένα κουτί σε όλο το bbox·
    1.4 (#467) = ένα κουτί ανά συνεκτικό κομμάτι (π.χ. 2 οδηγοί ρολού → 2 στενά κουτιά, όχι πλάκα σε όλο το πλάτος).
    Pa: οι κορυφές μετά την απλοποίηση (το bbox της 1.3)· P, I: το πλέγμα ΠΡΙΝ από την απλοποίηση (τα κομμάτια).
    → (κορυφές, τρίγωνα, πλήθος κουτιών)."""
    kk = kommatia(I) if S.get('BOX_ANA_KOMMATI') else []
    if not 1 < len(kk) <= S.get('BOX_KOMMATIA_MAX', 64):
        return (*box([float(x) for x in np.concatenate([Pa.min(0), Pa.max(0)])]), 1)
    Ps, Is = [], []
    for n, v in enumerate(kk):
        Q = P[v]
        Pb, Ib = box([float(x) for x in np.concatenate([Q.min(0), Q.max(0)])])
        Ps.append(Pb); Is.append(Ib + 8 * n)
    return np.vstack(Ps), np.vstack(Is).astype(np.uint32), len(kk)


def to_page(P, S):
    tx, tz = S['TX']
    Q = np.empty_like(P, dtype=np.float32)
    Q[:, 0] = (P[:, 0] - tx) / 100.0
    Q[:, 1] = P[:, 1] / 100.0
    Q[:, 2] = -(P[:, 2] - tz) / 100.0
    return Q


def signed_volume(P, I):
    a, b, c = P[I[:, 0]], P[I[:, 1]], P[I[:, 2]]
    return float(np.einsum('ij,ij->i', a, np.cross(b, c)).sum() / 6.0)


def kleisto_kelyfos(I):
    """Κλειστό κέλυφος: σχεδόν κάθε ακμή ανήκει σε ακριβώς δύο τρίγωνα (≥ 99 %)."""
    if len(I) < 4:
        return False
    E = np.sort(np.concatenate([I[:, [0, 1]], I[:, [1, 2]], I[:, [2, 0]]]), axis=1)
    _, c = np.unique(E, axis=0, return_counts=True)
    return (c == 2).mean() >= 0.99


def hexcol(c):
    return '#%02x%02x%02x' % tuple(int(round(max(0, min(1, v)) * 255)) for v in c)


def meshopt_kodikopoiisi():
    """1.7: υπάρχουν οι κωδικοποιητές του meshoptimizer (όχι το κενό module των τεστ χωρίς meshoptimizer)."""
    return all(hasattr(mo, x) for x in ('encode_vertex_buffer', 'encode_index_buffer', 'encode_vertex_version'))


def write_glb(path, floor_key, prims, materials, features, extras, onoma=None, sympiesi=False):
    """prims: λίστα (mat_index, P float32 Nx3, I uint32 Mx3, F uint16 N).
    1.7: sympiesi → EXT_meshopt_compression χωρίς κβάντιση (buffer 0 = συμπιεσμένα δεδομένα στο BIN, buffer 1 = fallback
    χωρίς δεδομένα, όπως ορίζει η προδιαγραφή)· θέσεις με τον κωδικοποιητή κορυφών (έκδοση 0), δείκτες με τον κωδικοποιητή
    τριγώνων. Χωρίς κωδικοποιητές (meshoptimizer λείπει) γράφει όπως η 1.6."""
    sympiesi = bool(sympiesi) and meshopt_kodikopoiisi()
    if sympiesi:
        mo.encode_vertex_version(0)   # EXT_meshopt_compression: μόνο η έκδοση 0 του κωδικοποιητή κορυφών
    bin_parts, views, accessors, gprims = [], [], [], []
    off, off_fb = 0, 0

    def grapse(b):
        nonlocal off
        pad = (-len(b)) % 4
        bin_parts.append(b + b'\x00' * pad)
        thesi = off
        off += len(b) + pad
        return thesi

    def add(data, target=None, mode=None, n_vertices=0):
        nonlocal off_fb
        b = data.tobytes()
        if not (sympiesi and mode):
            v = {'buffer': 0, 'byteOffset': grapse(b), 'byteLength': len(b)}
        else:
            stride = data.itemsize * (data.shape[1] if data.ndim == 2 else 1)
            if mode == 'ATTRIBUTES':
                count = data.shape[0]
                c = mo.encode_vertex_buffer(np.ascontiguousarray(data), count, stride)
            else:   # TRIANGLES: ο κωδικοποιητής δέχεται uint32· το byteStride λέει το μέγεθος του αποκωδικοποιημένου δείκτη
                count = int(data.size)
                c = mo.encode_index_buffer(np.ascontiguousarray(data, dtype=np.uint32).reshape(-1), count, n_vertices)
            v = {'buffer': 1, 'byteOffset': off_fb, 'byteLength': len(b),
                 'extensions': {'EXT_meshopt_compression': {'buffer': 0, 'byteOffset': grapse(c), 'byteLength': len(c),
                                                            'byteStride': stride, 'count': count, 'mode': mode}}}
            off_fb += len(b) + (-len(b)) % 4
        if target:
            v['target'] = target
        views.append(v)
        return len(views) - 1

    for mi, P, I, F in prims:
        pv = add(P.astype(np.float32), 34962, 'ATTRIBUTES')
        accessors.append({'bufferView': pv, 'componentType': 5126, 'count': len(P), 'type': 'VEC3',
                          'min': [float(x) for x in P.min(0)], 'max': [float(x) for x in P.max(0)]})
        pa = len(accessors) - 1
        if sympiesi:   # 1.9: uint16 + 2 μηδενικά → βήμα 4, συμπιέζεται (ATTRIBUTES, χωρίς απώλεια)
            Fp = np.zeros((len(F), 2), dtype=np.uint16)
            Fp[:, 0] = F
            fv = add(Fp, 34962, 'ATTRIBUTES')
            views[fv]['byteStride'] = 4
        else:
            fv = add(F.astype(np.uint16), 34962)
        accessors.append({'bufferView': fv, 'componentType': 5123, 'count': len(F), 'type': 'SCALAR'})
        fa = len(accessors) - 1
        big = len(P) > 65535
        iv = add(I.reshape(-1).astype(np.uint32 if big else np.uint16), 34963, 'TRIANGLES', len(P))
        accessors.append({'bufferView': iv, 'componentType': 5125 if big else 5123, 'count': int(I.size), 'type': 'SCALAR'})
        gprims.append({'attributes': {'POSITION': pa, '_FEATURE_ID_0': fa}, 'indices': len(accessors) - 1, 'material': mi, 'mode': 4})
    binb = b''.join(bin_parts)
    nm = onoma or ('orofos_' + floor_key)
    gl = {
        'asset': {'version': '2.0', 'generator': 'PAGONIS montelo_3d_glb.py %s (Κ-086)' % EKDOSI,
                  'copyright': 'PAGONIS energo — εσωτερικό, μόνο πίσω από σύνδεση (εγχ. §48)'},
        'scene': 0,
        'scenes': [{'name': nm, 'nodes': [0], 'extras': extras}],
        'nodes': [{'name': nm, 'mesh': 0}],
        'meshes': [{'name': nm, 'primitives': gprims, 'extras': {'features': features}}],
        'materials': materials,
        'buffers': [{'byteLength': len(binb)}],
        'bufferViews': views,
        'accessors': accessors,
    }
    if sympiesi:
        gl['buffers'].append({'byteLength': off_fb, 'extensions': {'EXT_meshopt_compression': {'fallback': True}}})
        gl['extensionsUsed'] = gl['extensionsRequired'] = ['EXT_meshopt_compression']
    js = json.dumps(gl, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    js += b' ' * ((-len(js)) % 4)
    total = 12 + 8 + len(js) + 8 + len(binb)
    with open(path, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, total))
        f.write(struct.pack('<II', len(js), 0x4E4F534A)); f.write(js)
        f.write(struct.pack('<II', len(binb), 0x004E4942)); f.write(binb)


def xoroi_glb(src, out, gt, S, rep, eidos='xoroi'):
    """1.2 (C-07, σημ. 18): χώροι ακινήτων (IfcSpace) → montelo_3d_xoroi.glb / .js, χωριστά από τους ορόφους. → εγγραφή index ή None.
    1.3 (bim#315): eidos='domatia' → montelo_3d_domatia.glb / .js (στρώση «Δωμάτια», κλειστή από προεπιλογή)."""
    K = STROMATA_XORON[eidos]
    p = os.path.join(src, K['json'])
    if not os.path.exists(p):
        return None
    X = json.load(open(p, encoding='utf-8'))
    fkey = lambda v: (int(v) if str(v).isdigit() else 99)
    xs = sorted(X[eidos], key=lambda x: (fkey(x['f']), x['kod'] or '', x['gid']))
    materials, mi_of = [], {}
    for ly in sorted(set(x['ly'] for x in xs)):
        L = X['layers'][ly]
        a = round(1.0 - float(L['diafaneia']), 4)
        mi_of[ly] = len(materials)
        materials.append({'name': ly, 'pbrMetallicRoughness': {'baseColorFactor': list(L['col']) + [a], 'metallicFactor': 0.0,
                                                               'roughnessFactor': 1.0},
                          'alphaMode': 'BLEND' if a < 1.0 else 'OPAQUE', 'doubleSided': True,
                          'extras': {'layer': ly, 'layer_rgb': hexcol(L['col']), 'orato': bool(L['orato']), 'diafaneia': L['diafaneia']}})
    feats, groups, flip = [], {}, 0
    for x in xs:
        Q = to_page(np.array(x['P'], dtype=np.float64), S)
        I = np.array(x['I'], dtype=np.int64)
        if signed_volume(Q.astype(np.float64), I) < 0:
            I = I[:, [0, 2, 1]]
            flip += 1
        fid = len(feats)
        z = x.get('zoni') or {}
        feats.append({'kod': x['kod'], 'n': x['n'], 'ly': x['ly'], 'gid': x['gid'], 'ifc': x['ifc'], 'eidos': x['eidos'],
                      'f': None if x['f'] is None else str(x['f']), 'zoni': z.get('kod'), 'zoni_gid': z.get('gid'),
                      'zoni_eidos': z.get('eidos'), 'meros_tou': x.get('meros_tou'),
                      'epipedo': x.get('epipedo'), 'emvado': x.get('emvado_m2'), 'ypsos': x.get('ypsos_m'), 'ogkos': x.get('ogkos_m3'),
                      'bb': [round(float(v), 3) for v in np.concatenate([Q.min(0), Q.max(0)])]})
        groups.setdefault((fkey(x['f']), str(x['f']), mi_of[x['ly']]), []).append((Q, I, fid))
    prims, prim_orofoi = [], []
    for (_, fk, mi), lst in sorted(groups.items()):
        Ps, Is, Fs, nn = [], [], [], 0
        for Q, I, fid in lst:
            Ps.append(Q); Is.append(I + nn); Fs.append(np.full(len(Q), fid, np.uint16)); nn += len(Q)
        prims.append((mi, np.vstack(Ps), np.vstack(Is), np.concatenate(Fs)))
        prim_orofoi.append(fk)
    allb = np.array([f_['bb'] for f_ in feats])
    bbox = [float(allb[:, i].min()) for i in range(3)] + [float(allb[:, i].max()) for i in range(3, 6)]
    lys = sorted(mi_of)
    extras = {'eidos': K['eidos'], 'layers': lys, 'orato': any(m['extras']['orato'] for m in materials) and not K['kleisto'],
              'primitives_orofoi': prim_orofoi, 'bbox': bbox, 'pigi': X['eggrafo'] + ' ' + X['xronos']}
    if K['stroma']:
        extras['stroma'] = K['stroma']
    raw = os.path.join(out, '_raw_montelo_3d_%s.glb' % eidos)
    write_glb(raw, eidos, prims, materials, feats, extras, onoma=K['eidos'], sympiesi=S['MESHOPT_SYMPIESI'])
    final = os.path.join(out, 'montelo_3d_%s.glb' % eidos)
    if gt and not (S['MESHOPT_SYMPIESI'] and meshopt_kodikopoiisi()):   # 1.7: όχι κβάντιση πάνω στη χωρίς απώλειες
        r = subprocess.run(gt.split() + ['meshopt', raw, final, '--level', 'medium'], capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit('gltf-transform: ' + r.stderr[-2000:])
        os.remove(raw)
    else:
        shutil.move(raw, final)
    data = open(final, 'rb').read()
    sha = hashlib.sha256(data).hexdigest()
    with open(os.path.join(out, 'montelo_3d_%s.js' % eidos), 'w', encoding='ascii') as f:
        f.write('/* montelo_3d_%s: GLB (glTF 2.0) base64 - internal only, never on a public page */\n' % eidos)
        f.write('ELEGXOI3D.%s(%s,"%s");\n' % (K['js'], json.dumps(sha), base64.b64encode(data).decode('ascii')))
    nt = sum(len(p_[2]) for p_ in prims)
    per = {}
    for f_ in feats:
        per[f_['f']] = per.get(f_['f'], 0) + 1
    rep.append(('χώροι (IfcSpace)' if eidos == 'xoroi' else 'στρώση «%s» (IfcSpace)' % K['stroma']) + ': %d σε %d ακίνητα · layers %s · ορατοί από προεπιλογή: %s · όροφοι %s · τρίγωνα %d · '
               'φορά διορθώθηκε %d · GLB %.1f KB'
               % (len(feats), len(set(f_['zoni'] for f_ in feats if f_['zoni_eidos'] == 'ΑΚΙΝΗΤΟ')), ', '.join(lys), extras['orato'],
                  ', '.join('%s:%d' % kv for kv in per.items()), nt, flip, len(data) / 1024))
    ei = {'arxeio': 'montelo_3d_%s.glb' % eidos, 'js': 'montelo_3d_%s.js' % eidos, 'layers': {ly: hexcol(X['layers'][ly]['col']) for ly in lys},
            'diafaneia': {ly: X['layers'][ly]['diafaneia'] for ly in lys}, 'orato': extras['orato'],
            'plithos': len(feats), 'akinita': len(set(f_['zoni'] for f_ in feats if f_['zoni_eidos'] == 'ΑΚΙΝΗΤΟ')), 'ana_orofo': per,
            'primitives_orofoi': prim_orofoi, 'trigwna': nt, 'bbox': [round(v, 3) for v in bbox], 'bytes': len(data), 'sha256': sha}
    if K['stroma']:
        ei['stroma'] = K['stroma']
    return ei


def omades_ogkon(groups, tol):
    """3D-ΚΟΥΦ-03 (#212): (διαδρομή ομάδας, κομμάτι) ανά όγκο. Τα κομμάτια της ίδιας διαδρομής κρατούν την ίδια
    διαδρομή (άρα ίδια 'n', 'p', 'kod'): ο κωδικός είναι του τύπου κουφώματος στο C4D, όπως στην πηγή· κάθε όγκος
    ξεχωρίζει από τα δικά του 'k' (και 'gid')."""
    return [(gp, c) for gp, os0 in groups.items() for c in synektika_kommatia(os0, tol)]


def synektika_kommatia(os_, tol):
    """3D-ΚΟΥΦ-03 (#212): ίδια διαδρομή ≠ ίδιο κούφωμα (πολλά κουφώματα με το ίδιο όνομα). Σπάει την ομάδα σε
    συνεκτικά κομμάτια (bbox που ακουμπούν ή τέμνονται, με ανοχή `tol` εκ.)· ένας όγκος ανά κομμάτι = ανά ρολό."""
    par = list(range(len(os_)))

    def riza(x):
        while par[x] != x:
            par[x] = par[par[x]]; x = par[x]
        return x
    for i in range(len(os_)):
        for j in range(i + 1, len(os_)):
            a_, b_ = os_[i]['bb'], os_[j]['bb']
            if all(a_[k] <= b_[k + 3] + tol and b_[k] <= a_[k + 3] + tol for k in range(3)):
                par[riza(i)] = riza(j)
    kom = {}
    for i, o_ in enumerate(os_):
        kom.setdefault(riza(i), []).append(o_)
    return sorted(kom.values(), key=lambda c: min(x['bb'][0] for x in c))


def main():
    S = SETTINGS
    args = sys.argv[1:]
    gt = None
    if '--gltf-transform' in args:
        i = args.index('--gltf-transform'); gt = args[i + 1]; del args[i:i + 2]
    src, out = args[0], args[1]
    os.makedirs(out, exist_ok=True)
    M = json.load(open(os.path.join(src, 'montelo_3d.json'), encoding='utf-8'))
    B = open(os.path.join(src, 'montelo_3d.bin'), 'rb').read()
    layers, mats = M['layers'], M['mats']
    rep = ['MONTELO 3D → GLB · πηγή: %s %s · αλλαγές πριν από την εξαγωγή: %s' % (M['eggrafo'], M['xronos'], M['allages_prin'])]

    def seg(s):
        off, npt, ioff, nt = s[0], s[1], s[2], s[3]
        P = np.frombuffer(B, dtype='<f4', count=npt * 3, offset=off).reshape(-1, 3)
        I = np.frombuffer(B, dtype='<u4', count=nt * 3, offset=ioff).reshape(-1, 3)
        return P, I

    # 1. στοιχεία → (όροφος, layer, υλικό, P, I, πληροφορίες)
    items = []           # (floor, ly, mat, P, I, info)
    groups = {}          # BOX_GROUP: διαδρομή ομάδας → [στοιχεία]
    cnt = {'drop': 0, 'drop_tris': 0, 'box_glass': 0, 'box_group': 0, 'simpl': 0, 'sloppy': 0}
    tris_in = 0
    kouti = {}           # γονική διαδρομή → bbox των ΚΟΥΤΙ_* (cm, C4D)
    for o in M['objs']:
        if o['n'].startswith(S['KOUTI']):
            kouti.setdefault(o['p'].rsplit('/', 1)[0], []).append(o['bb'])
    tol = S['KOUTI_TOL_CM']
    cnt['krymmeno'] = 0

    def mesa_se_kouti(o):
        if o['n'].startswith(S['KOUTI']):
            return False
        b = o['bb']
        for kb in kouti.get(o['p'].rsplit('/', 1)[0], []):
            if all(b[i] >= kb[i] - tol for i in range(3)) and all(b[i] <= kb[i] + tol for i in range(3, 6)):
                return True
        return False

    for o in M['objs']:
        tris_in += o['nt']
        n = o['n']
        if any(n.startswith(d) for d in S['DROP']):
            cnt['drop'] += 1; cnt['drop_tris'] += o['nt']
            continue
        if mesa_se_kouti(o):
            cnt['krymmeno'] += 1; cnt['drop_tris'] += o['nt']
            continue
        parts = o['p'].split('/')
        gi = next((i for i, p in enumerate(parts[:-1]) if p in S['BOX_GROUP']), None)
        if gi is not None:
            groups.setdefault('/'.join(parts[:gi + 1]), []).append(o)
            continue
        info = {'n': n, 'p': o['p'], 'ly': o['ly'], 'kod': kodikos(o), 'mat': o['mat'], 'ud': o['ud'], 'k': o['k']}
        if o.get('gid'):                     # 1.1 (C-07): ταυτότητα IFC (ISO 16739-1 GlobalId) — κλειδί για BCF / σύγκριση
            info['gid'] = o['gid']
        fk = orofos_key(o, S)
        kouf = o['ly'] in S['KOUF_LAYERS'] or any(S['KOUF_OMADA'].match(x) for x in parts[:-1])   # 1.5 (#214)
        orio = S['APOKLISI_KOUF_CM'] if kouf else S['APOKLISI_KELYFOS_CM']
        yal = o.get('yal')
        if yal:                              # 1.10: χωριστά τζάμια και αποστάτης, ένα feature
            info['fylla'] = yal['fylla']
            for i, (s, tz) in enumerate(zip(o['seg'], yal['tzami'])):
                P, I = seg(s)
                P, I = compact(*weld(P, I, S['WELD_CM']))
                meros = {'fylla': yal['fylla'] if tz else 0, 'proto': i == 0}
                items.append((fk, o['ly'], S['GLASS_MAT'] if tz else s[4], P, I, dict(info, _meros=meros)))
            cnt['yal'] = cnt.get('yal', 0) + 1
            continue
        if any(n.startswith(b) for b in S['BOX_GLASS']):
            P, I = box(o['bb'])
            info['apl'] = 'όγκος τζαμιού (§77.4)'
            items.append((fk, o['ly'], S['GLASS_MAT'], P, I, info)); cnt['box_glass'] += 1
            continue
        by_mat = {}
        for s in o['seg']:
            by_mat.setdefault(s[4] or o['mat'] or '-', []).append(s)
        for mname, ss in by_mat.items():
            Ps, Is, nn = [], [], 0
            for s in ss:
                P, I = seg(s); Ps.append(P); Is.append(I + nn); nn += len(P)
            P, I = weld(np.vstack(Ps), np.vstack(Is), S['WELD_CM'])
            if len(I) == 0:
                continue
            t0 = len(I)
            I_orig = I
            I = aplopoiisi(P, I, S, cnt, orio, kouf, o['ly'] in S['SLOPPY_LAYERS'])
            P_orig, nkout = P, 0
            P, I = compact(P, I)
            if t0 >= 12 and len(I) < 12:          # λιγότερα από έναν όγκο (π.χ. οδηγός ρολού) → ο όγκος του (§77.4)
                P, I, nkout = koutia(P, P_orig, I_orig, S)  # 1.4 (#467): ένα κουτί ανά συνεκτικό κομμάτι
            inf = dict(info)
            if nkout > 1:
                inf['koutia'] = nkout                 # 1.4: πόσα κουτιά (ένα ανά κομμάτι) — και για τη φορά (orient)
            if len(I) < t0:
                inf['apl'] = 'απλοποίηση %d → %d τρίγωνα' % (t0, len(I))
            items.append((fk, o['ly'], mname, P, I, inf))
    omades = omades_ogkon(groups, S.get('GROUP_TOL_CM', 1.0))
    for gp, os_ in omades:
        bb = [min(o['bb'][i] for o in os_) for i in range(3)] + [max(o['bb'][i] for o in os_) for i in range(3, 6)]
        o = os_[0]
        P, I = box(bb)
        info = {'n': gp.split('/')[-1], 'p': gp, 'ly': o['ly'], 'kod': kodikos({'ud': {}, 'p': gp}), 'mat': o['mat'],
                'ud': {}, 'k': [x['k'] for x in os_], 'apl': '%d φυλλαράκια → ένας όγκος (§77.4)' % len(os_)}
        if any(x.get('gid') for x in os_):   # 1.1: ένας όγκος από πολλά στοιχεία → όλα τα GlobalId, με τη σειρά του 'k'
            info['gid'] = [x.get('gid') for x in os_]
        items.append((orofos_key(o, S), o['ly'], o['mat'] or '-', P, I, info)); cnt['box_group'] += 1

    # φορά τριγώνων: το C4D είναι αριστερόστροφο, το glTF δεξιόστροφο (z → −z) → αντιστροφή a,b,c → a,c,b.
    # Κάθε κλειστό στερεό ελέγχεται με τον προσημασμένο όγκο: αρνητικός = κάθετα προς τα μέσα στο C4D → διορθώνεται εδώ,
    # ώστε στην τομή οι πίσω όψεις να δείχνουν το «γέμισμα» της τομής (ISO 128-50 / poché) σωστά.
    cnt['fora'] = 0

    def orient(Q, I, koutia=0):
        """→ (τρίγωνα με κάθετα προς τα έξω, κλειστό στερεό;). Ανοιχτά κελύφη (όγκος ≈ 0) δεν έχουν «μέσα».
        1.4: στοιχείο από πολλά κουτιά (ένα ανά κομμάτι, ίδια φορά όλα) → κρίνεται από το πρώτο κουτί· αλλιώς ο όγκος
        τους διαιρεμένος με το bbox ΟΛΟΥ του στοιχείου βγαίνει ≈ 0 και το στοιχείο θα έπαιρνε το «ανοιχτό» υλικό. Το κουτί
        μετατοπίζεται στη δική του αρχή (float64): ένα κουτί λίγων mm σε συντεταγμένες δεκάδων m χάνει το πρόσημο σε float32."""
        Isw = I[:, [0, 2, 1]]
        if koutia > 1:
            Qr = Q[:8].astype(np.float64); Qr, Ir = Qr - Qr.min(0), Isw[:12]
        else:
            Qr, Ir = Q, Isw
        ext = Qr.max(0) - Qr.min(0)
        bv = float(np.prod(np.maximum(ext, 1e-4)))
        r = signed_volume(Qr, Ir) / bv
        if r < -0.05:
            cnt['fora'] += 1
            return np.ascontiguousarray(I), True
        return np.ascontiguousarray(Isw), r > 0.05

    # 2. υλικά glTF = (layer, υλικό)
    mat_index, materials = {}, []

    def orient_somatos(Q, I):
        """1.10: σώμα υαλοπίνακα. Κρίνεται από την τοπολογία του: ένα λεπτό πλαίσιο έχει μικρό όγκο ως προς το κουτί του."""
        Isw = np.ascontiguousarray(I[:, [0, 2, 1]])
        if not kleisto_kelyfos(I):
            return Isw, False
        if signed_volume(Q.astype(np.float64) - Q.min(0), Isw) < 0:
            cnt['fora'] += 1
            return np.ascontiguousarray(I), True
        return Isw, True

    def material(ly, mname, kleisto, fylla=0):
        key = (ly, mname, kleisto, fylla) if fylla > 1 else (ly, mname, kleisto)
        if key in mat_index:
            return mat_index[key]
        lc = (layers.get(ly) or {}).get('col') or [0.7, 0.7, 0.7]
        md = mats.get(mname) or {}
        mc = md.get('col') or lc
        glass = mname == S['GLASS_MAT'] or (md.get('ut') == 1 and (md.get('tbr') or 0) > 0.5)
        m = {'name': ly + '|' + mname + ('' if kleisto else '|ανοιχτό'),
             'pbrMetallicRoughness': {'baseColorFactor': [lc[0], lc[1], lc[2], 0.35 if glass else 1.0],
                                      'metallicFactor': 0.0, 'roughnessFactor': 0.9},
             'doubleSided': True,
             'extras': {'layer': ly, 'yliko': mname, 'layer_rgb': hexcol(lc), 'yliko_rgb': hexcol(mc), 'tzami': glass,
                        'kleisto': bool(kleisto) and not glass}}
        if glass:
            m['alphaMode'] = 'BLEND'
        if fylla > 1:
            m['name'] += '|φύλλα %d' % fylla
            m['pbrMetallicRoughness']['baseColorFactor'][3] = round(1 - (1 - 0.35) ** (1.0 / fylla), 4)
            m['extras']['fylla'] = fylla
        materials.append(m)
        mat_index[key] = len(materials) - 1
        return mat_index[key]

    # 3. ανά όροφο
    floors = sorted(set(it[0] for it in items), key=lambda k: (k == 'st', int(k) if k.isdigit() else 99))
    index = {'v': 1, 'pigi': {'eggrafo': M['eggrafo'], 'xronos': M['xronos'], 'allages_prin': M['allages_prin']},
             'monades': 'm, συντεταγμένες σελίδας (κάτοψη x, y → glTF x, −z)', 'tx': S['TX'],
             'orofoi': [], 'layers': {k: hexcol(v.get('col') or [0.7] * 3) for k, v in layers.items()}}
    kouf_tris = {}
    tris_out = 0
    for fk in floors:
        fits = [it for it in items if it[0] == fk]
        feats, prim_data = [], {}
        for (_, ly, mname, P, I, info) in fits:
            Q = to_page(P, S)
            bbp = [float(x) for x in np.concatenate([Q.min(0), Q.max(0)])]
            info = dict(info); info['bb'] = [round(x, 3) for x in bbp]; info['t'] = int(len(I))
            meros = info.pop('_meros', None)
            if meros and not meros['proto']:            # 1.10: επόμενο σώμα του ίδιου υαλοπίνακα → ίδιο feature
                ft = feats[-1]
                ft['bb'] = [min(a, b) for a, b in zip(ft['bb'][:3], info['bb'][:3])] + [max(a, b) for a, b in zip(ft['bb'][3:], info['bb'][3:])]
                ft['t'] += info['t']
            else:
                feats.append(info)
            fid = len(feats) - 1
            Io, kl = orient_somatos(Q, I) if meros else orient(Q, I, info.get('koutia', 0))
            mi = material(ly, mname, kl, meros['fylla'] if meros else 0)
            prim_data.setdefault(mi, []).append((Q, Io, fid))
            # όριο §77.11 ανά συναρμολόγημα κουφώματος (όριο × αριθμός τελάρων του συναρμολογήματος)
            for part in info['p'].split('/'):
                if S['KOUF_OMADA'].match(part):
                    kt = kouf_tris.setdefault((fk, part), [0, 0])
                    kt[0] += len(I)
                    if info['n'].startswith('ΤΕΛΑΡΟ'):
                        kt[1] += 1
                    break
        prims = []
        for mi, lst in sorted(prim_data.items()):
            Ps, Is, Fs, nn = [], [], [], 0
            for Q, I, fid in lst:
                Ps.append(Q); Is.append(I + nn); Fs.append(np.full(len(Q), fid, np.uint16)); nn += len(Q)
            prims.append((mi, np.vstack(Ps), np.vstack(Is), np.concatenate(Fs)))
        nt = sum(len(p[2]) for p in prims)
        tris_out += nt
        if fk.isdigit():
            L = S['L_OFS'] + int(fk) * S['L_STEP']
            lev = {'L': L / 100.0, 'FFL': (L + S['FFL']) / 100.0, 'tomi': (L + S['TOMI']) / 100.0}
        else:
            lev = {}
        allb = np.array([f['bb'] for f in feats])
        bbox = [float(allb[:, i].min()) for i in range(3)] + [float(allb[:, i].max()) for i in range(3, 6)]
        extras = {'orofos': fk, 'stathmes': lev, 'bbox': bbox, 'pigi': M['eggrafo'] + ' ' + M['xronos']}
        raw = os.path.join(out, '_raw_montelo_3d_%s.glb' % fk)
        write_glb(raw, fk, prims, materials, feats, extras, sympiesi=S['MESHOPT_SYMPIESI'])
        final = os.path.join(out, 'montelo_3d_%s.glb' % fk)
        if gt and not (S['MESHOPT_SYMPIESI'] and meshopt_kodikopoiisi()):   # 1.7: όχι κβάντιση πάνω στη χωρίς απώλειες
            r = subprocess.run(gt.split() + ['meshopt', raw, final, '--level', 'medium'], capture_output=True, text=True)
            if r.returncode != 0:
                raise SystemExit('gltf-transform: ' + r.stderr[-2000:])
            os.remove(raw)
        else:
            shutil.move(raw, final)
        data = open(final, 'rb').read()
        sha = hashlib.sha256(data).hexdigest()
        with open(os.path.join(out, 'montelo_3d_%s.js' % fk), 'w', encoding='ascii') as f:
            f.write('/* montelo_3d_%s: GLB (glTF 2.0) base64 - internal only, never on a public page */\n' % fk)
            f.write('ELEGXOI3D.orofos(%s,%s,"%s");\n' % (json.dumps(fk), json.dumps(sha), base64.b64encode(data).decode('ascii')))
        index['orofoi'].append({'id': fk, 'onoma': ('Ισόγειο' if fk == '0' else ('Στέγη' if fk == 'st' else '%sος όροφος' % fk)),
                                'stathmes': lev, 'bbox': [round(x, 3) for x in bbox], 'stoixeia': len(feats), 'trigwna': nt,
                                'bytes': len(data), 'sha256': sha})
        rep.append('όροφος %-2s: στοιχεία %4d, τρίγωνα %7d, primitives %2d, GLB %6.0f KB' % (fk, len(feats), nt, len(prims), len(data) / 1024))
    index['materials'] = [{'name': m['name'], 'layer': m['extras']['layer'], 'yliko': m['extras']['yliko'],
                           'layer_rgb': m['extras']['layer_rgb'], 'yliko_rgb': m['extras']['yliko_rgb'], 'tzami': m['extras']['tzami'],
                           'kleisto': m['extras']['kleisto'], **({'fylla': m['extras']['fylla']} if 'fylla' in m['extras'] else {})}
                          for m in materials]
    xi = xoroi_glb(src, out, gt, S, rep)
    if xi is not None:
        index['xoroi'] = xi
    di = xoroi_glb(src, out, gt, S, rep, eidos='domatia')        # 1.3 (bim#315): στρώση «Δωμάτια»
    if di is not None:
        index['domatia'] = di
    with open(os.path.join(out, 'montelo_3d_index.json'), 'w', encoding='utf-8') as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    with open(os.path.join(out, 'montelo_3d_index.js'), 'w', encoding='utf-8') as f:
        f.write('ELEGXOI3D.index(' + json.dumps(index, ensure_ascii=False) + ');\n')
    over = sorted([(v[0], max(1, v[1]), k) for k, v in kouf_tris.items() if v[0] > S['KOUF_ORIO'] * max(1, v[1])], reverse=True)
    rep.append('τρίγωνα: είσοδος %d → έξοδος %d (%.1f %%)' % (tris_in, tris_out, 100.0 * tris_out / max(1, tris_in)))
    rep.append('1.7 (#105) συμπίεση GLB: %s · sloppy απλοποίηση στα layers: %s'
               % ('EXT_meshopt_compression χωρίς απώλειες' if S['MESHOPT_SYMPIESI'] and meshopt_kodikopoiisi()
                  else ('gltf-transform meshopt (κβάντιση)' if gt else 'καμία'), ', '.join(S['SLOPPY_LAYERS']) or 'κανένα'))
    rep.append('1.8 (#84) κλείδωμα κορυφών ακμών αιχμής (γωνία %.0f°): %s · πλέγματα με κλείδωμα: %d'
               % (S['GONIA_AIXMIS_MOIRES'], 'ναι' if S.get('KLEIDOMA_AIXMIS') else 'όχι', cnt.get('kleidoma', 0)))
    rep.append('φορά τριγώνων: διορθώθηκαν %d στερεά με κάθετα προς τα μέσα (από το C4D)' % cnt['fora'])
    rep.append('απλοποιήσεις κλειστών στερεών που απορρίφθηκαν (άλλαζε ο όγκος): %d' % cnt.get('apl_aporripsi', 0))
    if S['APOKLISI_ELEGXOS']:
        rep.append('1.5 (#214 ΑΠΛ-01) απόκλιση Hausdorff: όριο κουφώματα %.1f χιλ. / κέλυφος %.1f χιλ. · απορρίφθηκαν: '
                   'πρώτη δοκιμή %d, με όριο/2 ή /4 %d (δοκιμές %d), με LOCK_BORDER %d (δοκιμές %d), sloppy %d · '
                   'μέγιστη που κρατήθηκε: κουφώματα %.2f χιλ., κέλυφος %.2f χιλ.'
                   % (10 * S['APOKLISI_KOUF_CM'], 10 * S['APOKLISI_KELYFOS_CM'], cnt.get('haus_simpl', 0),
                      cnt.get('haus_mikr', 0), cnt.get('dokimi_mikr', 0), cnt.get('haus_lock', 0),
                      cnt.get('dokimi_lock', 0), cnt.get('haus_sloppy', 0),
                      10 * cnt.get('haus_max_kouf', 0.0), 10 * cnt.get('haus_max_kelyfos', 0.0)))
    rep.append('κόπηκαν: μικροεξαρτήματα §82.6 %d · κρυμμένα μέσα σε κουτί §77.1 %d · σύνολο %d τρίγωνα · όγκοι τζαμιών %d · '
               'ρολά ως ένας όγκος %d · απλοποιήσεις (0,5 εκ.) %d · προφίλ κουφωμάτων (%.1f εκ.) %d'
               % (cnt['drop'], cnt['krymmeno'], cnt['drop_tris'], cnt['box_glass'], cnt['box_group'], cnt['simpl'],
                  S['SLOPPY_ERR_CM'], cnt['sloppy']))
    if cnt.get('yal'):
        rep.append('1.10 υαλοπίνακες με χωριστά τζάμια: %d' % cnt['yal'])
    per_t = [v[0] / max(1, v[1]) for v in kouf_tris.values()]
    rep.append('κουφώματα (συναρμολογήματα): %d · τρίγωνα ανά τελάρο: μέσος όρος %.0f, μέγιστο %.0f · πάνω από το όριο §77.11 (%d ανά τελάρο): %d'
               % (len(kouf_tris), np.mean(per_t) if per_t else 0, max(per_t) if per_t else 0, S['KOUF_ORIO'], len(over)))
    for v, nt_, k in over[:15]:
        rep.append('   %s %s: %d τρίγωνα, %d τελάρα' % (k[0], k[1], v, nt_))
    open(os.path.join(out, 'montelo_3d_anafora.txt'), 'w', encoding='utf-8').write('\n'.join(rep) + '\n')
    print('\n'.join(rep))


if __name__ == '__main__':
    main()
