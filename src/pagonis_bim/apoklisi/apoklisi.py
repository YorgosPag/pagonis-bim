"""3D-ΚΟΥΦ-02 (#105): μετρήσεις για τη διάγνωση των κουφωμάτων στο 3D (κόσμος, μέτρα).

- `apostasi_apo_trigona`: ακριβής μικρότερη απόσταση σημείων από τρίγωνα (κοντινότερο σημείο τριγώνου, Ericson,
  «Real-Time Collision Detection» §5.1.5).
- `apoklisi_epifaneion`: συμμετρική απόσταση Hausdorff ανάμεσα σε δύο επιφάνειες (ίδιο στοιχείο από IFC και GLB), με
  δείγματα ανά VIMA_M και τις κορυφές. Πιάνει την αιχμή («δόντι») και τις μακριές διαγώνιες της sloppy απλοποίησης.
  Κριτήριο του #105: ≤ 2 χιλ. σε κάθε κούφωμα.
- `keno`: μικρότερη απόσταση ανάμεσα σε δύο στοιχεία (π.χ. κενό φύλλου–κάσας· 0 = επαφή ή τομή επιφανειών).

Τα δείγματα είναι ντετερμινιστικά (πλέγμα βαρυκεντρικών συντεταγμένων): ίδια είσοδος ⇒ ίδιο αποτέλεσμα.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

Pinakas = NDArray[np.float64]

VIMA_M = 0.005
_MEGETHOS_OMADAS = 400_000


def _deigmata(tri: Pinakas, vima: float) -> Pinakas:
    """Κορυφές + πλέγμα n × m σημείων ανά τρίγωνο: n κατά τη μεγαλύτερη ακμή, m κατά το ύψος (βήμα ≤ vima).

    Σημείο = (1 − t)·E(s) + t·κορυφή απέναντι, όπου E(s) σημείο της μεγαλύτερης ακμής: τα λεπτά μακριά τρίγωνα
    παίρνουν σημεία ανάλογα με το μήκος τους, όχι με το τετράγωνό του.
    """
    simeia = [tri.reshape(-1, 3)]
    akmes = np.stack([tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 1], tri[:, 0] - tri[:, 2]], axis=1)
    mikoi = np.linalg.norm(akmes, axis=2)
    i = mikoi.argmax(axis=1)
    r = np.arange(len(tri))
    a, b, c = tri[r, i], tri[r, (i + 1) % 3], tri[r, (i + 2) % 3]
    mikos = mikoi[r, i]
    ypsos = np.linalg.norm(np.cross(b - a, c - a), axis=1) / np.maximum(mikos, 1e-12)
    n = np.clip(np.ceil(mikos / vima), 1, 10_000).astype(np.int64)
    m = np.clip(np.ceil(ypsos / vima), 1, 10_000).astype(np.int64)
    for nn, mm in sorted({(int(x), int(y)) for x, y in zip(n, m, strict=True)}):
        k = (n == nn) & (m == mm)
        s = np.linspace(0.0, 1.0, nn + 1)
        t = np.linspace(0.0, 1.0, mm + 1)
        e = a[k, None, :] + s[None, :, None] * (b[k] - a[k])[:, None, :]
        p = (1 - t)[None, None, :, None] * e[:, :, None, :] + t[None, None, :, None] * c[k, None, None, :]
        simeia.append(p.reshape(-1, 3))
    return np.concatenate(simeia)


def _koda(p: Pinakas, tri: Pinakas) -> Pinakas:
    """(P, T) τετράγωνα αποστάσεων από το κοντινότερο σημείο κάθε τριγώνου."""
    a, b, c = tri[None, :, 0], tri[None, :, 1], tri[None, :, 2]
    pp = p[:, None, :]
    ab, ac, ap = b - a, c - a, pp - a
    d1, d2 = (ab * ap).sum(-1), (ac * ap).sum(-1)
    bp = pp - b
    d3, d4 = (ab * bp).sum(-1), (ac * bp).sum(-1)
    cp = pp - c
    d5, d6 = (ab * cp).sum(-1), (ac * cp).sum(-1)
    va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    with np.errstate(divide="ignore", invalid="ignore"):
        den = va + vb + vc
        v = np.where(den != 0, vb / den, 0.0)
        w = np.where(den != 0, vc / den, 0.0)
        q = a + v[..., None] * ab + w[..., None] * ac  # μέσα στο τρίγωνο
        t_ab = np.clip(d1 / np.where(d1 - d3 != 0, d1 - d3, 1.0), 0, 1)
        t_ac = np.clip(d2 / np.where(d2 - d6 != 0, d2 - d6, 1.0), 0, 1)
        t_bc = np.clip((d4 - d3) / np.where((d4 - d3) + (d5 - d6) != 0, (d4 - d3) + (d5 - d6), 1.0), 0, 1)
    perioxes = [
        (d1 <= 0) & (d2 <= 0),
        (d3 >= 0) & (d4 <= d3),
        (d6 >= 0) & (d5 <= d6),
        (vc <= 0) & (d1 >= 0) & (d3 <= 0),
        (vb <= 0) & (d2 >= 0) & (d6 <= 0),
        (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0),
    ]
    times = [
        np.broadcast_to(a, q.shape),
        np.broadcast_to(b, q.shape),
        np.broadcast_to(c, q.shape),
        a + t_ab[..., None] * ab,
        a + t_ac[..., None] * ac,
        b + t_bc[..., None] * (c - b),
    ]
    for m, x in zip(reversed(perioxes), reversed(times), strict=True):  # η πρώτη περιοχή έχει προτεραιότητα
        q = np.where(m[..., None], x, q)
    d = pp - q
    return np.asarray((d * d).sum(-1), dtype=np.float64)


def apostasi_apo_trigona(p: Pinakas, tri: Pinakas) -> Pinakas:
    """Μικρότερη απόσταση κάθε σημείου (P, 3) από τα τρίγωνα (T, 3, 3)· inf χωρίς τρίγωνα."""
    p = np.asarray(p, dtype=np.float64).reshape(-1, 3)
    tri = np.asarray(tri, dtype=np.float64).reshape(-1, 3, 3)
    ap = np.full(len(p), np.inf)
    if not len(tri):
        return ap
    vima = max(1, _MEGETHOS_OMADAS // len(tri))
    for i in range(0, len(p), vima):
        ap[i : i + vima] = np.sqrt(_koda(p[i : i + vima], tri).min(axis=1))
    return ap


def apoklisi_epifaneion(ifc: Pinakas, glb: Pinakas, vima: float = VIMA_M) -> float | None:
    """Συμμετρική απόσταση Hausdorff (μ.)· None αν ένα από τα δύο είναι κενό."""
    ifc, glb = np.asarray(ifc, dtype=np.float64), np.asarray(glb, dtype=np.float64)
    if not len(ifc) or not len(glb):
        return None
    return float(
        max(
            apostasi_apo_trigona(_deigmata(ifc, vima), glb).max(), apostasi_apo_trigona(_deigmata(glb, vima), ifc).max()
        )
    )


def keno(a: Pinakas, b: Pinakas, vima: float = VIMA_M) -> float | None:
    """Μικρότερη απόσταση ανάμεσα στις επιφάνειες δύο στοιχείων (μ.)· None αν ένα από τα δύο είναι κενό."""
    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    if not len(a) or not len(b):
        return None
    return float(
        min(apostasi_apo_trigona(_deigmata(a, vima), b).min(), apostasi_apo_trigona(_deigmata(b, vima), a).min())
    )
