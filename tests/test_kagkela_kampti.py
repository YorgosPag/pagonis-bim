"""ΚΑΤ-01 Κ2β (#151): κοπή κάμπτης ράβδου (Γ, Π, τόξο) σε σκέλη στη διχοτόμο. Μόνο συνθετικά πλέγματα."""

from __future__ import annotations

import math

import numpy as np
import pytest
from numpy.typing import NDArray
from shapely import MultiPoint, constrained_delaunay_triangles
from shapely.geometry import LineString, Polygon
from shapely.geometry.polygon import orient

from pagonis_bim.kagkela.diorthosi import _ogkos_m3
from pagonis_bim.kagkela.kampti import GONIA_EKTOS, KAMPYLI, kopse

PLATOS = 0.04
YPSOS = 0.03


def _stereo(pg: Polygon, z0: float = 1.0, z1: float = 1.0 + YPSOS) -> tuple[NDArray[np.float64], NDArray[np.int64]]:
    pg = orient(pg, 1.0)
    k = list(pg.exterior.coords)[:-1]
    n = len(k)
    p = np.array([[x, y, z] for z in (z0, z1) for x, y in k], dtype=np.float64)
    tri: list[list[int]] = []
    for i in range(n):
        j = (i + 1) % n
        tri += [[i, j, n + j], [i, n + j, n + i]]
    for t in constrained_delaunay_triangles(pg).geoms:
        a, b, c = (k.index(x) for x in list(t.exterior.coords)[:3])
        u, w = np.subtract(k[b], k[a]), np.subtract(k[c], k[a])
        if u[0] * w[1] - u[1] * w[0] < 0:
            b, c = c, b
        tri += [[n + a, n + b, n + c], [a, c, b]]
    return p, np.array(tri, dtype=np.int64)


def _diadromi(*simeia: tuple[float, float]) -> Polygon:
    pg = LineString(simeia).buffer(PLATOS / 2, join_style="mitre", cap_style="flat", mitre_limit=10.0)
    assert isinstance(pg, Polygon)
    return pg


def _gamma(theta: float) -> Polygon:
    th = math.radians(theta)
    return _diadromi((-1.0, 0.0), (0.0, 0.0), (-0.6 * math.cos(th), 0.6 * math.sin(th)))


def _ogkos(s: object) -> float:
    ogkos = _ogkos_m3(s.simeia, s.tri)  # type: ignore[attr-defined]
    assert ogkos is not None, "το σκέλος δεν είναι κλειστό στερεό"
    return ogkos


@pytest.mark.parametrize("theta", [90.0, 120.0, 60.0])
def test_kampti_ravdos_G_kovetai_sti_dixotomo(theta: float) -> None:
    pg = _gamma(theta)
    p, tri = _stereo(pg)
    skele = kopse(p, tri)
    assert not isinstance(skele, str)
    assert len(skele) == 2
    assert sum(_ogkos(s) for s in skele) == pytest.approx(pg.area * YPSOS, abs=1e-6)
    a, b = (MultiPoint([tuple(x) for x in s.simeia[:, :2]]).convex_hull for s in skele)
    assert a.intersection(b).area * YPSOS < 1e-6  # καμία επικάλυψη (< 1 εκ.³)


def test_kampti_ravdos_P_dyo_gonies() -> None:
    pg = _diadromi((0.0, 0.0), (0.0, 0.6), (0.8, 0.6), (0.8, 0.0))
    p, tri = _stereo(pg)
    skele = kopse(p, tri)
    assert not isinstance(skele, str)
    assert len(skele) == 3
    assert sum(_ogkos(s) for s in skele) == pytest.approx(pg.area * YPSOS, abs=1e-6)


def test_kampyli_ravdos_den_kovetai() -> None:
    arc = [(math.cos(t) * 1.0, math.sin(t) * 1.0) for t in np.linspace(0, math.pi / 2, 24)]
    p, tri = _stereo(_diadromi(*arc))
    assert kopse(p, tri) == KAMPYLI


def test_gonia_ektos_oria() -> None:
    th = math.radians(20.0)  # εκτός 30°–150°
    pg = _diadromi((-1.0, 0.0), (0.0, 0.0), (-0.6 * math.cos(th), 0.6 * math.sin(th)))
    p, tri = _stereo(pg)
    assert kopse(p, tri) == GONIA_EKTOS


def test_ntetermenismos() -> None:
    p, tri = _stereo(_gamma(90.0))
    a, b = kopse(p, tri), kopse(p, tri)
    assert not isinstance(a, str) and not isinstance(b, str)
    assert all(np.array_equal(x.simeia, y.simeia) and np.array_equal(x.tri, y.tri) for x, y in zip(a, b, strict=True))
