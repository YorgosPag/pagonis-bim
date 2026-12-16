#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
c4d_se_ifc.py — C-03 της μετάβασης στο Blender / Bonsai (εγχ. §85, Κ-085).

Μετατρέπει την πλήρη εξαγωγή του μοντέλου C4D (`ΜΟΝΤΕΛΟ_3D\\montelo_3d.json / .bin`, από το
`eksagwgi_3d_c4d.py`, μόνο ανάγνωση) σε μοντέλο IFC 4.3 (IFC4X3_ADD2, ISO 16739-1:2024):

  - έργο / οικόπεδο / κτίριο / όροφοι (κωδικοί επιπέδων 00…06, RF κατά ISO 19650)·
  - μονάδες χιλιοστά· συντεταγμένες του τοπικού συστήματος των σχεδίων (Tekton / DWG)·
  - γεωαναφορά IfcMapConversion → ΕΓΣΑ 87 (EPSG:2100) από το `ΓΕΩΑΝΑΦΟΡΑ.json`·
  - κάθε στοιχείο του C4D = ένα στοιχείο IFC με τριγωνική γεωμετρία (IfcTriangulatedFaceSet,
    επίπεδο «Reference View»), κλάση κατά τους κανόνες `IFC_KATATAXI`, υλικό κατά όνομα με χρώμα,
    όνομα / διαδρομή / layer / User Data σε σύνολα ιδιοτήτων PGH_C4D / PGH_Στοιχείο·
  - κουφώματα (ΚΟΥΦΩΜΑ_*) → IfcWindow / IfcDoor με τα μέρη τους (IfcRelAggregates)· σκάλες → IfcStair·
  - σταθερά GlobalId (uuid5 από PGH_ID), ώστε κάθε νέα μετατροπή να κρατά τις ίδιες ταυτότητες·
    σταθερά και τα GlobalId των 3 IfcRelAggregates της χωρικής δομής (έκδ. 1.0.1, εύρημα 1 του BLD-05).

Δεν αλλάζει κανένα αρχείο εισόδου. Γράφει: <έξοδος>.ifc + <έξοδος>_ΑΝΑΦΟΡΑ.json / .md.

Χρήση:
  python3 c4d_se_ifc.py --montelo <φάκελος ΜΟΝΤΕΛΟ_3D> --georef <ΓΕΩΑΝΑΦΟΡΑ.json>
                        --kanones <ifc_katataxi.json | kanones_parametroi.json> --exodos <αρχείο.ifc>
                        [--orofoi 2] [--elegxos]

Βάση: ISO 16739-1:2024 · buildingSMART IFC Reference View · ISO 19650-1 / -2 · ISO 12006-2.
"""
import argparse
import datetime
import hashlib
import json
import math
import os
import re
import sys
import time
import uuid
from collections import Counter, defaultdict

import numpy as np
import ifcopenshell
import ifcopenshell.api
import ifcopenshell.guid
import ifcopenshell.validate

EKDOSI = '1.0.1 (16/12/2026)'
SCHEMA = 'IFC4X3_ADD2'
NS = uuid.uuid5(uuid.NAMESPACE_URL, 'https://pagonis-ecobuild.gr/KOLEVO')
MAX_LABEL = 255


def gid(key):
    return ifcopenshell.guid.compress(uuid.uuid5(NS, key).hex)


def md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def load_rules(path):
    d = json.load(open(path, encoding='utf-8'))
    if 'IFC_KATATAXI' in d:
        d = d['IFC_KATATAXI']
    rules = []
    for r in d['KANONES']:
        rules.append(dict(r, _on=re.compile(r['onoma']), _ly=re.compile(r['layer']) if r.get('layer') else None,
                          _dr=re.compile(r['diadromi']) if r.get('diadromi') else None))
    synola = [dict(s, _tm=re.compile(s['tmima'])) for s in d['SYNOLA']]
    d['_proth'] = re.compile(d['PROTHEMATA_ALLAGWN']) if d.get('PROTHEMATA_ALLAGWN') else None
    return d, rules, synola


def classify(o, rules, prothemata=None):
    r = _classify(o['n'], o, rules)
    if r is None and prothemata is not None:
        n2 = prothemata.sub('', o['n'])
        if n2 != o['n']:
            r = _classify(n2, o, rules)
    return r


def _classify(name, o, rules):
    for r in rules:
        if not r['_on'].search(name):
            continue
        if r['_ly'] and not r['_ly'].search(o['ly'] or ''):
            continue
        if r['_dr'] and not r['_dr'].search(o['p']):
            continue
        return r
    return None


def floor_of(o, orofoi):
    """Αριθμός ορόφου 0…7 (7 = στέγη). Πρώτα ο όροφος του C4D, μετά η διαδρομή, μετά το ύψος."""
    if o['f'] is not None:
        return int(o['f'])
    if o['top'] == 'ΣΤΕΓΗ':
        return 7
    m = re.search(r'_ΟΡΟΦΟΣ_(\d)', o['p'])
    if m:
        return int(m.group(1))
    if '_ΙΣΟΓΕΙΟ' in o['p']:
        return 0
    if '_ΣΤΕΓΗ' in o['p']:
        return 7
    ymin = o['bb'][1]
    f = int(math.floor((ymin + 1.0 - orofoi['L_OFS']) / orofoi['L_STEP']))
    return max(0, min(7, f))


class Mesh:
    __slots__ = ('P', 'T', 'closed', 'flipped', 'vol', 'area', 'dropped', 'area_raw')


def build_mesh(pts_cm, tris, tx, tz):
    """C4D (X, Y πάνω, Z, εκ., αριστερόστροφο) → IFC (x, y, z πάνω, χιλ., δεξιόστροφο)."""
    P = np.empty((len(pts_cm), 3), dtype=np.float64)
    P[:, 0] = (pts_cm[:, 0].astype(np.float64) - tx) * 10.0
    P[:, 1] = (pts_cm[:, 2].astype(np.float64) - tz) * 10.0
    P[:, 2] = pts_cm[:, 1].astype(np.float64) * 10.0
    T = tris[:, [0, 2, 1]].astype(np.int64)          # η εναλλαγή αξόνων είναι κατοπτρισμός → αντιστροφή φοράς
    a0, b0, c0 = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    area_raw = float(np.linalg.norm(np.cross(b0 - a0, c0 - a0), axis=1).sum() / 2.0)
    # συγκόλληση κορυφών στο 0,01 χιλ. (ακρίβεια float32 της εξαγωγής ≈ 0,005 χιλ.)
    Pr = np.round(P, 2)
    U, inv = np.unique(Pr, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    T = inv[T]
    keep = (T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])
    m = Mesh()
    m.dropped = int((~keep).sum())
    T = T[keep]
    # κλειστό στερεό: κάθε ακμή ακριβώς σε 2 τρίγωνα
    closed = False
    if len(T):
        E = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
        _, cnt = np.unique(E, axis=0, return_counts=True)
        closed = bool((cnt == 2).all())
    a, b, c = U[T[:, 0]], U[T[:, 1]], U[T[:, 2]]
    cr = np.cross(b - a, c - a)
    area = float(np.linalg.norm(cr, axis=1).sum() / 2.0)
    vol = float(np.einsum('ij,ij->i', a, np.cross(b, c)).sum() / 6.0) if len(T) else 0.0
    flipped = False
    if closed and vol < 0:
        T = T[:, [0, 2, 1]]
        vol = -vol
        flipped = True
    m.P, m.T, m.closed, m.flipped, m.vol, m.area, m.area_raw = U, T, closed, flipped, vol, area, area_raw
    return m


def prop_value(f, v):
    if isinstance(v, bool):
        return f.create_entity('IfcBoolean', v)
    if isinstance(v, int):
        return f.create_entity('IfcInteger', v)
    if isinstance(v, float):
        return f.create_entity('IfcReal', v)
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    return f.create_entity('IfcLabel' if len(s) <= MAX_LABEL else 'IfcText', s)


def add_pset(f, obj, name, props, key):
    sv = [f.create_entity('IfcPropertySingleValue', Name=k, NominalValue=prop_value(f, v))
          for k, v in props.items() if v is not None and v != '']
    if not sv:
        return
    ps = f.create_entity('IfcPropertySet', GlobalId=gid('pset/' + name + '/' + key), Name=name, HasProperties=sv)
    f.create_entity('IfcRelDefinesByProperties', GlobalId=gid('rdp/' + name + '/' + key),
                    RelatedObjects=[obj], RelatingPropertyDefinition=ps)


def placement(f, rel_to, xyz):
    loc = f.create_entity('IfcCartesianPoint', [float(x) for x in xyz])
    ax = f.create_entity('IfcAxis2Placement3D', Location=loc)
    return f.create_entity('IfcLocalPlacement', PlacementRelTo=rel_to, RelativePlacement=ax)


def compound(deg):
    s = -1 if deg < 0 else 1
    d = abs(deg)
    D = int(d)
    M = int((d - D) * 60)
    S = int(((d - D) * 60 - M) * 60)
    U = int(round(((((d - D) * 60 - M) * 60) - S) * 1e6))
    return [s * D, s * M, s * S, s * U]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--montelo', required=True)
    ap.add_argument('--georef', required=True)
    ap.add_argument('--kanones', required=True)
    ap.add_argument('--exodos', required=True)
    ap.add_argument('--orofoi', default='')
    ap.add_argument('--elegxos', action='store_true')
    a = ap.parse_args()
    t0 = time.time()

    jpath = os.path.join(a.montelo, 'montelo_3d.json')
    bpath = os.path.join(a.montelo, 'montelo_3d.bin')
    D = json.load(open(jpath, encoding='utf-8'))
    BIN = np.fromfile(bpath, dtype=np.uint8)
    G = json.load(open(a.georef, encoding='utf-8'))
    K, rules, synola = load_rules(a.kanones)
    OR = K['OROFOI']
    if D.get('monades') != 'cm':
        sys.exit('μονάδες εξαγωγής όχι cm')
    TX, TZ = 4817.6, 3677.4                                  # ergo_kolokytha.py MODEL_TX: X = 100x + TX, Z = 100y + TZ
    keep_f = set(int(x) for x in a.orofoi.split(',') if x.strip()) if a.orofoi else None

    f = ifcopenshell.file(schema=SCHEMA)
    api = ifcopenshell.api.run
    project = api('root.create_entity', f, ifc_class='IfcProject', name='KOLEVO')
    project.GlobalId = gid('project')
    project.LongName = 'Ζέρβα – Κολοκυθά, Σμύρνης, Εύοσμος'
    project.Description = 'Μοντέλο κτιρίου Α από το C4D (ΚΟΛΟΚΥΘΑ_ΚΥΡΙΟ) — c4d_se_ifc.py %s' % EKDOSI
    api('unit.assign_unit', f, length={'is_metric': True, 'raw': 'MILLIMETERS'})
    ctx = api('context.add_context', f, context_type='Model')
    body = api('context.add_context', f, context_type='Model', context_identifier='Body', target_view='MODEL_VIEW', parent=ctx)

    # γεωαναφορά: τοπικό (μ.) → ΕΓΣΑ 87
    th = math.radians(G['stroph_deg'])
    metre = f.create_entity('IfcSIUnit', UnitType='LENGTHUNIT', Name='METRE')
    crs = f.create_entity('IfcProjectedCRS', Name='EPSG:2100', Description='GGRS87 / Greek Grid (ΕΓΣΑ 87)',
                          GeodeticDatum='GGRS87', MapUnit=metre)
    H0 = G['ypsos']['H_ref_abs'] - G['ypsos']['C4D_Y_ref_cm'] / 100.0   # απόλυτο ύψος του 0 του μοντέλου
    f.create_entity('IfcMapConversion', SourceCRS=ctx, TargetCRS=crs, Eastings=float(G['metatopisi'][0]),
                    Northings=float(G['metatopisi'][1]), OrthogonalHeight=float(H0),
                    XAxisAbscissa=math.cos(th), XAxisOrdinate=math.sin(th), Scale=0.001)

    site = api('root.create_entity', f, ifc_class='IfcSite', name='ΟΙΚΟΠΕΔΟ')
    site.GlobalId = gid('site')
    site.LongName = 'Οικόπεδο Ζέρβα – Κολοκυθά, Σμύρνης, Εύοσμος'
    lon, lat = G['topiko_0_0_wgs84']
    site.RefLatitude, site.RefLongitude, site.RefElevation = compound(lat), compound(lon), float(H0 * 1000.0)
    bld = api('root.create_entity', f, ifc_class='IfcBuilding', name='A')
    bld.GlobalId = gid('building/A')
    bld.LongName = 'Κτίριο Α'
    # σταθερά GlobalId και στις σχέσεις της χωρικής δομής (το assign_object δίνει τυχαίο — εύρημα 1 BLD-05)
    rel = api('aggregate.assign_object', f, products=[site], relating_object=project)
    rel.GlobalId = gid('xoriki_domi/project/site')
    rel = api('aggregate.assign_object', f, products=[bld], relating_object=site)
    rel.GlobalId = gid('xoriki_domi/site/building/A')
    site.ObjectPlacement = placement(f, None, (0, 0, 0))
    bld.ObjectPlacement = placement(f, site.ObjectPlacement, (0, 0, 0))

    storeys, elev = {}, {}
    for n, code, long in OR['LISTA']:
        z = (OR['L_OFS'] + n * OR['L_STEP']) * 10.0
        st = api('root.create_entity', f, ifc_class='IfcBuildingStorey', name=code)
        st.GlobalId = gid('storey/' + code)
        st.LongName, st.Elevation = long, z
        st.ObjectPlacement = placement(f, bld.ObjectPlacement, (0, 0, z))
        storeys[n], elev[n] = st, z
    rel = api('aggregate.assign_object', f, products=[storeys[n] for n in sorted(storeys)], relating_object=bld)
    rel.GlobalId = gid('xoriki_domi/building/A/storeys')
    rel.RelatedObjects = [storeys[n] for n in sorted(storeys)]   # σταθερή σειρά (το assign_object περνά από set)

    # υλικά + χρώματα
    mats, styles = {}, {}
    for mn, md in D['mats'].items():
        col = md.get('col') or [0.7, 0.7, 0.7]
        br = md.get('br') or 1.0
        rgb = [max(0.0, min(1.0, c * br)) for c in col]
        tr = 0.0
        if md.get('ut'):
            tr = max(0.0, min(0.95, (md.get('tbr') or 1.0) * sum(md.get('tcol') or [1, 1, 1]) / 3.0))
        colour = f.create_entity('IfcColourRgb', Name=None, Red=rgb[0], Green=rgb[1], Blue=rgb[2])
        shading = f.create_entity('IfcSurfaceStyleShading', SurfaceColour=colour, Transparency=tr)
        ss = f.create_entity('IfcSurfaceStyle', Name=mn, Side='BOTH', Styles=[shading])
        m = f.create_entity('IfcMaterial', Name=mn, Category=mn.split('_')[0])
        si = f.create_entity('IfcStyledItem', Item=None, Styles=[ss])
        srep = f.create_entity('IfcStyledRepresentation', ContextOfItems=body, RepresentationIdentifier='Style',
                               RepresentationType='Material', Items=[si])
        f.create_entity('IfcMaterialDefinitionRepresentation', RepresentedMaterial=m, Representations=[srep])
        props = {}
        if md.get('bmp'):
            props['Υφή'] = 'tex\\' + md['bmp'].replace('/', '\\').split('\\')[-1]
        if props:
            mp = [f.create_entity('IfcPropertySingleValue', Name=k, NominalValue=f.create_entity('IfcLabel', v)) for k, v in props.items()]
            f.create_entity('IfcMaterialProperties', Name='PGH_Υλικό', Properties=mp, Material=m)
        mats[mn], styles[mn] = m, ss

    # σύνολα (κουφώματα, σκάλες): ανά διαδρομή, χωρισμένα χωρικά (αντίγραφα με ίδιο όνομα)
    objs = D['objs']
    rep = {'eisodos': {'json': md5(jpath), 'bin': md5(bpath), 'stoixeia': len(objs), 'xronos_eksagwgis': D.get('xronos')},
           'klaseis': Counter(), 'proxy': [], 'dipla_pgh_id': [], 'kleista': 0, 'anoixta': 0, 'antistrofes': 0,
           'ekfylismena_trigwna': 0, 'synola': Counter(), 'orofoi': Counter(),
           # αρχικές τιμές: γράφονται πάντα, και όταν η συγκόλληση δεν αλλάζει τίποτα (εύρημα 2 BLD-05)
           'emvadon_pigis_mm2': 0.0, 'emvadon_ifc_mm2': 0.0, 'xeiroteri_apoklisi_syngollisis': 0.0}
    seen_pgh = Counter()
    asm_parts = defaultdict(list)
    sel = []
    for o in objs:
        fl = floor_of(o, OR)
        if keep_f is not None and fl not in keep_f:
            continue
        sel.append((o, fl))
        segs = o['p'].split('/')[:-1]
        for i, s in enumerate(segs):
            hit = next((S for S in synola if S['_tm'].search(s)), None)
            if hit:
                asm_parts[('/'.join(segs[:i + 1]), id(hit))].append(o['k'])
                o['_asm'] = ('/'.join(segs[:i + 1]), hit)
                break

    # χωρικός διαχωρισμός ομώνυμων συνόλων (union-find στα bbox με ανοχή 2 εκ.)
    bbk = {o['k']: o['bb'] for o, _ in sel}
    asm_of = {}
    asm_list = []
    for (path, _), ks in asm_parts.items():
        par = {k: k for k in ks}

        def fnd(x):
            while par[x] != x:
                par[x] = par[par[x]]
                x = par[x]
            return x
        for i in range(len(ks)):
            bi = bbk[ks[i]]
            for j in range(i + 1, len(ks)):
                bj = bbk[ks[j]]
                if all(bi[t] <= bj[t + 3] + 2 and bj[t] <= bi[t + 3] + 2 for t in range(3)):
                    par[fnd(ks[i])] = fnd(ks[j])
        groups = defaultdict(list)
        for k in ks:
            groups[fnd(k)].append(k)
        for n_, (r, g) in enumerate(sorted(groups.items(), key=lambda x: min(x[1]))):
            aid = len(asm_list)
            asm_list.append({'path': path, 'idx': n_, 'members': sorted(g)})
            for k in g:
                asm_of[k] = aid

    elements = {}
    contained = defaultdict(list)
    by_mat = defaultdict(list)
    t_geom = time.time()
    for o, fl in sel:
        k = o['k']
        r = classify(o, rules, K['_proth'])
        if r is None:
            cls, pdt, ot = 'IfcBuildingElementProxy', 'USERDEFINED', re.sub(r'[_\d.\-]+$', '', o['n']) or o['n']
            rep['proxy'].append(o['p'])
        else:
            cls, pdt, ot = r['klasi'], r['typos'], r.get('objecttype')
        pid = o['ud'].get('PGH_ID') or ('k%d' % k)
        seen_pgh[pid] += 1
        key = pid if seen_pgh[pid] == 1 else '%s#%d' % (pid, seen_pgh[pid])
        if seen_pgh[pid] == 2:
            rep['dipla_pgh_id'].append(pid)
        off, npt, ioff, ntri, mn = o['seg'][0]
        pts = np.frombuffer(BIN, dtype=np.float32, count=npt * 3, offset=off).reshape(-1, 3)
        tris = np.frombuffer(BIN, dtype=np.uint32, count=ntri * 3, offset=ioff).reshape(-1, 3)
        m = build_mesh(pts, tris, TX, TZ)
        rep['ekfylismena_trigwna'] += m.dropped
        rep['emvadon_pigis_mm2'] = rep.get('emvadon_pigis_mm2', 0.0) + m.area_raw
        rep['emvadon_ifc_mm2'] = rep.get('emvadon_ifc_mm2', 0.0) + m.area
        dr = abs(m.area_raw - m.area) / max(m.area_raw, 1.0)
        if dr > rep.get('xeiroteri_apoklisi_syngollisis', 0.0):
            rep['xeiroteri_apoklisi_syngollisis'] = dr
        if not len(m.T):
            rep.setdefault('xwris_geometria', []).append(o['p'])
            continue
        rep['kleista' if m.closed else 'anoixta'] += 1
        rep['antistrofes'] += int(m.flipped)
        org = np.floor(m.P.min(axis=0))
        L = np.round(m.P - org, 2)
        st_pl = storeys[fl].ObjectPlacement
        pl = placement(f, st_pl, (org[0], org[1], org[2] - elev[fl]))
        cl = f.create_entity('IfcCartesianPointList3D', CoordList=[tuple(map(float, p)) for p in L])
        fs = f.create_entity('IfcTriangulatedFaceSet', Coordinates=cl, Closed=m.closed,
                             CoordIndex=[tuple(int(i) + 1 for i in t) for t in m.T])
        f.create_entity('IfcStyledItem', Item=fs, Styles=[styles[mn]])
        sr = f.create_entity('IfcShapeRepresentation', ContextOfItems=body, RepresentationIdentifier='Body',
                             RepresentationType='Tessellation', Items=[fs])
        pds = f.create_entity('IfcProductDefinitionShape', Representations=[sr])
        kod = o['ud'].get('ΚΩΔΙΚΟΣ_ΣΤΟΙΧΕΙΟΥ') or o['ud'].get('KWDIKOS_STOIXEIOY')
        attrs = dict(GlobalId=gid('el/' + key), Name=o['n'], ObjectPlacement=pl, Representation=pds,
                     Tag=kod or pid, PredefinedType=pdt)
        if pdt == 'USERDEFINED':
            attrs['ObjectType'] = ot or o['n']
        el = f.create_entity(cls, **attrs)
        elements[k] = el
        rep['klaseis'][cls + ('.' + pdt if pdt else '')] += 1
        rep['orofoi'][fl] += 1
        by_mat[mn].append(el)
        add_pset(f, el, 'PGH_C4D', {'Όνομα_C4D': o['n'], 'Διαδρομή_C4D': o['p'], 'Layer_C4D': o['ly'],
                                    'Υλικό_C4D': mn, 'Τύπος_C4D': int(o['ty']), 'Αύξων_εξαγωγής': int(k)}, key)
        add_pset(f, el, 'PGH_Στοιχείο', {kk: vv for kk, vv in o['ud'].items()}, key)
        if r is not None and r.get('ferwn'):
            add_pset(f, el, 'Pset_WallCommon', {'LoadBearing': True}, key)
        o['_m'] = (m.area, m.vol, m.closed, len(m.T), [float(x) for x in m.P.min(axis=0)], [float(x) for x in m.P.max(axis=0)])
        if k not in asm_of:
            contained[fl].append(el)

    # σύνολα: γονικό IfcWindow / IfcDoor / IfcStair χωρίς δική του γεωμετρία
    for aid, A in enumerate(asm_list):
        segs = A['path'].split('/')
        S = next(S for S in synola if S['_tm'].search(segs[-1]))
        allowed = S.get('meri')
        parts, rest = [], []
        for k in A['members']:
            el = elements.get(k)
            if el is None:
                continue
            (parts if (allowed is None or el.is_a() in allowed) else rest).append(el)
        o0 = next(o for o, _ in sel if o['k'] == A['members'][0])
        fl = floor_of(o0, OR)
        for el in rest:
            contained[fl].append(el)
        if not parts:
            continue
        name = segs[-1]
        code = re.search(r'([FΘ]\d-\d+[A-ZΑ-Ω]?)', name)
        attrs = dict(GlobalId=gid('asm/%s/%d' % (A['path'], A['idx'])), Name=name,
                     ObjectPlacement=placement(f, storeys[fl].ObjectPlacement, (0, 0, 0)),
                     Tag=code.group(1) if code else None, PredefinedType=S['typos'])
        if S['typos'] == 'USERDEFINED':
            attrs['ObjectType'] = S.get('objecttype') or name
        par = f.create_entity(S['klasi'], **attrs)
        f.create_entity('IfcRelAggregates', GlobalId=gid('agg/%s/%d' % (A['path'], A['idx'])),
                        RelatingObject=par, RelatedObjects=parts)
        add_pset(f, par, 'PGH_C4D', {'Διαδρομή_C4D': A['path'], 'Μέρη': len(parts)}, 'asm/%s/%d' % (A['path'], A['idx']))
        contained[fl].append(par)
        rep['synola'][S['klasi']] += 1
        rep['klaseis'][S['klasi'] + '.' + S['typos'] + ' (σύνολο)'] += 1

    for fl, els in contained.items():
        f.create_entity('IfcRelContainedInSpatialStructure', GlobalId=gid('cont/%d' % fl),
                        RelatingStructure=storeys[fl], RelatedElements=els)
    for mn, els in by_mat.items():
        f.create_entity('IfcRelAssociatesMaterial', GlobalId=gid('mat/' + mn), RelatingMaterial=mats[mn], RelatedObjects=els)
    rep['xronos_geometrias_s'] = round(time.time() - t_geom, 1)

    out = a.exodos
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    f.header.file_name.name = os.path.basename(out)
    f.header.file_description.description = ('ViewDefinition [ReferenceView]', 'c4d_se_ifc.py ' + EKDOSI)
    f.write(out)
    rep['exodos'] = {'arxeio': os.path.basename(out), 'bytes': os.path.getsize(out), 'md5': md5(out), 'schema': SCHEMA,
                     'stoixeia_ifc': len(elements), 'synola': sum(rep['synola'].values())}

    # έλεγχοι
    log = ifcopenshell.validate.json_logger()
    g = ifcopenshell.open(out)
    ifcopenshell.validate.validate(g, log)
    rep['elegxos_sxhmatos'] = {'sfalmata': len(log.statements), 'deigma': [str(s.get('message'))[:200] for s in log.statements[:10]]}
    if a.elegxos:
        rep['elegxos_geometrias'] = roundtrip(g, sel, elements)
    rep['xronos_s'] = round(time.time() - t0, 1)
    rep['pote'] = datetime.datetime.now().strftime('%d/%m/%Y %H:%M')
    rep['klaseis'] = dict(rep['klaseis'].most_common())
    rep['synola'] = dict(rep['synola'])
    rep['orofoi'] = {str(k): v for k, v in sorted(rep['orofoi'].items())}
    rep['proxy_plithos'] = len(rep['proxy'])
    base = os.path.splitext(out)[0]
    json.dump(rep, open(base + '_ΑΝΑΦΟΡΑ.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in rep.items() if k not in ('proxy',)}, ensure_ascii=False, indent=1)[:6000])


def roundtrip(g, sel, elements):
    """Ανεξάρτητη ανάγνωση της γεωμετρίας από το IFC (ifcopenshell.geom, παγκόσμιες συντεταγμένες) και
    σύγκριση με την πηγή: εμβαδόν επιφάνειας, όγκος κλειστών στερεών, πλαίσιο (bbox)."""
    import ifcopenshell.geom
    s = ifcopenshell.geom.settings()
    s.set('use-world-coords', True)
    s.set('weld-vertices', False)
    byid = {el.GlobalId: k for k, el in elements.items()}
    src = {o['k']: o['_m'] for o, _ in sel if '_m' in o}
    worst = {'emvadon_sxetiko': 0.0, 'ogkos_sxetiko': 0.0, 'bbox_xil': 0.0}
    n = 0
    it = ifcopenshell.geom.iterator(s, g, 1)
    if it.initialize():
        while True:
            sh = it.get()
            k = byid.get(sh.guid)
            if k is not None:
                v = np.array(sh.geometry.verts, dtype=np.float64).reshape(-1, 3)
                fa = np.array(sh.geometry.faces, dtype=np.int64).reshape(-1, 3)
                v = v * 1000.0                                          # το geom δίνει πάντα μέτρα (SI)
                a, b, c = v[fa[:, 0]], v[fa[:, 1]], v[fa[:, 2]]
                area = np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() / 2.0
                vol = np.einsum('ij,ij->i', a, np.cross(b, c)).sum() / 6.0
                A0, V0, cl, nt, mn, mx = src[k]
                worst['emvadon_sxetiko'] = max(worst['emvadon_sxetiko'], abs(area - A0) / max(A0, 1.0))
                if cl:
                    worst['ogkos_sxetiko'] = max(worst['ogkos_sxetiko'], abs(vol - V0) / max(abs(V0), 1.0))
                worst['bbox_xil'] = max(worst['bbox_xil'], float(np.abs(v.min(axis=0) - mn).max()), float(np.abs(v.max(axis=0) - mx).max()))
                n += 1
            if not it.next():
                break
    worst = {k: float('%.3g' % v) for k, v in worst.items()}
    return dict(stoixeia=n, **worst)


if __name__ == '__main__':
    main()
