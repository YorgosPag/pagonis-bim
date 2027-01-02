"""Έλεγχος πτώσης μόνο από τη γεωμετρία (ΚτΚ, ΦΕΚ Β΄ 3985/2023, άρθρο 13).

Σε κάθε βατή στάθμη δοκιμάζει αν σώμα 0,15 μ. πλάτος x 0,25 μ. ύψος (13 παρ. 3α, 3β) περνά από το πάτημα ως σημείο όπου
η στάθμη πέφτει πάνω από 1,00 μ. (13 παρ. 1), σε οποιοδήποτε ύψος ως 1,00 μ. πάνω από το πάτημα (13 παρ. 2). Έτσι
βγαίνουν μαζί: καμία προστασία, κενό στο πλάι, κενό κάτω, αραιά κάγκελα, χαμηλό στηθαίο. Τα ονόματα των στοιχείων
γράφονται μόνο στην αναφορά, δεν κρίνουν τίποτα. Οι τιμές έρχονται όλες από το ``parametroi``.
"""

from __future__ import annotations

import collections
from collections.abc import Iterator
from typing import Any

import numpy as np
from numpy.typing import NDArray

Pinakas = NDArray[Any]
Stoixeio = dict[str, Any]
KINITA = ("IfcFurniture", "IfcFurnishingElement", "IfcSystemFurnitureElement")  # ούτε προστασία ούτε πάτημα
ANOIGOUN = ("IfcDoor", "IfcWindow")


def deigmata(T: Pinakas, s: float) -> Iterator[tuple[Pinakas, Pinakas]]:
    """Σημεία πάνω στα τρίγωνα κάθε s μ., με τον δείκτη του τριγώνου. Παράγει κομμάτια."""
    T = T.astype(np.float64)
    L = np.stack(
        [
            np.linalg.norm(T[:, 1] - T[:, 2], axis=1),
            np.linalg.norm(T[:, 2] - T[:, 0], axis=1),
            np.linalg.norm(T[:, 0] - T[:, 1], axis=1),
        ],
        1,
    )
    k = L.argmin(1)
    r = np.arange(len(T))
    A, B, C = T[r, k], T[r, (k + 1) % 3], T[r, (k + 2) % 3]

    def st(v: Pinakas) -> Pinakas:
        return np.asarray(np.where(v <= 1, 1, 2 ** np.ceil(np.log2(np.maximum(v, 1))))).astype(int)

    n, m = st(np.ceil(L.max(1) / s)), st(np.ceil(L.min(1) / s))
    for q in np.unique(np.stack([n, m], 1), axis=0):
        i = np.where((n == q[0]) & (m == q[1]))[0]
        u = np.linspace(0, 1, q[0] + 1)
        w = np.linspace(0, 1, q[1] + 1)
        U, W = [a.ravel() for a in np.meshgrid(u, w, indexing="ij")]
        bl = max(1, 4000000 // len(U))
        for j in range(0, len(i), bl):
            x = i[j : j + bl]
            yield (
                (A[x, None] + U[None, :, None] * ((B - A)[x, None] + W[None, :, None] * (C - B)[x, None])).reshape(
                    -1, 3
                ),
                np.repeat(x, len(U)),
            )


def fardos(a: Pinakas, n0: int, n1: int) -> Pinakas:
    """Διαστολή κατά n0 πίσω και n1 μπροστά, και στους δύο άξονες."""
    for ax in (0, 1):
        o = a.copy()
        for d in range(1, max(n0, n1) + 1):
            pano = (o[d:], a[:-d]) if ax == 0 else (o[:, d:], a[:, :-d])
            kato = (o[:-d], a[d:]) if ax == 0 else (o[:, :-d], a[:, d:])
            if d <= n1:
                np.logical_or(*pano, out=pano[0])
            if d <= n0:
                np.logical_or(*kato, out=kato[0])
        a = o
    return a


def anoigma(a: Pinakas, n: int) -> Pinakas:
    """Ό,τι του a χωρά τετράγωνο n κελιών."""
    if n <= 1:
        return a
    p = np.pad(a, n)
    e = ~fardos(~p, n - 1, 0)  # e = κάτω αριστερή γωνία τετραγώνου που χωρά
    return fardos(e, 0, n - 1)[n:-n, n:-n]


def omades(m: Pinakas) -> list[Pinakas]:
    """Συνεκτικά κομμάτια (8 γειτόνων) μιας αραιής μάσκας."""
    S = {(int(x), int(y)) for x, y in np.argwhere(m)}
    out = []
    while S:
        q = [S.pop()]
        g = []
        while q:
            x, y = q.pop()
            g.append((x, y))
            for i in (-2, -1, 0, 1, 2):
                for j in (-2, -1, 0, 1, 2):
                    if (x + i, y + j) in S:
                        S.remove((x + i, y + j))
                        q.append((x + i, y + j))
        out.append(np.array(g))
    return out


def kontinotero(g: Pinakas, t: Pinakas) -> tuple[Pinakas, Pinakas]:
    """Για κάθε κελί του g: ο δείκτης του πιο κοντινού του t και το τετράγωνο της απόστασης, σε κελιά."""
    i, d = [], []
    for q in np.array_split(g, len(g) // 200 + 1):
        a = ((q[:, None] - t[None]) ** 2).sum(2)
        i.append(a.argmin(1))
        d.append(a.min(1))
    return np.concatenate(i), np.concatenate(d)


class Plegma:
    def __init__(self, V: Pinakas, E: Pinakas, M: list[Stoixeio], P: dict[str, Any]) -> None:
        self.V, self.E, self.M, self.P = V, E, M, P
        c = np.array(
            [1 if m["c"] == "IfcSpace" else 2 if m["c"] in KINITA else 3 if m["c"] in ANOIGOUN else 0 for m in M]
        )
        self.k = c[E]
        self.me_kouf = True
        st = V[self.k != 1]
        lo = st.reshape(-1, 3).min(0) - 1.0
        hi = st.reshape(-1, 3).max(0) + 1.0
        self.o = np.array([np.floor(lo[0]) - 0.0125, np.floor(lo[1]) - 0.0125, np.floor(lo[2]) - 0.02])
        self.d = np.array([P["DX"], P["DX"], P["DZ"]])
        self.n = np.ceil((hi - self.o) / self.d).astype(int)
        self.A = np.zeros((self.n[2], self.n[0], self.n[1]), np.uint8)
        self.lo = V.min(1)
        self.hi = V.max(1)
        for kind, bit in ((0, 1), (3, 2)):
            w = np.where((self.k == kind) & (self.hi > lo).all(1) & (self.lo < hi).all(1))[0]
            for q, _ in deigmata(V[w], P["DX"] * 0.7):
                i = np.floor((q - self.o) / self.d).astype(np.int64)
                i = i[((i >= 0) & (i < self.n)).all(1)]
                f = np.unique((i[:, 2] * self.n[0] + i[:, 0]) * self.n[1] + i[:, 1])
                self.A.reshape(-1)[f] |= bit

    def patimata(self) -> int:
        """bit 4: επιφάνεια που πατιέται (πλάτος, ελεύθερο ύψος). bit 8: φτάνει κανείς εκεί από χώρο του IFC."""
        P = self.P
        A = self.A
        nz = len(A)
        fa = np.full(A.shape[1:], 999, np.int16)
        n = round(P["PATIMA_PLATOS"] / P["DX"])
        h = round(P["ELEFTHERO_YPSOS"] / P["DZ"])
        for z in range(nz - 1, -1, -1):
            oc = (A[z] & 1) > 0
            if oc.any():
                A[z][anoigma(oc & (fa >= h), n)] |= 4
            fa += 1
            fa[oc] = 0
        # σπορά: πάτωμα κάθε IfcSpace
        R = []
        w = np.where(self.k == 1)[0]
        tz = np.array([m["b"][5] if len(m.get("b", ())) else 1e9 for m in self.M])
        nn = self.V[w].astype(float)
        nn = np.cross(nn[:, 1] - nn[:, 0], nn[:, 2] - nn[:, 0])
        w = w[
            (abs(nn[:, 2]) > 0.7 * np.linalg.norm(nn, axis=1)) & (self.hi[w, 2] < tz[self.E[w]] - 1.0)
        ]  # μόνο οι κάτω επιφάνειες του χώρου
        for q, _ in deigmata(self.V[w], 0.1):
            i = np.floor((q - self.o) / self.d).astype(np.int64)
            for dz in range(-3, 4):
                j = i + np.array([0, 0, dz])
                j = j[((j >= 0) & (j < self.n)).all(1)]
                j = j[(A[j[:, 2], j[:, 0], j[:, 1]] & 4) > 0]
                R.append(j)
        F = np.unique(np.concatenate(R), axis=0) if R else np.zeros((0, 3), int)
        F = F[:, [2, 0, 1]]
        A[F[:, 0], F[:, 1], F[:, 2]] |= 8
        up, dn = round(P["SKALOPATI"] / P["DZ"]), round(P["PTOSI"] / P["DZ"])
        al = [1, *list(range(4, round(P["ALMA"] / P["DX"]) + 1, 4))]
        N = 0

        def vima(F: Pinakas, up: int) -> Pinakas:
            G = []
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ok = np.ones(len(F), bool)
                for a in range(1, al[-1] + 1):
                    x, y = F[:, 1] + dx * a, F[:, 2] + dy * a
                    ok &= (x >= 0) & (x < self.n[0]) & (y >= 0) & (y < self.n[1])
                    for kato in (-2, 0, 2) if a > 1 else ():  # σώμα, όχι γραμμή: δεν περνά ανάμεσα σε κάγκελα
                        xl, yl = (
                            np.clip(x[ok] + kato * dy, 0, self.n[0] - 1),
                            np.clip(y[ok] + kato * dx, 0, self.n[1] - 1),
                        )
                        ok[ok] &= (
                            (
                                A[np.minimum(F[ok, 0] + 14, nz - 1), xl, yl]
                                | A[np.minimum(F[ok, 0] + 19, nz - 1), xl, yl]
                            )
                            & 1
                        ) == 0
                    if a in al:
                        f0, xo, yo = F[ok, 0], x[ok], y[ok]
                        for dz in range(-dn, up + 1):
                            z = f0 + dz
                            k = (z >= 0) & (z < nz)
                            k[k] = (A[z[k], xo[k], yo[k]] & 12) == 4
                            if k.any():
                                G.append(np.stack([z[k], xo[k], yo[k]], 1))
                                A[z[k], xo[k], yo[k]] |= 8
            return np.unique(np.concatenate(G), axis=0) if G else np.zeros((0, 3), int)

        while len(F):
            N += len(F)
            F = vima(F, up)
        # όσα πατιούνται δίπλα στο δάπεδο χωρίς να είναι δρόμος (ζαρντινιέρα, πεζούλι): μία φορά
        L, pv = [np.zeros((0, 3), int)], round(P["PATIMA_VIMA"] / P["DZ"])
        for z in range(nz):
            m = (A[z] & 8) > 0
            if not m.any():
                continue
            c = np.zeros(m.shape, bool)  # μόνο όσα έχουν δίπλα τους κάτι που δεν πατήθηκε ακόμη
            for q in A[z + up + 1 : z + pv + 1]:
                c |= (q & 12) == 4
            m &= fardos(c, al[-1], al[-1])
            L.append(np.column_stack([np.full(int(m.sum()), z), *np.nonzero(m)]))
        F = np.concatenate(L)
        for i in range(0, len(F), 1000000):
            vima(F[i : i + 1000000], pv)
        return N

    def kindynos(self, emp: int) -> list[tuple[int, Pinakas, int, int, bool, float | None]]:
        """emp: τι εμποδίζει (3 = κλειστά κουφώματα, 1 = ανοιχτά). [(z, κελιά, ύψη που περνούν, πόσα ύψη, ευθεία)]"""
        P = self.P
        A = self.A
        nz = len(A)
        w = round(P["KENO_ORIZ"] / P["DX"])
        kv = round(P["KENO_KAT"] / P["DZ"])
        H = round(P["YPSOS"] / P["DZ"])
        pt = round(P["PTOSI"] / P["DZ"])
        rad = round(P["AKTINA"] / P["DX"])
        mg = rad + w + 2
        out = []
        for z in range(nz):
            T = (A[z] & 8) > 0
            if not T.any():
                continue
            ix = np.nonzero(T.any(1))[0]
            iy = np.nonzero(T.any(0))[0]
            sl = (slice(max(0, ix[0] - mg), ix[-1] + mg + 1), slice(max(0, iy[0] - mg), iy[-1] + mg + 1))
            T = T[sl]
            D = np.ones(T.shape, bool)
            for k in range(max(0, z - pt), min(nz, z + 2)):
                D &= (A[k][sl] & 3) == 0
            if (
                P["EDAFOS"] is not None and z * P["DZ"] + self.o[2] - P["EDAFOS"] <= P["PTOSI"]
            ):  # στο έδαφος: μόνο αν υπάρχει κάτι πιο χαμηλά στο IFC
                D &= (A[: max(0, z - pt)][(slice(None), *sl)] & 3).any(0)
            D = anoigma(D, w)
            if not (fardos(T, rad, rad) & D).any():
                continue
            hit = np.zeros(T.shape, np.uint32)
            oc = [((A[k][sl] & emp) > 0) if k < nz else np.zeros(T.shape, bool) for k in range(z + 1, z + H + 1)]
            par = [(b, b + kv) for b in range(1, H - kv + 1)] + [(H - 1, H)]  # τελευταίο: μόνο το ύψος
            cum = np.zeros(T.shape, bool)
            pano = []  # ό,τι περνά σε ύψος b πρέπει μετά να πέφτει ελεύθερα
            for q in oc:
                cum = cum | q
                pano.append(cum)
            for bi, (b0, b1) in enumerate(par):
                emp_ = np.logical_or.reduce(oc[b0:b1])
                Fr = anoigma(~emp_, w)
                X = T & Fr
                for _ in range(rad):
                    X = fardos(X, 1, 1) & Fr
                hit[X & D & ~pano[b1 - 1]] |= np.uint32(1 << bi)
            if hit.any():
                xam = self.xamila(z, sl, hit, len(par))
                # μόνο το χείλος: κελιά πτώσης δίπλα σε κελί που δεν είναι πτώση
                e = (hit > 0) & fardos(~(hit > 0), 2, 2)
                for m, xamilo in ((e & ~xam, False), (e & xam & (hit > 0), True)):
                    for g in omades(m):
                        g, eu = self.eutheia(g, hit, T, oc, par, rad)
                        arxi = np.array([sl[0].start, sl[1].start])
                        yp = self.ypsos_akmis(z, g + arxi) if xamilo else None
                        if yp is None or yp < P["YPSOS"] - 0.005:
                            bits = int(np.bitwise_or.reduce(hit[g[:, 0], g[:, 1]]))
                            out.append((z, g + arxi, bits, len(par), eu, yp))
        return out

    def epifaneia(self, z: int, sl: tuple[slice, slice]) -> Pinakas:
        """Η επιφάνεια κάθε πατήματος της στάθμης ως την άκρη της, και όπου στενεύει κάτω από το πλάτος του πέλματος."""
        A = self.A
        eleftheri = ((A[z][sl] & 1) > 0) & ~((A[z + 1 : z + 7][(slice(None), *sl)] & 1) > 0).any(0)
        s: Pinakas = (A[z][sl] & 8) > 0
        for _ in range(round(self.P["STENO"] / self.P["DX"])):
            if not s.any():
                break
            s = s | (fardos(s, 1, 1) & eleftheri)
        return s

    def xamila(self, z: int, sl: tuple[slice, slice], hit: Pinakas, n: int) -> Pinakas:
        """Κελιά όπου λείπει μόνο ύψος: κλειστά κάτω, ανοιχτά από ένα ύψος και πάνω.

        Το ύψος της κουπαστής μετριέται κάθετα πάνω από την ακμή του σκαλοπατιού. Κελί πιο κοντά σε χαμηλότερο πάτημα
        κρίνεται από εκείνο, στη δική του στάθμη, και εδώ σβήνεται από το `hit`."""
        kleisto = ~hit & np.uint32((1 << n) - 1)
        xam: Pinakas = (hit > 0) & (kleisto & 1 > 0) & ((kleisto & (kleisto + 1)) == 0)
        dn = round(self.P["PTOSI"] / self.P["DZ"])
        mg = round((self.P["AKTINA"] + self.P["STENO"]) / self.P["DX"])
        arxi = np.array([sl[0].start, sl[1].start])
        for g in omades(xam):
            gg = g + arxi
            lo, hi = np.maximum(gg.min(0) - mg, 0), gg.max(0) + mg + 1
            t = (slice(lo[0], hi[0]), slice(lo[1], hi[1]))
            kato = np.zeros(self.A[z][t].shape, bool)
            for k in range(max(0, z - dn), z - 1):
                kato |= self.epifaneia(k, t)
            a, b = np.argwhere(self.epifaneia(z, t)) + lo, np.argwhere(kato) + lo
            if len(a) and len(b):
                allo = g[kontinotero(gg, b)[1] < kontinotero(gg, a)[1]]
                hit[allo[:, 0], allo[:, 1]] = 0
        return xam

    def ypsos_akmis(self, z: int, g: Pinakas) -> float | None:
        """Ύψος του στηθαίου πάνω από το πάτημα (μ.), κάθετα, εκεί όπου η πιο σύντομη γραμμή προς την πτώση το κόβει."""
        P = self.P
        mg = round((P["AKTINA"] + P["STENO"]) / P["DX"])
        lo, hi = np.maximum(g.min(0) - mg, 0), g.max(0) + mg + 1
        t = np.argwhere(self.epifaneia(z, (slice(lo[0], hi[0]), slice(lo[1], hi[1])))) + lo
        if not len(t):
            return None
        g = g[:: max(1, len(g) // 80)]
        n = t[kontinotero(g, t)[0]]
        c, q = (x * P["DX"] + self.o[:2] + P["DX"] / 2 for x in (g, n))
        zz = z * P["DZ"] + self.o[2]
        a, b = np.minimum(c, q).min(0) - 0.1, np.maximum(c, q).max(0) + 0.1
        d, _ = self.simeia([*a, zz - 0.03], [*b, zz + P["DZ"] + 0.03], True)
        s, _ = self.simeia([*a, zz + 0.1], [*b, zz + 1.6])
        r = []
        for x, y in zip(c, q, strict=True):
            pat = d[((d[:, :2] - y) ** 2).sum(1) < 0.04**2, 2]
            if not len(pat):
                continue
            mikos = max(float(np.hypot(*(x - y))), 1e-6)
            u = (x - y) / mikos
            v = s[:, :2] - y
            k = (v @ u > -0.02) & (v @ u < mikos + 0.02) & (abs(v @ np.array([-u[1], u[0]])) < 0.015)
            r.append(float(s[k, 2].max() - pat.max()) if k.any() else 0.0)
        return float(np.percentile(r, 10)) if r else None

    def eutheia(
        self,
        g: Pinakas,
        hit: Pinakas,
        T: Pinakas,
        oc: list[Pinakas],
        par: list[tuple[int, int]],
        rad: int,
    ) -> tuple[Pinakas, bool]:
        """Κρατά όσα κελιά βλέπουν το κοντινότερο πάτημα χωρίς εμπόδιο· τα άλλα γέμισαν πίσω από κάγκελο."""
        lo, hi = np.maximum(g.min(0) - rad - 2, 0), g.max(0) + rad + 3
        t = np.argwhere(T[lo[0] : hi[0], lo[1] : hi[1]]) + lo
        if not len(t):
            return g, False
        n = np.concatenate(
            [t[((q[:, None] - t[None]) ** 2).sum(2).argmin(1)] for q in np.array_split(g, len(g) // 200 + 1)]
        )
        u = np.linspace(0, 1, 2 * rad)[None, :, None]
        p = np.rint(g[:, None] * (1 - u) + n[:, None] * u).astype(int)
        ok = np.zeros(len(g), bool)
        for bi, (b0, b1) in enumerate(par):
            k = (hit[g[:, 0], g[:, 1]] >> np.uint32(bi) & 1) > 0
            if k.any():
                ok[k] |= ~np.logical_or.reduce([oc[z][p[k, :, 0], p[k, :, 1]] for z in range(b0, b1)]).any(1)
        return (g[ok], True) if ok.any() else (g, False)

    def simeia(self, lo: Any, hi: Any, orizontia: bool = False) -> tuple[Pinakas, Pinakas]:
        lo, hi = np.asarray(lo, float), np.asarray(hi, float)
        w = np.where(
            (self.hi >= lo).all(1) & (self.lo <= hi).all(1) & ((self.k == 0) | ((self.k == 3) & self.me_kouf))
        )[0]
        T = self.V[w].astype(np.float64)
        if orizontia and len(w):
            c = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
            k = abs(c[:, 2]) > 0.95 * np.linalg.norm(c, axis=1)
            T, w = T[k], w[k]
        # τα μεγάλα τρίγωνα κόβονται στα τέσσερα και κρατιούνται μόνο όσα πιάνουν το κουτί
        while len(T):
            g = (T.max(1) - T.min(1)).max(1) > 0.5
            if not g.any():
                break
            a, b, c = T[g, 0], T[g, 1], T[g, 2]
            ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
            T = np.concatenate(
                [T[~g]] + [np.stack(q, 1) for q in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))]
            )
            w = np.concatenate([w[~g]] + [w[g]] * 4)
            k = (T.max(1) >= lo).all(1) & (T.min(1) <= hi).all(1)
            T, w = T[k], w[k]
        q = [(p, w[i]) for p, i in deigmata(T, 0.01)] if len(T) else []
        if not q:
            return np.zeros((0, 3)), np.zeros(0, int)
        p = np.concatenate([a for a, _ in q])
        e = self.E[np.concatenate([b for _, b in q])]
        k = ((p >= lo) & (p <= hi)).all(1)
        return p[k], e[k]


def horos(M: list[Stoixeio], x: float, y: float, z: float) -> Stoixeio | None:
    """Ο χώρος του IFC που περιέχει ή είναι πιο κοντά στο πάτημα."""
    b = None
    for _i, m in enumerate(M):
        if m["c"] != "IfcSpace" or not (m["b"][2] - 0.6 <= z <= m["b"][5]):
            continue
        dx = max(m["b"][0] - x, 0, x - m["b"][3])
        dy = max(m["b"][1] - y, 0, y - m["b"][4])
        d = (dx * dx + dy * dy) ** 0.5
        a = (round(d, 1), (m["b"][3] - m["b"][0]) * (m["b"][4] - m["b"][1]))
        if d < 1.5 and (b is None or a < b[0]):
            b = (a, m)
    return b[1] if b else None


def elegxos(V: Pinakas, E: Pinakas, M: list[Stoixeio], P: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """V: τρίγωνα (N x 3 x 3) σε μέτρα, E: δείκτης στοιχείου ανά τρίγωνο, M: στοιχεία (g, c, n, ln, kt, b).

    `kena`: με τα κουφώματα κλειστά. `koufomata`: μόνο όταν ανοίξουν. `oriaka`: μέσα στην ακρίβεια του πλέγματος."""
    pl = Plegma(V, E, M, P)
    if not pl.patimata():
        raise ValueError("κανένα βατό δάπεδο: το μοντέλο δεν έχει IfcSpace πάνω σε δάπεδο, άρα δεν ελέγχθηκε τίποτα")
    R: list[dict[str, Any]] = []
    for onoma, emp in (("kleista", 3), ("anoixta", 1)):
        pl.me_kouf = emp == 3
        J: list[dict[str, Any]] = []
        for z, g, b, n, eu, yp in sorted(pl.kindynos(emp), key=lambda q: -len(q[1])):
            # ίδιο χείλος σε γειτονικές στάθμες (σκάλες, στρώσεις) = ένα σημείο
            c = g * P["DX"] + pl.o[:2] + P["DX"] / 2
            zz = z * P["DZ"] + pl.o[2] + P["DZ"] / 2
            lo, hi = c.min(0), c.max(0)
            for q in J:
                if abs(zz - q["z"]) <= 0.55 and (lo <= q["hi"] + 0.1).all() and (hi >= q["lo"] - 0.1).all():
                    q["b"] |= b
                    q["eu"] |= eu
                    q["z0"] = min(q["z0"], zz)
                    q["z1"] = max(q["z1"], zz)
                    q["yp"] = min((v for v in (q["yp"], yp) if v is not None), default=None)
                    break
            else:
                J.append(dict(z=zz, z0=zz, z1=zz, lo=lo, hi=hi, b=b, n=n, c=c, eu=eu, yp=yp))
        for q in J:
            r = metra(pl, q, P)
            if r is None:
                continue
            m = horos(M, *r["patima"])
            r["horos"] = f"{m['ln']} {m['n']}".strip() if m else ""
            r["horos_globalid"] = m["g"] if m else ""
            r["kouf"] = onoma
            R.append(r)
    ori = [r for r in R if r["oriako"] and r["kouf"] == "kleista"]
    kl = [r for r in R if r["kouf"] == "kleista" and not r["oriako"]]
    an = [r for r in R if r["kouf"] == "anoixta" and not r["oriako"] and not any(idio(r, k) for k in kl + ori)]

    def seira(r: dict[str, Any]) -> tuple[Any, ...]:
        return (r["dapedo"], r["apo"], r["eos"])

    return {"kena": sorted(kl, key=seira), "koufomata": sorted(an, key=seira), "oriaka": sorted(ori, key=seira)}


def idio(r: dict[str, Any], k: dict[str, Any]) -> bool:
    """Το ίδιο χείλος, με κλειστά και με ανοιχτά κουφώματα."""
    return abs(r["dapedo"] - k["dapedo"]) < 0.3 and all(
        r["apo"][i] <= k["eos"][i] + 0.1 and r["eos"][i] >= k["apo"][i] - 0.1 for i in (0, 1)
    )


def metra(pl: Plegma, q: dict[str, Any], P: dict[str, Any]) -> dict[str, Any] | None:
    """Μετρά το σημείο πάνω στα τρίγωνα (βήμα 1 εκ.): τελικό δάπεδο, πλάτος κενού, ύψος πτώσης, τι λείπει."""
    lo, hi = q["lo"], q["hi"]
    ax = 0 if hi[0] - lo[0] >= hi[1] - lo[1] else 1
    o = 1 - ax
    c = q["c"]
    dx = P["DX"]
    # τελικό δάπεδο: η ψηλότερη επιφάνεια δίπλα στο χείλος, στη στάθμη του πατήματος
    za, zb = (
        (q["z0"], q["z1"]) if q["z1"] - q["z0"] <= 0.16 else (q["z"], q["z"])
    )  # στρώσεις του ίδιου δαπέδου, όχι σκαλιά
    d, de = pl.simeia([lo[0] - 0.45, lo[1] - 0.45, za - P["DZ"]], [hi[0] + 0.45, hi[1] + 0.45, zb + P["DZ"]], True)
    if not len(d):
        return None
    # η ψηλότερη στάθμη με αρκετή επιφάνεια, όχι βίδες και πέλματα
    u = np.unique(np.column_stack([np.floor(d[:, :2] / dx), np.rint(d[:, 2] * 100)]).astype(int), axis=0)[:, 2]
    v, k = np.unique(u, return_counts=True)
    z = v[k >= 0.25 * k.max()].max() / 100.0
    z = float(np.median(d[abs(d[:, 2] - z) < 0.008, 2]))
    kn = abs(d[:, 2] - z) < 0.03
    near, ne = d[kn], de[kn]
    mid = (lo + hi) / 2
    i = (((near[:, :2] - mid) ** 2).sum(1)).argmin()
    pat = near[i]
    ep = pl.M[collections.Counter(ne[((near[:, :2] - pat[:2]) ** 2).sum(1) < 0.3**2].tolist()).most_common(1)[0][0]]
    # κενό: ελεύθερο μήκος κατά το χείλος, στα ύψη όπου περνά το σώμα
    H = q["n"] - 1
    low = [b for b in range(H) if q["b"] >> b & 1]
    kv = P["KENO_KAT"]
    z0, z1 = (z + (min(low) + 1) * P["DZ"], z + (max(low) + 1) * P["DZ"] + kv) if low else (z + 0.93, z + 0.99)
    r0, r1 = lo[ax] - 1.0, hi[ax] + 1.0
    nb = round((r1 - r0) / 0.01)
    A3, B3 = [0, 0, z0 + 0.02], [0, 0, z1 - 0.02]
    A3[ax], B3[ax] = r0, r1
    A3[o], B3[o] = lo[o] - 0.3, hi[o] + 0.3
    g, _ge = pl.simeia(A3, B3)
    best: tuple[int, float, float] = (0, lo[ax], hi[ax])
    zs = np.arange(z0 + 0.02, z1 - 0.02 - kv + 0.07, 0.05) if low else [z0]
    for zz in zs:
        sto_ypsos: Pinakas = (g[:, 2] >= zz) & (g[:, 2] <= zz + (kv - 0.04 if low else 0.06))
        bl = np.zeros(nb + 1, bool)
        bl[np.clip(((g[sto_ypsos, ax] - r0) / 0.01).astype(int), 0, nb)] = True
        x = int((mid[ax] - r0) / 0.01)
        fr = np.nonzero(~bl)[0]
        if not len(fr):
            continue
        x = fr[abs(fr - x).argmin()]
        a = b = x
        while a > 0 and not bl[a - 1]:
            a -= 1
        while b < nb and not bl[b + 1]:
            b += 1
        if b - a > best[0]:
            best = (b - a, r0 + a * 0.01, r0 + (b + 1) * 0.01)
    pl_ = best[2] - best[1] if best[0] else hi[ax] - lo[ax]
    if best[0] and (best[1] <= r0 + 0.02 or best[2] >= r1 - 0.02):
        pl_ = hi[ax] - lo[ax]
        best = (1, lo[ax], hi[ax])  # ανοιχτή γωνία: το μήκος του χείλους
    # το κενό δεν μπορεί να είναι μακρύτερο από το χείλος που βρέθηκε
    best = (best[0], max(best[1], lo[ax] - P["KENO_ORIZ"]), min(best[2], hi[ax] + P["KENO_ORIZ"]))
    pl_ = min(pl_, max(best[2] - best[1], 0))
    # ύψος πτώσης
    g = np.floor((c - pl.o[:2]) / dx).astype(int)
    kz = int((z - pl.o[2]) / P["DZ"]) - 2
    col = (pl.A[:kz, g[:, 0], g[:, 1]] & 3) > 0
    ex = col.any(0)
    pt = None
    if ex.mean() > 0.5:
        pt = float(z - np.median(pl.o[2] + (kz - np.argmax(col[::-1], axis=0))[ex] * P["DZ"]))  # ακρίβεια 0,05
    elif P["EDAFOS"] is not None:
        pt = z - P["EDAFOS"]
    # ύψος υπάρχουσας προστασίας στο άνοιγμα
    s = 0.03
    A3 = [0, 0, z + 0.03]
    B3 = [0, 0, z + 1.6]
    A3[ax], B3[ax] = best[1] + s, best[2] - s
    A3[o], B3[o] = lo[o] - 0.3, hi[o] + 0.3
    g2, _e2 = pl.simeia(A3, B3)
    yp = 0.0
    if len(g2):
        k = np.floor((g2[:, ax] - best[1]) / 0.05).astype(int)
        t = [g2[k == i, 2].max() - z for i in np.unique(k)]
        yp = float(np.percentile(t, 10)) if len(t) >= 0.8 * max(1, (best[2] - best[1] - 2 * s) / 0.05) else 0.0
    if low and len(low) == H:
        ti = "καμία προστασία" if yp < 0.1 else "δεν υπάρχει προστασία σε όλο το ύψος"
    elif not low:
        ti = "χαμηλό στηθαίο"
    elif min(low) == 0:
        ti = "κενό κάτω"
    elif max(low) == H - 1:
        ti = "χαμηλό στηθαίο"
    else:
        ti = "κενό ανάμεσα στα στοιχεία"
    if ti == "χαμηλό στηθαίο" and q["yp"] is not None:
        yp = q["yp"]
    elif ti == "χαμηλό στηθαίο" and yp >= P["YPSOS"] - 0.005:
        return None
    if min(hi - lo) > 0.30 and pl_ < P["KENO_ORIZ"]:
        best = (1, lo[ax], hi[ax])
        pl_ = hi[ax] - lo[ax]  # κενό σε γωνία: το μήκος του χείλους
    oriako = (
        pl_ < P["KENO_ORIZ"] or not q["eu"]
    )  # το πέρασμα βγαίνει λοξά ή μέσα στην ακρίβεια του πλέγματος: ξεχωριστή λίστα
    A, B = [0.0, 0.0], [0.0, 0.0]
    A[ax], B[ax] = best[1], best[2]
    A[o], B[o] = lo[o], hi[o]
    gk = []
    for akro in (best[1], best[2]):
        A3 = [0, 0, z + 0.1]
        B3 = [0, 0, z + 1.0]
        A3[ax], B3[ax] = akro - 0.06, akro + 0.06
        A3[o], B3[o] = lo[o] - 0.3, hi[o] + 0.3
        _, e3 = pl.simeia(A3, B3)
        gk.append([pl.M[j]["n"] for j, _ in collections.Counter(e3.tolist()).most_common(2)])
    return dict(
        oriako=bool(oriako),
        apo=[round(float(v), 3) for v in A],
        eos=[round(float(v), 3) for v in B],
        platos=round(float(pl_), 3),
        dapedo=round(z, 3),
        ptosi=None if pt is None else round(pt, 2),
        leipei=ti,
        ypsos_prostasias=round(yp, 2),
        dipla=gk,
        patima_globalid=ep.get("g", ""),
        patima_stoixeio=ep["n"],
        ktirio=ep["kt"],
        patima=[round(float(v), 3) for v in pat],
        stathmes=[round(float(q["z0"]), 2), round(float(q["z1"]), 2)],
        xeilos=[round(float(v), 3) for v in (*lo, *hi)],
        vathos=round(float(hi[o] - lo[o]), 2),
    )
