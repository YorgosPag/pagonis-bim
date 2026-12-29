#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ifc_se_montelo3d.py — C-06 (εγχ. §85, Κ-085 · Κ-093 / Κ-096): το 3D της σελίδας από το IFC (μοντέλο εργασίας).

Προσαρμογέας, όχι νέο script GLB: γράφει από το IFC τα `montelo_3d.json / .bin` στην ΙΔΙΑ μορφή με το
`scripts\\eksagwgi_3d_c4d.py` (v 1), ώστε το `scripts\\montelo_3d_glb.py` να τρέχει ΧΩΡΙΣ καμία αλλαγή.
Ίδια λογική με το C-04 (`ifc_se_nok_eisodoi.py`): αλλάζει μόνο η πηγή.

Από πού έρχεται κάθε πεδίο (πρώτα το εγγενές του IFC, μετά τα σύνολα ιδιοτήτων PGH_*):
  γεωμετρία   IfcTriangulatedFaceSet του Body, μέσω IfcLocalPlacement → συντεταγμένες C4D (εκ.):
              X = x/10 + 4817,6 · Y = z/10 · Z = y/10 + 3677,4 (x, y, z του IFC σε χιλ.) · φορά τριγώνων όπως στο C4D
  υλικό       IfcRelAssociatesMaterial (IfcMaterial) · χρώμα / διαφάνεια από το IfcSurfaceStyle του στοιχείου,
              αλλιώς του υλικού · υφή από PGH_Υλικό
  layer       IfcPresentationLayerAssignment (αν υπάρχει) → αλλιώς PGH_C4D.Layer_C4D· χρώματα layer: πρώτα από
              IfcPresentationLayerWithStyle, αλλιώς ο πίνακας LAYERS (= ο πίνακας layers του C4D, παγωμένος 16/12/2026 20:07)
  όνομα       PGH_C4D.Όνομα_C4D → αλλιώς Name · διαδρομή PGH_C4D.Διαδρομή_C4D → αλλιώς <όροφος>/<κλάση>/<Name>
  όροφος      από τη διαδρομή (όπως το C4D) → αλλιώς από το IfcBuildingStorey του στοιχείου (IfcRelContainedInSpatialStructure)
  User Data   PGH_Στοιχείο · αύξων PGH_C4D.Αύξων_εξαγωγής (νέα στοιχεία: μετά τον μεγαλύτερο)

Χρήση:  python3 ifc_se_montelo3d.py <μοντέλο.ifc> <φάκελος εξόδου> [--anatheorisi P01]
Γράφει: montelo_3d.json · montelo_3d.bin · ifc_se_montelo3d_anafora.txt  (το IFC μόνο διαβάζεται)
        + montelo_3d_xoroi.json (1.1): οι χώροι IfcSpace (ακίνητα) ΧΩΡΙΣΤΑ — τα montelo_3d.json / .bin δεν τους περιέχουν,
          ώστε οι όροφοι του GLB να μένουν ίδιοι· το montelo_3d_glb.py (1.2) τους γράφει σε δικό τους κρυφό GLB.
        + montelo_3d_domatia.json (1.2): τα δωμάτια (IfcSpace με ObjectType «ΔΩΜΑΤΙΟ», DOM-01/02) ΧΩΡΙΣΤΑ από τα
          ακίνητα — το montelo_3d_xoroi.json μένει ίδιο· το montelo_3d_glb.py (1.3) τα γράφει στη στρώση «Δωμάτια».
          Γεωμετρία χώρων: IfcTriangulatedFaceSet όπως πριν, ΚΑΙ IfcExtrudedAreaSolid (SweptSolid) μέσω ifcopenshell.geom
          (bim#315 σημ. 4: τα 136 δωμάτια του v17 είναι extrusions και ως το 1.1 έμεναν «χωρίς τρίγωνα»).
        1.3 (bim#335): οι οπές (IfcFeatureElementSubtraction) δεν γράφονται ως αντικείμενα· αφαιρούνται από τη
          γεωμετρία του φορέα τους (IfcRelVoidsElement) με το ifcopenshell.geom.
Μετά:   python3 montelo_3d_glb.py <φάκελος εξόδου> <φάκελος GLB> [--gltf-transform …]   (χωρίς αλλαγή)

Βάση: ISO 16739-1:2024 (IFC 4.3 ADD2) · ISO 19650-1 / -2 (ένα μοντέλο εργασίας, παράγωγα από αυτό) · ISO/IEC 12113:2022 (glTF).
"""
import hashlib
import json
import os
import re
import sys
import time
from array import array
from collections import Counter

import numpy as np
import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
from ifcopenshell.util.placement import get_mappeditem_transformation

EKDOSI = '1.4 (29/12/2026)'
# Ιστορικό αλλαγών:
#   1.0          C-06: στοιχεία IfcElement (IfcTriangulatedFaceSet) → montelo_3d.json / .bin
#   1.1          + χώροι IfcSpace → montelo_3d_xoroi.json (C-07, σημ. 18)
#   1.2          + δωμάτια → montelo_3d_domatia.json · χώροι και από IfcExtrudedAreaSolid (bim#315 σημ. 4)
#   1.3 23/12    ΟΠΗ-GLB-01 (bim#335): τα IfcFeatureElementSubtraction (IfcOpeningElement κ.λπ.) ΔΕΝ γίνονται αντικείμενα·
#                ο φορέας με οπές (IfcRelVoidsElement) βγαίνει από το ifcopenshell.geom με ενεργή αφαίρεση οπών
#                (ISO 16739-1, IfcRelVoidsElement)· έλεγχος λογικότητας (όρια, εμβαδό)· αποτυχία ή απόρριψη →
#                γεωμετρία χωρίς τρύπα + ΠΡΟΣΟΧΗ στην αναφορά (τα πλέγματα του C4D δεν είναι πάντα κλειστά στερεά).
#                Τα δωμάτια / χώροι της 1.2 μένουν ως έχουν.
#   1.4 29/12    Υαλοπίνακας με χωριστά τζάμια: όταν τα διαφανή σώματα είναι δύο ή περισσότερα και όσα δηλώνει το μοντέλο
#                (IDIOTITES_FYLLON), κάθε τζάμι και κάθε αποστάτης γράφεται ως δικό του seg με το υλικό του, σε ένα
#                αντικείμενο με ένα GlobalId ('yal'). Διαβάζεται και μέσα από IfcMappedItem. Κάθε άλλο στοιχείο όπως στην 1.3.
EIDOS_DOMATIO = 'ΔΩΜΑΤΙΟ'     # IfcSpace.ObjectType των δωματίων (DOM-01/02)
TX, TZ = 4817.6, 3677.4                       # ergo_kolokytha.py MODEL_TX (ίδια με c4d_se_ifc / ifc_se_nok_eisodoi)
L_OFS, L_STEP = -300.0, 300.0
OROFOI = [(0, 'ΙΣΟΓΕΙΟ'), (1, 'ΟΡΟΦΟΣ_1'), (2, 'ΟΡΟΦΟΣ_2'), (3, 'ΟΡΟΦΟΣ_3'), (4, 'ΟΡΟΦΟΣ_4'), (5, 'ΟΡΟΦΟΣ_5'), (6, 'ΟΡΟΦΟΣ_6')]
STOREY_TOP = {'00': 'ΙΣΟΓΕΙΟ', '01': 'ΟΡΟΦΟΣ_1', '02': 'ΟΡΟΦΟΣ_2', '03': 'ΟΡΟΦΟΣ_3', '04': 'ΟΡΟΦΟΣ_4',
              '05': 'ΟΡΟΦΟΣ_5', '06': 'ΟΡΟΦΟΣ_6', 'RF': 'ΣΤΕΓΗ'}
# Πίνακας layers του C4D (montelo_3d.json της εξαγωγής 16/12/2026 20:07:40, md5 f8994958…) — το C4D είναι παγωμένο από
# 17/12/2026 00:26. Ισχύει όσο το IFC δεν έχει δικά του IfcPresentationLayerWithStyle (πρόταση για το C-07).
LAYERS = {
    'ΕΞΩΣΤΕΣ': [0.902, 0.5882, 0.5882], 'ΘΕΡΜΟΠΡΟΣΟΨΗ': [0.7059, 0.8627, 0.3529], 'ΔΑΠΕΔΑ': [0.7843, 0.6667, 0.4314],
    'ΤΟΙΧΟΠΟΙΙΕΣ': [0.8627, 0.4706, 0.2353], 'ΥΔΡΟΡΡΟΕΣ': [0.1569, 0.3137, 0.6275], 'ΦΕΡΩΝ': [0.7843, 0.2353, 0.2353],
    'ΣΕΝΑΖ_ΠΡΕΚΙΑ': [0.6275, 0.3529, 0.1569], 'ΚΑΓΚΕΛΑ': [0.3529, 0.3529, 0.3529], 'ΔΙΑΚΟΣΜΗΤΙΚΑ': [0.902, 0.7843, 0.2353],
    'ΚΟΥΦΩΜΑΤΑ': [0.2353, 0.549, 0.8627], 'ΣΚΑΛΕΣ': [0.5882, 0.3922, 0.7843], 'ΦΩΤΙΣΤΙΚΑ': [1.0, 0.7843, 0.4706],
    'ΕΡΚΕΡ': [0.2353, 0.7059, 0.6275], 'ΣΤΕΓΗ': [0.4706, 0.2353, 0.1569],
}
OPOLYGON = 5100
# 1.4: πλήθος τζαμιών ενός υαλοπίνακα. Πρώτα το πρότυπο (Pset_DoorWindowGlazingType.GlassLayers, ISO 16739-1).
IDIOTITES_FYLLON = ('GlassLayers', 'GlassPaneCount')


def md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def floor_of_path(p):
    """Όπως το eksagwgi_3d_c4d.py: αριθμός ορόφου μόνο για στοιχεία κάτω από τα null ορόφων, αλλιώς None."""
    top = p.split('/')[0]
    for n, code in OROFOI:
        if top == code:
            return n
    return None


def surface_style(item):
    """IfcSurfaceStyle ενός IfcRepresentationItem (IfcStyledItem.Styles, άμεσα ή μέσω IfcPresentationStyleAssignment)."""
    for si in (getattr(item, 'StyledByItem', None) or []):
        for s in si.Styles or []:
            if s.is_a('IfcSurfaceStyle'):
                return s
            for s2 in (getattr(s, 'Styles', None) or []):
                if s2.is_a('IfcSurfaceStyle'):
                    return s2
    return None


def material_style(mat):
    for mdr in (getattr(mat, 'HasRepresentation', None) or []):
        for r in mdr.Representations or []:
            for it in r.Items or []:
                if it.is_a('IfcStyledItem'):
                    for s in it.Styles or []:
                        if s.is_a('IfcSurfaceStyle'):
                            return s
    return None


def style_rgb_tr(ss):
    for st in ss.Styles or []:
        if st.is_a('IfcSurfaceStyleShading'):
            c = st.SurfaceColour
            return [float(c.Red), float(c.Green), float(c.Blue)], float(st.Transparency or 0.0)
    return None, 0.0


def _trigona(items, M):
    """1.4: [(IfcTriangulatedFaceSet, πίνακας στο πλαίσιο του στοιχείου)] και μέσα από IfcMappedItem· None αν υπάρχει άλλο σχήμα."""
    r = []
    for it in items:
        if it.is_a('IfcMappedItem'):
            mesa = _trigona(it.MappingSource.MappedRepresentation.Items, M @ np.asarray(get_mappeditem_transformation(it), dtype=np.float64))
            if mesa is None:
                return None
            r += mesa
        elif it.is_a('IfcTriangulatedFaceSet'):
            r.append((it, M))
        else:
            return None
    return r


def yalopinakas(el):
    """1.4: τα χωριστά σώματα ενός υαλοπίνακα, πρώτα τα τζάμια: {'fylla': n, 'somata': [(faceset, πίνακας, υλικό, στυλ, τζάμι;)],
    'ektos': πόσα έμειναν έξω}. None για κάθε στοιχείο που δεν έχει δύο ή περισσότερα διαφανή σώματα· κείμενο αιτίας όταν
    έχει, αλλά δεν συμφωνούν με το πλήθος που δηλώνει το μοντέλο.
    Εκτός από τα τζάμια μένουν τα σώματα με υλικό του στοιχείου (αποστάτης). Τα υπόλοιπα (λάστιχα) είναι μικροεξαρτήματα (§82.6)."""
    if el.Representation is None or getattr(el, 'HasOpenings', None):
        return None
    reps = [r for r in el.Representation.Representations if (r.RepresentationIdentifier or '') == 'Body']
    items = [it for r in reps for it in r.Items]
    if len(items) < 2 and not any(it.is_a('IfcMappedItem') for it in items):
        return None
    tr = _trigona(items, np.eye(4))
    if tr is None or len(tr) < 2:
        return None
    styl = [(it, M, surface_style(it)) for it, M in tr]
    tzamia = [x for x in styl if x[2] is not None and style_rgb_tr(x[2])[1] > 0]
    if len(tzamia) < 2:
        return None
    ps = uel.get_psets(el)
    n = next((d[k] for k in IDIOTITES_FYLLON for d in ps.values() if d.get(k)), None)
    if n is None:
        return None
    if int(n) != len(tzamia):
        return 'δηλώνει %s τζάμια, έχει %d διαφανή σώματα' % (n, len(tzamia))
    ylika = [m.Name for m in uel.get_materials(el)]
    alla = [x for x in styl if not any(x is t for t in tzamia)]
    meta = [x for x in alla if x[2] is not None and x[2].Name in ylika]
    onoma = next((y for y in ylika if y not in [x[2].Name for x in meta]), tzamia[0][2].Name)
    return {'fylla': len(tzamia), 'ektos': len(alla) - len(meta),
            'somata': [(it, M, onoma, s, True) for it, M, s in tzamia] + [(it, M, s.Name, s, False) for it, M, s in meta]}


def layer_of(rep, items):
    """IfcPresentationLayerAssignment: πρώτα στο στοιχείο γεωμετρίας, μετά στην αναπαράσταση."""
    for obj in list(items) + [rep]:
        for la in (getattr(obj, 'LayerAssignment', None) or getattr(obj, 'LayerAssignments', None) or []):
            return la
    return None


def embado(P, I):
    """Εμβαδό επιφάνειας τριγωνικού πλέγματος (μονάδες² του P)."""
    return float(0.5 * np.linalg.norm(np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]), axis=1).sum())


def tomes_eftheias(P, I, c, ax):
    """Πόσα τρίγωνα τέμνει η ευθεία παράλληλη στον άξονα ax που περνά από το σημείο c (έλεγχος σε προβολή 2Δ)."""
    a, b = [k for k in range(3) if k != ax]
    A, B, C = P[I[:, 0]], P[I[:, 1]], P[I[:, 2]]

    def cr(U, V):
        return (V[:, a] - U[:, a]) * (c[b] - U[:, b]) - (V[:, b] - U[:, b]) * (c[a] - U[:, a])
    d1, d2, d3 = cr(A, B), cr(B, C), cr(C, A)
    mesa = ((d1 >= 0) & (d2 >= 0) & (d3 >= 0)) | ((d1 <= 0) & (d2 <= 0) & (d3 <= 0))
    ekfylismeno = np.abs((B[:, a] - A[:, a]) * (C[:, b] - A[:, b]) - (B[:, b] - A[:, b]) * (C[:, a] - A[:, a])) < 1e-6
    return int((mesa & ~ekfylismeno).sum())


def afairesi_opon(gset, el, P0, I0, ops, sc):
    """1.3 (bim#335): γεωμετρία του φορέα με αφαιρεμένες τις οπές του (ifcopenshell.geom, OpenCascade).
    P0 / I0: η γεωμετρία χωρίς αφαίρεση (χιλ., φορά C4D). Επιστρέφει (P, I) ή κείμενο αιτίας απόρριψης.
    Έλεγχος λογικότητας: τα πλέγματα του C4D δεν είναι πάντα κλειστά στερεά και η αφαίρεση σε τέτοιο πλέγμα
    μπορεί να βγάλει γεωμετρία έξω από τον φορέα ή να σβήσει κομμάτια του. Γίνεται δεκτή μόνο αν (α) τα όρια
    μένουν μέσα στα αρχικά (±1 χιλ.), (β) το εμβαδό επιφάνειας αλλάζει το πολύ όσο η επιφάνεια των οπών (+1 %) και
    (γ) η ευθεία από το κέντρο κάθε οπής, κατά το πάχος του φορέα, δεν τέμνει περισσότερα τρίγωνα απ' ό,τι πριν.
    Ο όγκος ΔΕΝ είναι κριτήριο: σε ανοιχτό ή ασυνεπώς προσανατολισμένο πλέγμα δεν ορίζεται."""
    try:
        g = ifcopenshell.geom.create_shape(gset, el).geometry
    except Exception as e:
        return 'σφάλμα ifcopenshell: %s' % e
    P = np.asarray(g.verts, dtype=np.float64).reshape(-1, 3) * 1000.0
    I = np.asarray(g.faces, dtype=np.int64).reshape(-1, 3)[:, [0, 2, 1]]
    if not len(I):
        return 'κενό αποτέλεσμα'
    if np.any(P.min(0) < P0.min(0) - 1.0) or np.any(P.max(0) > P0.max(0) + 1.0):
        return 'όρια έξω από τον φορέα κατά %.0f χιλ.' % max(float((P0.min(0) - P.min(0)).max()), float((P.max(0) - P0.max(0)).max()))
    ao = 0.0
    ax = int(np.argmin(P0.max(0) - P0.min(0)))          # διεύθυνση διέλευσης = το πάχος του φορέα (πλάκα: z, τοίχος: οριζόντια)
    for o in ops:
        if o.Representation is None:
            continue
        M = upl.get_local_placement(o.ObjectPlacement)
        Qs = []
        for r in o.Representation.Representations:
            if (r.RepresentationIdentifier or '') != 'Body':
                continue
            for it in r.Items:
                if it.is_a('IfcTriangulatedFaceSet'):
                    Q = np.asarray(it.Coordinates.CoordList, dtype=np.float64)
                    Q = (np.c_[Q, np.ones(len(Q))] @ M.T)[:, :3] * sc
                    ao += embado(Q, np.asarray(it.CoordIndex, dtype=np.int64) - 1)
                    Qs.append(Q)
        if Qs:                                           # (γ) η τομή δεν κλείνει τρύπα: ευθεία από το κέντρο της οπής
            Q = np.vstack(Qs)
            c = (Q.min(0) + Q.max(0)) / 2.0
            if tomes_eftheias(P, I, c, ax) > tomes_eftheias(P0, I0, c, ax):
                return 'η τομή γεμίζει την οπή %s' % o.GlobalId
    da = embado(P, I) - embado(P0, I0)
    if ao > 0 and abs(da) > ao * 1.01 + 1.0:
        return 'μεταβολή εμβαδού %.3f μ² ενώ οι οπές έχουν %.3f μ²' % (da / 1e6, ao / 1e6)
    return P, I


def main():
    args = sys.argv[1:]
    rev = None
    if '--anatheorisi' in args:
        i = args.index('--anatheorisi')
        rev = args[i + 1]
        del args[i:i + 2]
    src, out = args[0], args[1]
    t0 = time.time()
    os.makedirs(out, exist_ok=True)
    f = ifcopenshell.open(src)
    sc = uun.calculate_unit_scale(f) * 1000.0              # μονάδες αρχείου → χιλ.
    fn = f.header.file_name
    ts = str(fn.time_stamp).replace('T', ' ')[:19]
    rep = ['IFC → MONTELO_3D (ifc_se_montelo3d.py %s) %s' % (EKDOSI, time.strftime('%Y-%m-%d %H:%M:%S')),
           'πηγή: %s%s · md5 %s · σχήμα %s · χρόνος αρχείου %s · κλίμακα μονάδων → χιλ. %g'
           % (os.path.basename(src), (' ' + rev) if rev else '', md5(src), getattr(f, 'schema_identifier', f.schema), ts, sc)]

    # όροφοι IFC: έλεγχος σταθμών (L = L_OFS + n·L_STEP) και χάρτης ορόφου → top του C4D
    st_code = {}
    for st in f.by_type('IfcBuildingStorey'):
        st_code[st.id()] = st.Name
        m = re.match(r'^0(\d)$', st.Name or '')
        if m:
            n = int(m.group(1))
            z = (L_OFS + n * L_STEP) * 10.0
            if abs(float(st.Elevation or 0.0) * sc - z) > 0.5:
                rep.append('ΠΡΟΣΟΧΗ: στάθμη ορόφου %s = %.1f χιλ., αναμενόταν %.1f' % (st.Name, float(st.Elevation) * sc, z))

    def storey_of(el):
        c = uel.get_container(el)
        x = el
        while c is None:
            x = uel.get_aggregate(x)
            if x is None:
                return None
            c = uel.get_container(x)
        return c

    mats, layers_used = {}, {}
    cnt = Counter()
    objs, newk = [], []
    fb = open(os.path.join(out, 'montelo_3d.bin'), 'wb')
    # ifcopenshell.geom: παγκόσμιες συντεταγμένες (μ) και ΕΝΕΡΓΗ αφαίρεση οπών (1.3, ρητά — είναι και η προεπιλογή)
    gset = ifcopenshell.geom.settings()
    gset.set('use-world-coords', True)
    gset.set('disable-opening-subtractions', False)
    for el in f.by_type('IfcElement'):
        if el.is_a('IfcFeatureElementSubtraction'):    # 1.3 (bim#335): οπή = αφαίρεση από τον φορέα, ποτέ αντικείμενο
            cnt['afairesi_' + el.is_a()] += 1
            continue
        R = el.Representation
        if R is None:
            continue
        reps = [r for r in R.Representations if (r.RepresentationIdentifier or '') == 'Body']
        yal = yalopinakas(el)                            # 1.4: χωριστά τζάμια
        if isinstance(yal, str):
            rep.append('ΠΡΟΣΟΧΗ: υαλοπίνακας %s «%s»: %s — μένει ένα σώμα' % (el.GlobalId, el.Name, yal))
            yal = None
        fs = [(r, it) for r in reps for it in r.Items if yal or it.is_a('IfcTriangulatedFaceSet')]
        if not fs:
            if any(it for r in reps for it in r.Items):
                cnt['body_xwris_trigwna'] += 1           # άλλη γεωμετρία (π.χ. extrusion) — δεν υπάρχει στο P01
            continue
        pc = uel.get_pset(el, 'PGH_C4D') or {}
        ud = {k: v for k, v in (uel.get_pset(el, 'PGH_Στοιχείο') or {}).items() if k != 'id'}
        M = upl.get_local_placement(el.ObjectPlacement)
        # υλικό: IfcRelAssociatesMaterial → όνομα· έλεγχος με το στυλ της γεωμετρίας και το PGH_C4D.Υλικό_C4D
        mt = uel.get_material(el, should_skip_usage=True)
        mname = mt.Name if (mt is not None and mt.is_a('IfcMaterial')) else (pc.get('Υλικό_C4D') or '-')
        ss_item = surface_style(fs[0][1])
        if yal:
            mname, ss_item = yal['somata'][0][2], yal['somata'][0][3]
        if pc.get('Υλικό_C4D') and pc['Υλικό_C4D'] != mname:
            cnt['yliko_pset_diaferei'] += 1
        if ss_item is not None and ss_item.Name != mname:
            cnt['yliko_styl_diaferei'] += 1
        for _, _, y, s, _ in (yal['somata'] if yal else []):
            if y != mname and y not in mats:             # 1.4: το υλικό του αποστάτη
                rgb, tr = style_rgb_tr(s)
                mats[y] = {'ty': 'IFC', 'uc': 1, 'col': [round(c, 4) for c in rgb] if rgb else [0.7, 0.7, 0.7], 'br': 1.0,
                           'ut': 1 if tr > 0 else 0, 'tcol': [1.0, 1.0, 1.0], 'tbr': round(tr, 4), 'ua': 0, 'csh': None}
        if mname not in mats:
            ss = ss_item or (material_style(mt) if mt is not None else None)
            rgb, tr = style_rgb_tr(ss) if ss is not None else (None, 0.0)
            d = {'ty': 'IFC', 'uc': 1, 'col': [round(c, 4) for c in rgb] if rgb else [0.7, 0.7, 0.7], 'br': 1.0,
                 'ut': 1 if tr > 0 else 0, 'tcol': [1.0, 1.0, 1.0], 'tbr': round(tr, 4), 'ua': 0, 'csh': None}
            if mt is not None:
                for mp in (getattr(mt, 'HasProperties', None) or []):
                    for p in mp.Properties or []:
                        if p.Name == 'Υφή' and p.NominalValue is not None:
                            d['bmp'] = p.NominalValue.wrappedValue
                            d['csh'] = 'Bitmap'
            mats[mname] = d
        # layer
        la = layer_of(fs[0][0], [it for _, it in fs])
        if la is not None:
            ly = la.Name
            cnt['layer_apo_ifc'] += 1
            if ly not in layers_used and la.is_a('IfcPresentationLayerWithStyle'):
                for s in la.LayerStyles or []:
                    if s.is_a('IfcSurfaceStyle'):
                        rgb, _ = style_rgb_tr(s)
                        if rgb:
                            layers_used[ly] = {'col': [round(c, 4) for c in rgb], 'view': bool(la.LayerOn), 'render': True}
        else:
            ly = pc.get('Layer_C4D') or '-'
        if ly not in layers_used:
            col = LAYERS.get(ly)
            if col is None:
                cnt['layer_agnwsto'] += 1
            layers_used[ly] = {'col': col, 'view': True, 'render': True}
        # όνομα, διαδρομή, όροφος
        name = pc.get('Όνομα_C4D') or el.Name or el.is_a()
        st = storey_of(el)
        stc = st.Name if st is not None else None
        path = pc.get('Διαδρομή_C4D')
        if not path:
            path = '%s/%s/%s' % (STOREY_TOP.get(stc, 'ΧΩΡΙΣ_ΟΡΟΦΟ'), el.is_a(), name)
            cnt['xwris_diadromi_c4d'] += 1
        fl = floor_of_path(path)
        fl_ifc = int(stc) if (stc and stc.isdigit()) else None
        if fl is not None and fl_ifc is not None and fl != fl_ifc:
            cnt['orofos_diadromis_ne_ifc'] += 1
        # γεωμετρία → C4D (εκ.)
        Ps, Is, nn = [], [], 0
        for it, Mt in ([(x[0], M @ x[1]) for x in yal['somata']] if yal else [(it, M) for _, it in fs]):
            P = np.asarray(it.Coordinates.CoordList, dtype=np.float64)
            P = (np.c_[P, np.ones(len(P))] @ Mt.T)[:, :3] * sc
            T = np.asarray(it.CoordIndex, dtype=np.int64) - 1
            if yal and it.PnIndex:
                T = np.asarray(it.PnIndex, dtype=np.int64)[T] - 1
            Ps.append(P)
            Is.append(T[:, [0, 2, 1]] + (0 if yal else nn))   # αντίστροφη της εναλλαγής του c4d_se_ifc (κατοπτρισμός αξόνων)
            nn += len(P)
            if len(fs) > 1:
                cnt['polla_facesets'] += 1
        ops = [r.RelatedOpeningElement for r in (getattr(el, 'HasOpenings', None) or [])]
        if ops:                                         # 1.3 (bim#335): φορέας με οπές → γεωμετρία με αφαιρεμένες τις οπές
            cnt['forees_me_opes'] += 1
            res = afairesi_opon(gset, el, np.vstack(Ps), np.vstack(Is), ops, sc)
            if isinstance(res, str):                    # ποτέ σιωπηλά: μένει η αρχική γεωμετρία, μετριέται και γράφεται
                cnt['foreas_afairesi_apetyxe'] += 1
                rep.append('ΠΡΟΣΟΧΗ: αφαίρεση οπών απορρίφθηκε στο %s %s «%s» (%s) — μένει η γεωμετρία χωρίς τρύπα'
                           % (el.is_a(), el.GlobalId, el.Name, res))
            else:
                Ps, Is = [res[0]], [res[1]]
                cnt['forees_kommenoi'] += 1
                cnt['opes_afairethikan'] += len(ops)
        P = np.vstack(Ps)
        W = np.empty_like(P)
        W[:, 0] = P[:, 0] / 10.0 + TX
        W[:, 1] = P[:, 2] / 10.0
        W[:, 2] = P[:, 1] / 10.0 + TZ
        pa = array('f', W.astype(np.float32).reshape(-1).tolist())
        ia = array('I', np.vstack(Is).astype(np.uint32).reshape(-1).tolist())
        off = fb.tell()
        fb.write(pa.tobytes())
        ioff = fb.tell()
        fb.write(ia.tobytes())
        W32 = W.astype(np.float32)
        bb = [round(float(x), 2) for x in np.concatenate([W32.min(0), W32.max(0)])]
        nt = len(ia) // 3
        k = pc.get('Αύξων_εξαγωγής')
        o = {'k': k, 'top': path.split('/')[0], 'f': fl, 'n': name, 'p': path, 'ly': ly,
             'ty': int(pc.get('Τύπος_C4D') or OPOLYGON), 'mat': mname, 'ud': ud,
             'seg': [[off, len(W), ioff, nt, mname]], 'nt': nt, 'bb': bb,
             'gid': el.GlobalId, 'ifc': el.is_a() + ('.' + el.PredefinedType if getattr(el, 'PredefinedType', None) else ''),
             'orofos_ifc': stc}
        if yal:                                         # 1.4: ένα seg ανά σώμα με τοπικούς δείκτες
            o['seg'], arxi, trig = [], 0, 0
            for Pi, Ii, x in zip(Ps, Is, yal['somata']):
                o['seg'].append([off + 12 * arxi, len(Pi), ioff + 12 * trig, len(Ii), x[2]])
                arxi, trig = arxi + len(Pi), trig + len(Ii)
            o['yal'] = {'fylla': yal['fylla'], 'tzami': [bool(x[4]) for x in yal['somata']]}
            cnt['yalopinakes'] += 1
            cnt['yal_ektos'] += yal['ektos']
        (objs if k is not None else newk).append(o)
        cnt['stoixeia'] += 1
        cnt['trigwna'] += nt
        cnt['simeia'] += len(W)
    fb.close()
    # 1.1 (C-07 · σημ. 18 · Κ-099): χώροι IfcSpace → montelo_3d_xoroi.json (ίδιος μετασχηματισμός με τα στοιχεία)
    # 1.2: δωμάτια → montelo_3d_domatia.json · IfcExtrudedAreaSolid → τρίγωνα με ifcopenshell.geom (παγκόσμιες συντεταγμένες, μ → χιλ.)
    xoroi, xlayers, domatia, dlayers = [], {}, [], {}          # gset: το ίδιο με των στοιχείων (παγκόσμιες συντ.)
    for sp in sorted(f.by_type('IfcSpace'), key=lambda s: s.GlobalId):
        R = sp.Representation
        if R is None:
            cnt['xoros_xwris_geometria'] += 1
            continue
        reps = [r for r in R.Representations if (r.RepresentationIdentifier or '') == 'Body']
        fs = [(r, it) for r in reps for it in r.Items if it.is_a('IfcTriangulatedFaceSet')]
        ex = [(r, it) for r in reps for it in r.Items if it.is_a('IfcExtrudedAreaSolid')]
        if not fs and not ex:
            cnt['xoros_xwris_trigwna'] += 1
            continue
        dom = (sp.ObjectType or '') == EIDOS_DOMATIO
        lst, lys = (domatia, dlayers) if dom else (xoroi, xlayers)
        agg = uel.get_aggregate(sp)
        meros_tou = None
        if agg is not None and agg.is_a('IfcSpace'):          # PARTIAL (π.χ. χώρος εσωτερικής σκάλας): μέρος του χώρου του ακινήτου
            meros_tou, agg = agg, uel.get_aggregate(agg)
        st = agg if (agg is not None and agg.is_a('IfcBuildingStorey')) else storey_of(sp)
        stc = st.Name if st is not None else None
        M = upl.get_local_placement(sp.ObjectPlacement)
        Ps, Is, nn = [], [], 0
        for _, it in fs:
            P = np.asarray(it.Coordinates.CoordList, dtype=np.float64)
            P = (np.c_[P, np.ones(len(P))] @ M.T)[:, :3] * sc
            T = np.asarray(it.CoordIndex, dtype=np.int64) - 1
            Ps.append(P)
            Is.append(T[:, [0, 2, 1]] + nn)
            nn += len(P)
        if ex:                                                  # 1.2: SweptSolid → τρίγωνα (ifcopenshell.geom, σε μ)
            g = ifcopenshell.geom.create_shape(gset, sp).geometry
            P = np.asarray(g.verts, dtype=np.float64).reshape(-1, 3) * 1000.0
            T = np.asarray(g.faces, dtype=np.int64).reshape(-1, 3)
            Ps.append(P)
            Is.append(T[:, [0, 2, 1]] + nn)
            nn += len(P)
            cnt['xoros_apo_extrusion'] += 1
            if fs:
                cnt['xoros_mikti_geometria'] += 1
            fs = fs or ex
        P = np.vstack(Ps)
        W = np.empty_like(P)
        W[:, 0] = P[:, 0] / 10.0 + TX
        W[:, 1] = P[:, 2] / 10.0
        W[:, 2] = P[:, 1] / 10.0 + TZ
        la = layer_of(fs[0][0], [it for _, it in fs])
        ly = la.Name if la is not None else '-'
        if ly not in lys:
            col, tr = None, 0.0
            if la is not None and la.is_a('IfcPresentationLayerWithStyle'):
                for s_ in la.LayerStyles or []:
                    if s_.is_a('IfcSurfaceStyle'):
                        col, tr = style_rgb_tr(s_)
            if col is None:
                ss = surface_style(fs[0][1])
                col, tr = style_rgb_tr(ss) if ss is not None else ([0.35, 0.63, 0.9], 0.75)
            lys[ly] = {'col': [round(c, 4) for c in col], 'diafaneia': round(tr, 4),
                           'orato': bool(la.LayerOn) if la is not None and la.is_a('IfcPresentationLayerWithStyle') else True}
        zoni = None
        for rel in list(getattr(sp, 'HasAssignments', None) or []) + list(getattr(meros_tou, 'HasAssignments', None) or []):
            if rel.is_a('IfcRelAssignsToGroup') and rel.RelatingGroup.is_a('IfcZone'):
                z = rel.RelatingGroup
                zoni = {'gid': z.GlobalId, 'kod': z.Name, 'onoma': z.LongName, 'eidos': z.ObjectType}
        q = uel.get_pset(sp, 'Qto_SpaceBaseQuantities') or {}
        pg = uel.get_pset(sp, 'PGH_Χώρος_ακινήτου') or {}
        lst.append({'gid': sp.GlobalId, 'kod': sp.Name, 'n': sp.LongName or sp.Name,
                      'ifc': 'IfcSpace' + ('.' + sp.PredefinedType if sp.PredefinedType else ''),
                      'eidos': sp.ObjectType or 'ΑΚΙΝΗΤΟ', 'orofos_ifc': stc,
                      'f': int(stc) if (stc and stc.isdigit()) else None, 'ly': ly, 'zoni': zoni,
                      'meros_tou': meros_tou.GlobalId if meros_tou is not None else None,
                      'epipedo': pg.get('Επίπεδο'),
                      'emvado_m2': q.get('GrossFloorArea'), 'ypsos_m': round(q['Height'] / 1000.0, 4) if q.get('Height') else None,
                      'perimetros_m': round(q['GrossPerimeter'] / 1000.0, 4) if q.get('GrossPerimeter') else None,
                      'ogkos_m3': q.get('GrossVolume'),
                      'P': [[round(float(v), 3) for v in r] for r in W],
                      'I': np.vstack(Is).astype(int).tolist()})
        cnt['domatia' if dom else 'xoroi'] += 1
    for onoma_, lst, lys in (('xoroi', xoroi, xlayers), ('domatia', domatia, dlayers)):
        if lst:
            xm = {'v': 1, 'eggrafo': os.path.basename(src) + ((' ' + rev) if rev else ''), 'xronos': ts, 'monades': 'cm (όπως montelo_3d.json)',
                  'prosarmogeas': 'ifc_se_montelo3d.py ' + EKDOSI, 'layers': lys, onoma_: lst}
            with open(os.path.join(out, 'montelo_3d_%s.json' % onoma_), 'w', encoding='utf-8') as fx:
                fx.write(json.dumps(xm, ensure_ascii=False, separators=(',', ':')))
    objs.sort(key=lambda o: o['k'])
    kmax = max([o['k'] for o in objs] + [-1])
    for i, o in enumerate(sorted(newk, key=lambda o: o['gid'])):
        o['k'] = kmax + 1 + i
        objs.append(o)
    if len(set(o['k'] for o in objs)) != len(objs):
        raise SystemExit('ΣΤΟΠ: διπλός αύξων εξαγωγής στο IFC')
    meta = {'v': 1, 'eggrafo': os.path.basename(src) + ((' ' + rev) if rev else ''), 'xronos': ts, 'monades': 'cm',
            'axones': 'C4D: Y pano, aristerostrofo', 'L_OFS': L_OFS, 'L_STEP': L_STEP,
            'orofoi': [[n, c] for n, c in OROFOI], 'skip_layers': [], 'allages_prin': False,
            'pigi_ifc': {'arxeio': os.path.basename(src), 'anatheorisi': rev, 'md5': md5(src), 'schema': getattr(f, 'schema_identifier', f.schema),
                         'xronos_arxeiou': ts, 'prosarmogeas': 'ifc_se_montelo3d.py ' + EKDOSI},
            'layers': layers_used, 'mats': mats, 'objs': objs}
    with open(os.path.join(out, 'montelo_3d.json'), 'w', encoding='ascii') as fj:
        fj.write(json.dumps(meta, ensure_ascii=True, separators=(',', ':')))
    per = Counter((o['top'], o['f']) for o in objs)
    for (top, fl), n in sorted(per.items(), key=lambda x: str(x[0])):
        rep.append('%s (όροφος %s): στοιχεία %d, τρίγωνα %d' % (top, fl, n, sum(o['nt'] for o in objs if o['top'] == top)))
    rep.append('σύνολο: στοιχεία %d, τρίγωνα %d, σημεία %d, υλικά %d, layers %d'
               % (cnt['stoixeia'], cnt['trigwna'], cnt['simeia'], len(mats), len(layers_used)))
    rep.append('νέα στοιχεία χωρίς αύξοντα C4D: %d · χωρίς διαδρομή C4D: %d · layer από το IFC: %d · άγνωστο layer: %d'
               % (len(newk), cnt['xwris_diadromi_c4d'], cnt['layer_apo_ifc'], cnt['layer_agnwsto']))
    rep.append('έλεγχοι υλικού: PGH_C4D ≠ IfcMaterial %d · στυλ γεωμετρίας ≠ IfcMaterial %d · Body χωρίς τρίγωνα %d · πολλά face sets %d'
               % (cnt['yliko_pset_diaferei'], cnt['yliko_styl_diaferei'], cnt['body_xwris_trigwna'], cnt['polla_facesets']))
    if cnt['yalopinakes']:
        rep.append('1.4 υαλοπίνακες με χωριστά τζάμια: %d · σώματα εκτός (λάστιχα, §82.6): %d' % (cnt['yalopinakes'], cnt['yal_ektos']))
    rep.append('όροφος από τη διαδρομή C4D ≠ IfcBuildingStorey: %d' % cnt['orofos_diadromis_ne_ifc'])
    afair = ', '.join('%s %d' % (k[len('afairesi_'):], v) for k, v in sorted(cnt.items()) if k.startswith('afairesi_')) or '0'
    rep.append('οπές (IfcFeatureElementSubtraction) εκτός αντικειμένων: %s · φορείς με οπές %d: κομμένοι %d (οπές %d), '
               'απορρίφθηκαν %d (χωρίς τρύπα, δες ΠΡΟΣΟΧΗ)'
               % (afair, cnt['forees_me_opes'], cnt['forees_kommenoi'], cnt['opes_afairethikan'], cnt['foreas_afairesi_apetyxe']))
    rep.append('χώροι IfcSpace → montelo_3d_xoroi.json: %d (layers %s) · χωρίς γεωμετρία %d · χωρίς τρίγωνα %d'
               % (cnt['xoroi'], ', '.join(sorted(xlayers)) or '-', cnt['xoros_xwris_geometria'], cnt['xoros_xwris_trigwna']))
    rep.append('δωμάτια (ObjectType %s) → montelo_3d_domatia.json: %d (layers %s) · χώροι από IfcExtrudedAreaSolid %d · μικτή γεωμετρία %d'
               % (EIDOS_DOMATIO, cnt['domatia'], ', '.join(sorted(dlayers)) or '-', cnt['xoros_apo_extrusion'], cnt['xoros_mikti_geometria']))
    rep.append('montelo_3d.bin %.1f MB · χρόνος %.1f s' % (os.path.getsize(os.path.join(out, 'montelo_3d.bin')) / 1048576.0, time.time() - t0))
    open(os.path.join(out, 'ifc_se_montelo3d_anafora.txt'), 'w', encoding='utf-8').write('\n'.join(rep) + '\n')
    print('\n'.join(rep))


if __name__ == '__main__':
    main()
