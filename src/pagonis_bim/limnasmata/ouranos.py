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
_OMADA_AKTINON = 20000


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
) -> NDArray[np.bool_]:
    """Για κάθε σημείο (N × 3, μέτρα): True όταν έστω μία οριζόντια ακτίνα σε `ypsos` πάνω του φτάνει ως
    `apostasi` χωρίς εμπόδιο ανάμεσα στα τρίγωνα των `empodia` (κατακόρυφα μαζί)."""
    if ypsos < 0 or apostasi <= 0 or kateythynseis < 1:
        raise ValueError("πλάγια βροχή: ύψος ≥ 0, απόσταση > 0, κατευθύνσεις ≥ 1")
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
    dentro = shapely.STRtree(shapely.box(lo[:, 0], lo[:, 1], hi[:, 0], hi[:, 1]))
    gonies = 2 * np.pi * np.arange(kateythynseis) / kateythynseis
    dk = np.stack([np.cos(gonies), np.sin(gonies), np.zeros(kateythynseis)], axis=1)
    o = np.repeat(simeia + np.array([0.0, 0.0, ypsos]), kateythynseis, axis=0)
    d = np.tile(dk, (n, 1))
    kleisti = np.zeros(len(o), dtype=bool)
    for i in range(0, len(o), _OMADA_AKTINON):
        oo, dd = o[i : i + _OMADA_AKTINON], d[i : i + _OMADA_AKTINON]
        grammes = shapely.linestrings(np.stack([oo[:, :2], oo[:, :2] + dd[:, :2] * apostasi], axis=1))
        qi, qt = dentro.query(grammes)
        z = oo[qi, 2]
        mesa = (lo[qt, 2] <= z) & (z <= hi[qt, 2])
        qi, qt = qi[mesa], qt[mesa]
        xt = _xtypimata(oo[qi], dd[qi], olo[qt], apostasi)
        kleisti[i + qi[xt]] = True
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
