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
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun

EKDOSI = '1.1 (17/12/2026)'   # 1.1: + χώροι IfcSpace → montelo_3d_xoroi.json (C-07, σημ. 18)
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


def layer_of(rep, items):
    """IfcPresentationLayerAssignment: πρώτα στο στοιχείο γεωμετρίας, μετά στην αναπαράσταση."""
    for obj in list(items) + [rep]:
        for la in (getattr(obj, 'LayerAssignment', None) or getattr(obj, 'LayerAssignments', None) or []):
            return la
    return None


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
    for el in f.by_type('IfcElement'):
        R = el.Representation
        if R is None:
            continue
        reps = [r for r in R.Representations if (r.RepresentationIdentifier or '') == 'Body']
        fs = [(r, it) for r in reps for it in r.Items if it.is_a('IfcTriangulatedFaceSet')]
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
        if pc.get('Υλικό_C4D') and pc['Υλικό_C4D'] != mname:
            cnt['yliko_pset_diaferei'] += 1
        if ss_item is not None and ss_item.Name != mname:
            cnt['yliko_styl_diaferei'] += 1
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
        for _, it in fs:
            P = np.asarray(it.Coordinates.CoordList, dtype=np.float64)
            P = (np.c_[P, np.ones(len(P))] @ M.T)[:, :3] * sc
            T = np.asarray(it.CoordIndex, dtype=np.int64) - 1
            Ps.append(P)
            Is.append(T[:, [0, 2, 1]] + nn)            # αντίστροφη της εναλλαγής του c4d_se_ifc (κατοπτρισμός αξόνων)
            nn += len(P)
            if len(fs) > 1:
                cnt['polla_facesets'] += 1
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
        (objs if k is not None else newk).append(o)
        cnt['stoixeia'] += 1
        cnt['trigwna'] += nt
        cnt['simeia'] += len(W)
    fb.close()
    # 1.1 (C-07 · σημ. 18 · Κ-099): χώροι IfcSpace → montelo_3d_xoroi.json (ίδιος μετασχηματισμός με τα στοιχεία)
    xoroi, xlayers = [], {}
    for sp in sorted(f.by_type('IfcSpace'), key=lambda s: s.GlobalId):
        R = sp.Representation
        if R is None:
            cnt['xoros_xwris_geometria'] += 1
            continue
        reps = [r for r in R.Representations if (r.RepresentationIdentifier or '') == 'Body']
        fs = [(r, it) for r in reps for it in r.Items if it.is_a('IfcTriangulatedFaceSet')]
        if not fs:
            cnt['xoros_xwris_trigwna'] += 1
            continue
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
        P = np.vstack(Ps)
        W = np.empty_like(P)
        W[:, 0] = P[:, 0] / 10.0 + TX
        W[:, 1] = P[:, 2] / 10.0
        W[:, 2] = P[:, 1] / 10.0 + TZ
        la = layer_of(fs[0][0], [it for _, it in fs])
        ly = la.Name if la is not None else '-'
        if ly not in xlayers:
            col, tr = None, 0.0
            if la is not None and la.is_a('IfcPresentationLayerWithStyle'):
                for s_ in la.LayerStyles or []:
                    if s_.is_a('IfcSurfaceStyle'):
                        col, tr = style_rgb_tr(s_)
            if col is None:
                ss = surface_style(fs[0][1])
                col, tr = style_rgb_tr(ss) if ss is not None else ([0.35, 0.63, 0.9], 0.75)
            xlayers[ly] = {'col': [round(c, 4) for c in col], 'diafaneia': round(tr, 4),
                           'orato': bool(la.LayerOn) if la is not None and la.is_a('IfcPresentationLayerWithStyle') else True}
        zoni = None
        for rel in list(getattr(sp, 'HasAssignments', None) or []) + list(getattr(meros_tou, 'HasAssignments', None) or []):
            if rel.is_a('IfcRelAssignsToGroup') and rel.RelatingGroup.is_a('IfcZone'):
                z = rel.RelatingGroup
                zoni = {'gid': z.GlobalId, 'kod': z.Name, 'onoma': z.LongName, 'eidos': z.ObjectType}
        q = uel.get_pset(sp, 'Qto_SpaceBaseQuantities') or {}
        pg = uel.get_pset(sp, 'PGH_Χώρος_ακινήτου') or {}
        xoroi.append({'gid': sp.GlobalId, 'kod': sp.Name, 'n': sp.LongName or sp.Name,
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
        cnt['xoroi'] += 1
    if xoroi:
        xm = {'v': 1, 'eggrafo': os.path.basename(src) + ((' ' + rev) if rev else ''), 'xronos': ts, 'monades': 'cm (όπως montelo_3d.json)',
              'prosarmogeas': 'ifc_se_montelo3d.py ' + EKDOSI, 'layers': xlayers, 'xoroi': xoroi}
        with open(os.path.join(out, 'montelo_3d_xoroi.json'), 'w', encoding='utf-8') as fx:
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
    rep.append('όροφος από τη διαδρομή C4D ≠ IfcBuildingStorey: %d' % cnt['orofos_diadromis_ne_ifc'])
    rep.append('χώροι IfcSpace → montelo_3d_xoroi.json: %d (layers %s) · χωρίς γεωμετρία %d · χωρίς τρίγωνα %d'
               % (cnt['xoroi'], ', '.join(sorted(xlayers)) or '-', cnt['xoros_xwris_geometria'], cnt['xoros_xwris_trigwna']))
    rep.append('montelo_3d.bin %.1f MB · χρόνος %.1f s' % (os.path.getsize(os.path.join(out, 'montelo_3d.bin')) / 1048576.0, time.time() - t0))
    open(os.path.join(out, 'ifc_se_montelo3d_anafora.txt'), 'w', encoding='utf-8').write('\n'.join(rep) + '\n')
    print('\n'.join(rep))


if __name__ == '__main__':
    main()
