"""ΥΔΡ-02 (#186): τύπος οριζόντιου κομματιού (ανοιχτό λούκι / κλειστό κουτί) και συμβατότητα πλάτους με τη στήλη."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray

from pagonis_bim.ydrorroes.elegxos import elegxos
from pagonis_bim.ydrorroes.loukia import ANOIXTO, KLEISTO, platos, stili_platyteri, typos_louk
from test_ydrorroes import KATAKORYFO, ORIZONTIO, ftiaxe

_AXON = np.array([0.0, 0.0, 0.0]), np.array([2.0, 0.0, 0.0])


def _kouti(
    x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, *, panw: bool = True
) -> tuple[NDArray[np.float64], NDArray[np.int64]]:
    v = np.array([(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], dtype=np.float64)
    q = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    if not panw:
        q = [x for x in q if x != (4, 5, 6, 7)]
    return v, np.array([f for a, b, c, d in q for f in ((a, b, c), (a, c, d))], dtype=np.int64)


def test_kleisto_kouti() -> None:
    v, t = _kouti(0, 2, -0.1, 0.1, -0.2, 0.0)
    assert typos_louk(v, t, *_AXON) == KLEISTO


def test_anoixto_louki_xoris_kapaki() -> None:
    v, t = _kouti(0, 2, -0.1, 0.1, -0.2, 0.0, panw=False)
    assert typos_louk(v, t, *_AXON) == ANOIXTO


def test_anoixto_louki_me_xeili() -> None:
    """Σχήμα U: δύο τοιχώματα στο ψηλότερο ύψος, τίποτα πάνω από τον άξονα."""
    v1, t1 = _kouti(0, 2, -0.1, 0.1, -0.2, -0.18)
    v2, t2 = _kouti(0, 2, -0.1, -0.08, -0.18, 0.0)
    v3, t3 = _kouti(0, 2, 0.08, 0.1, -0.18, 0.0)
    v = np.concatenate([v1, v2, v3])
    t = np.concatenate([t1, t2 + 8, t3 + 16])
    assert typos_louk(v, t, *_AXON) == ANOIXTO


def test_platos_kai_stili() -> None:
    w = np.array([0.0, 1.0, 0.0])
    louki, _ = _kouti(0, 2, -0.1, 0.1, -0.2, 0.0)
    stena, _ = _kouti(1.9, 2.0, -0.04, 0.04, -3.0, 0.0)
    platia, _ = _kouti(1.9, 2.0, -0.15, 0.15, -3.0, 0.0)
    assert platos(louki, w) == pytest.approx(0.2)
    assert stili_platyteri(louki, stena, w) is None
    assert stili_platyteri(louki, platia, w) == pytest.approx(0.1)


def test_elegxos_typos_kai_stili_pou_xorai(tmp_path: Path) -> None:
    a = elegxos(ftiaxe(tmp_path, {"Ydr_H": [ORIZONTIO], "Ydr_V": [KATAKORYFO]}))
    assert {o["typos"] for o in a.dedomena["orizontia"]} == {KLEISTO}
    assert "DIK-LOUKI-STILI" not in a.dedomena["synolo"]["ana_kodiko"]
    assert a.dedomena["parametroi"]["anoxi_platous_louki_stilis_m"] == 0.005


def test_elegxos_stili_platyteri(tmp_path: Path) -> None:
    platia = (1.40, -0.10, -3.0, 1.60, 0.10, -0.20)  # πλάτος 20 εκ. > λούκι 12 εκ.
    a = elegxos(ftiaxe(tmp_path, {"Ydr_H": [ORIZONTIO], "Ydr_V": [platia]}))
    k = [x for x in a.dedomena["euremata"] if x["kodikos"] == "DIK-LOUKI-STILI"]
    assert len(k) == 1 and k[0]["varytita"] == "proeidopoiisi" and k[0]["typos"] == KLEISTO
    assert k[0]["platos_perissotero_m"] == pytest.approx(0.08)
