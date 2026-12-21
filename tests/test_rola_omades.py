"""3D-ΚΟΥΦ-01 (#51, elegxoi): ρολά με το ίδιο όνομα δεν ενώνονται σε έναν όγκο (συνεκτικά κομμάτια)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("meshoptimizer")
pytest.importorskip("numpy")

_SPEC = importlib.util.spec_from_file_location(
    "montelo_3d_glb", Path(__file__).resolve().parents[1] / "vendor" / "claude_bim" / "montelo_3d_glb.py"
)
assert _SPEC and _SPEC.loader
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)
synektika_kommatia = _MOD.synektika_kommatia


def _fyllaraki(x0: float, z: float) -> dict:
    # bbox σε εκατοστά (C4D): πλάκα 1,5 εκ. πλάτους, πάχους 1 εκ., ύψους 4 εκ.
    return {"bb": [x0, 0.0, z, x0 + 1.5, 1.0, z + 4.0]}


def _rolo(x0: float) -> list[dict]:
    return [_fyllaraki(x0, 4.0 * i) for i in range(11)]  # 11 φυλλαράκια το ένα πάνω στο άλλο


def test_ena_rolo_ena_kommati() -> None:
    assert [len(c) for c in synektika_kommatia(_rolo(0.0), 1.0)] == [11]


def test_dyo_rola_idio_onoma_dyo_kommatia() -> None:
    # δύο κουφώματα με την ίδια διαδρομή, 18 μ. μακριά: δύο όγκοι των 11, όχι ένας των 22 (18,5 μ. πλάτος)
    kom = synektika_kommatia(_rolo(0.0) + _rolo(1850.0), 1.0)
    assert sorted(len(c) for c in kom) == [11, 11]
    assert [min(f["bb"][0] for f in c) for c in kom] == [0.0, 1850.0]  # σταθερή σειρά (κατά x)


def test_adeia_omada() -> None:
    assert synektika_kommatia([], 1.0) == []
