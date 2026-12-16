#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ifc_se_nok_eisodoi.py — C-04 (πιλότος, εγχ. §85) και Κ-094 Φ1: τα τρία αρχεία μοντέλου του ελέγχου ΝΟΚ
από το IFC, στην ΙΔΙΑ μορφή με τα scripts του C4D, ώστε το nok_fylla.py να τρέχει χωρίς αλλαγή:

  katopsi_montelou.txt  (όπως scripts\\katopsi_montelou.py)  αποτυπώματα οριζόντιων επιφανειών ανά όροφο
  tomi_montelou.txt     (όπως scripts\\tomi_montelou.py)     οριζόντιες τομές H / X / S ανά όροφο
  stegasi_56.txt        (όπως scripts\\stegasi_elegxos.py)   κατακόρυφες ακτίνες στέγασης 5ου / 6ου

Οι αλγόριθμοι είναι οι ίδιοι γραμμή προς γραμμή (κατώφλια, ύψη, κάναβος, MAXHITS)· αλλάζει μόνο η πηγή:
τα στοιχεία IFC (IfcTriangulatedFaceSet) με τα σύνολα ιδιοτήτων PGH_C4D (διαδρομή, layer, τύπος) αντί για το C4D.
Συντεταγμένες εξόδου = του μοντέλου C4D (εκ.): X = x/10 + 4817,6 · Y = z/10 · Z = y/10 + 3677,4 (x, y, z του IFC σε χιλ.).

Χρήση: python3 ifc_se_nok_eisodoi.py <μοντέλο.ifc> <φάκελος εξόδου>
   ή  από το nok_fylla.py (C-05): MODEL_IFC στο αρχείο έργου → paragogi() αυτόματα, με προσωρινή φύλαξη ανά md5 του IFC.
"""
import math
import os
import sys
import time
from collections import defaultdict

import numpy as np
import ifcopenshell
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl

TX, TZ = 4817.6, 3677.4
L_OFS, L_STEP = -300.0, 300.0
KATOPSI = dict(NY=0.3, SKIP=['ΚΑΤΟΨΕΙΣ_DXF', 'NOK', 'ΒΟΗΘΗΤΙΚΑ', 'ΘΕΡΜΟΠΡΟΣΟΨΗ', 'ΕΠΙΠΛΩΣΗ', 'ΕΞΟΠΛΙΣΜΟΣ', 'ΔΙΚΤΥΑ', 'ΦΩΤΙΣΤΙΚΑ', 'ΥΔΡΟΡΡΟΕΣ'])
TOMI = dict(FLOORS=[0, 1, 2, 3, 4, 5, 6], CUTS=[('H', 110.0), ('X', 50.0), ('S', -8.0)], SKIP=['ΚΑΤΟΨΕΙΣ_DXF', 'NOK', 'ΒΟΗΘΗΤΙΚΑ'], EPS=0.0137)
STEG = dict(FLOORS=[(6, 1512.0, 10.0), (5, 1212.0, 20.0)], Y_TOP=2600.0, DOWN_LEN=40.0, X0=140.0, X1=2090.0, Z0=-130.0, Z1=2230.0,
            MAXHITS=4, HIGH_Y=1600.0, POLY_NAMES=['ΠΛΑΚΑ_ΣΤΕΓΗ', 'ΣΤΕΓΑΣΤΡΟ', 'ΠΛΑΚΑ_ΦΡΕΑΤΙΟΥ'])
OPOLYGON = 5100


def load(path):
    f = ifcopenshell.open(path)
    E = []
    for el in f.by_type('IfcElement'):
        rep = el.Representation
        if rep is None:
            continue
        fs = [it for r in rep.Representations for it in r.Items if it.is_a('IfcTriangulatedFaceSet')]
        if not fs:
            continue
        ps = uel.get_pset(el, 'PGH_C4D') or {}
        M = upl.get_local_placement(el.ObjectPlacement)
        Ps, Ts, off = [], [], 0
        for it in fs:
            P = np.array(it.Coordinates.CoordList, dtype=np.float64)
            P = (np.c_[P, np.ones(len(P))] @ M.T)[:, :3]
            Ps.append(P)
            Ts.append(np.array(it.CoordIndex, dtype=np.int64) - 1 + off)
            off += len(P)
        P = np.vstack(Ps)
        W = np.empty_like(P)                      # → συντεταγμένες C4D (εκ.)
        W[:, 0] = P[:, 0] / 10.0 + TX
        W[:, 1] = P[:, 2] / 10.0
        W[:, 2] = P[:, 1] / 10.0 + TZ
        T = np.vstack(Ts)
        E.append(dict(path=ps.get('Διαδρομή_C4D', el.Name), ly=ps.get('Layer_C4D', '-'), ty=ps.get('Τύπος_C4D'),
                      k0=ps.get('Αύξων_εξαγωγής', 0), W=W, T=T, ymin=float(W[:, 1].min()), ymax=float(W[:, 1].max()),
                      bb=(float(W[:, 0].min()), float(W[:, 0].max()), float(W[:, 1].min()), float(W[:, 1].max()),
                          float(W[:, 2].min()), float(W[:, 2].max()))))
    E.sort(key=lambda e: e['k0'])
    return f, E


def floor_of_path(p):
    top = p.split('/')[0]
    if top == 'ΙΣΟΓΕΙΟ':
        return 0
    if top.startswith('ΟΡΟΦΟΣ_'):
        try:
            return int(top.split('_')[1])
        except ValueError:
            return None
    return None


def katopsi(E, src, out):
    S = KATOPSI
    lines, k, npoly, per = [], 0, 0, defaultdict(int)
    for f in range(7):
        L = L_OFS + f * L_STEP
        lines.append('F %d %.1f' % (f, L))
        for e in E:
            if floor_of_path(e['path']) != f or e['ly'] in S['SKIP']:
                continue
            W, T = e['W'], e['T']
            a, b, c = W[T[:, 0]], W[T[:, 1]], W[T[:, 2]]
            n = np.cross(b - a, c - a)
            ln = np.linalg.norm(n, axis=1)
            ok = (ln >= 1e-6) & (np.abs(n[:, 1]) >= S['NY'] * np.maximum(ln, 1e-30))
            if not ok.any():
                continue
            lines.append('O %d %d %s %.1f %.1f %s' % (k, f, e['ly'], e['ymin'], e['ymax'], e['path']))
            for t in T[ok]:
                lines.append('P %d ' % k + ' '.join('%.1f,%.1f' % (W[i, 0], W[i, 2]) for i in t))
                npoly += 1
            per[f] += 1
            k += 1
    head = ['M KATOPSI MONTELOU (IFC) %s | %s' % (time.strftime('%Y-%m-%d %H:%M'), src)]
    head += ['M orofos %d (L %d): antikeimena me apotypwma %d' % (f, L_OFS + f * L_STEP, per[f]) for f in range(7)]
    head += ['M synolo antikeimena %d, polygwna %d' % (k, npoly)]
    open(out, 'w', encoding='utf-8').write('\n'.join(head + lines) + '\n')
    return dict(antikeimena=k, polygwna=npoly)


def tomi(E, src, out):
    S = TOMI
    cuts = []
    for f in S['FLOORS']:
        L = L_OFS + f * L_STEP
        for kw, dh in S['CUTS']:
            cuts.append((f, kw, L + dh + S['EPS']))
    lines = ['K %d %d %s %.2f' % (i, f, kw, h) for i, (f, kw, h) in enumerate(cuts)]
    OB, seg, npol = [], defaultdict(list), 0
    for e in E:
        if e['ly'] in S['SKIP'] or e['ty'] != OPOLYGON:
            continue
        H = [(i, h) for i, (_, _, h) in enumerate(cuts) if e['ymin'] <= h <= e['ymax']]
        k = len(OB)
        OB.append(e)
        if not H:
            continue
        W, T = e['W'], e['T']
        npol += len(T)
        A, B_, C = W[T[:, 0]], W[T[:, 1]], W[T[:, 2]]
        lo = np.minimum(np.minimum(A[:, 1], B_[:, 1]), C[:, 1])
        hi = np.maximum(np.maximum(A[:, 1], B_[:, 1]), C[:, 1])
        for i, h in H:
            m = (lo <= h) & (hi >= h)
            if not m.any():
                continue
            for a, b, c in zip(A[m], B_[m], C[m]):
                q = []
                for p1, p2 in ((a, b), (b, c), (c, a)):
                    d1, d2 = p1[1] - h, p2[1] - h
                    if (d1 < 0) != (d2 < 0):
                        s = d1 / (d1 - d2)
                        q.append((p1[0] + s * (p2[0] - p1[0]), p1[2] + s * (p2[2] - p1[2])))
                if len(q) == 2:
                    seg[(i, k)].append('%.1f,%.1f,%.1f,%.1f' % (q[0][0], q[0][1], q[1][0], q[1][1]))
    used = sorted(set(k for (_, k) in seg))
    for k in used:
        lines.append('O %d %s %s' % (k, OB[k]['ly'], OB[k]['path']))
    nseg = 0
    for (i, k) in sorted(seg):
        nseg += len(seg[(i, k)])
        lines.append('G %d %d ' % (i, k) + ' '.join(seg[(i, k)]))
    head = ['M TOMI MONTELOU (IFC) %s | %s' % (time.strftime('%Y-%m-%d %H:%M'), src),
            'M polygwna elegxthikan %d | antikeimena me tomi %d | tmimata %d' % (npol, len(used), nseg)]
    open(out, 'w', encoding='utf-8').write('\n'.join(head + lines) + '\n')
    return dict(antikeimena=len(used), tmimata=nseg)


def stegasi(E, src, out):
    S = STEG
    X0, X1, Z0, Z1, YT = S['X0'], S['X1'], S['Z0'], S['Z1'], S['Y_TOP']
    lines = ['S %d %s' % (k, e['path']) for k, e in enumerate(E)]
    for k, e in enumerate(E):
        b = e['bb']
        if b[3] > S['HIGH_Y'] and not (b[1] < X0 or b[0] > X1 or b[5] < Z0 or b[4] > Z1):
            lines.append('H %d %.1f %.1f %.1f %.1f %.1f %.1f' % ((k,) + tuple(b)))
    npoly = 0
    for k, e in enumerate(E):
        last = e['path'].split('/')[-1]
        if not any(last.startswith(q) for q in S['POLY_NAMES']):
            continue
        W = e['W']
        for t in e['T']:
            lines.append('P %d ' % k + ' '.join('%.1f,%.1f,%.1f' % (W[i, 0], W[i, 1], W[i, 2]) for i in t))
            npoly += 1
    info = {}
    for (f, ys, st) in S['FLOORS']:
        nx = int((X1 - X0) / st) + 1
        nz = int((Z1 - Z0) / st) + 1
        yd = ys - S['DOWN_LEN']
        UP = defaultdict(dict)     # (ix, iz) -> {k: ελάχιστο h ≥ ys}
        DN = {}                    # (ix, iz) -> (h, k) μέγιστο h στο [yd, ys]
        for k, e in enumerate(E):
            b = e['bb']
            up_ok = b[3] > ys and b[2] < YT
            dn_ok = b[3] >= yd and b[2] <= ys
            if not (up_ok or dn_ok) or b[1] < X0 or b[0] > X1 or b[5] < Z0 or b[4] > Z1:
                continue
            W, T = e['W'], e['T']
            A, B_, C = W[T[:, 0]], W[T[:, 1]], W[T[:, 2]]
            xs = np.stack([A[:, 0], B_[:, 0], C[:, 0]], 1)
            zs = np.stack([A[:, 2], B_[:, 2], C[:, 2]], 1)
            ix0 = np.ceil((xs.min(1) - X0) / st - 1e-9).astype(int)
            ix1 = np.floor((xs.max(1) - X0) / st + 1e-9).astype(int)
            iz0 = np.ceil((zs.min(1) - Z0) / st - 1e-9).astype(int)
            iz1 = np.floor((zs.max(1) - Z0) / st + 1e-9).astype(int)
            ix0 = np.maximum(ix0, 0); iz0 = np.maximum(iz0, 0)
            ix1 = np.minimum(ix1, nx - 1); iz1 = np.minimum(iz1, nz - 1)
            sel = np.nonzero((ix0 <= ix1) & (iz0 <= iz1))[0]
            for t in sel:
                a, bb_, c = A[t], B_[t], C[t]
                det = (bb_[2] - c[2]) * (a[0] - c[0]) + (c[0] - bb_[0]) * (a[2] - c[2])
                if abs(det) < 1e-12:
                    continue                                    # κατακόρυφο τρίγωνο: η κατακόρυφη ακτίνα δεν το τέμνει
                gx = X0 + np.arange(ix0[t], ix1[t] + 1) * st
                gz = Z0 + np.arange(iz0[t], iz1[t] + 1) * st
                GX, GZ = np.meshgrid(gx, gz)
                l1 = ((bb_[2] - c[2]) * (GX - c[0]) + (c[0] - bb_[0]) * (GZ - c[2])) / det
                l2 = ((c[2] - a[2]) * (GX - c[0]) + (a[0] - c[0]) * (GZ - c[2])) / det
                l3 = 1.0 - l1 - l2
                tol = -1e-9
                inside = (l1 >= tol) & (l2 >= tol) & (l3 >= tol)
                if not inside.any():
                    continue
                Y = l1 * a[1] + l2 * bb_[1] + l3 * c[1]
                for jz, jx in zip(*np.nonzero(inside)):
                    y = float(Y[jz, jx])
                    key = (int(ix0[t] + jx), int(iz0[t] + jz))
                    if up_ok and ys <= y <= YT:
                        d = UP[key]
                        if k not in d or y < d[k]:
                            d[k] = y
                    if dn_ok and yd <= y <= ys:
                        cur = DN.get(key)
                        if cur is None or y > cur[0]:
                            DN[key] = (y, k)
        lines.append('F %d %.1f %.1f %.1f %.1f %d %d' % (f, ys, st, X0, Z0, nx, nz))
        nup = 0
        for iz in range(nz):
            row = []
            for ix in range(nx):
                dnb = DN.get((ix, iz))
                ups = sorted((h, k) for k, h in UP.get((ix, iz), {}).items())
                if ups:
                    nup += 1
                tok = ('%d:%.1f' % (dnb[1], dnb[0])) if dnb else '-'
                if ups:
                    tok += '/' + ','.join('%d:%.1f' % (k, h) for (h, k) in ups[:S['MAXHITS']])
                row.append(tok)
            lines.append('R %d ' % iz + ' '.join(row))
        info[f] = dict(nx=nx, nz=nz, me_kati_apo_panw=nup)
    head = ['M STEGASI 5/6 (IFC) %s | %s' % (time.strftime('%Y-%m-%d %H:%M'), src),
            'M pigi polygwnwn %d' % len(E), 'M polygwna stegis/stegastrwn/freatiou %d' % npoly]
    head += ['M orofos %d: %d x %d simeia, me kati apo panw %d' % (f, v['nx'], v['nz'], v['me_kati_apo_panw']) for f, v in info.items()]
    open(out, 'w', encoding='utf-8').write('\n'.join(head + lines) + '\n')
    return info


def paragogi(src, od):
    """Τα 3 αρχεία εισόδου του ελέγχου ΝΟΚ από το IFC src στον φάκελο od· επιστρέφει σύνοψη (καλείται και από το nok_fylla.py, C-05)."""
    os.makedirs(od, exist_ok=True)
    t0 = time.time()
    _, E = load(src)
    t1 = time.time()
    r1 = katopsi(E, os.path.basename(src), os.path.join(od, 'katopsi_montelou.txt'))
    t2 = time.time()
    r2 = tomi(E, os.path.basename(src), os.path.join(od, 'tomi_montelou.txt'))
    t3 = time.time()
    r3 = stegasi(E, os.path.basename(src), os.path.join(od, 'stegasi_56.txt'))
    t4 = time.time()
    return dict(stoixeia=len(E), katopsi=r1, tomi=r2, stegasi=r3,
                xronoi=dict(anagnosi=round(t1 - t0, 1), katopsi=round(t2 - t1, 1), tomi=round(t3 - t2, 1), stegasi=round(t4 - t3, 1)))


def main():
    print(paragogi(sys.argv[1], sys.argv[2]))


if __name__ == '__main__':
    main()
