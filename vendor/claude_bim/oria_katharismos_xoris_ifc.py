#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
oria_katharismos_xoris_ifc.py — C-07 P04 (Γιώργος 17/12/2026 11:39 «εγώ το εγκρίνω»): ο ΙΔΙΟΣ καθαρισμός γεωμετρίας με το
ifc_allages.py katharismos_oriwn, για τα όρια κτιρίου που δεν έχει ακόμη δικό του IFC (Κολοκυθά: κτίριο Β), μέσα στο αρχείο
ορίων. Ίδια συνάρτηση (katharise_daktylio), ίδια ανοχή (kanones_parametroi.json → IFC_ALLAGES.ORIA_MIA_PIGI.
ANOXI_GEOMETRIAS_MM) — μία υλοποίηση, Κ-099. Τα εμβαδά (mikto / emvado) ΔΕΝ αλλάζουν: είναι τα εγκεκριμένα· ΣΤΟΠ αν το
εμβαδό του πολυγώνου αλλάξει πάνω από 0,001 τ.μ. Καταγραφή στο «allages» του αρχείου.

Χρήση: python3 oria_katharismos_xoris_ifc.py <ΟΡΙΑ.json> --ktiria Β --ergo <ergo.py> --exodos <νέο.json> [--xronos …]
Το αρχείο εισόδου μόνο διαβάζεται. Κτίριο: όπως το ifc_se_oria.py (ktirio για τα ακίνητα, αρμός ARMOS_X για τα άλλα).
"""
import json
import os
import sys
from collections import OrderedDict

from shapely.geometry import Polygon

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ifc_allages import MEGISTI_ALLAGI_EMVADOU_MM2, anoxi_oriwn_mm, katharise_daktylio  # noqa: E402
from ifc_se_oria import ktirio_apo_armo, load_ergo  # noqa: E402

EKDOSI = '1.0 (17/12/2026)'


def main():
    args = sys.argv[1:]

    def opt(name, default=None):
        if name in args:
            i = args.index(name)
            v = args[i + 1]
            del args[i:i + 2]
            return v
        return default
    ktiria = set((opt('--ktiria') or 'Β').split(','))
    armos = float(load_ergo(opt('--ergo')).get('ARMOS_X', 1e9))
    exodos, xronos = opt('--exodos'), opt('--xronos') or ''
    src = args[0]
    if os.path.abspath(src) == os.path.abspath(exodos):
        raise SystemExit('ΣΤΟΠ: η έξοδος πρέπει να είναι άλλο αρχείο')
    J = json.load(open(src, encoding='utf-8'), object_pairs_hook=OrderedDict)
    tol = anoxi_oriwn_mm() / 1000.0
    rep = []
    for fl, o in J['orofoi'].items():
        for kat in ('akinita', 'hmiypaiqrioi', 'koina_toixoi', 'skales_plt'):
            for e in o.get(kat, []):
                kt = e.get('ktirio') if kat == 'akinita' else ktirio_apo_armo(e, armos)
                if kt not in ktiria:
                    continue
                for r in e['oria']:
                    prin = Polygon(r['ext'], r.get('holes', []))
                    ext, log = katharise_daktylio(r['ext'], tol)
                    holes = []
                    for h in r.get('holes', []):
                        hc, hl = katharise_daktylio(h, tol)
                        holes.append(hc)
                        log += hl
                    if not log:
                        continue
                    meta = Polygon(ext, holes)
                    if not meta.is_valid:
                        raise SystemExit('ΣΤΟΠ: %s %s όροφος %s: μη έγκυρο μετά τον καθαρισμό' % (kat, e.get('kodikos', ''), fl))
                    dA = (meta.area - prin.area) * 1e6
                    if abs(dA) > MEGISTI_ALLAGI_EMVADOU_MM2:
                        raise SystemExit('ΣΤΟΠ: %s %s όροφος %s: Δεμβαδού %.1f χιλ.²' % (kat, e.get('kodikos', ''), fl, dA))
                    r['ext'] = [[round(x, 6), round(y, 6)] for x, y in ext]
                    r['holes'] = [[[round(x, 6), round(y, 6)] for x, y in h] for h in holes]
                    rep.append(OrderedDict([('orofos', fl), ('katigoria', kat), ('kodikos', e.get('kodikos') or e.get('idioktitis') or ''),
                                            ('ktirio', kt), ('afaireseis', len(log)), ('diafora_mm2', round(dA, 2))]))
    if rep:
        J.setdefault('allages', [])          # λίστα κειμένων, όπως οι ΟΡΙ-nn
        J['allages'].append('C-07 P04 καθαρισμός γεωμετρίας ορίων κτιρίου %s (%s): %d στοιχεία, ακμές / γυρίσματα < %.1f χιλ., '
                            'εμβαδά αμετάβλητα (μέγ. %.1f χιλ.²) — oria_katharismos_xoris_ifc.py %s' % (
                                ','.join(sorted(ktiria)), xronos[:10], len(rep), tol * 1000,
                                max(abs(x['diafora_mm2']) for x in rep), EKDOSI))
    with open(exodos, 'w', encoding='utf-8') as fo:
        json.dump(J, fo, ensure_ascii=False, indent=1)
    print(json.dumps({'stoixeia_allaxan': len(rep), 'afaireseis': sum(x['afaireseis'] for x in rep),
                      'xeiroteri_diafora_mm2': max([abs(x['diafora_mm2']) for x in rep] + [0.0])}, ensure_ascii=False))
    json.dump(rep, open(os.path.splitext(exodos)[0] + '_ΚΑΘΑΡΙΣΜΟΣ.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
