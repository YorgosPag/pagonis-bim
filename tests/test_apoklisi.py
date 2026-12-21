"""3D-ΚΟΥΦ-02 (#105): απόκλιση επιφανειών και κενό φύλλου–κάσας σε συνθετικό κούφωμα."""

from __future__ import annotations

import numpy as np
import pytest

from pagonis_bim.apoklisi import apoklisi_epifaneion, apostasi_apo_trigona, keno

_OPSEIS = (
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7),
    (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6),
    (1, 2, 6), (1, 6, 5), (0, 4, 7), (0, 7, 3),
)  # fmt: skip


def _kouti(k: tuple[float, float, float], p: tuple[float, float, float]) -> np.ndarray:
    (x0, y0, z0), (x1, y1, z1) = k, p
    v = np.array(
        [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    )
    return np.asarray(v[np.array(_OPSEIS)], dtype=np.float64)


def _plaisio(x0: float, z0: float, x1: float, z1: float, pr: float) -> np.ndarray:
    """Πλαίσιο από 4 προφίλ pr × pr (τραβέρσες και ορθοστάτες), βάθος y 0–pr."""
    return np.concatenate(
        [
            _kouti((x0, 0, z0), (x1, pr, z0 + pr)),
            _kouti((x0, 0, z1 - pr), (x1, pr, z1)),
            _kouti((x0, 0, z0 + pr), (x0 + pr, pr, z1 - pr)),
            _kouti((x1 - pr, 0, z0 + pr), (x1, pr, z1 - pr)),
        ]
    )


FYLLO = _plaisio(0.0, 0.0, 1.0, 1.2, 0.07)  # φύλλο 100x120, προφίλ 7x7
KASA = _plaisio(-0.0703, -0.0703, 1.0703, 1.2703, 0.07)  # κάσα με κενό 0,3 χιλ.


def test_apostasi_simeion_apo_trigono() -> None:
    tri = np.array([[[0, 0, 0], [1, 0, 0], [0, 1, 0]]], dtype=np.float64)
    p = np.array([[0.2, 0.2, 0.5], [-1, -1, 0], [2, 0, 0], [0.5, 0.5, 0], [0.5, -0.3, 0], [0.7, 0.7, 0]])
    d = apostasi_apo_trigona(p, tri)
    assert d == pytest.approx([0.5, np.sqrt(2), 1.0, 0.0, 0.3, np.sqrt(2) * 0.2])
    assert np.isinf(apostasi_apo_trigona(p, np.zeros((0, 3, 3)))).all()


def test_idio_kouphoma_mideniki_apoklisi() -> None:
    assert apoklisi_epifaneion(FYLLO, FYLLO[::-1].copy(), vima=0.05) == pytest.approx(0.0, abs=1e-12)


def test_donti_stin_traversa() -> None:
    """Η sloppy απλοποίηση σηκώνει μία κορυφή της πάνω τραβέρσας κατά 7 χιλ. («δόντι») ⇒ 7 χιλ. > 2 χιλ."""
    glb = FYLLO.copy()
    m = np.isclose(glb[..., 0], 0.0) & np.isclose(glb[..., 1], 0.0) & np.isclose(glb[..., 2], 1.2)
    glb[m, 2] += 0.007
    d = apoklisi_epifaneion(FYLLO, glb, vima=0.05)
    assert d == pytest.approx(0.007, abs=1e-9)
    assert d is not None and d > 0.002


def test_keno_fyllou_kasas() -> None:
    assert keno(FYLLO, KASA, vima=0.05) == pytest.approx(0.0003, abs=1e-9)
    assert keno(FYLLO, FYLLO, vima=0.05) == pytest.approx(0.0, abs=1e-12)


def test_kena_stoixeia() -> None:
    adeio = np.zeros((0, 3, 3))
    assert apoklisi_epifaneion(adeio, FYLLO) is None
    assert keno(FYLLO, adeio) is None
