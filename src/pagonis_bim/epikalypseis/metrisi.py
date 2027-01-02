"""Κοινός όγκος και βάθος δύο στερεών, για την αυστηρή πύλη (ADR-0029).

Κατακόρυφες ακτίνες σε κάναβο που περνά από κάθε κορυφή των δύο στερεών, στραμμένο όπως οι περισσότερες κατακόρυφες
όψεις τους. Σε ορθογώνια σχήματα ο όγκος βγαίνει ακριβής, όσο λεπτή κι αν είναι η επικάλυψη· σε λοξά και καμπύλα
προσεγγίζεται με πυκνότερο βήμα. Το μέσα και το έξω βγαίνουν από αριθμό περιέλιξης: στοιχείο με δύο σώματα που πατούν
το ένα στο άλλο δεν μπερδεύει τη μέτρηση. Όπου ένα από τα δύο δεν κλείνει, η μέτρηση το λέει (`akyro`).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import pairwise

import numpy as np
from numpy.typing import NDArray

Fl = NDArray[np.float64]
In = NDArray[np.intp]
KENO = 1e-4  # κορυφές πιο κοντά από 0,1 χιλιοστό είναι η ίδια γραμμή του κανάβου
PYKNOSI = 5  # πόσο πυκνώνει ο κάναβος σε λοξά και καμπύλα σχήματα
KENTRO = (0.4863, 0.5091)  # θέση της ακτίνας στο κελί: όχι στο κέντρο, εκεί πέφτει η διαγώνιος δύο τριγώνων
DOKIMES = 100_000  # ζεύγη ακτίνας-τριγώνου ανά κομμάτι σειρών: όριο στη μνήμη, όχι στο αποτέλεσμα


@dataclass(frozen=True)
class Koino:
    ogkos: float = 0.0
    vathos: float = 0.0
    kentro: tuple[float, ...] = ()
    akyro: float = 0.0  # μέρος του κοινού κουτιού όπου ένα από τα δύο δεν κλείνει, άρα δεν μετρήθηκε


def _korifes(times: Fl, a: float, b: float) -> Fl:
    """Άκρα και κορυφές κατά μήκος ενός άξονα. Όσες απέχουν κάτω από `KENO` λογαριάζονται μία."""
    o = [a]
    for v in np.unique(np.round(times[(times > a + KENO) & (times < b - KENO)], 5)):
        if v - o[-1] >= KENO:
            o.append(float(v))
    return np.array([*o, b])


def _grammes(o: Fl, vima: float, max_kelia: int) -> Fl:
    """Υποδιαίρεση ανάμεσα στις κορυφές ως το βήμα, όσο χωρά στο όριο. Καμία κορυφή δεν χάνεται."""
    n = np.maximum(1, np.ceil(np.diff(o) / vima)).astype(int)
    if n.sum() > max_kelia:
        n = np.maximum(1, (n * (max_kelia / n.sum())).astype(int))
    return np.concatenate([np.linspace(o[i], o[i + 1], n[i], endpoint=False) for i in range(len(n))] + [o[-1:]])


def _kopsimo(tr: Fl, k: Fl) -> Fl:
    lo, hi = tr.min(axis=1), tr.max(axis=1)
    r: Fl = tr[(hi[:, 0] >= k[0]) & (lo[:, 0] <= k[3]) & (hi[:, 1] >= k[1]) & (lo[:, 1] <= k[4])]
    return r


class _Akt:
    """Τα τρίγωνα ενός στερεού, έτοιμα για τις ακτίνες ενός κανάβου.

    Κάθε τρίγωνο δοκιμάζεται μόνο με τις ακτίνες του ορθογωνίου του, για πολλές σειρές μαζί."""

    def __init__(self, tr: Fl) -> None:
        e1, e2 = tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0]
        det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
        ok = np.abs(det) > 1e-12  # οι κατακόρυφες όψεις δεν τέμνονται
        tr, e1, e2, det = tr[ok], e1[ok], e2[ok], det[ok]
        self.px, self.py, self.pz = tr[:, 0].T
        self.ax, self.ay, self.az = e1.T
        self.bx, self.by, self.bz = e2.T
        self.det, self.fora = det, -np.sign(det)
        self.lo, self.hi = tr[:, :, :2].min(axis=1).T, tr[:, :, :2].max(axis=1).T

    def oria(self, px: Fl, ys: Fl) -> tuple[In, In, In, In]:
        """Ανά τρίγωνο, οι σειρές [r0, r1) και οι στήλες [c0, c1) των ακτίνων που μπορεί να το τέμνουν.

        Το ορθογώνιο ανοίγει όσο το σφάλμα στρογγυλοποίησης: σε βελόνα η δοκιμή δέχεται και ακτίνες λίγο πιο έξω."""
        ex, ey = np.abs(self.ax) + np.abs(self.bx), np.abs(self.ay) + np.abs(self.by)
        mak = np.maximum(np.abs(px[0] - self.px), np.abs(px[-1] - self.px))
        sf = 64 * np.finfo(np.float64).eps / np.abs(self.det)
        anoigma = sf * ex * ((mak + ex) * ey + (self.hi[1] - self.lo[1] + ey) * ex)
        anoigma = np.where(sf * ex * ey > 0.25, np.inf, anoigma + 1e-9)
        return (
            np.searchsorted(ys, self.lo[1], "left"),
            np.searchsorted(ys, self.hi[1], "right"),
            np.searchsorted(px, self.lo[0] - anoigma, "left"),
            np.searchsorted(px, self.hi[0] + anoigma, "right"),
        )

    def tomes(self, px: Fl, ys: Fl, oria: tuple[In, In, In, In], arxi: int, telos: int) -> tuple[In, Fl, Fl, In]:
        """Οι τομές των σειρών [arxi, telos): (ακτίνα, z, φορά) και το πλήθος ανά ακτίνα.

        Φορά +1 μπαίνει στο στερεό, −1 βγαίνει. Ταξινομημένες ανά ακτίνα, και μέσα της με τη σειρά των τριγώνων."""
        r0, r1, c0, c1 = oria
        apo = np.maximum(r0, arxi)
        platos = c1 - c0
        plithos = np.maximum(np.minimum(r1, telos) - apo, 0) * platos
        energa = np.flatnonzero(plithos)
        plithos = plithos[energa]
        t = np.repeat(energa, plithos)
        k = np.arange(len(t)) - np.repeat(np.cumsum(plithos) - plithos, plithos)
        seira, stili = np.divmod(k, platos[t])
        seira += apo[t]
        stili += c0[t]
        dx, dy = px[stili] - self.px[t], ys[seira] - self.py[t]
        det = self.det[t]
        s = (dx * self.by[t] - dy * self.bx[t]) / det
        r = (dy * self.ax[t] - dx * self.ay[t]) / det
        mesa = np.flatnonzero((s >= 0) & (r >= 0) & (s + r <= 1))
        t, s, r = t[mesa], s[mesa], r[mesa]
        z = self.pz[t] + s * self.az[t] + r * self.bz[t]
        aktina = (seira[mesa] - arxi) * len(px) + stili[mesa]
        n = (telos - arxi) * len(px)
        # σε 16 bit η σταθερή ταξινόμηση είναι radix
        taxi = np.argsort(aktina.astype(np.uint16) if n <= 1 << 16 else aktina, kind="stable")
        return aktina[taxi], z[taxi], self.fora[t[taxi]], np.bincount(aktina, minlength=n)


def _kommatia(kostos: In) -> list[tuple[int, int]]:
    """Διαδοχικές σειρές με άθροισμα κόστους περίπου `DOKIMES`. Μια σειρά δεν κόβεται."""
    pou = np.cumsum(kostos) // DOKIMES
    akra = [0, *(np.flatnonzero(np.diff(pou)) + 1).tolist(), len(kostos)]
    return list(pairwise(akra))


def _aktines(a: _Akt, b: _Akt, px: Fl, ys: Fl, dx: Fl, dy: Fl) -> tuple[Fl, Fl, float, float, float]:
    """Ανά κελί το κοινό μήκος της ακτίνας και η πιο μεγάλη κοινή λωρίδα· μαζί το άκυρο εμβαδόν και τα άκρα σε z.

    Οι σειρές με ίδιο πλήθος τομών λογαριάζονται μαζί. Το πλάτος του πίνακα βγαίνει από τη σειρά, όχι από το
    κομμάτι: από αυτό εξαρτώνται η σειρά των ισοπαλιών στην ταξινόμηση και η στρογγυλοποίηση των αθροισμάτων."""
    ny, nx = len(ys), len(px)
    mikos, megisto, akyra = np.zeros((ny, nx)), np.zeros((ny, nx)), np.zeros(ny)
    z0, z1 = np.inf, -np.inf
    oria = [x.oria(px, ys) for x in (a, b)]
    kostos = np.full(ny + 1, 0)
    for r0, r1, c0, c1 in oria:
        np.add.at(kostos, r0, c1 - c0)
        np.add.at(kostos, r1, c0 - c1)
    for arxi, telos in _kommatia(np.cumsum(kostos[:-1]) + nx):
        meri, platoi = [], []
        for x, o in zip((a, b), oria, strict=True):
            aktina, z, fora, plithos = x.tomes(px, ys, o, arxi, telos)
            thesi = np.arange(len(aktina)) - np.repeat(np.cumsum(plithos) - plithos, plithos)
            seira, stili = np.divmod(aktina, nx)
            meri.append((seira, stili, thesi, z, fora))
            platoi.append(plithos.reshape(telos - arxi, nx).max(axis=1))
        ka, kb = platoi
        for na, nb in sorted({(int(i), int(j)) for i, j in zip(ka, kb, strict=True) if i and j}):
            omada = np.flatnonzero((ka == na) & (kb == nb))
            nea = np.full(telos - arxi, -1)
            nea[omada] = np.arange(len(omada))
            sxima = (len(omada) * nx, na + nb)
            z, fa, fb = np.full(sxima, np.inf), np.zeros(sxima), np.zeros(sxima)
            for (seira, stili, thesi, zt, fora), f, metatopisi in zip(meri, (fa, fb), (0, na), strict=True):
                j = nea[seira]
                e = np.flatnonzero(j >= 0)
                pou = (j[e] * nx + stili[e]) * sxima[1] + thesi[e] + metatopisi
                z.reshape(-1)[pou] = zt[e]
                f.reshape(-1)[pou] = fora[e]
            lathos = (fa.sum(axis=1) != 0) | (fb.sum(axis=1) != 0)
            for i, lath in zip(arxi + omada, lathos.reshape(len(omada), nx), strict=True):
                if lath.any():
                    akyra[i] = dx[lath].sum() * dy[i]
            taxi = np.argsort(z, axis=1) + np.arange(sxima[0])[:, None] * sxima[1]
            z = z.reshape(-1)[taxi]
            wa = np.cumsum(fa.reshape(-1)[taxi], axis=1)
            wb = np.cumsum(fb.reshape(-1)[taxi], axis=1)
            mesa = (wa[:, :-1] != 0) & (wb[:, :-1] != 0) & np.isfinite(z[:, 1:]) & ~lathos[:, None]
            if not mesa.any():
                continue
            kato, pano = np.where(mesa, z[:, :-1], 0.0), np.where(mesa, z[:, 1:], 0.0)
            ll = pano - kato
            mikos[arxi + omada] = ll.sum(axis=1).reshape(len(omada), nx)
            megisto[arxi + omada] = ll.max(axis=1).reshape(len(omada), nx)
            z0, z1 = min(z0, float(kato[mesa].min())), max(z1, float(pano[mesa].max()))
    akyro = 0.0
    for v in akyra.tolist():  # με τη σειρά των σειρών, ένα ένα
        akyro += v
    return mikos, megisto, akyro, z0, z1


def _vathos(ypsos: Fl, gx: Fl, gy: Fl) -> float:
    """Πλευρά του μεγαλύτερου κύβου που χωρά στον κοινό όγκο. `ypsos`: η πιο ψηλή κοινή λωρίδα κάθε κελιού.

    Όχι το μικρότερο από ύψος και πλάτη: σε λεπτή γωνία ή δαχτυλίδι οι δύο σκέλες μαζί μοιάζουν με βαθιά επικάλυψη."""

    def xora(d: float) -> bool:
        kena = np.pad(np.cumsum(np.cumsum(ypsos < d - 1e-7, axis=0), axis=1), ((1, 0), (1, 0)))
        ex, ey = (np.searchsorted(g, g[:-1] + d - 1e-7) for g in (gx, gy))
        x, y = np.flatnonzero(ex < len(gx)), np.flatnonzero(ey < len(gy))
        if not len(x) or not len(y):
            return False
        ex, ey = ex[x], ey[y]
        mesa = kena[np.ix_(ey, ex)] - kena[np.ix_(y, ex)] - kena[np.ix_(ey, x)] + kena[np.ix_(y, x)]
        return bool((mesa == 0).any())

    pano = min(float(ypsos.max()), float(gx[-1] - gx[0]), float(gy[-1] - gy[0]))
    if xora(pano):
        return pano
    kato = 0.0
    while pano - kato > 1e-5:
        mesi = (kato + pano) / 2
        kato, pano = (mesi, pano) if xora(mesi) else (kato, mesi)
    return kato


def _katheta(tr: Fl) -> Fl:
    r: Fl = np.cross(tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0])
    return r


def _gonia(tr: Fl) -> float:
    """Η στροφή γύρω από τον κατακόρυφο που φέρνει τις περισσότερες κατακόρυφες όψεις παράλληλα στους άξονες."""
    n = _katheta(tr)
    m = np.linalg.norm(n, axis=1)
    ok = (m > 1e-10) & (np.abs(n[:, 2]) < 1e-3 * m)
    if not ok.any():
        return 0.0
    g = np.round(np.mod(np.arctan2(n[ok, 1], n[ok, 0]), np.pi / 2), 4)
    g[g >= round(np.pi / 2, 4)] = 0.0
    times, pou = np.unique(g, return_inverse=True)
    emvada = np.bincount(pou.reshape(-1), weights=m[ok])
    k = int(np.argmax(emvada))
    if times[0] < 1e-3 and emvada[0] >= 0.99 * emvada[k]:
        return 0.0
    # η ακριβής γωνία, όχι η στρογγυλεμένη: σε μήκος 10 μ. το 0,0001 είναι ένα χιλιοστό
    i = int(np.flatnonzero(ok)[pou.reshape(-1) == k][np.argmax(m[ok][pou.reshape(-1) == k])])
    return float(np.mod(np.arctan2(n[i, 1], n[i, 0]), np.pi / 2))


def _loxa(tr: Fl) -> bool:
    n = np.abs(_katheta(tr))
    m = np.linalg.norm(n, axis=1)
    return bool((n.max(axis=1) < (1 - 1e-6) * m)[m > 1e-10].any())


def _enose(meri: list[tuple[Koino, float]]) -> Koino:
    """Τα κομμάτια ενός κουτιού μαζί: ο όγκος αθροίζεται, το βάθος και η θέση είναι του βαθύτερου."""
    vathytero = max((k for k, _ in meri), key=lambda k: k.vathos)
    akyro = sum(k.akyro * m for k, m in meri) / sum(m for _, m in meri)
    return Koino(sum(k.ogkos for k, _ in meri), vathytero.vathos, vathytero.kentro, akyro)


def metrise(tra: Fl, trb: Fl, kouti: Fl, vima: float = 0.05, max_kelia: int = 200) -> Koino:
    """`tra`, `trb`: τρίγωνα (N × 3 × 3). `kouti`: το κοινό κουτί. Το πολύ `max_kelia` κελιά σε κάθε άξονα."""
    ta, tb = _kopsimo(tra, kouti), _kopsimo(trb, kouti)
    if not len(ta) or not len(tb):
        return Koino()
    g = _gonia(np.concatenate([ta, tb]))
    arxi = (kouti[:3] + kouti[3:]) / 2
    strofi = np.array([[np.cos(g), np.sin(g), 0], [-np.sin(g), np.cos(g), 0], [0, 0, 1]])
    if g:
        tra, trb = (tra - arxi) @ strofi.T, (trb - arxi) @ strofi.T
        kouti = np.concatenate(
            [
                np.maximum(tra.min(axis=(0, 1)), trb.min(axis=(0, 1))),
                np.minimum(tra.max(axis=(0, 1)), trb.max(axis=(0, 1))),
            ]
        )
        if float((kouti[3:] - kouti[:3]).min()) <= 1e-6:
            return Koino()
        ta, tb = _kopsimo(tra, kouti), _kopsimo(trb, kouti)
        if not len(ta) or not len(tb):
            return Koino()
    if _loxa(np.concatenate([ta, tb])):
        vima /= PYKNOSI
    k = _metra(ta, tb, kouti, vima, max_kelia)
    if g and k.kentro:
        k = replace(k, kentro=tuple(float(x) for x in np.array(k.kentro) @ strofi + arxi))
    return k


def _metra(ta: Fl, tb: Fl, kouti: Fl, vima: float, max_kelia: int) -> Koino:
    """Η μέτρηση στους άξονες. Κουτί με περισσότερες κορυφές από τα κελιά κόβεται στα δύο, δεν χάνει κορυφές."""
    ta, tb = _kopsimo(ta, kouti), _kopsimo(tb, kouti)
    if not len(ta) or not len(tb):
        return Koino()
    ola = np.concatenate([ta, tb]).reshape(-1, 3)
    ox, oy = (_korifes(ola[:, i], kouti[i], kouti[i + 3]) for i in (0, 1))
    if max(len(ox), len(oy)) - 1 > max_kelia:
        axonas, o = (0, ox) if len(ox) >= len(oy) else (1, oy)
        a_k, b_k = kouti.copy(), kouti.copy()
        a_k[axonas + 3] = b_k[axonas] = o[len(o) // 2]
        return _enose([(_metra(ta, tb, k, vima, max_kelia), float(k[axonas + 3] - k[axonas])) for k in (a_k, b_k)])
    gx, gy = _grammes(ox, vima, max_kelia), _grammes(oy, vima, max_kelia)
    dx, dy = np.diff(gx), np.diff(gy)
    px = gx[:-1] + dx * KENTRO[0]
    ys = gy[:-1] + dy * KENTRO[1]
    mikos, megisto, akyro, z0, z1 = _aktines(_Akt(ta), _Akt(tb), px, ys, dx, dy)
    akyro /= float(dx.sum() * dy.sum())
    m = megisto > 1e-6
    if not m.any():
        return Koino(akyro=akyro)
    ix, iy = np.flatnonzero(m.any(axis=0)), np.flatnonzero(m.any(axis=1))
    lo = np.array([gx[ix[0]], gy[iy[0]], z0])
    k = (lo + np.array([gx[ix[-1] + 1], gy[iy[-1] + 1], z1])) / 2
    return Koino(float((mikos * dx * dy[:, None]).sum()), _vathos(megisto, gx, gy), tuple(float(x) for x in k), akyro)
