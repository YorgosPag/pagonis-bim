#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ifc_se_oria.py — C-07 «μία πηγή για τα όρια ακινήτων» (εγχ. §85, Κ-085 · Κ-099): το αρχείο ορίων ως ΠΑΡΑΓΩΓΟ του IFC.

Προσαρμογέας, όπως το ifc_se_nok_eisodoi.py (C-04) και το ifc_se_montelo3d.py (C-06): γράφει το
AUTOCAD\\ΟΡΙΑ_ΑΚΙΝΗΤΩΝ_<ΕΡΓΟ>.json στην ΙΔΙΑ μορφή που διαβάζουν ο έλεγχος ΝΟΚ (nok_fylla.py, S['ORIA_JSON']),
το symfwnia_montelou_dwg.py και το oria_eisagogi.py (layers A-AREA-* των DWG). Αλλάζει μόνο η πηγή.

Από πού έρχεται κάθε πεδίο:
  κτίριο του μοντέλου (--ktirio, π.χ. Α)   ΜΟΝΟ από το IFC: IfcSpace / IfcZone (ifc_allages.py xoroi_akiniton + xoroi_oriwn)
      akinita        IfcSpace χωρίς ObjectType (ELEMENT): κωδικός = Name, κτίριο = IfcZone PGH_Ακίνητο.Κτίριο,
                     επίπεδο = PGH_Χώρος_ακινήτου.Επίπεδο, mikto = εμβαδό του ίχνους, egkrisi = PGH_Όρια_ιστορικό.Έγκριση
      hmiypaiqrioi   IfcSpace «ΗΜΙΥΠΑΙΘΡΙΟΣ»: idioktitis = PGH_Χώρος_ακινήτου.Κωδικός_ακινήτου, emvado = εμβαδό ίχνους
      koina_toixoi   IfcSpace «ΚΟΙΝΟΧΡΗΣΤΟΣ_ΤΟΙΧΟΣ_ΚΛΙΜΑΚΟΣΤΑΣΙΟΥ»: emvado
      skales_plt     IfcSpace «ΧΩΡΟΣ_ΕΣΩΤΕΡΙΚΗΣ_ΣΚΑΛΑΣ» (PARTIAL, μέρος του διαμερίσματος): emvado, allagi = PGH_Όρια_ιστορικό.Αλλαγή
      ίχνος          η κάτω όψη του στερεού (Body) του IfcSpace, στο σύστημα του έργου (χιλ. → μ.), δεξιόστροφος εξωτερικός
                     δακτύλιος, ανοιχτός (όπως το αρχείο ορίων)
  άλλα κτίρια (π.χ. Β, χωρίς μοντέλο ακόμη)   αντιγραφή ΩΣ ΕΧΟΥΝ από το προηγούμενο αρχείο ορίων (--prin), ως το δικό τους IFC
  domisi_geometria   ΔΕΝ γράφεται για το κτίριο του μοντέλου: είναι αποτέλεσμα του ελέγχου ΝΟΚ (στιγμιότυπο 13/12/2026), όχι
                     όριο· κανένα script δεν το διαβάζει. Η δόμηση ανά ακίνητο = ο έλεγχος ΝΟΚ (σελίδα).

Χρήση:  python3 ifc_se_oria.py <μοντέλο.ifc> --prin <ΟΡΙΑ προηγούμενο.json> --exodos <ΟΡΙΑ νέο.json>
                               --ergo <ergo_kolokytha.py> [--anatheorisi P03] [--ktirio Α]
ΦΥΛΑΚΑΣ (1.1, C-07 P04): αν ένα ίχνος έχει ακμή μικρότερη από την ανοχή ή γύρισμα (αιχμή), ΣΤΟΠ με λίστα — ποτέ σιωπηλά
παράγωγο με χαλασμένη γεωμετρία. Ίδιος έλεγχος και ίδια ανοχή με τον καθαρισμό (ifc_allages.py: elattomata_daktyliou,
anoxi_oriwn_mm → kanones_parametroi.json IFC_ALLAGES.ORIA_MIA_PIGI.ANOXI_GEOMETRIAS_MM — μία θέση, Κ-099).
Το IFC και το --prin μόνο διαβάζονται. Ίδια είσοδος → ίδιο αρχείο (χρόνος παραγωγής = χρόνος κεφαλίδας του IFC).

Βάση: ISO 16739-1:2024 (IfcSpace, IfcZone, IfcRelAggregates) · ISO 19650-1/-2 (μία πηγή, παράγωγα από το μοντέλο) ·
ISO 9836:2017 (μικτό εμβαδό) · ISO 13567 (layers A-AREA-*) · Κ-099.
"""
import hashlib
import json
import os
import sys
from collections import OrderedDict

import numpy as np
import ifcopenshell
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ifc_allages import anoxi_oriwn_mm, elattomata_daktyliou  # noqa: E402  (μία υλοποίηση του ελέγχου)

EKDOSI = '1.1 (17/12/2026)'   # 1.1: φύλακας γεωμετρίας (C-07 P04)
KAT = OrderedDict([(None, 'akinita'), ('ΗΜΙΥΠΑΙΘΡΙΟΣ', 'hmiypaiqrioi'), ('ΚΟΙΝΟΧΡΗΣΤΟΣ_ΤΟΙΧΟΣ_ΚΛΙΜΑΚΟΣΤΑΣΙΟΥ', 'koina_toixoi'),
                   ('ΧΩΡΟΣ_ΕΣΩΤΕΡΙΚΗΣ_ΣΚΑΛΑΣ', 'skales_plt')])


def md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def ixnos(sp, sc):
    """Κάτω όψη του στερεού του IfcSpace → Polygon (μ., σύστημα έργου)."""
    M = upl.get_local_placement(sp.ObjectPlacement)
    tris = []
    for r in sp.Representation.Representations:
        if (r.RepresentationIdentifier or '') != 'Body':
            continue
        for it in r.Items:
            if not it.is_a('IfcTriangulatedFaceSet'):
                continue
            P = np.asarray(it.Coordinates.CoordList, dtype=np.float64)
            W = (np.c_[P, np.ones(len(P))] @ M.T)[:, :3] * sc / 1000.0
            zmin = W[:, 2].min()
            for t in np.asarray(it.CoordIndex, dtype=np.int64) - 1:
                if all(abs(W[i, 2] - zmin) < 1e-6 for i in t):
                    tris.append(Polygon([tuple(W[i, :2]) for i in t]))
    g = unary_union(tris)
    if g.geom_type != 'Polygon':
        raise SystemExit('ΣΤΟΠ: %s: το ίχνος δεν είναι ένα πολύγωνο (%s)' % (sp.Name, g.geom_type))
    return orient(g, sign=-1.0)                                     # δεξιόστροφος εξωτερικός, όπως το αρχείο ορίων· όλες οι κορυφές μένουν


def ktirio_apo_armo(e, armos):
    """Όπως το ifc_allages.py xoroi_oriwn: Α αριστερά του αρμού (ergo ARMOS_X), Β δεξιά· πάνω στον αρμό = ΣΤΟΠ."""
    xs = [x for pr in e['oria'] for x, _ in pr['ext']]
    if max(xs) <= armos + 0.001:
        return 'Α'
    if min(xs) >= armos - 0.001:
        return 'Β'
    raise SystemExit('ΣΤΟΠ: όριο πάνω στον αρμό (x %.3f…%.3f)' % (min(xs), max(xs)))


def load_ergo(path):
    ns = {}
    exec(open(path, encoding='utf-8').read(), ns)
    return ns['ERGO']


def rings(p):
    r6 = lambda cs: [[round(float(x), 6), round(float(y), 6)] for x, y in list(cs)[:-1]]
    return [{'ext': r6(p.exterior.coords), 'holes': [r6(h.coords) for h in p.interiors]}]


def main():
    args = sys.argv[1:]

    def opt(name, default=None):
        if name in args:
            i = args.index(name)
            v = args[i + 1]
            del args[i:i + 2]
            return v
        return default
    prin, exodos, rev, ktirio = opt('--prin'), opt('--exodos'), opt('--anatheorisi'), opt('--ktirio', 'Α')
    armos = float(load_ergo(opt('--ergo')).get('ARMOS_X', 1e9))
    src = args[0]
    f = ifcopenshell.open(src)
    sc = uun.calculate_unit_scale(f) * 1000.0
    O = json.load(open(prin, encoding='utf-8'), object_pairs_hook=OrderedDict)
    ts = str(f.header.file_name.time_stamp).replace('T', ' ')[:16]
    zoni_ktirio = {}
    for z in f.by_type('IfcZone'):
        zoni_ktirio[z.Name] = (uel.get_pset(z, 'PGH_Ακίνητο') or {}).get('Κτίριο')
    ana = OrderedDict()                       # όροφος → κατηγορία → [εγγραφές]
    cnt = OrderedDict((k, 0) for k in KAT.values())
    tol_m = anoxi_oriwn_mm() / 1000.0
    provlimata = []
    for sp in sorted(f.by_type('IfcSpace'), key=lambda s: s.GlobalId):
        if sp.ObjectType not in KAT or sp.Representation is None:
            continue
        kat = KAT[sp.ObjectType]
        agg = uel.get_aggregate(sp)
        st = agg if agg.is_a('IfcBuildingStorey') else uel.get_aggregate(agg)          # PARTIAL: μέσω του διαμερίσματος
        fl = str(int(st.Name))
        pg = uel.get_pset(sp, 'PGH_Χώρος_ακινήτου') or {}
        ist = uel.get_pset(sp, 'PGH_Όρια_ιστορικό') or {}
        p = ixnos(sp, sc)
        el = elattomata_daktyliou(list(p.exterior.coords)[:-1], tol_m)
        for h in p.interiors:
            el += elattomata_daktyliou(list(h.coords)[:-1], tol_m)
        if el:
            provlimata.append('%s (%s, όροφος %s): %s' % (sp.Name, sp.ObjectType or 'ΑΚΙΝΗΤΟ', fl, el[:4]))
        if kat == 'akinita':
            if zoni_ktirio.get(sp.Name) != ktirio:
                continue
            e = OrderedDict([('kodikos', sp.Name), ('ktirio', ktirio), ('epipedo', int(pg.get('Επίπεδο'))),
                             ('mikto', round(p.area, 3)), ('oria', rings(p))])
            if ist.get('Έγκριση'):
                e['egkrisi'] = ist['Έγκριση']
        elif kat == 'hmiypaiqrioi':
            e = OrderedDict([('idioktitis', pg.get('Κωδικός_ακινήτου')), ('emvado', round(p.area, 3)), ('oria', rings(p))])
        else:
            e = OrderedDict([('emvado', round(p.area, 3)), ('oria', rings(p))])
            if ist.get('Αλλαγή'):
                e['allagi'] = ist['Αλλαγή']
        c = p.representative_point()
        ana.setdefault(fl, OrderedDict()).setdefault(kat, []).append(((e.get('kodikos') or e.get('idioktitis') or ''),
                                                                      round(c.x, 3), round(c.y, 3), e))
        cnt[kat] += 1
    if provlimata:
        raise SystemExit('ΣΤΟΠ (φύλακας γεωμετρίας, ανοχή %.1f χιλ.): %d ίχνη με ακμή < ανοχής ή γύρισμα — καθαρισμός στο IFC '
                         '(ifc_allages.py katharismos_oriwn), όχι στο παράγωγο:\n  %s' % (tol_m * 1000, len(provlimata), '\n  '.join(provlimata)))
    # νέο αρχείο: ίδια μορφή· κτίριο του μοντέλου από το IFC, τα άλλα κτίρια ως έχουν
    N = OrderedDict()
    for k, v in O.items():
        if k == 'orofoi':
            break
        N[k] = v
    N['ekdoxi'] = 'ifc'
    N['paragogi'] = ts
    pigi = OrderedDict([
        ('ktirio_%s' % ktirio, '%s%s (md5 %s) — ifc_se_oria.py %s' % (os.path.basename(src), (' ' + rev) if rev else '', md5(src), EKDOSI)),
        ('alla_ktiria', 'ως έχουν από %s (md5 %s), ως το δικό τους μοντέλο' % (os.path.basename(prin), md5(prin))),
        ('domisi_geometria', 'μόνο στα άλλα κτίρια (μεταφορά)· για το κτίριο %s η δόμηση ανά ακίνητο είναι αποτέλεσμα του ελέγχου ΝΟΚ' % ktirio),
        ('kanonas', 'ΠΑΡΑΓΩΓΟ — καμία αλλαγή με το χέρι· αλλαγή ορίου = αλλαγή C-07 στο IFC (ifc_allages.py) → ifc_se_oria.py (Κ-099)'),
    ])
    N['katastasi'] = 'ΠΑΡΑΓΩΓΟ του IFC (κτίριο %s) — %s · ιστορικό εγκρίσεων: %s' % (ktirio, N['paragogi'], O.get('katastasi', ''))
    N['pigi'] = pigi
    N['orofoi'] = OrderedDict()
    for fl, o in O['orofoi'].items():
        no = OrderedDict([('onoma', o['onoma'])])
        for kat in KAT.values():
            dik = [t[3] for t in sorted(ana.get(fl, {}).get(kat, []), key=lambda t: (t[0], t[1], t[2]))]
            if kat == 'akinita':
                alla = [e for e in o.get(kat, []) if e.get('ktirio') != ktirio]
            else:
                alla = [e for e in o.get(kat, []) if ktirio_apo_armo(e, armos) != ktirio]
            for e in alla:                                              # φύλακας και για τα άλλα κτίρια (χωρίς IFC ακόμη)
                for r in e['oria']:
                    el = elattomata_daktyliou(r['ext'], tol_m) + [x for h in r.get('holes', []) for x in elattomata_daktyliou(h, tol_m)]
                    if el:
                        provlimata.append('%s %s όροφος %s (άλλο κτίριο, από το --prin): %s' % (
                            kat, e.get('kodikos') or e.get('idioktitis') or '', fl, el[:4]))
            no[kat] = dik + alla
        N['orofoi'][fl] = no
    if provlimata:
        raise SystemExit('ΣΤΟΠ (φύλακας γεωμετρίας, ανοχή %.1f χιλ.): %d όρια άλλων κτιρίων με ακμή < ανοχής ή γύρισμα — '
                         'καθαρισμός με το oria_katharismos_xoris_ifc.py (ίδια συνάρτηση, με έγκριση):\n  %s' % (
                             tol_m * 1000, len(provlimata), '\n  '.join(provlimata)))
    for k, v in O.items():
        if k not in N and k != 'orofoi':
            N[k] = v
    os.makedirs(os.path.dirname(os.path.abspath(exodos)) or '.', exist_ok=True)
    with open(exodos, 'w', encoding='utf-8') as fo:
        json.dump(N, fo, ensure_ascii=False, indent=1)
    print('ifc_se_oria.py %s: %s → %s · κτίριο %s από το IFC: %s' % (EKDOSI, os.path.basename(src), exodos, ktirio,
                                                                  ', '.join('%s %d' % kv for kv in cnt.items())))


if __name__ == '__main__':
    main()
