"""Επικάλυψη όταν ένα από τα δύο σώματα είναι ανοιχτό (#711, ADR-0029).

Κοινός όγκος δεν ορίζεται εκεί που ένα σώμα δεν κλείνει. Αντί για όγκο ψάχνεται σημείο που είναι μέσα και στα δύο. Τα
υποψήφια σημεία βγαίνουν από τα πρόσωπα (λίγο μέσα από κάθε πρόσωπο, άρα και όπου δύο πρόσωπα συμπίπτουν), από τις
τομές τριγώνων και από έναν αραιό κάναβο στο κοινό κουτί.

Το «μέσα» κρίνεται με τον γενικευμένο αριθμό περιέλιξης (Jacobson, Kavan, Sorkine-Hornung, 2013): η στερεά γωνία που
καλύπτει το πλέγμα γύρω από το σημείο. Κλειστό σώμα δίνει ακριβώς 1 ή 0. Ανοιχτό δίνει κάτι ανάμεσα, τόσο πιο μακριά
από το 0 και το 1 όσο μεγαλύτερη φαίνεται η τρύπα από εκεί. Όπου δεν είναι καθαρό, η απάντηση είναι «δεν ξέρουμε».
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

Fl = NDArray[np.float64]
KOMMATI = 1_000_000  # σημεία × τρίγωνα μαζί στη μνήμη
OMADA = 64  # τρίγωνα ανά ομάδα
MAKRIA = 3.0  # ομάδα πιο μακριά από τόσες ακτίνες της μετρά σαν ένα δίπολο
MERIDA = 2000  # σημεία που δοκιμάζονται μαζί
KANAVOS = 6  # σημεία του αραιού κανάβου σε κάθε άξονα
VATHI = (1.0, 2.0, 5.0, 10.0, 25.0, 50.0)  # πόσο μέσα από το πρόσωπο δοκιμάζεται, σε πολλαπλάσια του ορίου


@dataclass(frozen=True)
class Epafi:
    vathos: float = 0.0  # τόσο τουλάχιστον: η διάμετρος σφαίρας που χωρά και στα δύο
    simeio: tuple[float, ...] = ()
    avevaio: tuple[float, ...] = ()  # σημείο που μπορεί να είναι μέσα και στα δύο, αλλά η τρύπα δεν αφήνει να κριθεί


def _sterees_gonies(p: Fl, tr: Fl) -> Fl:
    """Άθροισμα στερεών γωνιών με πρόσημο, σε μέρη της σφαίρας, με τον τύπο Van Oosterom – Strackee."""
    r = np.zeros(len(p))
    vima = max(1, KOMMATI // max(1, len(tr)))
    for i in range(0, len(p), vima):
        a, b, c = (tr[None, :, k] - p[i : i + vima, None] for k in range(3))
        la, lb, lc = (np.sqrt(np.einsum("ijk,ijk->ij", x, x)) for x in (a, b, c))
        ar = np.einsum("ijk,ijk->ij", a, np.cross(b, c))
        par = (
            la * lb * lc
            + np.einsum("ijk,ijk->ij", a, b) * lc
            + np.einsum("ijk,ijk->ij", b, c) * la
            + np.einsum("ijk,ijk->ij", c, a) * lb
        )
        r[i : i + vima] = np.arctan2(ar, par).sum(axis=1) / (2 * np.pi)
    return r


def _omades(kentra: Fl, poia: NDArray[np.intp]) -> list[NDArray[np.intp]]:
    """Γειτονικά τρίγωνα μαζί: κόψιμο στη μέση του μεγαλύτερου άξονα ως τα `OMADA` τρίγωνα."""
    if len(poia) <= OMADA:
        return [poia]
    x = kentra[poia]
    seira = poia[np.argsort(x[:, int(np.argmax(np.ptp(x, axis=0)))], kind="stable")]
    m = len(seira) // 2
    return _omades(kentra, seira[:m]) + _omades(kentra, seira[m:])


def perielixi(p: Fl, tr: Fl) -> Fl:
    """|αριθμός περιέλιξης| κάθε σημείου (N × 3) ως προς τα τρίγωνα (M × 3 × 3).

    Ομάδα τριγώνων μακριά από το σημείο μετρά σαν ένα δίπολο (Barill κ.ά., 2018)· οι κοντινές μετρούν ακριβώς."""
    if len(tr) <= 2 * OMADA or not len(p):
        r: Fl = np.abs(_sterees_gonies(p, tr))
        return r
    n = np.cross(tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0]) / 2
    emvado, kentra, r = np.linalg.norm(n, axis=1), tr.mean(axis=1), np.zeros(len(p))
    for o in _omades(kentra, np.arange(len(tr))):
        if emvado[o].sum() <= 0:
            continue
        k = np.average(kentra[o], axis=0, weights=emvado[o])
        d = k - p
        apo = np.sqrt((d * d).sum(axis=1))
        makria = apo > MAKRIA * float(np.sqrt(((tr[o] - k) ** 2).sum(axis=2)).max())
        r[makria] += (d[makria] @ n[o].sum(axis=0)) / (4 * np.pi * apo[makria] ** 3)
        r[~makria] += _sterees_gonies(p[~makria], tr[o])
    return np.abs(r)


def _apostasi(p: Fl, tr: Fl) -> Fl:
    akmi = np.linalg.norm(np.cross(tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0]), axis=1)
    n = np.cross(tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0]) / np.maximum(akmi, 1e-30)[:, None]
    r = np.full(len(p), np.inf)
    vima = max(1, KOMMATI // max(1, len(tr)))
    for i in range(0, len(p), vima):
        q = p[i : i + vima, None]
        mesa = np.broadcast_to(akmi > 1e-14, (q.shape[0], len(tr))).copy()
        d = np.full(mesa.shape, np.inf)
        for k in range(3):
            a, e = tr[:, k], tr[:, (k + 1) % 3] - tr[:, k]
            w = q - a
            t = np.clip((w * e).sum(axis=2) / np.maximum((e * e).sum(axis=1), 1e-30), 0, 1)
            d = np.minimum(d, np.linalg.norm(w - t[..., None] * e, axis=2))
            mesa &= (np.cross(e[None], w) * n).sum(axis=2) >= 0
        d = np.where(mesa, np.abs(((q - tr[:, 0]) * n).sum(axis=2)), d)
        r[i : i + vima] = d.min(axis=1)
    return r


def apostasi(p: Fl, tr: Fl) -> Fl:
    """Η μικρότερη απόσταση κάθε σημείου από τα τρίγωνα. Ομάδα που δεν μπορεί να είναι πιο κοντά δεν μετριέται."""
    if len(tr) <= 2 * OMADA or not len(p):
        return _apostasi(p, tr)
    omades = _omades(tr.mean(axis=1), np.arange(len(tr)))
    kentra = [tr[o].reshape(-1, 3).mean(axis=0) for o in omades]
    aktines = np.array([np.sqrt(((tr[o] - k) ** 2).sum(axis=2)).max() for o, k in zip(omades, kentra, strict=True)])
    apo = np.stack([np.linalg.norm(p - k, axis=1) for k in kentra])
    r: Fl = (apo + aktines[:, None]).min(axis=0)
    for i in np.argsort(apo.min(axis=1)):
        m = apo[i] - aktines[i] < r
        if m.any():
            r[m] = np.minimum(r[m], _apostasi(p[m], tr[omades[i]]))
    return r


def _katheta(tr: Fl) -> Fl:
    n = np.cross(tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0])
    r: Fl = n / np.maximum(np.linalg.norm(n, axis=1), 1e-30)[:, None]
    return r


def _sto_kouti(tr: Fl, kouti: Fl) -> Fl:
    r: Fl = tr[((tr.max(axis=1) >= kouti[:3]) & (tr.min(axis=1) <= kouti[3:])).all(axis=1)]
    return r


def _kopse(pol: Fl, kouti: Fl) -> Fl:
    """Το κομμάτι ενός τριγώνου μέσα στο κουτί."""
    for i in range(3):
        for s, orio in ((1.0, kouti[i]), (-1.0, -kouti[i + 3])):
            if not len(pol):
                return pol
            d = s * pol[:, i] - orio
            epomeno, de = np.roll(pol, -1, axis=0), np.roll(d, -1)
            r = []
            for k in range(len(pol)):
                if d[k] >= 0:
                    r.append(pol[k])
                if (d[k] >= 0) != (de[k] >= 0):
                    r.append(pol[k] + (epomeno[k] - pol[k]) * d[k] / (d[k] - de[k]))
            pol = np.array(r).reshape(-1, 3)
    return pol


def _apo_prosopa(tr: Fl, kouti: Fl) -> tuple[Fl, Fl]:
    """(σημεία, προς τα μέσα) από κάθε πρόσωπο που περνά από το κουτί, και από τις δύο πλευρές του."""
    p, n = [], []
    for t, nt in zip(tr, _katheta(tr), strict=True):
        pol = _kopse(t, kouti)
        if len(pol) and np.abs(nt).max() > 0:
            kentro = pol.mean(axis=0)
            x = np.concatenate([kentro[None], kentro + 0.9 * (pol - kentro)])
            p += [x, x]
            n += [np.tile(nt, (len(x), 1)), np.tile(-nt, (len(x), 1))]
    if not p:
        return np.zeros((0, 3)), np.zeros((0, 3))
    return np.concatenate(p), np.concatenate(n)


def _apo_tomes(ta: Fl, tb: Fl) -> tuple[Fl, Fl]:
    """(σημεία, κατεύθυνση) πάνω στις τομές τριγώνων: ένα βήμα δ απομακρύνει κατά δ και από τα δύο πρόσωπα."""
    na, nb = _katheta(ta), _katheta(tb)
    p, k = [], []
    for i in range(len(ta)):
        j = np.flatnonzero(((tb.max(axis=1) >= ta[i].min(axis=0)) & (tb.min(axis=1) <= ta[i].max(axis=0))).all(axis=1))
        da = ((ta[i][None] - tb[j, :1]) * nb[j, None]).sum(axis=2)  # κορυφές του a ως προς το επίπεδο του b
        db = ((tb[j] - ta[i, 0]) * na[i]).sum(axis=2)
        m = (da.min(axis=1) < 0) & (da.max(axis=1) > 0) & (db.min(axis=1) < 0) & (db.max(axis=1) > 0)
        for x, dax, dbx in zip(j[m], da[m], db[m], strict=True):
            syn = float(na[i] @ nb[x])
            if abs(syn) > 1 - 1e-9:
                continue
            f = np.cross(na[i], nb[x])
            a, b = _me_epipedo(ta[i], dax), _me_epipedo(tb[x], dbx)
            sa, sb = np.sort(a @ f), np.sort(b @ f)
            lo, hi = max(sa[0], sb[0]), min(sa[1], sb[1])
            if hi <= lo:
                continue
            for u in (0.1, 0.5, 0.9):
                q = a[0] + f * ((lo + (hi - lo) * u) - a[0] @ f) / (f @ f)
                for s in (1.0, -1.0):
                    v = (na[i] + s * nb[x]) / (1 + s * syn)
                    p += [q, q]
                    k += [v, -v]
    if not p:
        return np.zeros((0, 3)), np.zeros((0, 3))
    return np.array(p), np.array(k)


def _me_epipedo(t: Fl, d: Fl) -> Fl:
    """Τα δύο σημεία όπου το επίπεδο κόβει το τρίγωνο. `d`: απόσταση κάθε κορυφής, με πρόσημο."""
    r = []
    for k in range(3):
        e = (k + 1) % 3
        if (d[k] > 0) != (d[e] > 0):
            r.append(t[k] + (t[e] - t[k]) * d[k] / (d[k] - d[e]))
    return np.array(r)


def metrise_anoixta(tra: Fl, trb: Fl, kouti: Fl, vathos_m: float, ektos: float, mesa: float) -> Epafi:
    """Αν υπάρχει σημείο μέσα και στα δύο σώματα, με σφαίρα διαμέτρου πάνω από `vathos_m` γύρω του.

    `ektos`, `mesa`: κάτω από το πρώτο το σημείο είναι έξω από ένα σώμα, πάνω από το δεύτερο είναι μέσα."""
    ta, tb = _sto_kouti(tra, kouti), _sto_kouti(trb, kouti)
    aktina = vathos_m / 2
    if float((kouti[3:] - kouti[:3]).min()) <= 2 * aktina:
        return Epafi()
    meri = (_apo_prosopa(ta, kouti), _apo_prosopa(tb, kouti))
    simeia, fores = np.concatenate([x for x, _ in meri]), np.concatenate([x for _, x in meri])
    g = [np.linspace(kouti[i], kouti[i + 3], KANAVOS + 2)[1:-1] for i in range(3)]
    kanavos = np.stack(np.meshgrid(*g, indexing="ij"), axis=-1).reshape(-1, 3)
    # πρώτα το σώμα με τα λιγότερα τρίγωνα, το άλλο μόνο για όσα σημεία μένουν
    seira = sorted((tra, trb), key=len)

    def krine(p: Fl) -> tuple[Fl, Fl, NDArray[np.intp]]:
        """Από τα σημεία όσα δεν είναι σίγουρα έξω: πόσο μέσα είναι, η απόσταση από τα δύο σώματα, ποια είναι."""
        poia = np.flatnonzero(((p > kouti[:3] + aktina) & (p < kouti[3:] - aktina)).all(axis=1))
        poia = poia[np.unique(np.round(p[poia], 6), axis=0, return_index=True)[1]]
        w = np.full(len(poia), np.inf)
        for tr in seira:
            w = np.minimum(w, perielixi(p[poia], tr))
            poia, w = poia[w > ektos], w[w > ektos]
        # τα πλέγματα δεν βγαίνουν από το κοινό κουτί: όσα τρίγωνα είναι έξω του δεν είναι πιο κοντά από τα όριά του
        d = np.minimum(p[poia] - kouti[:3], kouti[3:] - p[poia]).min(axis=1)
        for tr in (ta, tb):
            if len(tr) and len(poia):
                d = np.minimum(d, apostasi(p[poia], tr))
        m = d > aktina
        return w[m], d[m], poia[m]

    def psaxe(p: Fl, fores: Fl) -> tuple[list[tuple[float, Fl]], Fl, Fl]:
        """Σε μερίδες απλωμένες σε όλα τα σημεία, ως την πρώτη με σίγουρο: (αμφίβολα, σίγουρα, οι φορές τους)."""
        amfivola: list[tuple[float, Fl]] = []
        plithos = -(-len(p) // MERIDA)
        for i in range(plithos):
            q = p[i::plithos]
            w, _, poia = krine(q + fores[i::plithos] * 1.001 * aktina)
            m = w >= mesa
            if m.any():
                k = np.sort(poia[m])
                return amfivola, q[k], fores[i::plithos][k]
            if len(w):
                amfivola.append((float(w.max()), q[poia[np.argmax(w)]]))
        return amfivola, p[:0], fores[:0]

    # οι τομές τριγώνων είναι πολλές: μόνο όταν τα πρόσωπα δεν έδωσαν σίγουρο σημείο
    amfivola, p, n = psaxe(np.concatenate([kanavos, simeia]), np.concatenate([kanavos * 0, fores]))
    if not len(p):
        kai, p, n = psaxe(*_apo_tomes(ta, tb))
        amfivola += kai
    if not len(p):
        return Epafi(avevaio=tuple(float(x) for x in max(amfivola, key=lambda x: x[0])[1])) if amfivola else Epafi()
    # πόσο βαθιά πάει: από τα σίγουρα σημεία, όλο και πιο μέσα
    vathos, simeio = 0.0, p[0]
    for x in VATHI:
        q = p + n * 1.001 * aktina * x
        w, d, poia = krine(q)
        m = w >= mesa
        if not m.any():
            break
        if float(d[m].max()) > vathos:
            vathos, simeio = float(d[m].max()), q[poia[m][np.argmax(d[m])]]
        p, n = p[poia[m]], n[poia[m]]
    return Epafi(2 * vathos, tuple(float(x) for x in simeio))
