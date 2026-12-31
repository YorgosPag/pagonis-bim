"""Κοινός όγκος και βάθος δύο στερεών, για την αυστηρή πύλη (ADR-0029).

Κατακόρυφες ακτίνες σε κάναβο που περνά από κάθε κορυφή των δύο στερεών, στραμμένο όπως οι περισσότερες κατακόρυφες
όψεις τους. Σε ορθογώνια σχήματα ο όγκος βγαίνει ακριβής, όσο λεπτή κι αν είναι η επικάλυψη· σε λοξά και καμπύλα
προσεγγίζεται με πυκνότερο βήμα. Το μέσα και το έξω βγαίνουν από αριθμό περιέλιξης: στοιχείο με δύο σώματα που πατούν
το ένα στο άλλο δεν μπερδεύει τη μέτρηση. Όπου ένα από τα δύο δεν κλείνει, η μέτρηση το λέει (`akyro`).
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from numpy.typing import NDArray

Fl = NDArray[np.float64]
KENO = 1e-4  # κορυφές πιο κοντά από 0,1 χιλιοστό είναι η ίδια γραμμή του κανάβου
PYKNOSI = 5  # πόσο πυκνώνει ο κάναβος σε λοξά και καμπύλα σχήματα
KENTRO = (0.4863, 0.5091)  # θέση της ακτίνας στο κελί: όχι στο κέντρο, εκεί πέφτει η διαγώνιος δύο τριγώνων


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
    """Τα τρίγωνα ενός στερεού, έτοιμα για σειρές ακτίνων με ίδιο y."""

    def __init__(self, tr: Fl) -> None:
        e1, e2 = tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0]
        det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
        ok = np.abs(det) > 1e-12  # οι κατακόρυφες όψεις δεν τέμνονται
        self.p, self.e1, self.e2, self.det = tr[ok, 0], e1[ok], e2[ok], det[ok]
        self.lo, self.hi = tr[ok, :, 1].min(axis=1), tr[ok, :, 1].max(axis=1)

    def seira(self, px: Fl, y: float) -> tuple[Fl, Fl]:
        """(z, φορά) ανά ακτίνα: +1 μπαίνει στο στερεό, −1 βγαίνει, inf όπου δεν τέμνει."""
        m = (self.lo <= y) & (self.hi >= y)
        p, e1, e2, det = self.p[m], self.e1[m], self.e2[m], self.det[m]
        dx, dy = px[:, None] - p[None, :, 0], y - p[None, :, 1]
        s = (dx * e2[None, :, 1] - dy * e2[None, :, 0]) / det
        r = (dy * e1[None, :, 0] - dx * e1[None, :, 1]) / det
        mesa = (s >= 0) & (r >= 0) & (s + r <= 1)
        z = p[None, :, 2] + s * e1[None, :, 2] + r * e2[None, :, 2]
        # μόνο όσες στήλες χρειάζονται: από εκατοντάδες τρίγωνα της σειράς κάθε ακτίνα τέμνει λίγα
        aktina, trigono = np.nonzero(mesa)
        plithos = np.bincount(aktina, minlength=len(px))
        stili = np.arange(len(aktina)) - np.repeat(np.cumsum(plithos) - plithos, plithos)
        zz, fora = np.full((len(px), int(plithos.max(initial=0))), np.inf), np.zeros((len(px), plithos.max(initial=0)))
        zz[aktina, stili] = z[aktina, trigono]
        fora[aktina, stili] = -np.sign(det)[trigono]
        return zz, fora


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
    a, b = _Akt(ta), _Akt(tb)
    mikos, megisto = np.zeros((len(dy), len(dx))), np.zeros((len(dy), len(dx)))
    akyro, z0, z1 = 0.0, np.inf, -np.inf
    for i, y in enumerate(gy[:-1] + dy * KENTRO[1]):
        za, fa = a.seira(px, float(y))
        zb, fb = b.seira(px, float(y))
        if not za.shape[1] or not zb.shape[1]:
            continue
        lathos = (fa.sum(axis=1) != 0) | (fb.sum(axis=1) != 0)
        akyro += float(dx[lathos].sum() * dy[i])
        z = np.concatenate([za, zb], axis=1)
        s = np.argsort(z, axis=1)
        z = np.take_along_axis(z, s, axis=1)
        wa = np.cumsum(np.take_along_axis(np.concatenate([fa, np.zeros_like(fb)], axis=1), s, axis=1), axis=1)
        wb = np.cumsum(np.take_along_axis(np.concatenate([np.zeros_like(fa), fb], axis=1), s, axis=1), axis=1)
        mesa = (wa[:, :-1] != 0) & (wb[:, :-1] != 0) & np.isfinite(z[:, 1:]) & ~lathos[:, None]
        if not mesa.any():
            continue
        kato, pano = np.where(mesa, z[:, :-1], 0.0), np.where(mesa, z[:, 1:], 0.0)
        ll = pano - kato
        mikos[i], megisto[i] = ll.sum(axis=1), ll.max(axis=1)
        z0, z1 = min(z0, float(kato[mesa].min())), max(z1, float(pano[mesa].max()))
    akyro /= float(dx.sum() * dy.sum())
    m = megisto > 1e-6
    if not m.any():
        return Koino(akyro=akyro)
    ix, iy = np.flatnonzero(m.any(axis=0)), np.flatnonzero(m.any(axis=1))
    lo = np.array([gx[ix[0]], gy[iy[0]], z0])
    k = (lo + np.array([gx[ix[-1] + 1], gy[iy[-1] + 1], z1])) / 2
    return Koino(float((mikos * dx * dy[:, None]).sum()), _vathos(megisto, gx, gy), tuple(float(x) for x in k), akyro)
