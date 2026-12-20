"""3D-ΟΠΗ-01 (#84): συνθετική πλάκα με οπή διέλευσης 14x8 και > 200 τρίγωνα."""

from __future__ import annotations

import numpy as np
import pytest

from pagonis_bim.akmes import akmes_aixmis, apoklisi_akmon

X = np.unique(np.concatenate([np.linspace(0, 1, 11), [0.43, 0.57]]))
Y = np.unique(np.concatenate([np.linspace(0, 1, 11), [0.46, 0.54]]))
PAXOS = 0.01  # πλακάκι 1 εκ.


def _plaka_me_opi() -> np.ndarray:
    """Πλάκα 1 × 1 × 0,01 μ. με οπή 0,14 × 0,08 μ. (x 0,43–0,57, y 0,46–0,54), τρίγωνα (n, 3, 3)."""
    xm, ym = (X[:-1] + X[1:]) / 2, (Y[:-1] + Y[1:]) / 2
    gemato = ~((np.abs(xm[:, None] - 0.5) < 0.07) & (np.abs(ym[None, :] - 0.5) < 0.04))
    tri: list[list[tuple[float, float, float]]] = []

    def tetra(a: tuple[float, ...], b: tuple[float, ...], c: tuple[float, ...], d: tuple[float, ...]) -> None:
        tri.extend([[a, b, c], [a, c, d]])  # type: ignore[list-item]

    for i in range(len(xm)):
        for j in range(len(ym)):
            if not gemato[i, j]:
                continue
            x0, x1, y0, y1 = X[i], X[i + 1], Y[j], Y[j + 1]
            for z in (0.0, PAXOS):
                tetra((x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z))
            for di, dj, akmi in (
                (-1, 0, ((x0, y0), (x0, y1))),
                (1, 0, ((x1, y0), (x1, y1))),
                (0, -1, ((x0, y0), (x1, y0))),
                (0, 1, ((x0, y1), (x1, y1))),
            ):
                ii, jj = i + di, j + dj
                if 0 <= ii < len(xm) and 0 <= jj < len(ym) and gemato[ii, jj]:
                    continue
                (ax, ay), (bx, by) = akmi
                tetra((ax, ay, 0.0), (bx, by, 0.0), (bx, by, PAXOS), (ax, ay, PAXOS))
    return np.asarray(tri, dtype=np.float64)


def test_plaka_exei_pano_apo_200_trigona_kai_akmes_opis() -> None:
    t = _plaka_me_opi()
    assert len(t) > 200
    a = akmes_aixmis(t)
    simeia = a.reshape(-1, 3)
    # 4 + 4 κατακόρυφες ακμές γωνιών και τα περιγράμματα πάνω / κάτω (έξω και οπή)
    assert np.isclose(simeia[:, 0], 0.43).any() and np.isclose(simeia[:, 1], 0.54).any()
    mikos = float(np.linalg.norm(a[:, 1] - a[:, 0], axis=1).sum())
    assert mikos == pytest.approx(2 * (4 + 2 * (0.14 + 0.08)) + 8 * PAXOS)


def test_idio_plegma_mideniki_apoklisi() -> None:
    t = _plaka_me_opi()
    assert apoklisi_akmon(t, t[::-1].copy()) == pytest.approx(0.0, abs=1e-9)


def test_metakinisi_akmis_opis_3_xil() -> None:
    """Η απλοποίηση μετακινεί τη γωνία της οπής (0,57, 0,54) κατά 3 χιλ. μόνο στο πάνω στρώμα ⇒ ~3 χιλ."""
    ifc = _plaka_me_opi()
    glb = ifc.copy()
    m = np.isclose(glb[..., 0], 0.57) & np.isclose(glb[..., 1], 0.54) & np.isclose(glb[..., 2], PAXOS)
    glb[m, 0] += 0.003
    d = apoklisi_akmon(ifc, glb)
    assert d is not None
    assert 0.0025 < d <= 0.003 + 1e-9
    assert d > 0.0005  # πάνω από το όριο του #84


def test_xoris_akmes() -> None:
    assert apoklisi_akmon(np.zeros((0, 3, 3)), _plaka_me_opi()) is None
    assert akmes_aixmis(np.zeros((1, 3, 3))).shape == (0, 2, 3)
