"""Ελαφρύτερο αρχείο θέασης: ίδια σχήματα μία φορά, και απλό σχήμα για μικροεξαρτήματα."""

from __future__ import annotations

from typing import Any

import numpy as np
from ezdxf.math import Vec2
from ezdxf.math.triangulation import mapbox_earcut_2d
from numpy.typing import NDArray
from shapely.geometry import MultiPoint, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from ..symfiliosi.geometria import Plegma
from .sxima import kolla

Pinakas = NDArray[np.float64]
ANOXI = 1e-4  # m: τόσο διαφέρουν το πολύ δύο κορυφές για να είναι ίδιο σχήμα
APLOPOIISI = 1e-3  # m: τόσο απέχει το πολύ το απλό περίγραμμα από το αρχικό· επιλογή μας


def idio_allou(a: Pinakas, b: Pinakas) -> Pinakas | None:
    """Ο πίνακας που πάει το σχήμα `a` πάνω στο `b`, και κατοπτρικά (δεξί και αριστερό φύλλο). None: άλλο σχήμα."""
    ca, cb = a.mean(0), b.mean(0)
    u, _, vt = np.linalg.svd((a - ca).T @ (b - cb))
    d = np.linalg.det(vt.T @ u.T)
    for s in (d, -d):
        r = vt.T @ np.diag([1.0, 1.0, np.sign(s)]) @ u.T
        if np.abs((a - ca) @ r.T + cb - b).max() <= ANOXI:
            m = np.eye(4)
            m[:3, :3], m[:3, 3] = r, cb - r @ ca
            return m
    return None


def aplo(p: Plegma) -> Plegma | None:
    """Το περίγραμμα του σχήματος στη μικρότερη διάστασή του, με σταθερό πάχος. None αν δεν έχει πάχος ή δεν γίνεται
    ελαφρύτερο."""
    v, t = p
    if len(v) < 3 or not isinstance(o := MultiPoint(v[:, :2]).minimum_rotated_rectangle, Polygon):
        return None  # κατακόρυφο επίπεδο: στην κάτοψη είναι γραμμή
    q = np.array(o.exterior.coords)
    if np.linalg.norm(np.diff(q, axis=0), axis=1).min() < ANOXI:
        return None  # το ίδιο, σε λοξή θέση
    x = q[1] - q[0]
    x = np.array([*(x / np.linalg.norm(x)), 0.0])
    axones = np.array([x, np.cross([0.0, 0.0, 1.0], x), [0.0, 0.0, 1.0]])
    k = v @ axones.T
    i = int(np.argmin(np.ptp(k, axis=0)))
    if np.ptp(k[:, i]) < ANOXI:
        return None  # οριζόντιο επίπεδο χωρίς πάχος
    a, b = [j for j in range(3) if j != i]
    g: Any = unary_union([y for y in map(Polygon, k[t][:, :, [a, b]]) if y.is_valid and y.area > 1e-12])
    g = g.buffer(APLOPOIISI / 2, join_style="mitre").buffer(-APLOPOIISI / 2, join_style="mitre").simplify(APLOPOIISI)
    kato, pano = float(k[:, i].min()), float(k[:, i].max())
    tr: list[list[tuple[float, float, float]]] = []

    def simeio(p2: Any, h: float) -> tuple[float, float, float]:
        r = [0.0, 0.0, 0.0]
        r[a], r[b], r[i] = float(p2[0]), float(p2[1]), h
        return r[0], r[1], r[2]

    for y in getattr(g, "geoms", None) or (g,):
        if y.is_empty or not y.is_valid:
            return None
        y = orient(y)  # έξω αριστερόστροφα, τρύπες δεξιόστροφα: οι όψεις κοιτούν προς τα έξω
        kykloi = [list(c.coords)[:-1] for c in (y.exterior, *y.interiors)]
        for w in mapbox_earcut_2d(Vec2.list(kykloi[0]), [Vec2.list(c) for c in kykloi[1:]]):
            if (w[1] - w[0]).det(w[2] - w[0]) < 0:
                w = w[::-1]
            tr += [[simeio(s, pano) for s in w], [simeio(s, kato) for s in reversed(w)]]
        for c in kykloi:
            for s, e in zip(c, (*c[1:], c[0]), strict=True):
                tr += [
                    [simeio(s, kato), simeio(e, kato), simeio(e, pano)],
                    [simeio(s, kato), simeio(e, pano), simeio(s, pano)],
                ]
    if not tr or 2 * len(tr) > len(t):
        return None
    if i == 1:  # x, z, y: αριστερόστροφο σύστημα
        tr = [w[::-1] for w in tr]
    n = np.array(tr).reshape(-1, 3) @ axones
    return kolla((n, np.arange(len(n)).reshape(-1, 3)))
