"""GLB-ΑΠΟΘ-01: με το πραγματικό meshoptimizer, η αποθήκη δίνει το ίδιο πλέγμα και τους ίδιους μετρητές."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("meshoptimizer")

from pagonis_bim.glb_orofon.apothiki import me_apothiki  # noqa: E402
from pagonis_bim.glb_orofon.orofoi import fortose_paragogo  # noqa: E402


def _kylindros(n: int = 96, m: int = 6) -> tuple[Any, Any]:
    P = [
        [4 * math.cos(2 * math.pi * i / n), 4 * math.sin(2 * math.pi * i / n), 20.0 * j]
        for j in range(m)
        for i in range(n)
    ]
    tr = []
    for j in range(m - 1):
        for i in range(n):
            a, b = j * n + i, j * n + (i + 1) % n
            tr += [[a, b, a + n], [b, b + n, a + n]]
    return np.array(P, np.float32), np.array(tr, np.uint32)


def test_idio_me_kai_xoris_apothiki(tmp_path: Path) -> None:
    mod: Any = fortose_paragogo()
    P, I = _kylindros()  # noqa: E741
    ref_cnt: dict[str, Any] = {}
    ref = mod.aplopoiisi(P, I, mod.SETTINGS, ref_cnt, 0.1, True)
    assert len(ref) < len(I)
    for etoima in (0, 1):
        cnt: dict[str, Any] = {}
        with me_apothiki(mod, tmp_path / "a.sqlite") as m:
            apot = mod.aplopoiisi(P, I, mod.SETTINGS, cnt, 0.1, True)
        assert m.etoima == etoima
        assert apot.dtype == ref.dtype and np.array_equal(apot, ref) and cnt == ref_cnt
