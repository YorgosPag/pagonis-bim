"""Γεωμετρικά εργαλεία της συμφιλίωσης (ΣΥΜΦ-01, #251): ενώσεις, «άνοιγμα» λωρίδων, ορθογώνιο ελάχιστου εμβαδού,
οριζόντια τομή τριγωνικού πλέγματος σε ύψος και αποτύπωμα (κάτοψη) πλέγματος.

Όλα σε μέτρα, στις συντεταγμένες του σχεδίου (το IFC σε μέτρα κόσμου = συντεταγμένες DXF).
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import Any

import numpy as np
from numpy.typing import NDArray
from shapely.geometry import LineString, Polygon, box
from shapely.ops import polygonize, unary_union

MITRE = 2  # join_style: γωνίες χωρίς στρογγύλεμα

Plegma = tuple[NDArray[np.float64], NDArray[np.int64]]


def enosi(gs: Iterable[Any]) -> Any:
    """Ένωση γεωμετριών· κενό πολύγωνο αν δεν υπάρχει καμία."""
    lista = [g for g in gs if g is not None and not g.is_empty]
    return unary_union(lista) if lista else Polygon()


def kommatia(g: Any) -> list[Any]:
    """Τα πολύγωνα μιας (πολυ)γεωμετρίας."""
    if g is None or g.is_empty:
        return []
    return [q for q in getattr(g, "geoms", [g]) if q.geom_type == "Polygon" and not q.is_empty]


def anoigma(g: Any, r: float) -> Any:
    """Μορφολογικό «άνοιγμα»: σβήνει λωρίδες πλάτους κάτω από 2r και κρατά τις ορθές γωνίες."""
    if g is None or g.is_empty:
        return Polygon()
    return g.buffer(-r, join_style=MITRE).buffer(r, join_style=MITRE)


def orthogonio(q: Any) -> tuple[float, float, float]:
    """(μήκος, πλάτος, γωνία 0..180°) του ορθογωνίου ελάχιστου εμβαδού."""
    r = q.minimum_rotated_rectangle
    if r.geom_type != "Polygon":
        return 0.0, 0.0, 0.0
    c = list(r.exterior.coords)
    a, b = math.dist(c[0], c[1]), math.dist(c[1], c[2])
    if a >= b:
        gonia = math.degrees(math.atan2(c[1][1] - c[0][1], c[1][0] - c[0][0]))
    else:
        gonia = math.degrees(math.atan2(c[2][1] - c[1][1], c[2][0] - c[1][0]))
    return max(a, b), min(a, b), gonia % 180


def plaisio(orio: tuple[float, float, float, float] | None) -> Any:
    """Το πλαίσιο αποκοπής (``--orio``) ή None."""
    return None if orio is None else box(*orio)


def apokopi(g: Any, orio: Any) -> Any:
    """Τομή με το πλαίσιο αποκοπής, αν υπάρχει."""
    if orio is None or g is None or g.is_empty:
        return g if g is not None else Polygon()
    return g.intersection(orio)


def tomi(plegma: Plegma, ypsos: float, vima: float = 2e-4) -> Any:
    """Οριζόντια τομή κλειστού πλέγματος στο ύψος `ypsos`: τα εσωτερικά πολύγωνα (κανόνας άρτιου–περιττού).

    Τα σημεία τομής στρογγυλεύονται σε κάναβο `vima` ώστε τα τμήματα γειτονικών τριγώνων να ενώνονται ακριβώς."""
    korifes, trigona = plegma
    if not len(trigona):
        return Polygon()
    z = korifes[:, 2]
    zt = z[trigona]
    m = (zt.min(1) < ypsos) & (zt.max(1) > ypsos)
    if not m.any():
        return Polygon()
    tmimata: list[tuple[tuple[float, float], tuple[float, float]]] = []
    for tri in trigona[m]:
        simeia: list[tuple[float, float]] = []
        for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            pa, pb = korifes[a], korifes[b]
            if tuple(pa) > tuple(pb):
                pa, pb = pb, pa
            if (pa[2] - ypsos) * (pb[2] - ypsos) < 0:
                t = (ypsos - pa[2]) / (pb[2] - pa[2])
                p = pa + t * (pb - pa)
                simeia.append((round(p[0] / vima) * vima, round(p[1] / vima) * vima))
        if len(simeia) == 2 and simeia[0] != simeia[1]:
            tmimata.append((simeia[0], simeia[1]))
    if not tmimata:
        return Polygon()
    s = np.array(tmimata)
    x1, y1, x2, y2 = s[:, 0, 0], s[:, 0, 1], s[:, 1, 0], s[:, 1, 1]
    entos = []
    for q in polygonize(unary_union([LineString(t) for t in tmimata])):
        if q.area < 1e-6:
            continue
        rp = q.representative_point()
        x0, y0 = rp.x, rp.y
        diastavrosi = (y1 > y0) != (y2 > y0)
        with np.errstate(divide="ignore", invalid="ignore"):
            xi = x1 + (y0 - y1) * (x2 - x1) / (y2 - y1)
        if int(np.sum(diastavrosi & (xi > x0))) % 2 == 1:
            entos.append(q)
    return enosi(entos)


def apotyposa(plegma: Plegma) -> Any:
    """Κάτοψη πλέγματος: ένωση των τριγώνων που κοιτούν προς τα πάνω (πλάκες, σκάλες)."""
    korifes, trigona = plegma
    if not len(trigona):
        return Polygon()
    a, b, c = korifes[trigona[:, 0]], korifes[trigona[:, 1]], korifes[trigona[:, 2]]
    n = np.cross(b - a, c - a)
    ln = np.linalg.norm(n, axis=1)
    ok = (ln > 1e-9) & (n[:, 2] > 0.3 * np.maximum(ln, 1e-30))
    tr = [Polygon([(p[0], p[1]) for p in t]) for t in np.stack([a, b, c], 1)[ok]]
    tr = [p for p in tr if p.is_valid and p.area > 1e-8]
    if not tr:
        return Polygon()
    return unary_union(tr).buffer(0.0005, join_style=MITRE).buffer(-0.0005, join_style=MITRE)


def gemisma(g: Any, r: float, peri: float = 5.0) -> Any:
    """Γεμίζει ό,τι κλείνει μια γεωμετρία γραμμών/λωρίδων: πλαίσιο μείον ό,τι μένει έξω και αγγίζει το πλαίσιο."""
    if g is None or g.is_empty:
        return Polygon()
    minx, miny, maxx, maxy = g.bounds
    b = box(minx - peri, miny - peri, maxx + peri, maxy + peri)
    exo = [c for c in kommatia(b.difference(g)) if c.intersects(b.exterior)]
    f = b.difference(enosi(exo)) if exo else b
    return f.buffer(-r, join_style=MITRE)


def stroggylo(x: float, d: int = 2) -> float:
    """Στρογγύλεμα για τις αναφορές (και −0.0 → 0.0)."""
    return round(float(x), d) + 0.0


def zoni(g: Any) -> list[float]:
    """Το ορθογώνιο περιβλήματος [minx, miny, maxx, maxy] σε εκατοστά του μέτρου."""
    return [stroggylo(v) for v in g.bounds]
