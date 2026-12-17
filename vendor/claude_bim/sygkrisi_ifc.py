#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sygkrisi_ifc.py — C-07 (Κ-099 · σημ. 25 των 3D θεμάτων): σύγκριση δύο αναθεωρήσεων IFC κατά GlobalId.

Για κάθε αντικείμενο με GlobalId (IfcRoot): ΠΡΟΣΤΕΘΗΚΕ / ΑΦΑΙΡΕΘΗΚΕ / ΑΛΛΑΞΕ, και τι άλλαξε:
  klasi (κλάση.τύπος) · onoma (Name, LongName, ObjectType, Description) · thesi (απόλυτη θέση, 0,01 χιλ.) ·
  geometria (σημεία + τρίγωνα των αναπαραστάσεων, sha1) · idiotites (σύνολα ιδιοτήτων / ποσοτήτων) · yliko ·
  orofos (IfcBuildingStorey) · layer (IfcPresentationLayerAssignment) · omades (IfcZone / IfcGroup).
Οι σχέσεις (IfcRel*) και τα σύνολα ιδιοτήτων μετρώνται χωριστά (δεν είναι «στοιχεία» για τη σελίδα).
Χρήση:  python3 sygkrisi_ifc.py <παλιό.ifc> <νέο.ifc> <diff.json>
Έξοδος: diff.json {prostethikan, afairethikan, allaxan: [{gid, klasi, onoma, ti}], synopsi} — η μορφή που διαβάζει
η σελίδα για τον χρωματισμό «προστέθηκε / άλλαξε / αφαιρέθηκε» (BCF Coloring, Φ4).
Βάση: ISO 16739-1:2024 (GlobalId = μόνιμη ταυτότητα) · ISO 19650-2 (έλεγχος αναθεώρησης πριν από την κοινή χρήση).
"""
import hashlib
import json
import sys
from collections import Counter, OrderedDict

import numpy as np
import ifcopenshell
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl


def klasi(e):
    t = getattr(e, 'PredefinedType', None)
    return e.is_a() + ('.' + t if t else '')


def geom_hash(e):
    r = getattr(e, 'Representation', None)
    if r is None:
        return None
    h = hashlib.sha1()
    for rep in r.Representations:
        h.update(('%s|%s' % (rep.RepresentationIdentifier, rep.RepresentationType)).encode())
        for it in rep.Items:
            h.update(it.is_a().encode())
            if it.is_a('IfcTriangulatedFaceSet'):
                h.update(np.round(np.asarray(it.Coordinates.CoordList, dtype=np.float64), 2).tobytes())
                h.update(np.asarray(it.CoordIndex, dtype=np.int64).tobytes())
            else:
                h.update(str(it).encode())
    return h.hexdigest()


def thesi(e):
    p = getattr(e, 'ObjectPlacement', None)
    if p is None:
        return None
    return [round(float(x), 2) for x in upl.get_local_placement(p).reshape(-1)]


def layers(e):
    out = []
    r = getattr(e, 'Representation', None)
    if r is None:
        return out
    for rep in r.Representations:
        for la in (getattr(rep, 'LayerAssignments', None) or []):
            out.append(la.Name)
        for it in rep.Items:
            for la in (getattr(it, 'LayerAssignment', None) or []):
                out.append(la.Name)
    return sorted(set(out))


def ypografi(e):
    """Τα πεδία σύγκρισης ενός αντικειμένου (μόνο για IfcProduct / IfcGroup / IfcProject / IfcTypeObject)."""
    d = OrderedDict()
    d['klasi'] = klasi(e)
    d['onoma'] = [getattr(e, a, None) for a in ('Name', 'LongName', 'ObjectType', 'Description')]
    if e.is_a('IfcProduct'):
        d['thesi'] = thesi(e)
        d['geometria'] = geom_hash(e)
        st = uel.get_container(e)
        d['orofos'] = st.Name if st is not None else (uel.get_aggregate(e).Name if uel.get_aggregate(e) is not None else None)
        m = uel.get_material(e, should_skip_usage=True)
        d['yliko'] = m.Name if m is not None and hasattr(m, 'Name') else None
        d['layer'] = layers(e)
    if e.is_a('IfcObjectDefinition'):
        ps = uel.get_psets(e)
        d['idiotites'] = hashlib.sha1(json.dumps({k: {kk: str(vv) for kk, vv in v.items() if kk != 'id'} for k, v in ps.items()},
                                                 sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        d['omades'] = sorted(r.RelatingGroup.GlobalId for r in (getattr(e, 'HasAssignments', None) or [])
                             if r.is_a('IfcRelAssignsToGroup'))
    return d


def katalogos(f):
    out = OrderedDict()
    rel = Counter()
    for e in f.by_type('IfcRoot'):
        if e.is_a('IfcRelationship') or e.is_a('IfcPropertyDefinition'):
            rel[e.is_a()] += 1
            continue
        out[e.GlobalId] = (e, ypografi(e))
    return out, rel


def main():
    a, b, out = sys.argv[1], sys.argv[2], sys.argv[3]
    fa, fb = ifcopenshell.open(a), ifcopenshell.open(b)
    A, ra = katalogos(fa)
    B, rb = katalogos(fb)
    pros = [OrderedDict([('gid', g), ('klasi', B[g][1]['klasi']), ('onoma', B[g][1]['onoma'][0])]) for g in B if g not in A]
    afair = [OrderedDict([('gid', g), ('klasi', A[g][1]['klasi']), ('onoma', A[g][1]['onoma'][0])]) for g in A if g not in B]
    allax = []
    ti_cnt = Counter()
    for g in A:
        if g in B:
            da, db = A[g][1], B[g][1]
            ti = [k for k in db if da.get(k) != db.get(k)]
            if ti:
                allax.append(OrderedDict([('gid', g), ('klasi', db['klasi']), ('onoma', db['onoma'][0]), ('ti', ti)]))
                ti_cnt[tuple(ti)] += 1
    syn = OrderedDict()
    syn['palio'] = a.replace('\\', '/').split('/')[-1]
    syn['neo'] = b.replace('\\', '/').split('/')[-1]
    syn['antikeimena'] = [len(A), len(B)]
    syn['prostethikan'] = dict(Counter(x['klasi'] for x in pros))
    syn['afairethikan'] = dict(Counter(x['klasi'] for x in afair))
    syn['allaxan'] = {'+'.join(k): v for k, v in ti_cnt.most_common()}
    syn['sxeseis_kai_synola'] = {k: [ra.get(k, 0), rb.get(k, 0)] for k in sorted(set(ra) | set(rb)) if ra.get(k, 0) != rb.get(k, 0)}
    res = OrderedDict([('synopsi', syn), ('prostethikan', pros), ('afairethikan', afair), ('allaxan', allax)])
    json.dump(res, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(syn, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
