"""ΛΙΜ-01 (#88): «εκτεθειμένο» χωρίς IsExternal: πάνω επιφάνεια που βλέπει τον ουρανό.

Κάθε τρίγωνο της πάνω επιφάνειας (κλίση < 45°) υποδιαιρείται σε δείγματα (ισεμβαδικά κομμάτια με ακμή ≤ 0,25 μ.,
`keluphos.deigmata`). Ένα δείγμα βρέχεται όταν η κατακόρυφη ακτίνα από αυτό προς τα πάνω δεν συναντά κανένα μη
κατακόρυφο τρίγωνο **κανενός** στοιχείου (και του ίδιου: ενωμένα κομμάτια σε άλλο ύψος σκιάζουν) πάνω από το
δείγμα, πέρα από την ανοχή. Τα εμπόδια ψάχνονται με STRtree στην κάτοψη. Το κλάσμα βρεγμένου εμβαδού ανά τρίγωνο
(0…1) είναι το άθροισμα των βαρών των βρεγμένων δειγμάτων προς το εμβαδό του.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import shapely
from numpy.typing import NDArray

from ..keluphos.elegxos import deigmata

ANOXI_Z_M = 0.001  # ως 1 χιλ. πάνω από το δείγμα (ίδιο επίπεδο, z-fighting) δεν σκιάζει· στρώσεις ≥ 1 χιλ. σκιάζουν
VIMA_M = 0.25  # μέγιστη ακμή υποδιαίρεσης για τη σκίαση
_ORIO_KATAKORYFOU = 0.05  # |nz| κάτω από αυτό: κατακόρυφο τρίγωνο, δεν σκιάζει (μηδενική κάτοψη)


def _kathetoi(tri: NDArray[np.float64]) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    m = np.linalg.norm(n, axis=1)
    return n / np.where(m > 1e-12, m, 1.0)[:, None], m / 2


def vrexomeno_klasma(
    empodia: dict[int, NDArray[np.float64]],
    ypopsifia: dict[int, tuple[NDArray[np.float64], NDArray[np.int64]]],
    vima: float = VIMA_M,
) -> dict[int, NDArray[np.float64]]:
    """`empodia`: id → τρίγωνα (N × 3 × 3, μέτρα, κόσμος) όσων στοιχείων σκιάζουν.
    `ypopsifia`: id → (τρίγωνα του στοιχείου, δείκτες των πάνω τριγώνων προς έλεγχο).
    Επιστρέφει id → κλάσμα βρεγμένου εμβαδού (0…1) ανά υποψήφιο τρίγωνο."""
    lista = []
    for k in sorted(empodia):
        t = empodia[k]
        n, emv = _kathetoi(t)
        lista.append(t[(np.abs(n[:, 2]) >= _ORIO_KATAKORYFOU) & (emv > 1e-10)])
    olo = np.concatenate(lista) if lista else np.zeros((0, 3, 3))
    ap: dict[int, NDArray[np.float64]] = {}
    dentro = shapely.STRtree(shapely.polygons(olo[:, :, :2])) if len(olo) else None
    a = olo[:, 0] if len(olo) else olo
    n_olo, _ = _kathetoi(olo) if len(olo) else (olo, olo)
    for k in sorted(ypopsifia):
        tri, idx = ypopsifia[k]
        ap[k] = np.ones(len(idx))
        if not len(idx) or dentro is None:
            continue
        t = tri[idx]
        _, emv = _kathetoi(t)
        p, w, ti = deigmata(t, vima)
        if not len(p):
            continue
        qi, qt = dentro.query(shapely.points(p[:, :2]), predicate="intersects")
        z = p[qi, 2] - ((p[qi] - a[qt]) * n_olo[qt]).sum(1) / n_olo[qt, 2]
        skia = np.zeros(len(p), dtype=bool)
        skia[qi[z > p[qi, 2] + ANOXI_Z_M]] = True
        vrexei = np.bincount(ti[~skia], weights=w[~skia], minlength=len(t))
        ap[k] = np.clip(vrexei / np.where(emv > 1e-12, emv, 1.0), 0.0, 1.0)
    return ap


# ΛΙΜ-01 (#88, απόφαση Γιώργου 21/12/2026): σκεπαστοί εξώστες / ημιυπαίθριοι αυτόματα από τη γεωμετρία.
# Ένα σκεπασμένο σημείο βρέχεται από πλάγια βροχή όταν, σε ύψος PLAGIA_YPSOS_M πάνω του, έστω μία από τις
# PLAGIA_KATEYTHYNSEIS οριζόντιες ακτίνες φτάνει ως PLAGIA_APOSTASI_M χωρίς να βρει εμπόδιο (τοίχο, κούφωμα, πλάκα).
# Ένα δωμάτιο κλείνεται από τοίχους και κουφώματα σε όλες τις κατευθύνσεις· ένας εξώστης κάτω από άλλον όχι.
PLAGIA_YPSOS_M = 1.2  # χωρίς πηγή: πάνω από κάγκελο / στηθαίο εξώστη (1,0–1,1 μ.), ώστε να μην το μετρά ως τοίχο
PLAGIA_APOSTASI_M = 20.0  # χωρίς πηγή: πέρα από αυτό η ακτίνα λογίζεται ελεύθερη (μεγαλύτερο από κάθε δωμάτιο)
PLAGIA_KATEYTHYNSEIS = 8  # χωρίς πηγή: ανά 45°
PLAGIA_VIMA_M = 0.5  # χωρίς πηγή: ακμή υποδιαίρεσης των σκεπασμένων τριγώνων για τον έλεγχο
MEGISTA_ZEYGI = (
    2_000_000  # χωρίς πηγή: ζεύγη ακτίνας–τριγώνου ανά βήμα (~0,5 GB στο Möller–Trumbore, μνήμη, όχι αποτέλεσμα)
)
TMIMA_AKTINAS_M = (
    2.0  # χωρίς πηγή: η ακτίνα ψάχνεται στο δέντρο σε τμήματα (μικρό ορθογώνιο ⇒ γρήγορο ερώτημα, ίδια ζεύγη)
)
ZONI_YPSOUS_M = 0.5  # χωρίς πηγή: οι ακτίνες ομαδοποιούνται ανά ζώνη ύψους· το δέντρο έχει μόνο τα τρίγωνα της ζώνης


def _xtypimata(o: NDArray[np.float64], d: NDArray[np.float64], tri: NDArray[np.float64], mikos: float) -> Any:
    """Möller–Trumbore ανά ζεύγος (ακτίνα i ↔ τρίγωνο i): True όταν η ακτίνα το βρίσκει σε 0 < t ≤ mikos."""
    a = tri[:, 0]
    e1 = tri[:, 1] - a
    e2 = tri[:, 2] - a
    p = np.cross(d, e2)
    det = (p * e1).sum(1)
    ok = np.abs(det) > 1e-12
    inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
    s = o - a
    u = (s * p).sum(1) * inv
    q = np.cross(s, e1)
    v = (q * d).sum(1) * inv
    t = (q * e2).sum(1) * inv
    return ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-6) & (t <= mikos)


def anoixta_plagia(
    empodia: dict[int, NDArray[np.float64]],
    simeia: NDArray[np.float64],
    ypsos: float = PLAGIA_YPSOS_M,
    apostasi: float = PLAGIA_APOSTASI_M,
    kateythynseis: int = PLAGIA_KATEYTHYNSEIS,
    *,
    megista_zeygi: int = MEGISTA_ZEYGI,
    zoni: float = ZONI_YPSOUS_M,
) -> NDArray[np.bool_]:
    """Για κάθε σημείο (N × 3, μέτρα): True όταν έστω μία οριζόντια ακτίνα σε `ypsos` πάνω του φτάνει ως
    `apostasi` χωρίς εμπόδιο ανάμεσα στα τρίγωνα των `empodia` (κατακόρυφα μαζί).

    Μνήμη φραγμένη (#362): οι ακτίνες χωρίζονται σε ζώνες ύψους `zoni` και κάθε ζώνη έχει δικό της δέντρο μόνο με
    τα τρίγωνα που την αγγίζουν (το φίλτρο ύψους πριν από τα ζεύγη). Το δέντρο κρατά ζεύγη μόνο όταν το ορθογώνιο του
    τριγώνου αγγίζει την ακτίνα (`intersects`, η ακτίνα σε τμήματα `TMIMA_AKTINAS_M`). Το πλήθος ακτίνων ανά ερώτημα
    προσαρμόζεται ώστε τα ζεύγη να μένουν ως `megista_zeygi` (εκτός αν μία ακτίνα μόνη της τα ξεπερνά), και ο έλεγχος
    τρέχει το πολύ `megista_zeygi` ζεύγη τη φορά. Το αποτέλεσμα δεν εξαρτάται από αυτά.
    """
    if ypsos < 0 or apostasi <= 0 or kateythynseis < 1:
        raise ValueError("πλάγια βροχή: ύψος ≥ 0, απόσταση > 0, κατευθύνσεις ≥ 1")
    if megista_zeygi < 1 or zoni <= 0:
        raise ValueError("πλάγια βροχή: μέγιστα ζεύγη ≥ 1, ζώνη ύψους > 0")
    n = len(simeia)
    if not n:
        return np.zeros(0, dtype=bool)
    lista = []
    for k in sorted(empodia):
        t = empodia[k]
        _, emv = _kathetoi(t)
        lista.append(t[emv > 1e-10])
    olo = np.concatenate(lista) if lista else np.zeros((0, 3, 3))
    if not len(olo):
        return np.ones(n, dtype=bool)
    lo = olo.min(axis=1)
    hi = olo.max(axis=1)
    gonies = 2 * np.pi * np.arange(kateythynseis) / kateythynseis
    dk = np.stack([np.cos(gonies), np.sin(gonies), np.zeros(kateythynseis)], axis=1)
    o = np.repeat(simeia + np.array([0.0, 0.0, ypsos]), kateythynseis, axis=0)
    d = np.tile(dk, (n, 1))
    kleisti = np.zeros(len(o), dtype=bool)
    zones = np.floor(o[:, 2] / zoni).astype(np.int64)
    bimata = np.append(np.arange(0.0, apostasi, TMIMA_AKTINAS_M), apostasi)  # όρια τμημάτων πάνω στην ακτίνα
    for zn in np.unique(zones):
        aktines = np.flatnonzero(zones == zn)
        z0, z1 = zn * zoni, (zn + 1) * zoni
        tri_z = np.flatnonzero((lo[:, 2] <= z1) & (hi[:, 2] >= z0))  # τρίγωνα που αγγίζουν τη ζώνη
        if not len(tri_z):
            continue
        dentro = shapely.STRtree(shapely.box(lo[tri_z, 0], lo[tri_z, 1], hi[tri_z, 0], hi[tri_z, 1]))
        i, r = 0, min(len(aktines), megista_zeygi)
        while i < len(aktines):
            ak = aktines[i : i + r]
            arxi = o[ak, None, :2] + d[ak, None, :2] * bimata[None, :-1, None]
            telos = o[ak, None, :2] + d[ak, None, :2] * bimata[None, 1:, None]
            grammes = shapely.linestrings(np.stack([arxi, telos], axis=2).reshape(-1, 2, 2))
            qs, qt = dentro.query(grammes, predicate="intersects")
            qi, qt = np.unique(np.stack([qs // len(bimata[1:]), qt]), axis=1)  # ζεύγος ακτίνας–τριγώνου μία φορά
            if len(qi) > megista_zeygi and r > 1:  # πολλά ζεύγη: λιγότερες ακτίνες, ανάλογα με την πυκνότητα
                r = max(1, r * megista_zeygi // len(qi))
                continue
            ri, ti = ak[qi], tri_z[qt]
            z = o[ri, 2]
            mesa = (lo[ti, 2] <= z) & (z <= hi[ti, 2])
            ri, ti = ri[mesa], ti[mesa]
            for j in range(0, len(ri), megista_zeygi):  # μία ακτίνα με πάνω από το όριο: σε κομμάτια
                rj, tj = ri[j : j + megista_zeygi], ti[j : j + megista_zeygi]
                kleisti[rj[_xtypimata(o[rj], d[rj], olo[tj], apostasi)]] = True
            i += r
            r = max(1, min(megista_zeygi, r * megista_zeygi // max(len(qi), 1)))
    return np.asarray(~kleisti.reshape(n, kateythynseis).all(axis=1))


def eleuthero_ypsos(empodia: dict[int, NDArray[np.float64]], simeia: NDArray[np.float64]) -> NDArray[np.float64]:
    """Ελεύθερο ύψος (μ.) πάνω από κάθε σημείο ως το πρώτο μη κατακόρυφο τρίγωνο των `empodia` (inf: ουρανός)."""
    ap = np.full(len(simeia), np.inf)
    lista = []
    for k in sorted(empodia):
        t = empodia[k]
        n, emv = _kathetoi(t)
        lista.append(t[(np.abs(n[:, 2]) >= _ORIO_KATAKORYFOU) & (emv > 1e-10)])
    olo = np.concatenate(lista) if lista else np.zeros((0, 3, 3))
    if not len(olo) or not len(simeia):
        return ap
    n_olo, _ = _kathetoi(olo)
    qi, qt = shapely.STRtree(shapely.polygons(olo[:, :, :2])).query(
        shapely.points(simeia[:, :2]), predicate="intersects"
    )
    z = simeia[qi, 2] - ((simeia[qi] - olo[qt, 0]) * n_olo[qt]).sum(1) / n_olo[qt, 2]
    dz = z - simeia[qi, 2]
    pano = dz > ANOXI_Z_M
    np.minimum.at(ap, qi[pano], dz[pano])
    return ap


def plagio_klasma(
    empodia: dict[int, NDArray[np.float64]],
    tri: NDArray[np.float64],
    ypsos: float = PLAGIA_YPSOS_M,
    apostasi: float = PLAGIA_APOSTASI_M,
    kateythynseis: int = PLAGIA_KATEYTHYNSEIS,
    vima: float = PLAGIA_VIMA_M,
) -> NDArray[np.float64]:
    """Κλάσμα εμβαδού (0…1) ανά τρίγωνο (σκεπασμένο) που βλέπει έξω πλάγια (`anoixta_plagia`). Σημείο με ελεύθερο
    ύψος ως το σκέπαστρο κάτω από `ypsos` (π.χ. η κορυφή τοίχου κάτω από την πλάκα) δεν μετρά: εκεί η ακτίνα θα
    περνούσε πάνω από το σκέπαστρο."""
    if not len(tri):
        return np.zeros(0)
    _, emv = _kathetoi(tri)
    p, w, ti = deigmata(tri, vima)
    if not len(p):
        return np.zeros(len(tri))
    anoixto = np.zeros(len(p), dtype=bool)
    xoros = eleuthero_ypsos(empodia, p) > ypsos
    anoixto[xoros] = anoixta_plagia(empodia, p[xoros], ypsos, apostasi, kateythynseis)
    vrexei = np.bincount(ti[anoixto], weights=w[anoixto], minlength=len(tri))
    return np.asarray(np.clip(vrexei / np.where(emv > 1e-12, emv, 1.0), 0.0, 1.0))
