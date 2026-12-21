"""ΛΙΜ-01 (#88): «εκτεθειμένο» χωρίς IsExternal: τρίγωνα της πάνω επιφάνειας που βλέπουν τον ουρανό.

Ένα τρίγωνο της πάνω επιφάνειας (κλίση < 45°) βρέχεται όταν η κατακόρυφη ακτίνα από το κέντρο του προς τα πάνω
δεν συναντά κανένα άλλο στοιχείο του μοντέλου. Τα εμπόδια είναι τα τρίγωνα όλων των στοιχείων που δεν είναι
κατακόρυφα. Ψάχνονται με STRtree στην κάτοψη και κρατιούνται όσα είναι πάνω από το κέντρο (z στο επίπεδό τους).
Το ίδιο το στοιχείο δεν σκιάζει τον εαυτό του: ένα τρίγωνο πάνω από το κέντρο στο ίδιο στοιχείο (π.χ. κάτω όψη
πρόβολου) δεν μετρά, γιατί μετρά μόνο η πάνω επιφάνεια.
"""

from __future__ import annotations

import numpy as np
import shapely
from numpy.typing import NDArray

ANOXI_Z_M = (
    0.001  # ό,τι είναι ως 1 χιλ. πάνω από το κέντρο (ίδιο επίπεδο, z-fighting) δεν σκιάζει· στρώσεις ≥ 1 χιλ. σκιάζουν
)
_ORIO_KATAKORYFOU = 0.05  # |nz| κάτω από αυτό: κατακόρυφο τρίγωνο, δεν σκιάζει (μηδενική κάτοψη)


def _kathetoi(tri: NDArray[np.float64]) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    m = np.linalg.norm(n, axis=1)
    return n / np.where(m > 1e-12, m, 1.0)[:, None], m / 2


def ektethimena_trigona(
    plegmata: dict[int, NDArray[np.float64]], ypopsifia: dict[int, NDArray[np.int64]]
) -> dict[int, NDArray[np.bool_]]:
    """`plegmata`: id → τρίγωνα (N × 3 × 3, μέτρα, κόσμος) όλων των στοιχείων (εμπόδια).
    `ypopsifia`: id → δείκτες τριγώνων προς έλεγχο. Επιστρέφει id → μάσκα «βλέπει τον ουρανό» ανά υποψήφιο."""
    kleidia = sorted(plegmata)
    empodia, idioktitis = [], []
    for k in kleidia:
        t = plegmata[k]
        n, emv = _kathetoi(t)
        mi = (np.abs(n[:, 2]) >= _ORIO_KATAKORYFOU) & (emv > 1e-10)
        empodia.append(t[mi])
        idioktitis.append(np.full(int(mi.sum()), k, dtype=np.int64))
    ap: dict[int, NDArray[np.bool_]] = {k: np.ones(len(v), dtype=bool) for k, v in ypopsifia.items()}
    if not empodia or not sum(len(e) for e in empodia):
        return ap
    olo = np.concatenate(empodia)
    owner = np.concatenate(idioktitis)
    dentro = shapely.STRtree(shapely.polygons(olo[:, :, :2]))
    a = olo[:, 0]
    n_olo, _ = _kathetoi(olo)
    for k in sorted(ypopsifia):
        idx = ypopsifia[k]
        if not len(idx):
            continue
        c = plegmata[k][idx].mean(axis=1)
        qi, qt = dentro.query(shapely.points(c[:, :2]), predicate="intersects")
        if not len(qi):
            continue
        allo = owner[qt] != k
        qi, qt = qi[allo], qt[allo]
        # z του επιπέδου του εμποδίου στο (x, y) του κέντρου
        d = c[qi] - a[qt]
        nz = n_olo[qt, 2]
        z = c[qi, 2] - (d * n_olo[qt]).sum(1) / nz
        pano = z > c[qi, 2] + ANOXI_Z_M
        skia = np.zeros(len(idx), dtype=bool)
        skia[qi[pano]] = True
        ap[k] = ~skia
    return ap
