"""ΘΡΑΥ-01 (#189): όρια θραυσμάτων και άρνηση εξόδου κάτω από public."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from pagonis_bim.thrausmata import exagogi, grapse
from pagonis_bim.thrausmata.anaphora import _metra


def _kouti(a: float, b: float, c: float) -> tuple[list[float], list[int]]:
    v = [x for z in (0, c) for x, y in ((0, 0), (a, 0), (a, b), (0, b)) for x in (x, y, z)]
    f = [0, 2, 1, 0, 3, 2, 4, 5, 6, 4, 6, 7, 0, 1, 5, 0, 5, 4, 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 3, 0, 4, 3, 4, 7]
    return v, f


def test_metra() -> None:
    og, d, k = _metra(*_kouti(0.1, 0.2, 0.3))
    assert og == pytest.approx(0.006) and d == pytest.approx(0.3) and k == pytest.approx(0.02)
    assert np.isfinite(og)


def test_xoris_ifc_kai_public(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        exagogi(tmp_path / "den_yparxei.ifc")
    from pagonis_bim.thrausmata.anaphora import Apotelesma

    with pytest.raises(ValueError, match="public"):
        grapse(Apotelesma({}, b"{}"), tmp_path / "public" / "x")
