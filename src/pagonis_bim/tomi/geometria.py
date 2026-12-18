"""ΤΟΜ-02.1: τομή τριγωνικού πλέγματος με κατακόρυφο επίπεδο → κλειστά πολύγωνα (shapely).

Συντεταγμένες κόσμου σε μέτρα. Επίπεδο: σημείο L, κάθετο n (οριζόντιο, μοναδιαίο). Ο θεατής κοιτά προς −n, άρα η δεξιά
του είναι r = z × n· τομή: x = (p − L)·r, y = Z.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from shapely.geometry import LineString, MultiPolygon, Polygon, box
from shapely.ops import polygonize, unary_union

Pinakas = NDArray[np.float64]
AKRIVEIA = 6  # δεκαδικά (μm) για τον κόμβο των τμημάτων
ELAXISTO_EMVADO = 1e-9


def dexia(n: tuple[float, float, float]) -> tuple[float, float, float]:
    """Δεξιά διεύθυνση θεατή που κοιτά προς −n: r = z × n."""
    return (-n[1], n[0], 0.0)


def tmimata_tomis(
    koryfes: Pinakas, trigona: NDArray[np.int64], location: tuple[float, float, float], n: tuple[float, float, float]
) -> Pinakas:
    """Τμήματα τομής (K, 2, 2) σε (x, y). Σημεία πάνω στο επίπεδο μετρούν ως «θετικά» (συνεπής διαταραχή)."""
    nn = np.asarray(n)
    rr = np.asarray(dexia(n))
    ll = np.asarray(location)
    d = (koryfes - ll) @ nn
    thetiko = d >= 0.0
    s = thetiko[trigona]  # (M, 3)
    diaforetiko = ~(s.all(axis=1) | (~s).all(axis=1))
    if not diaforetiko.any():
        return np.zeros((0, 2, 2))
    t = trigona[diaforetiko]
    sizigies = []
    for k in range(3):
        a, b = t[:, k], t[:, (k + 1) % 3]
        tom = thetiko[a] != thetiko[b]
        da, db = d[a], d[b]
        den = np.where(tom, da - db, 1.0)
        lam = np.where(tom, da / den, 0.0)
        p = koryfes[a] + lam[:, None] * (koryfes[b] - koryfes[a])
        sizigies.append((tom, p))
    tom_pinakas = np.stack([s_[0] for s_ in sizigies], axis=1)  # (K, 3)
    p_pinakas = np.stack([s_[1] for s_ in sizigies], axis=1)  # (K, 3, 3)
    seira = np.argsort(~tom_pinakas, axis=1, kind="stable")[:, :2]
    k_idx = np.arange(len(t))[:, None]
    dyo = p_pinakas[k_idx, seira]  # (K, 2, 3)
    xy = np.stack([(dyo - ll) @ rr, dyo[:, :, 2]], axis=2)
    return np.round(xy, AKRIVEIA)


def polygona_apo_tmimata(tmimata: Pinakas) -> Polygon | MultiPolygon | None:
    """Κλειστά πολύγωνα από τα τμήματα (άρτιο-περιττό: οι εσωτερικοί δακτύλιοι γίνονται τρύπες)."""
    if len(tmimata) == 0:
        return None
    monadika = np.unique(tmimata.reshape(-1, 4), axis=0)
    grammes = [LineString([(a, b), (c, d)]) for a, b, c, d in monadika if (a, b) != (c, d)]
    if not grammes:
        return None
    prosopa = list(polygonize(unary_union(grammes)))
    if not prosopa:
        return None
    apotelesma = Polygon()
    for p in prosopa:
        apotelesma = apotelesma.symmetric_difference(Polygon(p.exterior))
    if apotelesma.is_empty or apotelesma.area < ELAXISTO_EMVADO:
        return None
    if not apotelesma.is_valid:
        apotelesma = apotelesma.buffer(0)
    if isinstance(apotelesma, (Polygon, MultiPolygon)):
        return apotelesma
    return None


def kopi_oriou(g: Polygon | MultiPolygon, oria: tuple[float, float] | None) -> Polygon | MultiPolygon | None:
    """Κόβει στο [min, max] κατά x (προαιρετικά όρια τομής)."""
    if oria is None:
        return g
    ypsos = 1e6
    k = g.intersection(box(oria[0], -ypsos, oria[1], ypsos))
    if k.is_empty or k.area < ELAXISTO_EMVADO:
        return None
    if isinstance(k, (Polygon, MultiPolygon)):
        return k
    parts = [p for p in getattr(k, "geoms", []) if isinstance(p, Polygon) and p.area >= ELAXISTO_EMVADO]
    return MultiPolygon(parts) if parts else None


def polygona(g: Polygon | MultiPolygon) -> list[Polygon]:
    return sorted(g.geoms if isinstance(g, MultiPolygon) else [g], key=lambda p: (p.bounds, p.area))


def pachos_kataskevis(koryfes: Pinakas) -> float:
    """Πάχος τοίχου: η μικρή πλευρά του ελάχιστου περιστραμμένου ορθογωνίου της κάτοψης των κορυφών."""
    from shapely.geometry import MultiPoint

    orth = MultiPoint(koryfes[:, :2]).minimum_rotated_rectangle
    if not isinstance(orth, Polygon):
        return 0.0
    kseno = list(orth.exterior.coords)
    pleures = sorted(float(np.hypot(kseno[i + 1][0] - kseno[i][0], kseno[i + 1][1] - kseno[i][1])) for i in range(2))
    return pleures[0]
