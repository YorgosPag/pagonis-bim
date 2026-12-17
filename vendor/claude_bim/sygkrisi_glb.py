#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sygkrisi_glb.py — C-07 (Κ-099): σύγκριση δύο φακέλων GLB της σελίδας (π.χ. P01 ↔ ΔΟΚΙΜΗ), όροφο προς όροφο.

Ελέγχει: (1) το δυαδικό τμήμα (γεωμετρία, BIN chunk) ίδιο byte προς byte · (2) το JSON ίδιο, εκτός από τα κλειδιά που
δίνονται με --epitrepetai (π.χ. gid στα features, generator) · (3) πόσα features έχουν GlobalId.
Χρήση:  python3 sygkrisi_glb.py <φάκελος Α> <φάκελος Β> [--epitrepetai gid,generator]
Έξοδος: κείμενο αναφοράς (stdout)· κωδικός εξόδου 0 = μόνο επιτρεπτές διαφορές.
Βάση: ISO/IEC 12113:2022 (glTF 2.0) — δομή GLB: header 12 bytes, chunk JSON, chunk BIN.
"""
import json
import os
import struct
import sys


def read_glb(path):
    b = open(path, 'rb').read()
    magic, ver, total = struct.unpack('<III', b[:12])
    assert magic == 0x46546C67 and ver == 2 and total == len(b), path
    off, js, binb = 12, None, b''
    while off < len(b):
        ln, typ = struct.unpack('<II', b[off:off + 8])
        data = b[off + 8:off + 8 + ln]
        if typ == 0x4E4F534A:
            js = json.loads(data.decode('utf-8'))
        elif typ == 0x004E4942:
            binb = data
        off += 8 + ln
    return js, binb


def strip(js, allowed):
    js = json.loads(json.dumps(js))
    if 'generator' in allowed:
        js.get('asset', {}).pop('generator', None)
    if 'pigi' in allowed:                    # όνομα / αναθεώρηση / χρόνος του εγγράφου-πηγής στα extras της σκηνής
        for s in js.get('scenes', []):
            (s.get('extras') or {}).pop('pigi', None)
    for m in js.get('meshes', []):
        for ft in (m.get('extras') or {}).get('features', []):
            for k in allowed:
                ft.pop(k, None)
    return js


def main():
    a, b = sys.argv[1], sys.argv[2]
    allowed = []
    if '--epitrepetai' in sys.argv:
        allowed = sys.argv[sys.argv.index('--epitrepetai') + 1].split(',')
    names = sorted(n for n in os.listdir(a) if n.endswith('.glb') and not n.startswith('_'))
    ok = True
    out = ['ΣΥΓΚΡΙΣΗ GLB: %s ↔ %s · επιτρεπτές διαφορές: %s' % (a, b, ', '.join(allowed) or '—')]
    for n in names:
        pb = os.path.join(b, n)
        if not os.path.exists(pb):
            out.append('%s: ΛΕΙΠΕΙ στο Β' % n)
            ok = False
            continue
        ja, ba = read_glb(os.path.join(a, n))
        jb, bb = read_glb(pb)
        same_bin = ba == bb
        same_js = strip(ja, allowed) == strip(jb, allowed)
        fa = [f for m in ja.get('meshes', []) for f in (m.get('extras') or {}).get('features', [])]
        fb = [f for m in jb.get('meshes', []) for f in (m.get('extras') or {}).get('features', [])]
        gid_b = sum(1 for f in fb if f.get('gid'))
        gids = [g for f in fb for g in (f.get('gid') if isinstance(f.get('gid'), list) else [f.get('gid')]) if g]
        out.append('%-18s γεωμετρία %s · JSON %s · features %d → %d · με GlobalId %d (μοναδικά GlobalId %d)'
                   % (n, 'ΙΔΙΑ' if same_bin else 'ΔΙΑΦΕΡΕΙ', 'ίδιο' if same_js else 'ΔΙΑΦΕΡΕΙ', len(fa), len(fb), gid_b, len(set(gids))))
        ok = ok and same_bin and same_js and len(fa) == len(fb)
    for n in sorted(os.listdir(b)):
        if n.endswith('.glb') and not n.startswith('_') and n not in names:
            out.append('%s: ΝΕΟ στο Β' % n)
    out.append('ΑΠΟΤΕΛΕΣΜΑ: %s' % ('μόνο επιτρεπτές διαφορές ✅' if ok else 'ΥΠΑΡΧΟΥΝ ΔΙΑΦΟΡΕΣ ❌'))
    print('\n'.join(out))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
