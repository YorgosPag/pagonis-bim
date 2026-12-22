# mypy: disallow-untyped-calls=False
"""ΚΑΤ-01 Κ2β (#151): κοπή καμπτής οριζόντιας ράβδου κάγκελου σε ευθύγραμμα τμήματα στις γωνίες της.

Η καμπτή ράβδος (Γ, Π) είναι ένα πρίσμα με σταθερό πλάτος και κάτοψη πολύγωνο. Το πολύγωνο έχει δύο πλευρές-άκρες
και δύο αλυσίδες κορυφών: κάθε γωνία δίνει μία κορυφή σε κάθε αλυσίδα, και το ευθύγραμμο τμήμα που τις ενώνει είναι
η τομή φάλτσα (η διχοτόμος της γωνίας, κατακόρυφο επίπεδο). Κάθε τμήμα γίνεται κλειστό πρίσμα (12 τρίγωνα).

Ποτέ εικασία: ό,τι δεν είναι καθαρό πρίσμα με κυρτά τετράπλευρα τμήματα (τόξο, τρύπα, κεκλιμένη ράβδος, ασυνέπεια
στην τομή) δεν κόβεται· επιστρέφεται η αιτία (``KAMPYLI`` για τόξο, ``KAMPTI`` για κάθε άλλο).
"""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray
from shapely.geometry import LineString, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import polygonize, unary_union

_EPIPEDO_M = 1e-4  # οι κορυφές είναι στο κάτω ή στο πάνω επίπεδο του πρίσματος
_ARITHMOS_AKMON_MAX = 12  # έως 4 γωνίες· περισσότερες ακμές μετά την απλοποίηση = τόξο
_ANOXI_M = 1e-3  # απλοποίηση κάτοψης: αφαιρούνται οι συνευθειακές κορυφές
_EMBADO_M2 = 1e-6


def _tetrapleuro(q: Polygon, z0: float, z1: float) -> tuple[NDArray[np.float64], NDArray[np.int64]]:
    """Κλειστό πρίσμα (εξωτερικές κάθετες) από κυρτό τετράπλευρο κάτοψης."""
    p = list(orient(q, 1.0).exterior.coords)[:4]
    kata = [(x, y, z0) for x, y in p]
    pano = [(x, y, z1) for x, y in p]
    tri = [(4, 5, 6), (4, 6, 7), (0, 2, 1), (0, 3, 2)]
    for i in range(4):
        j = (i + 1) % 4
        tri += [(i, j, 4 + j), (i, 4 + j, 4 + i)]
    return np.asarray(kata + pano, dtype=np.float64), np.asarray(tri, dtype=np.int64)


def kopse_kampti(
    w: NDArray[np.float64], tri: NDArray[np.int64]
) -> list[tuple[NDArray[np.float64], NDArray[np.int64]]] | str:
    """Τα τμήματα (κορυφές κόσμου σε μέτρα, τρίγωνα) της καμπτής ράβδου, αλλιώς η αιτία ``KAMPYLI`` / ``KAMPTI``."""
    z0, z1 = float(w[:, 2].min()), float(w[:, 2].max())
    if np.any(np.minimum(np.abs(w[:, 2] - z0), np.abs(w[:, 2] - z1)) > _EPIPEDO_M):
        return "KAMPTI"
    polys = [Polygon(w[t][:, :2]) for t in tri]
    pol = unary_union([p for p in polys if p.area > 0.0])
    pol = pol.buffer(1e-4, join_style=2).buffer(-1e-4, join_style=2).simplify(_ANOXI_M)
    if not isinstance(pol, Polygon) or pol.is_empty or len(pol.interiors) or not pol.is_valid:
        return "KAMPTI"
    kor = list(orient(pol, 1.0).exterior.coords)[:-1]
    n = len(kor)
    if n > _ARITHMOS_AKMON_MAX:
        return "KAMPYLI"
    if n < 6 or n % 2:
        return "KAMPTI"
    h = n // 2
    mikos = [math.dist(kor[i], kor[(i + 1) % n]) for i in range(n)]
    i0 = min(range(h), key=lambda i: (mikos[i] + mikos[i + h], i))  # οι δύο απέναντι πλευρές-άκρες
    k = h - 2
    tomes = [LineString([kor[(i0 + 1 + m) % n], kor[(i0 - m) % n]]) for m in range(1, k + 1)]
    kommatia = [g for g in polygonize(unary_union([pol.exterior, *tomes])) if isinstance(g, Polygon)]
    if len(kommatia) != k + 1 or abs(sum(g.area for g in kommatia) - pol.area) > _EMBADO_M2:
        return "KAMPTI"
    out: list[tuple[NDArray[np.float64], NDArray[np.int64]]] = []
    for g in sorted(kommatia, key=lambda g: (round(g.centroid.x, 4), round(g.centroid.y, 4))):
        q = g.simplify(_ANOXI_M)
        if not isinstance(q, Polygon) or len(q.exterior.coords) != 5 or q.area < _EMBADO_M2:
            return "KAMPTI"
        if q.convex_hull.area - q.area > _EMBADO_M2:
            return "KAMPTI"
        out.append(_tetrapleuro(q, z0, z1))
    return out


__all__ = ["kopse_kampti"]
