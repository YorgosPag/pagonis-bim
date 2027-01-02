"""Έλεγχος μέσα στο κούφωμα: κανένα στερεό δεν μπαίνει σε άλλο.

Τα στερεά έχουν επίπεδες έδρες, άρα η τομή τους αλλάζει μορφή μόνο στα ύψη όπου υπάρχει κορυφή. Αρκεί μία οριζόντια
τομή στη μέση κάθε διαστήματος ανάμεσα σε διαδοχικά ύψη κορυφών.
"""

from __future__ import annotations

import itertools
from typing import Any

import numpy as np
import shapely

from . import kataskevi as kt
from .geometria import Stereo

EMVADO_MIN_MM2 = 0.5  # κάτω από αυτό είναι στρογγύλευση, όχι διείσδυση
VIMA_MIN_MM = 0.05  # ύψη κορυφών πιο κοντά από τόσο μετρούν για ένα


def _trigona(s: Stereo) -> Any:
    return np.asarray(s.koryfes, dtype=float)[np.asarray(s.trigona(), dtype=int)]


def tomi(t: Any, z: float) -> Any:
    """Η οριζόντια τομή των τριγώνων ``t`` (n×3×3) στο ύψος ``z`` (όχι σε ύψος κορυφής)."""
    pano = t[:, :, 2] > z
    t = t[pano.any(1) & ~pano.all(1)]
    if not len(t):
        return shapely.Polygon()
    a, b = t, np.roll(t, -1, axis=1)
    kovei = (a[:, :, 2] > z) != (b[:, :, 2] > z)
    p, q = a[kovei], b[kovei]
    u = ((z - p[:, 2]) / (q[:, 2] - p[:, 2]))[:, None]
    x = np.round(p[:, :2] + u * (q[:, :2] - p[:, :2]), 5).reshape(-1, 2, 2)
    x = x[np.any(x[:, 0] != x[:, 1], axis=1)]
    prosopa = shapely.get_parts(shapely.polygonize([shapely.union_all(shapely.linestrings(x))]))
    # οι έδρες του γραφήματος που περικλείονται μονό πλήθος φορές
    kales = []
    for f in prosopa:
        c = f.representative_point()
        y0, y1 = x[:, 0, 1], x[:, 1, 1]
        m = (y0 > c.y) != (y1 > c.y)
        xt = x[m, 0, 0] + (c.y - y0[m]) / (y1[m] - y0[m]) * (x[m, 1, 0] - x[m, 0, 0])
        if int((xt > c.x).sum()) % 2:
            kales.append(f)
    return shapely.union_all(kales) if kales else shapely.Polygon()


def _ypsi(stereo: list[Stereo]) -> list[float]:
    res: list[float] = []
    for z in sorted({v[2] for s in stereo for v in s.koryfes}):
        if not res or z - res[-1] > VIMA_MIN_MM:
            res.append(z)
    return res


def epikalypseis_stereon(ola: list[tuple[str, Stereo]]) -> list[tuple[str, str, float]]:
    """Ζεύγη με κοινό όγκο: (όνομα, όνομα, μεγαλύτερο κοινό εμβαδόν σε τομή, χιλ.²)."""
    oria = [s.oria() for _, s in ola]
    trig = [_trigona(s) for _, s in ola]
    zeygi = [
        (i, j)
        for i, j in itertools.combinations(range(len(ola)), 2)
        if all(min(oria[i][1][k], oria[j][1][k]) - max(oria[i][0][k], oria[j][0][k]) > 1e-3 for k in range(3))
    ]
    xristika = {i for z in zeygi for i in z}
    koino: dict[tuple[int, int], float] = {}
    for p, q in itertools.pairwise(_ypsi([ola[i][1] for i in sorted(xristika)])):
        z = (p + q) / 2
        tomes = {i: tomi(trig[i], z) for i in xristika if oria[i][0][2] < z < oria[i][1][2]}
        for i, j in zeygi:
            if i in tomes and j in tomes:
                e = float(tomes[i].intersection(tomes[j]).area)
                if e > EMVADO_MIN_MM2:
                    koino[(i, j)] = max(e, koino.get((i, j), 0.0))
    return [(ola[i][0], ola[j][0], round(e, 2)) for (i, j), e in sorted(koino.items())]


def epikalypseis(k: kt.Koufoma) -> list[tuple[str, str, float]]:
    """Από τα ίδια τυπικά φυλλαράκια μπαίνουν τα τρία κάτω και τα τρία πάνω."""
    ola: list[tuple[str, Stereo]] = []
    for (eidos, i), st in k.mere.items():
        if eidos in (kt.TYPIKO, kt.PROTO, kt.TERMATIKO):
            continue
        ola += [(f"{eidos} {i}.{j}", s) for j, s in enumerate(st)]
    n = len(k.fyllarakia)
    for j, (eidos, z) in enumerate(k.fyllarakia):
        if j < 3 or j >= n - 3:
            ola += [(f"{eidos} {j}", s.metakinisi(0, 0, z)) for s in k.mere[(eidos, 0)]]
    return epikalypseis_stereon(ola)
