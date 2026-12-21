"""ΛΙΜ-01 (#88): «εκτεθειμένο» χωρίς IsExternal: πάνω επιφάνεια που βλέπει τον ουρανό.

Κάθε τρίγωνο της πάνω επιφάνειας (κλίση < 45°) υποδιαιρείται σε δείγματα (ισεμβαδικά κομμάτια με ακμή ≤ 0,25 μ.,
`keluphos.deigmata`). Ένα δείγμα βρέχεται όταν η κατακόρυφη ακτίνα από αυτό προς τα πάνω δεν συναντά κανένα μη
κατακόρυφο τρίγωνο **κανενός** στοιχείου (και του ίδιου: ενωμένα κομμάτια σε άλλο ύψος σκιάζουν) πάνω από το
δείγμα, πέρα από την ανοχή. Τα εμπόδια ψάχνονται με STRtree στην κάτοψη. Το κλάσμα βρεγμένου εμβαδού ανά τρίγωνο
(0…1) είναι το άθροισμα των βαρών των βρεγμένων δειγμάτων προς το εμβαδό του.
"""

from __future__ import annotations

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
