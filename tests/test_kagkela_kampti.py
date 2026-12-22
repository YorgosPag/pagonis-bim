"""ΚΑΤ-01 Κ2β (#151): κοπή καμπτής ράβδου στις γωνίες της (συνθετικά δεδομένα, χωρίς πραγματικό IFC)."""

from __future__ import annotations

import math

import numpy as np
import pytest
from numpy.typing import NDArray
from shapely.geometry import LineString, Polygon

from pagonis_bim.kagkela.diorthosi import _ogkos_m3
from pagonis_bim.kagkela.kampti import kopse_kampti


def _prisma(p: Polygon, z0: float, z1: float) -> tuple[NDArray[np.float64], NDArray[np.int64]]:
    """Πρίσμα από απλό πολύγωνο κάτοψης, με τρίγωνα (κάτω / πάνω από ear clipping του shapely)."""
    import shapely

    kor = list(Polygon(p).exterior.coords)[:-1]
    n = len(kor)
    pts = [(x, y, z0) for x, y in kor] + [(x, y, z1) for x, y in kor]
    tri: list[tuple[int, int, int]] = []
    for t in shapely.constrained_delaunay_triangles(Polygon(kor)).geoms:
        ix = [kor.index(c) for c in list(t.exterior.coords)[:3]]
        a, b, c = ix
        cr = (kor[b][0] - kor[a][0]) * (kor[c][1] - kor[a][1]) - (kor[b][1] - kor[a][1]) * (kor[c][0] - kor[a][0])
        if cr < 0:
            b, c = c, b
        tri += [(a + n, b + n, c + n), (a, c, b)]
    ccw = Polygon(kor).exterior.is_ccw
    for i in range(n):
        j = (i + 1) % n
        q = [(i, j, j + n), (i, j + n, i + n)]
        tri += q if ccw else [(a, c, b) for a, b, c in q]
    return np.asarray(pts, dtype=np.float64), np.asarray(tri, dtype=np.int64)


def _kampti(gonia_deg: float, platos: float = 0.2, mikos: float = 1.0) -> Polygon:
    """Γ από δύο σκέλη σταθερού πλάτους που κάνουν γωνία gonia_deg, με κοπή φάλτσα στη διχοτόμο."""
    th = math.radians(gonia_deg)
    d1 = np.array([1.0, 0.0])
    d2 = np.array([math.cos(math.pi - th), math.sin(math.pi - th)])  # από την κορυφή προς το δεύτερο σκέλος
    ax1 = LineString([tuple(-d1 * mikos), (0.0, 0.0), tuple(d2 * mikos)])
    pol = ax1.buffer(platos / 2, cap_style=2, join_style=2, mitre_limit=10.0)
    assert isinstance(pol, Polygon)
    return pol


@pytest.mark.parametrize("gonia", [90.0, 120.0, 60.0])
def test_kampti_ravdos_G_kovetai_sti_dixotomo(gonia: float) -> None:
    pol = _kampti(gonia)
    w, t = _prisma(pol, 0.05, 0.08)
    res = kopse_kampti(w, t)
    assert not isinstance(res, str)
    assert len(res) == 2
    # καμία επικάλυψη, κανένα κενό: το άθροισμα όγκων = όγκος πρίσματος, κάθε τμήμα κλειστό με θετικό όγκο
    ogkoi = [_ogkos_m3(p, tr) for p, tr in res]
    assert all(o is not None and o > 0 for o in ogkoi)
    assert sum(o for o in ogkoi if o) == pytest.approx(pol.area * 0.03, rel=1e-6)
    # η τομή είναι η διχοτόμος: η ευθεία της είναι κάθετη στο άθροισμα των μοναδιαίων διευθύνσεων των σκελών
    kopi = Polygon(res[0][0][:4, :2]).intersection(Polygon(res[1][0][:4, :2]))
    assert isinstance(kopi, LineString)
    c = np.array(kopi.coords[-1]) - np.array(kopi.coords[0])
    th = math.radians(gonia)
    d_mesa, d_exo = np.array([1.0, 0.0]), np.array([math.cos(math.pi - th), math.sin(math.pi - th)])
    s_ = d_mesa + d_exo
    assert abs(float(c @ s_)) / (np.linalg.norm(c) * np.linalg.norm(s_)) < 1e-6
    z = {round(v, 6) for p, _ in res for v in p[:, 2]}
    assert z == {0.05, 0.08}


def test_kampti_ravdos_P_dyo_gonies() -> None:
    ax = LineString([(0.0, 1.0), (0.0, 0.0), (1.0, 0.0), (1.0, 1.0)])
    pol = ax.buffer(0.1, cap_style=2, join_style=2)
    assert isinstance(pol, Polygon)
    w, t = _prisma(pol, 0.0, 0.03)
    res = kopse_kampti(w, t)
    assert not isinstance(res, str)
    assert len(res) == 3
    assert sum(o or 0 for o in (_ogkos_m3(p, tr) for p, tr in res)) == pytest.approx(pol.area * 0.03, rel=1e-6)


def test_kampyli_ravdos_den_kovetai() -> None:
    ax = LineString([(math.cos(a), math.sin(a)) for a in np.linspace(0.0, math.pi / 2, 40)])
    pol = ax.buffer(0.1, cap_style=2, join_style=2)
    assert isinstance(pol, Polygon)
    w, t = _prisma(pol, 0.0, 0.03)
    assert kopse_kampti(w, t) == "KAMPYLI"


def test_kekklimeni_ravdos_den_kovetai() -> None:
    w, t = _prisma(_kampti(90.0), 0.05, 0.08)
    w[:, 2] += 0.2 * w[:, 0]  # λοξό πρίσμα: όχι καθαρή ράβδος
    assert kopse_kampti(w, t) == "KAMPTI"
