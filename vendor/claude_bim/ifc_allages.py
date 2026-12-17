#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ifc_allages.py — C-07 (εγχ. §85, Κ-085 · Κ-094 Φ1 · Κ-099): βιβλιοθήκη αλλαγών στο IFC, το μοντέλο εργασίας του κτιρίου Α.

Ο «εκτελεστής»: κάθε αλλαγή είναι μία συνάρτηση (ALLAGES) που δουλεύει με το IfcOpenShell πάνω σε ΑΝΤΙΓΡΑΦΟ του IFC
και γράφει νέα αναθεώρηση. Το αρχείο εισόδου ΜΟΝΟ διαβάζεται. Ροή: ΔΟΚΙΜΗ (00_WIP) → έλεγχος → έγκριση Γιώργου →
ΕΦΑΡΜΟΓΗ (P0n στο 10_SHARED, η προηγούμενη στο 30_ARCHIVED, ΜΗΤΡΩΟ_ΜΟΝΤΕΛΩΝ).

Αλλαγές (με τη σειρά που δίνονται στο --allages):
  xoroi_akiniton   Ένα IfcSpace ανά ακίνητο και όροφο (μεζονέτα: ένα ανά επίπεδο), ομαδοποιημένα σε ένα IfcZone ανά
                   ακίνητο. Ίχνος = τα ΕΓΚΕΚΡΙΜΕΝΑ όρια ακινήτων (AUTOCAD\\ΟΡΙΑ_ΑΚΙΝΗΤΩΝ_ΚΟΛΟΚΥΘΑ.json, layer A-AREA-UNIT,
                   ISO 9836:2017 μικτό εμβαδό)· κωδικοί και ονόματα από το ΜΗΤΡΩΟ ΑΚΙΝΗΤΩΝ του αρχείου έργου (AKINITA,
                   ίδιοι με την εφαρμογή Pagonis, PRJ-010). Όγκος: πρίσμα από τη στάθμη του ορόφου ως την κάτω παρειά της
                   κύριας πλάκας από πάνω (μετρημένη στο ίδιο το IFC), τριγωνικό κλειστό στερεό (Reference View).
                   Ποσότητες στο Qto_SpaceBaseQuantities. Layer ΧΩΡΟΙ_ΑΚΙΝΗΤΩΝ, κρυφό από προεπιλογή (LayerOn = false).
  layers           IfcPresentationLayerWithStyle μέσα στο IFC: ένα ανά layer του μοντέλου, με το χρώμα του (πίνακας
                   LAYERS του ifc_se_montelo3d.py = τα layers του C4D, παγωμένα 16/12/2026 20:07). Κάθε στοιχείο → το
                   layer του PGH_C4D.Layer_C4D (μένει ως ιστορικό προέλευσης). Από εδώ η ΜΙΑ πηγή του layer είναι το IFC.
  xoroi_oriwn      (1.1, C-07 «μία πηγή για τα όρια», Κ-099) Τα υπόλοιπα όρια του κτιρίου (Α) από το ίδιο αρχείο ορίων, ώστε
                   ΟΛΑ τα όρια του κτιρίου να ζουν στο IFC και το ΟΡΙΑ_ΑΚΙΝΗΤΩΝ_*.json να γίνει ΠΑΡΑΓΩΓΟ (ifc_se_oria.py):
                   ημιυπαίθριοι (IfcSpace USERDEFINED «ΗΜΙΥΠΑΙΘΡΙΟΣ», IsExternal, στο IfcZone του ιδιοκτήτη) · κοινόχρηστοι
                   τοίχοι κλιμακοστασίου (IfcSpace «ΚΟΙΝΟΧΡΗΣΤΟΣ_ΤΟΙΧΟΣ_ΚΛΙΜΑΚΟΣΤΑΣΙΟΥ», IfcZone ΚΟΙΝΟΧΡΗΣΤΑ_<κτίριο>) · χώροι
                   εσωτερικής σκάλας (IfcSpace PARTIAL «ΧΩΡΟΣ_ΕΣΩΤΕΡΙΚΗΣ_ΣΚΑΛΑΣ», μέρος του χώρου του διαμερίσματος —
                   IfcRelAggregates). Κτίριο από τον αρμό (ergo ARMOS_X). Layers ανά κατηγορία, κρυφά, με Identifier κατά
                   ISO 13567 = τα layers των DWG (A-AREA-UNIT / -SEMI / -COMN / -STRS-SPCE). Έγκριση / αλλαγή → PGH_Όρια_ιστορικό.
  katharismos_oriwn (1.2, C-07 P04 — Γιώργος 17/12/2026 11:39 «εγώ το εγκρίνω») Καθαρή γεωμετρία σε ΟΛΑ τα IfcSpace ορίων
                   (ακίνητα, ημιυπαίθριοι, κοινόχρηστοι τοίχοι, χώροι σκάλας): ακμή μικρότερη από την ανοχή → φεύγει η κορυφή που
                   αλλάζει λιγότερο το εμβαδό· γύρισμα (αιχμή μηδενικού εμβαδού) → φεύγει η κορυφή της αιχμής. Τίποτα άλλο δεν
                   αλλάζει (ούτε κορυφές σε ευθεία). Ανοχή: ΜΙΑ θέση — kanones_parametroi.json → IFC_ALLAGES.ORIA_MIA_PIGI.ANOXI_GEOMETRIAS_MM.
                   Ίδιο GlobalId, ίδιο ύψος· νέο στερεό + Qto· σημείωση στο PGH_Όρια_ιστορικό.Καθαρισμός. ΣΤΟΠ αν το εμβαδό ενός
                   χώρου αλλάξει πάνω από 0,001 τ.μ. ή αν το πολύγωνο δεν είναι έγκυρο.

Χρήση:
  python3 ifc_allages.py <είσοδος.ifc> <έξοδος.ifc|.ifczip> --allages xoroi_akiniton,layers --anatheorisi P02
         --oria <ΟΡΙΑ_ΑΚΙΝΗΤΩΝ_ΚΟΛΟΚΥΘΑ.json> --ergo <ergo_kolokytha.py> [--xronos 2026-12-17T03:00:00] [--ktirio Α]
  python3 ifc_allages.py <P02.ifc> <P03.ifc> --allages xoroi_oriwn --anatheorisi P03 --oria <…json> --ergo <…py> --xronos …
  python3 ifc_allages.py <P03.ifc> <P04.ifc> --allages katharismos_oriwn --anatheorisi P04 --xronos …
Γράφει: <έξοδος> + <έξοδος>_ΑΝΑΦΟΡΑ.json. Σταθερά GlobalId (uuid5, ίδιος χώρος ονομάτων με το c4d_se_ifc.py) και
σταθερός χρόνος κεφαλίδας (--xronos) → ίδια είσοδος δίνει ίδιο αρχείο, byte προς byte.

Βάση: ISO 16739-1:2024 (IFC 4.3 ADD2: IfcSpace, IfcZone, IfcRelAggregates, IfcRelAssignsToGroup,
IfcPresentationLayerWithStyle, Qto_SpaceBaseQuantities, Pset_SpaceCommon) · buildingSMART IFC4 Reference View ·
ISO 9836:2017 (εμβαδά) · ISO 19650-1/-2 (ένα μοντέλο εργασίας, αναθεωρήσεις) · Κ-099 (μία πηγή αλήθειας).
"""
import datetime
import hashlib
import json
import os
import re
import sys
import time
import uuid
from collections import Counter, OrderedDict

import numpy as np
import shapely
import shapely.validation
from shapely.geometry import Point, Polygon
import ifcopenshell
import ifcopenshell.guid
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.validate

EKDOSI = '1.2 (17/12/2026)'   # 1.1: + xoroi_oriwn (C-07 · μία πηγή για τα όρια) · 1.2: + katharismos_oriwn (P04)
NS = uuid.uuid5(uuid.NAMESPACE_URL, 'https://pagonis-ecobuild.gr/KOLEVO')     # ίδιος με το c4d_se_ifc.py
SXHMA = 'IFC4X3_ADD2'
XOROI_LAYER = 'ΧΩΡΟΙ_ΑΚΙΝΗΤΩΝ'
XOROI_XROMA = (0.3529, 0.6275, 0.902)           # ανοιχτό μπλε, διαφανές
XOROI_DIAFANEIA = 0.75
XOROI_ISO13567 = 'A-AREA-UNIT'                  # ίδιο με το layer των DWG (ISO 13567)
# κατηγορίες του αρχείου ορίων → IfcSpace (1.1, xoroi_oriwn)
KATIGORIES = OrderedDict([
    ('hmiypaiqrioi', dict(otype='ΗΜΙΥΠΑΙΘΡΙΟΣ', layer='ΧΩΡΟΙ_ΗΜΙΥΠΑΙΘΡΙΟΙ', iso='A-AREA-SEMI', xroma=(0.2353, 0.7059, 0.2353),
                          external=True, comp='ELEMENT', syntomo='ΗΜ', onoma='Ημιυπαίθριος',
                          perigrafi='Ημιυπαίθριος χώρος (ΝΟΚ 11 παρ. 6α, ορισμός 33) — ιδιοκτήτης στο IfcZone')),
    ('koina_toixoi', dict(otype='ΚΟΙΝΟΧΡΗΣΤΟΣ_ΤΟΙΧΟΣ_ΚΛΙΜΑΚΟΣΤΑΣΙΟΥ', layer='ΧΩΡΟΙ_ΚΟΙΝΟΧΡΗΣΤΑ', iso='A-AREA-COMN',
                          xroma=(0.8627, 0.2353, 0.2353), external=False, comp='ELEMENT', syntomo='ΚΤ', onoma='Κοινόχρηστος τοίχος κλιμακοστασίου',
                          perigrafi='Κοινόχρηστος τοίχος κλιμακοστασίου — μόνο ό,τι ακουμπά τη σκάλα (Εγκ. 63234/2012, 11 παρ. 6δ)')),
    ('skales_plt', dict(otype='ΧΩΡΟΣ_ΕΣΩΤΕΡΙΚΗΣ_ΣΚΑΛΑΣ', layer='ΧΩΡΟΙ_ΣΚΑΛΩΝ', iso='A-AREA-STRS-SPCE', xroma=(0.55, 0.55, 0.55),
                        external=False, comp='PARTIAL', syntomo='ΣΚ', onoma='Χώρος εσωτερικής σκάλας',
                        perigrafi='Χώρος εσωτερικής σκάλας που αφαιρεί ο έλεγχος (κανόνας Α, ΝΟΚ 11 παρ. 6ε / Κώδικας 206) — μέρος του διαμερίσματος')),
])
KATHARISMA_MM = 0.05                            # διαδοχικές κορυφές πιο κοντά από 0,05 χιλ. = μία (ακρίβεια DXF)
ISO9836 = 'ISO 9836:2017 — μικτό εμβαδό πάνω στα εγκεκριμένα όρια ακινήτων (layer A-AREA-UNIT των A-FPnn)'

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def gid(key):
    return ifcopenshell.guid.compress(uuid.uuid5(NS, key).hex)


def md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


# ---------------------------------------------------------------------------------------------------- βοηθητικά IFC
def val(f, typ, v):
    return f.create_entity(typ, v)


def pset(f, obj, name, props, key):
    """props: [(όνομα, τύπος IFC, τιμή)] — τύποι ρητά (IfcIdentifier, IfcLabel, IfcBoolean, IfcInteger, IfcText)."""
    sv = [f.create_entity('IfcPropertySingleValue', Name=k, NominalValue=val(f, t, v)) for k, t, v in props if v is not None]
    ps = f.create_entity('IfcPropertySet', GlobalId=gid('pset/%s/%s' % (name, key)), Name=name, HasProperties=sv)
    f.create_entity('IfcRelDefinesByProperties', GlobalId=gid('rdp/%s/%s' % (name, key)), RelatedObjects=[obj],
                    RelatingPropertyDefinition=ps)
    return ps


def qto(f, obj, name, method, quantities, key):
    """quantities: [(κλάση IfcQuantityXxx, όνομα, τιμή)] — μονάδες του έργου (χιλ., τ.μ., κ.μ.)."""
    field = {'IfcQuantityLength': 'LengthValue', 'IfcQuantityArea': 'AreaValue', 'IfcQuantityVolume': 'VolumeValue'}
    qs = [f.create_entity(c, **{'Name': n, field[c]: float(v)}) for c, n, v in quantities]
    eq = f.create_entity('IfcElementQuantity', GlobalId=gid('qto/%s/%s' % (name, key)), Name=name,
                         MethodOfMeasurement=method, Quantities=qs)
    f.create_entity('IfcRelDefinesByProperties', GlobalId=gid('rdq/%s/%s' % (name, key)), RelatedObjects=[obj],
                    RelatingPropertyDefinition=eq)
    return eq


def surface_style(f, name, rgb, transparency):
    colour = f.create_entity('IfcColourRgb', Name=None, Red=float(rgb[0]), Green=float(rgb[1]), Blue=float(rgb[2]))
    shading = f.create_entity('IfcSurfaceStyleShading', SurfaceColour=colour, Transparency=float(transparency))
    return f.create_entity('IfcSurfaceStyle', Name=name, Side='BOTH', Styles=[shading])


def body_context(f):
    for c in f.by_type('IfcGeometricRepresentationSubContext'):
        if c.ContextIdentifier == 'Body':
            return c
    raise SystemExit('ΣΤΟΠ: δεν βρέθηκε υποπλαίσιο Body στο IFC')


def world_points(el):
    M = upl.get_local_placement(el.ObjectPlacement)
    Ps = []
    for r in (el.Representation.Representations if el.Representation else []):
        for it in r.Items:
            if it.is_a('IfcTriangulatedFaceSet'):
                P = np.asarray(it.Coordinates.CoordList, dtype=np.float64)
                Ps.append((np.c_[P, np.ones(len(P))] @ M.T)[:, :3])
    return np.vstack(Ps) if Ps else None


def plan_area(el):
    """Εμβαδό κάτοψης (χιλ.²) = άθροισμα |προβολής| των τριγώνων / 2 (κλειστό στερεό: πάνω + κάτω όψη)."""
    M = upl.get_local_placement(el.ObjectPlacement)
    a = 0.0
    for r in (el.Representation.Representations if el.Representation else []):
        for it in r.Items:
            if it.is_a('IfcTriangulatedFaceSet'):
                P = np.asarray(it.Coordinates.CoordList, dtype=np.float64)
                P = (np.c_[P, np.ones(len(P))] @ M.T)[:, :3]
                T = np.asarray(it.CoordIndex, dtype=np.int64) - 1
                A, B, C = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
                a += float(np.abs(np.cross(B - A, C - A)[:, 2]).sum()) / 2.0
    return a / 2.0


# ---------------------------------------------------------------------------------------------- γεωμετρία χώρου
def kathari_daktylios(coords_mm):
    out = []
    for x, y in coords_mm:
        p = (round(float(x), 2), round(float(y), 2))
        if out and abs(p[0] - out[-1][0]) <= KATHARISMA_MM and abs(p[1] - out[-1][1]) <= KATHARISMA_MM:
            continue
        out.append(p)
    while len(out) > 1 and abs(out[0][0] - out[-1][0]) <= KATHARISMA_MM and abs(out[0][1] - out[-1][1]) <= KATHARISMA_MM:
        out.pop()
    return out


def prisma(poly, h):
    """Πολύγωνο (χιλ., τοπικό του ορόφου) → κλειστό τριγωνικό πρίσμα ύψους h: (σημεία, τρίγωνα 0-based, όγκος)."""
    poly = shapely.geometry.polygon.orient(poly, sign=1.0)          # εξωτερικός αριστερόστροφος, τρύπες δεξιόστροφες
    rings = [list(poly.exterior.coords)[:-1]] + [list(r.coords)[:-1] for r in poly.interiors]
    V, idx = [], {}
    ring_idx = []
    for ring in rings:
        ri = []
        for x, y in ring:
            k = (round(x, 2), round(y, 2))
            if k not in idx:
                idx[k] = len(V)
                V.append(k)
            ri.append(idx[k])
        ring_idx.append(ri)
    n = len(V)
    T = []
    for tri in shapely.constrained_delaunay_triangles(poly).geoms:
        c = list(tri.exterior.coords)[:-1]
        ii = []
        for x, y in c:
            k = (round(x, 2), round(y, 2))
            if k not in idx:
                raise SystemExit('ΣΤΟΠ: η τριγωνοποίηση πρόσθεσε κορυφή (%s)' % (k,))
            ii.append(idx[k])
        a, b, cc = ii
        (x0, y0), (x1, y1), (x2, y2) = V[a], V[b], V[cc]
        if (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0) < 0:
            b, cc = cc, b
        T.append((a + n, b + n, cc + n))      # πάνω όψη (κάθετο προς τα πάνω)
        T.append((a, cc, b))                  # κάτω όψη (κάθετο προς τα κάτω)
    for ri in ring_idx:
        for i in range(len(ri)):
            a, b = ri[i], ri[(i + 1) % len(ri)]
            T.append((a, b, b + n))
            T.append((a, b + n, a + n))
    P = np.array([(x, y, 0.0) for x, y in V] + [(x, y, float(h)) for x, y in V], dtype=np.float64)
    T = np.array(T, dtype=np.int64)
    E = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
    _, cnt = np.unique(E, axis=0, return_counts=True)
    kleisto = bool((cnt == 2).all())
    A, B, C = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    vol = float(np.einsum('ij,ij->i', A, np.cross(B, C)).sum() / 6.0)
    return P, T, vol, kleisto


def ypsi_orofon(f, storeys, elev, seira):
    """Ύψος ανά όροφο: κάτω παρειά της ΚΥΡΙΑΣ πλάκας (μεγαλύτερο εμβαδό κάτοψης, IfcSlab FLOOR/ROOF) του επόμενου ορόφου."""
    upsos = OrderedDict()
    for i, k in enumerate(seira[:-1]):
        above = seira[i + 1]
        slabs = [s for s in f.by_type('IfcSlab') if s.PredefinedType in ('FLOOR', 'ROOF')
                 and (uel.get_container(s) is not None and uel.get_container(s).Name == above)]
        if not slabs:
            continue
        main = max(slabs, key=lambda s: (round(plan_area(s)), s.GlobalId))
        top = float(world_points(main)[:, 2].min())
        upsos[k] = {'ypsos_mm': round(top - elev[k], 1), 'plaka': main.Name, 'plaka_gid': main.GlobalId, 'orofos_plakas': above}
    return upsos


def xoros_ifc(f, st, body, sty, P, T, guid, name, long, descr, ptype, otype=None, comp='ELEMENT'):
    """Ένα IfcSpace με τριγωνικό κλειστό στερεό (Reference View), τοποθετημένο στον όροφο st (ίδια σειρά οντοτήτων με την 1.0)."""
    cl = f.create_entity('IfcCartesianPointList3D', CoordList=[tuple(map(float, p)) for p in np.round(P, 2)])
    fs = f.create_entity('IfcTriangulatedFaceSet', Coordinates=cl, Closed=True,
                         CoordIndex=[tuple(int(i) + 1 for i in t) for t in T])
    f.create_entity('IfcStyledItem', Item=fs, Styles=[sty])
    sr = f.create_entity('IfcShapeRepresentation', ContextOfItems=body, RepresentationIdentifier='Body',
                         RepresentationType='Tessellation', Items=[fs])
    pds = f.create_entity('IfcProductDefinitionShape', Representations=[sr])
    loc0 = f.create_entity('IfcCartesianPoint', (0.0, 0.0, 0.0))
    plc = f.create_entity('IfcLocalPlacement', PlacementRelTo=st.ObjectPlacement,
                          RelativePlacement=f.create_entity('IfcAxis2Placement3D', Location=loc0))
    kw = dict(GlobalId=guid, Name=name, LongName=long, Description=descr, ObjectPlacement=plc, Representation=pds,
              CompositionType=comp, PredefinedType=ptype)
    if otype is not None:
        kw['ObjectType'] = otype
    return f.create_entity('IfcSpace', **kw)


def polygono_ifc(ring_list, Minv, diorthoseis=None, etiketa=''):
    """Δακτύλιοι του αρχείου ορίων (μ., σύστημα σελίδας = IFC/1000) → (Polygon κόσμου χιλ., Polygon ορόφου χιλ.).
    Μη έγκυρο πολύγωνο: διορθώνεται ΜΟΝΟ αν η διόρθωση δεν αλλάζει το εμβαδό (≤ 1 χιλ.², π.χ. αιχμή μηδενικού εμβαδού)
    και καταγράφεται στο diorthoseis· αλλιώς ΣΤΟΠ."""
    polys = []
    for pr in ring_list:
        ext = kathari_daktylios([(x * 1000.0, y * 1000.0) for x, y in pr['ext']])
        holes = [kathari_daktylios([(x * 1000.0, y * 1000.0) for x, y in h]) for h in pr.get('holes', [])]
        polys.append(Polygon(ext, holes))
    if len(polys) != 1:
        raise SystemExit('ΣΤΟΠ: %d πολύγωνα (αναμενόταν 1)' % len(polys))
    pw = polys[0]
    if not pw.is_valid:
        fx = pw.buffer(0)
        if diorthoseis is None or fx.geom_type != 'Polygon' or abs(fx.area - pw.area) > 1.0:
            raise SystemExit('ΣΤΟΠ: μη έγκυρο πολύγωνο ορίων %s' % etiketa)
        diorthoseis.append(OrderedDict([('xoros', etiketa), ('provlima', shapely.validation.explain_validity(pw)),
                                        ('emvado_prin_m2', round(pw.area / 1e6, 6)), ('emvado_meta_m2', round(fx.area / 1e6, 6)),
                                        ('koryfes_prin', len(pw.exterior.coords) - 1), ('koryfes_meta', len(fx.exterior.coords) - 1)]))
        pw = fx
    loc = [tuple((Minv @ np.array([x, y, 0.0, 1.0]))[:2]) for x, y in pw.exterior.coords]
    hl = [[tuple((Minv @ np.array([x, y, 0.0, 1.0]))[:2]) for x, y in h.coords] for h in pw.interiors]
    return pw, Polygon(loc, hl)


# ------------------------------------------------------------------------------------------ αλλαγή: xoroi_akiniton
def load_ergo(path):
    ns = {}
    exec(open(path, encoding='utf-8').read(), ns)
    return ns['ERGO']


def allagi_xoroi_akiniton(f, a, rep):
    E = load_ergo(a['ergo'])
    AK = E['AKINITA']
    O = json.load(open(a['oria'], encoding='utf-8'))
    ktirio = a.get('ktirio') or 'Α'
    lat = AK['KTIRIO_LAT'][ktirio]
    rx = re.compile(r'^([A-Z])-([A-Z]{2})-(Y?\d+)\.(\d{2,})$')
    body = body_context(f)
    storeys = {s.Name: s for s in f.by_type('IfcBuildingStorey')}
    elev = {k: float(upl.get_local_placement(s.ObjectPlacement)[2, 3]) for k, s in storeys.items()}
    seira = sorted(storeys, key=lambda k: elev[k])
    R = rep.setdefault('xoroi_akiniton', OrderedDict())
    R['pigi_orion'] = {'arxeio': os.path.basename(a['oria']), 'md5': md5(a['oria']), 'katastasi': O.get('katastasi', '')[:300],
                       'paragogi': O.get('paragogi'), 'allages': O.get('allages', [])}
    R['mitroo'] = {'arxeio': os.path.basename(a['ergo']), 'md5': md5(a['ergo']), 'PROJECT_ID': AK['PROJECT_ID']}

    # ύψος ανά όροφο: κάτω παρειά της ΚΥΡΙΑΣ πλάκας (μεγαλύτερο εμβαδό κάτοψης, IfcSlab FLOOR/ROOF) του επόμενου ορόφου
    upsos = ypsi_orofon(f, storeys, elev, seira)
    R['ypsos_ana_orofo'] = upsos

    sty = surface_style(f, 'ΧΩΡΟΣ_ΑΚΙΝΗΤΟΥ', XOROI_XROMA, XOROI_DIAFANEIA)
    zones = OrderedDict()       # κωδικός → [spaces]
    info = OrderedDict()
    xoroi = []
    for fl in sorted(O['orofoi'], key=int):
        sname = '%02d' % int(fl)
        if sname not in storeys:
            continue
        st = storeys[sname]
        Minv = np.linalg.inv(upl.get_local_placement(st.ObjectPlacement))
        spaces = []
        for ak in O['orofoi'][fl]['akinita']:
            if ak['ktirio'] != ktirio:
                continue
            code = ak['kodikos']
            m = rx.match(code)
            if not m or m.group(1) != lat:
                raise SystemExit('ΣΤΟΠ: κωδικός ακινήτου εκτός μορφής ή κτιρίου: %s' % code)
            typ, fk, pos = m.group(2), int(m.group(3).replace('Y', '-')), int(m.group(4))
            # έλεγχος με το ΜΗΤΡΩΟ ΑΚΙΝΗΤΩΝ: όροφος σχεδίου → (τύπος, όροφος κωδικού) και θέση
            oo = AK['OROFOI'][ktirio].get(int(fl))
            if tuple(oo) != (typ, fk) or pos not in AK['THESEIS'][ktirio]:
                raise SystemExit('ΣΤΟΠ: %s (όροφος %s) δεν συμφωνεί με το ΜΗΤΡΩΟ ΑΚΙΝΗΤΩΝ %s' % (code, fl, oo))
            levels = sorted(ff for ff, o2 in AK['OROFOI'][ktirio].items() if tuple(o2) == (typ, fk))
            onoma = '%s %s%s.%d' % (AK['TYPOI'][typ], ktirio, ('Y%d' % -fk) if fk < 0 else fk, pos)
            epipedo = levels.index(int(fl)) + 1
            # ίχνος: τοπικό σύστημα (μ.) → IFC (χιλ.) → σύστημα του ορόφου (polygono_ifc: ΜΙΑ υλοποίηση για όλους τους χώρους)
            pw, pl = polygono_ifc(ak['oria'], Minv)
            # σημείο θέσης του μητρώου μέσα στο ίχνος (όπως ο έλεγχος ΝΟΚ)
            px, py = AK['THESEIS'][ktirio][pos]
            thesi_mesa = pw.contains(Point(px * 1000.0, py * 1000.0))
            dz = float((Minv @ np.array([0.0, 0.0, elev[sname], 1.0]))[2])
            if abs(dz) > 0.01:
                raise SystemExit('ΣΤΟΠ: η τοποθέτηση του ορόφου %s δεν είναι στη στάθμη του' % sname)
            H = upsos[sname]['ypsos_mm']
            P, T, vol, kleisto = prisma(pl, H)
            if not kleisto:
                raise SystemExit('ΣΤΟΠ: %s όροφος %s: το πρίσμα δεν κλείνει' % (code, fl))
            key = '%s/%s' % (code, sname)
            long = onoma if len(levels) == 1 else '%s — επίπεδο %d από %d' % (onoma, epipedo, len(levels))
            sp = xoros_ifc(f, st, body, sty, P, T, gid('xoros/' + key), code, long,
                           'Ακίνητο %s — μικτό ίχνος (ISO 9836), εγκεκριμένα όρια ακινήτων' % code, 'INTERNAL')
            area_m2 = pw.area / 1e6
            per_mm = pw.exterior.length
            pset(f, sp, 'Pset_SpaceCommon', [('IsExternal', 'IfcBoolean', False)], key)
            pset(f, sp, 'PGH_Χώρος_ακινήτου', [
                ('Κωδικός_ακινήτου', 'IfcIdentifier', code),
                ('Επίπεδο', 'IfcInteger', epipedo),
                ('Πηγή_ορίων', 'IfcText', 'AUTOCAD\\%s (md5 %s) — %s' % (os.path.basename(a['oria']), R['pigi_orion']['md5'][:8],
                                                                         (O.get('katastasi') or '')[:120])),
            ], key)
            qto(f, sp, 'Qto_SpaceBaseQuantities', ISO9836, [
                ('IfcQuantityLength', 'Height', round(H, 1)),
                ('IfcQuantityLength', 'GrossPerimeter', round(per_mm, 1)),
                ('IfcQuantityArea', 'GrossFloorArea', round(area_m2, 4)),
                ('IfcQuantityVolume', 'GrossVolume', round(vol / 1e9, 4)),
            ], key)
            spaces.append(sp)
            zones.setdefault(code, []).append(sp)
            info.setdefault(code, dict(onoma=onoma, typ=typ, fk=fk, pos=pos, levels=levels))
            xoroi.append(OrderedDict([
                ('kodikos', code), ('orofos', sname), ('epipedo', epipedo), ('gid', sp.GlobalId),
                ('emvado_m2', round(area_m2, 4)), ('mikto_oria_m2', ak.get('mikto')),
                ('diafora_m2', round(area_m2 - float(ak.get('mikto') or 0.0), 4)),
                ('ypsos_mm', H), ('ogkos_m3', round(vol / 1e9, 4)), ('ogkos_elegxos_m3', round(area_m2 * H / 1000.0, 4)),
                ('kleisto', kleisto), ('trigwna', int(len(T))), ('thesi_mitroou_mesa', thesi_mesa),
                ('_poly', pw)]))
        if spaces:
            f.create_entity('IfcRelAggregates', GlobalId=gid('xoriki_domi/storey/%s/xoroi' % sname), RelatingObject=st,
                            RelatedObjects=spaces)
    for code, sps in zones.items():
        i = info[code]
        z = f.create_entity('IfcZone', GlobalId=gid('zoni/' + code), Name=code, LongName=i['onoma'], ObjectType='ΑΚΙΝΗΤΟ',
                            Description='Ακίνητο — κωδικός της εφαρμογής Pagonis (%s)' % AK['PROJECT_ID'])
        f.create_entity('IfcRelAssignsToGroup', GlobalId=gid('zoni_meli/' + code), RelatedObjects=sps, RelatingGroup=z)
        pset(f, z, 'PGH_Ακίνητο', [
            ('Κωδικός', 'IfcIdentifier', code),
            ('Κωδικός_έργου', 'IfcIdentifier', AK['PROJECT_ID']),
            ('Κτίριο', 'IfcLabel', ktirio),
            ('Τύπος', 'IfcLabel', i['typ']),
            ('Τύπος_ονομασία', 'IfcLabel', AK['TYPOI'][i['typ']]),
            ('Θέση', 'IfcInteger', i['pos']),
            ('Όροφος_κωδικού', 'IfcInteger', i['fk']),
            ('Όροφοι_σχεδίου', 'IfcLabel', ', '.join(str(x) for x in i['levels'])),
        ], 'zoni/' + code)
    # έλεγχοι: επικαλύψεις στον ίδιο όροφο
    epik = []
    for i, x in enumerate(xoroi):
        for y in xoroi[i + 1:]:
            if x['orofos'] == y['orofos']:
                a2 = x['_poly'].intersection(y['_poly']).area / 1e6
                if a2 > 0.001:
                    epik.append('%s ∩ %s (όροφος %s): %.4f τ.μ.' % (x['kodikos'], y['kodikos'], x['orofos'], a2))
    for x in xoroi:
        x.pop('_poly')
    R['xoroi'] = xoroi
    R['zones'] = len(zones)
    R['epikalypseis'] = epik
    R['plithos'] = len(xoroi)
    return R


# ------------------------------------------------------------------------------------------------- αλλαγή: layers
def allagi_layers(f, a, rep):
    import ifc_se_montelo3d as ISM          # ο πίνακας LAYERS ζει ΜΙΑ φορά (στον προσαρμογέα)· από εδώ μπαίνει στο IFC
    LAYERS = ISM.LAYERS
    R = rep.setdefault('layers', OrderedDict())
    if f.by_type('IfcPresentationLayerAssignment'):
        raise SystemExit('ΣΤΟΠ: το IFC έχει ήδη layers — η αλλαγή «layers» είναι για αρχείο χωρίς layers')
    perigrafi = ('Layer του μοντέλου κτιρίου Α — πίνακας layers του C4D (παγωμένος 16/12/2026 20:07)· από 17/12/2026 '
                 'η μία πηγή του layer είναι αυτό το IFC (C-07, Κ-099)')
    groups = OrderedDict()
    xoris = 0
    for el in f.by_type('IfcElement'):
        if el.Representation is None:
            continue
        reps = [r for r in el.Representation.Representations if r.RepresentationIdentifier == 'Body']
        if not reps:
            continue
        ly = (uel.get_pset(el, 'PGH_C4D') or {}).get('Layer_C4D')
        if not ly:
            xoris += 1
            continue
        groups.setdefault(ly, []).extend(reps)
    agnwsta = []
    out = OrderedDict()
    for ly in list(LAYERS) + [k for k in groups if k not in LAYERS]:
        if ly not in groups:
            continue
        if ly in LAYERS:
            st = surface_style(f, 'LAYER_' + ly, LAYERS[ly], 0.0)
            f.create_entity('IfcPresentationLayerWithStyle', Name=ly, Description=perigrafi, AssignedItems=groups[ly],
                            Identifier=None, LayerOn=True, LayerFrozen=False, LayerBlocked=False, LayerStyles=[st])
        else:
            agnwsta.append(ly)
            f.create_entity('IfcPresentationLayerAssignment', Name=ly, Description=perigrafi + ' — χωρίς χρώμα στον πίνακα',
                            AssignedItems=groups[ly], Identifier=None)
        out[ly] = {'stoixeia': len(groups[ly]), 'xroma': LAYERS.get(ly)}
    # χώροι ακινήτων: δικό τους layer, κρυφό από προεπιλογή
    sp_reps = [r for s in f.by_type('IfcSpace') if s.Representation for r in s.Representation.Representations
               if r.RepresentationIdentifier == 'Body']
    if sp_reps:
        st = surface_style(f, 'LAYER_' + XOROI_LAYER, XOROI_XROMA, XOROI_DIAFANEIA)
        f.create_entity('IfcPresentationLayerWithStyle', Name=XOROI_LAYER,
                        Description='Χώροι ακινήτων (IfcSpace, μικτό ίχνος) — κρυφοί από προεπιλογή (C-07)',
                        AssignedItems=sp_reps, Identifier=None, LayerOn=False, LayerFrozen=False, LayerBlocked=False,
                        LayerStyles=[st])
        out[XOROI_LAYER] = {'stoixeia': len(sp_reps), 'xroma': list(XOROI_XROMA), 'krymmeno': True}
    R['layers'] = out
    R['xoris_layer_c4d'] = xoris
    R['agnwsta'] = agnwsta
    R['stoixeia_me_layer'] = sum(v['stoixeia'] for k, v in out.items() if k != XOROI_LAYER)
    return R


# ------------------------------------------------------------------------------------------- αλλαγή: xoroi_oriwn (1.1)
def allagi_xoroi_oriwn(f, a, rep):
    E = load_ergo(a['ergo'])
    AK = E['AKINITA']
    ax = float(E.get('ARMOS_X', 1e9)) * 1000.0
    O = json.load(open(a['oria'], encoding='utf-8'))
    ktirio = a.get('ktirio') or 'Α'
    lat = AK['KTIRIO_LAT'][ktirio]
    body = body_context(f)
    storeys = {s.Name: s for s in f.by_type('IfcBuildingStorey')}
    elev = {k: float(upl.get_local_placement(s.ObjectPlacement)[2, 3]) for k, s in storeys.items()}
    seira = sorted(storeys, key=lambda k: elev[k])
    upsos = ypsi_orofon(f, storeys, elev, seira)
    R = rep.setdefault('xoroi_oriwn', OrderedDict())
    R['pigi_orion'] = {'arxeio': os.path.basename(a['oria']), 'md5': md5(a['oria'])}
    pigi = 'AUTOCAD\\%s (md5 %s) — %s' % (os.path.basename(a['oria']), R['pigi_orion']['md5'][:8], (O.get('katastasi') or '')[:120])
    if not any(s.Name and rx_code(s.Name, lat) for s in f.by_type('IfcSpace')):
        raise SystemExit('ΣΤΟΠ: πρώτα η αλλαγή xoroi_akiniton (δεν υπάρχουν χώροι ακινήτων στο IFC)')
    if any(s.ObjectType in [k['otype'] for k in KATIGORIES.values()] for s in f.by_type('IfcSpace')):
        raise SystemExit('ΣΤΟΠ: το IFC έχει ήδη χώρους ορίων — η αλλαγή xoroi_oriwn γίνεται μία φορά')
    layers = {L.Name: L for L in f.by_type('IfcPresentationLayerWithStyle')}
    if XOROI_LAYER in layers and not layers[XOROI_LAYER].Identifier:
        layers[XOROI_LAYER].Identifier = XOROI_ISO13567
    styles, reps_ana_kat, nees = {}, OrderedDict((k, []) for k in KATIGORIES), []
    for kat, K in KATIGORIES.items():
        styles[kat] = surface_style(f, 'ΧΩΡΟΣ_' + K['otype'], K['xroma'], XOROI_DIAFANEIA)
    zone_rel = {r.RelatingGroup.Name: r for r in f.by_type('IfcRelAssignsToGroup') if r.RelatingGroup.is_a('IfcZone')}
    koina_zoni = []
    elegxoi = []
    diorthoseis = []
    for fl in sorted(O['orofoi'], key=int):
        sname = '%02d' % int(fl)
        if sname not in storeys:
            continue
        st = storeys[sname]
        Minv = np.linalg.inv(upl.get_local_placement(st.ObjectPlacement))
        H = upsos[sname]['ypsos_mm']
        apt = {s.Name: s for s in f.by_type('IfcSpace') if s.ObjectType is None and uel.get_aggregate(s) == st}
        apt_poly = {}
        for ak in O['orofoi'][fl]['akinita']:
            if ak['kodikos'] in apt:
                apt_poly[ak['kodikos']] = polygono_ifc(ak['oria'], Minv)[0]
                if ak.get('egkrisi'):
                    pset(f, apt[ak['kodikos']], 'PGH_Όρια_ιστορικό', [('Έγκριση', 'IfcText', ak['egkrisi'])],
                         'xoros/%s/%s' % (ak['kodikos'], sname))
        sto_orofo = []
        for kat, K in KATIGORIES.items():
            items = []
            for e in O['orofoi'][fl].get(kat, []):
                xs = [x * 1000.0 for pr in e['oria'] for x, _ in pr['ext']]
                b = 'Α' if max(xs) <= ax + 1.0 else ('Β' if min(xs) >= ax - 1.0 else None)
                if b is None:
                    raise SystemExit('ΣΤΟΠ: %s όροφος %s: όριο πάνω στον αρμό' % (kat, fl))
                if b != ktirio:
                    continue
                pw, pl = polygono_ifc(e['oria'], Minv, diorthoseis, '%s όροφος %s %s' % (kat, fl, e.get('idioktitis', '')))
                if kat == 'hmiypaiqrioi':
                    owner = e['idioktitis']
                elif kat == 'skales_plt':
                    cand = [(pw.intersection(q).area / pw.area, k) for k, q in apt_poly.items()]
                    cand = [k for r_, k in cand if r_ > 0.999]
                    if len(cand) != 1:
                        raise SystemExit('ΣΤΟΠ: χώρος σκάλας όροφος %s: ιδιοκτήτης %s' % (fl, cand))
                    owner = cand[0]
                else:
                    owner = None
                if owner is not None and (owner not in zone_rel or not rx_code(owner, lat)):
                    raise SystemExit('ΣΤΟΠ: %s όροφος %s: ιδιοκτήτης %s χωρίς IfcZone' % (kat, fl, owner))
                c = pw.representative_point()
                items.append((owner or '', round(c.x, 0), round(c.y, 0), e, pw, pl))
            items.sort(key=lambda t: (t[0], t[1], t[2]))
            n_owner = Counter()
            for owner, _, _, e, pw, pl in items:
                n_owner[owner] += 1
                i = n_owner[owner]
                key = '%s/%s/%s/%d' % (kat, sname, owner or 'ΚΟΙΝΟΧΡΗΣΤΑ_' + ktirio, i)
                P, T, vol, kleisto = prisma(pl, H)
                if not kleisto:
                    raise SystemExit('ΣΤΟΠ: %s: το πρίσμα δεν κλείνει' % key)
                name = ('%s %s-%d' % (owner, K['syntomo'], i)) if owner else ('%s-%s.%d' % (K['syntomo'], sname, i))
                long = '%s %d — %s' % (K['onoma'], i, owner) if owner else '%s — όροφος %s, κτίριο %s' % (K['onoma'], sname, ktirio)
                ptype = 'USERDEFINED'
                sp = xoros_ifc(f, st, body, styles[kat], P, T, gid('xoros_oriou/' + key), name, long, K['perigrafi'], ptype,
                               otype=K['otype'], comp=K['comp'])
                area_m2 = pw.area / 1e6
                pset(f, sp, 'Pset_SpaceCommon', [('IsExternal', 'IfcBoolean', K['external'])], 'oriou/' + key)
                pset(f, sp, 'PGH_Χώρος_ακινήτου', [
                    ('Κωδικός_ακινήτου', 'IfcIdentifier', owner),
                    ('Κατηγορία_ορίου', 'IfcLabel', K['otype']),
                    ('Layer_DWG', 'IfcIdentifier', K['iso']),
                    ('Πηγή_ορίων', 'IfcText', pigi),
                ], 'oriou/' + key)
                if e.get('allagi'):
                    pset(f, sp, 'PGH_Όρια_ιστορικό', [('Αλλαγή', 'IfcText', e['allagi'])], 'oriou/' + key)
                qto(f, sp, 'Qto_SpaceBaseQuantities', ISO9836, [
                    ('IfcQuantityLength', 'Height', round(H, 1)),
                    ('IfcQuantityLength', 'GrossPerimeter', round(pw.exterior.length, 1)),
                    ('IfcQuantityArea', 'GrossFloorArea', round(area_m2, 4)),
                    ('IfcQuantityVolume', 'GrossVolume', round(vol / 1e9, 4)),
                ], 'oriou/' + key)
                reps_ana_kat[kat].append(sp.Representation.Representations[0])
                if K['comp'] == 'PARTIAL':
                    f.create_entity('IfcRelAggregates', GlobalId=gid('xoros_meros/' + key), RelatingObject=apt[owner], RelatedObjects=[sp])
                else:
                    sto_orofo.append(sp)
                if kat == 'hmiypaiqrioi':
                    r_ = zone_rel[owner]
                    r_.RelatedObjects = list(r_.RelatedObjects) + [sp]
                elif kat == 'koina_toixoi':
                    koina_zoni.append(sp)
                d_ = round(area_m2 - float(e.get('emvado') or 0.0), 4)
                elegxoi.append(OrderedDict([('katigoria', kat), ('orofos', sname), ('onoma', name), ('idioktitis', owner),
                                            ('gid', sp.GlobalId), ('emvado_m2', round(area_m2, 4)), ('emvado_oria', e.get('emvado')),
                                            ('diafora_m2', d_), ('ypsos_mm', H), ('ogkos_m3', round(vol / 1e9, 4)), ('kleisto', kleisto)]))
                nees.append(sp)
        if sto_orofo:
            f.create_entity('IfcRelAggregates', GlobalId=gid('xoriki_domi/storey/%s/xoroi_oriwn' % sname), RelatingObject=st,
                            RelatedObjects=sto_orofo)
    if koina_zoni:
        zn = 'ΚΟΙΝΟΧΡΗΣΤΑ_' + ktirio
        z = f.create_entity('IfcZone', GlobalId=gid('zoni/' + zn), Name=zn, LongName='Κοινόχρηστα κτιρίου ' + ktirio,
                            ObjectType='ΚΟΙΝΟΧΡΗΣΤΑ', Description='Κοινόχρηστοι χώροι / τοίχοι του κτιρίου (όρια ακινήτων)')
        f.create_entity('IfcRelAssignsToGroup', GlobalId=gid('zoni_meli/' + zn), RelatedObjects=koina_zoni, RelatingGroup=z)
    out = OrderedDict()
    for kat, K in KATIGORIES.items():
        if reps_ana_kat[kat]:
            stl = surface_style(f, 'LAYER_' + K['layer'], K['xroma'], XOROI_DIAFANEIA)
            f.create_entity('IfcPresentationLayerWithStyle', Name=K['layer'], Description=K['perigrafi'] + ' — κρυφό από προεπιλογή (C-07)',
                            AssignedItems=reps_ana_kat[kat], Identifier=K['iso'], LayerOn=False, LayerFrozen=False,
                            LayerBlocked=False, LayerStyles=[stl])
            out[K['layer']] = {'xoroi': len(reps_ana_kat[kat]), 'iso13567': K['iso']}
    R['layers'] = out
    R['xoroi'] = elegxoi
    R['plithos'] = len(nees)
    R['ana_katigoria'] = {k: len(v) for k, v in reps_ana_kat.items()}
    R['xeiroteri_diafora_m2'] = max([abs(x['diafora_m2']) for x in elegxoi] + [0.0])
    R['diorthoseis_geometrias'] = diorthoseis
    return R


# --------------------------------------------------------------------------------------- αλλαγή: katharismos_oriwn
GYRISMA_COS = -0.999                              # γωνία > ~177,4° ανάμεσα σε διαδοχικές ακμές = γύρισμα (αιχμή)
MEGISTI_ALLAGI_EMVADOU_MM2 = 1000.0               # 0,001 τ.μ. ανά χώρο — πάνω από αυτό ΣΤΟΠ (ο καθαρισμός δεν αλλάζει όρια)


def anoxi_oriwn_mm():
    """Ανοχή γεωμετρίας ορίων (χιλ.) — ΜΙΑ θέση (Κ-099): kanones_parametroi.json → IFC_ALLAGES.ORIA_MIA_PIGI.ANOXI_GEOMETRIAS_MM."""
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (os.path.join(here, '..', 'kanones_parametroi.json'), os.path.join(here, 'kanones_parametroi.json')):
        if os.path.isfile(p):
            v = ((json.load(open(p, encoding='utf-8')).get('IFC_ALLAGES') or {}).get('ORIA_MIA_PIGI') or {}).get('ANOXI_GEOMETRIAS_MM')
            if v is not None:
                return float(v)
    raise SystemExit('ΣΤΟΠ: λείπει IFC_ALLAGES.ORIA_MIA_PIGI.ANOXI_GEOMETRIAS_MM στο kanones_parametroi.json')


def elattomata_daktyliou(coords, tol):
    """Ανοιχτός δακτύλιος [(x, y)] → [(δείκτης, είδος, μήκη)]: ακμή < tol ή γύρισμα. Κοινό με το ifc_se_oria.py (φύλακας)."""
    n, out = len(coords), []
    for i in range(n):
        (ax, ay), (bx, by), (cx, cy) = coords[i - 1], coords[i], coords[(i + 1) % n]
        l1, l2 = float(np.hypot(bx - ax, by - ay)), float(np.hypot(cx - bx, cy - by))
        if l2 < tol:
            out.append((i, 'akmi', round(l1, 4), round(l2, 4)))
        elif l1 > 0 and ((bx - ax) * (cx - bx) + (by - ay) * (cy - by)) / (l1 * l2) < GYRISMA_COS:
            out.append((i, 'gyrisma', round(l1, 4), round(l2, 4)))
    return out


def katharise_daktylio(coords, tol):
    """Αφαιρεί κορυφές ώσπου να μη μείνει ακμή < tol ή γύρισμα. Σε μικρή ακμή φεύγει η κορυφή (από τις δύο) που αλλάζει
    λιγότερο το εμβαδό· σε γύρισμα φεύγει η κορυφή της αιχμής. Επιστρέφει (κορυφές, αφαιρέσεις)."""
    pts = [tuple(map(float, p)) for p in coords]
    log = []
    while len(pts) > 3:
        el = elattomata_daktyliou(pts, tol)
        if not el:
            break
        i, eidos, l1, l2 = el[0]
        n = len(pts)
        if eidos == 'akmi':
            cand = []
            for j in (i, (i + 1) % n):
                q = pts[:j] + pts[j + 1:]
                cand.append((abs(Polygon(q).area - Polygon(pts).area), j))
            j = min(cand)[1]
        else:
            j = i
        log.append({'eidos': eidos, 'koryfi': [round(pts[j][0], 2), round(pts[j][1], 2)], 'mikoi_mm': [l1, l2]})
        pts = pts[:j] + pts[j + 1:]
    return pts, log


def ixnos_topiko(fs):
    """Τριγωνικό στερεό χώρου (πρίσμα του prisma()) → (Polygon κάτω όψης στο τοπικό σύστημα, χιλ., ύψος)."""
    P = np.asarray(fs.Coordinates.CoordList, dtype=np.float64)
    z0, z1 = float(P[:, 2].min()), float(P[:, 2].max())
    tris = [Polygon([tuple(P[i, :2]) for i in t]) for t in np.asarray(fs.CoordIndex, dtype=np.int64) - 1
            if all(abs(P[i, 2] - z0) < 1e-6 for i in t)]
    g = shapely.ops.unary_union(tris)
    if g.geom_type != 'Polygon':
        raise SystemExit('ΣΤΟΠ: το ίχνος δεν είναι ένα πολύγωνο (%s)' % g.geom_type)
    if abs(z0) > 1e-6:
        raise SystemExit('ΣΤΟΠ: η κάτω όψη του χώρου δεν είναι στο 0 του τοπικού συστήματος (%.3f)' % z0)
    return g, z1 - z0


def orofos_xorou(sp):
    """Ο όροφος ενός IfcSpace: άμεσα (ELEMENT) ή μέσω του χώρου του διαμερίσματος (PARTIAL, χώρος σκάλας)."""
    agg = uel.get_aggregate(sp)
    if agg is not None and agg.is_a('IfcSpace'):
        agg = uel.get_aggregate(agg)
    return agg.Name if agg is not None else None


def istoriko_prosthese(f, sp, onoma, keimeno, key):
    """Ιδιότητα στο PGH_Όρια_ιστορικό: στο υπάρχον σύνολο αν υπάρχει, αλλιώς νέο (pset())."""
    for rel in sp.IsDefinedBy or []:
        ps = getattr(rel, 'RelatingPropertyDefinition', None)
        if ps is not None and ps.is_a('IfcPropertySet') and ps.Name == 'PGH_Όρια_ιστορικό':
            ps.HasProperties = list(ps.HasProperties) + [f.create_entity('IfcPropertySingleValue', Name=onoma,
                                                                         NominalValue=val(f, 'IfcText', keimeno))]
            return ps
    return pset(f, sp, 'PGH_Όρια_ιστορικό', [(onoma, 'IfcText', keimeno)], key)


def allagi_katharismos_oriwn(f, a, rep):
    import shapely.ops  # noqa: F401  (unary_union)
    tol = anoxi_oriwn_mm()
    R = rep.setdefault('katharismos_oriwn', OrderedDict())
    R['anoxi_mm'] = tol
    otypes = {None} | {K['otype'] for K in KATIGORIES.values()}
    xoroi, allages_ = [], []
    for sp in sorted(f.by_type('IfcSpace'), key=lambda s: s.GlobalId):
        if sp.ObjectType not in otypes or sp.Representation is None:
            continue
        if sp.ObjectType is None and not (uel.get_pset(sp, 'PGH_Χώρος_ακινήτου') or {}).get('Κωδικός_ακινήτου'):
            continue
        fss = [it for r in sp.Representation.Representations if (r.RepresentationIdentifier or '') == 'Body'
               for it in r.Items if it.is_a('IfcTriangulatedFaceSet')]
        if len(fss) != 1:
            raise SystemExit('ΣΤΟΠ: %s: %d στερεά Body (αναμενόταν 1)' % (sp.Name, len(fss)))
        fs = fss[0]
        g, H = ixnos_topiko(fs)
        xoroi.append(sp.GlobalId)
        ext, log = katharise_daktylio(list(g.exterior.coords)[:-1], tol)
        holes = []
        for h in g.interiors:
            hc, hl = katharise_daktylio(list(h.coords)[:-1], tol)
            holes.append(hc)
            log += hl
        if not log:
            continue
        g2 = Polygon(ext, holes)
        if not g2.is_valid:
            raise SystemExit('ΣΤΟΠ: %s: μη έγκυρο πολύγωνο μετά τον καθαρισμό (%s)' % (sp.Name, shapely.validation.explain_validity(g2)))
        dA = g2.area - g.area
        if abs(dA) > MEGISTI_ALLAGI_EMVADOU_MM2:
            raise SystemExit('ΣΤΟΠ: %s: ο καθαρισμός αλλάζει το εμβαδό κατά %.1f χιλ.²' % (sp.Name, dA))
        P, T, vol, kleisto = prisma(g2, H)
        if not kleisto:
            raise SystemExit('ΣΤΟΠ: %s: το νέο πρίσμα δεν κλείνει' % sp.Name)
        palia = fs.Coordinates
        fs.Coordinates = f.create_entity('IfcCartesianPointList3D', CoordList=[tuple(map(float, p)) for p in np.round(P, 2)])
        fs.CoordIndex = [tuple(int(i) + 1 for i in t) for t in T]
        f.remove(palia)
        timi = {'GrossPerimeter': ('LengthValue', round(g2.exterior.length, 1)), 'GrossFloorArea': ('AreaValue', round(g2.area / 1e6, 4)),
                'GrossVolume': ('VolumeValue', round(vol / 1e9, 4))}
        for rel in sp.IsDefinedBy or []:
            q = getattr(rel, 'RelatingPropertyDefinition', None)
            if q is not None and q.is_a('IfcElementQuantity') and q.Name == 'Qto_SpaceBaseQuantities':
                for x in q.Quantities:
                    if x.Name in timi:
                        setattr(x, timi[x.Name][0], float(timi[x.Name][1]))
        keim = 'C-07 P04 (%s): καθαρισμός γεωμετρίας — %d κορυφές έφυγαν (ακμές / γυρίσματα < %.1f χιλ.), εμβαδό %+.1f χιλ.²' % (
            a['xronos'][:10], len(log), tol, dA)
        istoriko_prosthese(f, sp, 'Καθαρισμός', keim, 'katharismos/' + sp.GlobalId)
        allages_.append(OrderedDict([('onoma', sp.Name), ('katigoria', sp.ObjectType or 'ΑΚΙΝΗΤΟ'), ('gid', sp.GlobalId),
                                     ('orofos', orofos_xorou(sp)),
                                     ('koryfes_prin', len(g.exterior.coords) - 1), ('koryfes_meta', len(ext)),
                                     ('emvado_prin_m2', round(g.area / 1e6, 6)), ('emvado_meta_m2', round(g2.area / 1e6, 6)),
                                     ('diafora_mm2', round(dA, 2)), ('afaireseis', log)]))
    R['xoroi_elegxthikan'] = len(xoroi)
    R['xoroi_allaxan'] = len(allages_)
    R['xeiroteri_diafora_mm2'] = max([abs(x['diafora_mm2']) for x in allages_] + [0.0])
    R['allages'] = allages_
    return R


def rx_code(code, lat):
    m = re.match(r'^([A-Z])-([A-Z]{2})-(Y?\d+)\.(\d{2,})$', code or '')
    return bool(m and m.group(1) == lat)


ALLAGES = OrderedDict([('xoroi_akiniton', allagi_xoroi_akiniton), ('layers', allagi_layers), ('xoroi_oriwn', allagi_xoroi_oriwn),
                       ('katharismos_oriwn', allagi_katharismos_oriwn)])


# ------------------------------------------------------------------------------------------------------------ main
def main():
    args = sys.argv[1:]

    def opt(name, default=None):
        if name in args:
            i = args.index(name)
            v = args[i + 1]
            del args[i:i + 2]
            return v
        return default
    allages = [x for x in (opt('--allages') or '').split(',') if x]
    a = {'anatheorisi': opt('--anatheorisi'), 'oria': opt('--oria'), 'ergo': opt('--ergo'), 'ktirio': opt('--ktirio', 'Α'),
         'xronos': opt('--xronos') or datetime.datetime.now().strftime('%Y-%m-%dT%H:%M:%S')}
    src, out = args[0], args[1]
    if not allages or any(x not in ALLAGES for x in allages):
        raise SystemExit('δώσε --allages από: %s' % ', '.join(ALLAGES))
    if os.path.abspath(src) == os.path.abspath(out):
        raise SystemExit('ΣΤΟΠ: η έξοδος πρέπει να είναι άλλο αρχείο (το IFC εισόδου μόνο διαβάζεται)')
    t0 = time.time()
    f = ifcopenshell.open(src)
    if f.schema_identifier != SXHMA:
        raise SystemExit('ΣΤΟΠ: σχήμα %s (αναμενόταν %s)' % (f.schema_identifier, SXHMA))
    rep = OrderedDict()
    rep['ekdosi'] = 'ifc_allages.py ' + EKDOSI
    rep['eisodos'] = {'arxeio': os.path.basename(src), 'md5': md5(src), 'bytes': os.path.getsize(src)}
    rep['anatheorisi'] = a['anatheorisi']
    rep['allages'] = allages
    n0 = Counter(e.is_a() for e in f)
    for x in allages:
        ALLAGES[x](f, a, rep)
    n1 = Counter(e.is_a() for e in f)
    rep['nees_ontotites'] = {k: n1[k] - n0.get(k, 0) for k in sorted(n1) if n1[k] != n0.get(k, 0)}
    # κεφαλίδα: σταθερός χρόνος, ίχνος της αλλαγής (η ViewDefinition μένει πρώτη)
    f.header.file_name.name = os.path.basename(out)
    f.header.file_name.time_stamp = a['xronos']
    d = list(f.header.file_description.description)
    d = [x for x in d if not x.startswith('ifc_allages.py')]
    d.append('ifc_allages.py %s %s: %s' % (EKDOSI, a['anatheorisi'] or '-', ', '.join(allages)))
    f.header.file_description.description = tuple(d)
    os.makedirs(os.path.dirname(os.path.abspath(out)) or '.', exist_ok=True)
    f.write(out)
    rep['exodos'] = {'arxeio': os.path.basename(out), 'md5': md5(out), 'bytes': os.path.getsize(out), 'xronos_kefalidas': a['xronos']}
    # έλεγχος σχήματος του αρχείου που γράφτηκε
    g = ifcopenshell.open(out)
    log = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(g, log)
    rep['elegxos_sxhmatos'] = {'sfalmata': len(log.statements), 'deigma': [str(s.get('message'))[:200] for s in log.statements[:10]]}
    rep['xronos_s'] = round(time.time() - t0, 1)
    base = os.path.splitext(out)[0]
    json.dump(rep, open(base + '_ΑΝΑΦΟΡΑ.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in rep.items() if k not in ('xoroi_akiniton',)}, ensure_ascii=False, indent=1)[:4000])


if __name__ == '__main__':
    main()
