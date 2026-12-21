"""3D-ΚΟΥΦ-03 (#212, elegxoi): ρολά με το ίδιο όνομα δεν ενώνονται σε έναν όγκο (συνεκτικά κομμάτια).

Το meshoptimizer δεν είναι εξάρτηση του repository (το αποφασίζει ο Γιώργος). Οι συναρτήσεις που ελέγχονται εδώ δεν
το χρησιμοποιούν, οπότε όταν λείπει μπαίνει ένα κενό module στη θέση του μόνο για τη φόρτωση. Έτσι το τεστ τρέχει
πραγματικά και στο CI και δεν παραλείπεται.
"""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

import pytest

pytest.importorskip("numpy")


def _fortose() -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(
        "montelo_3d_glb", Path(__file__).resolve().parents[1] / "vendor" / "claude_bim" / "montelo_3d_glb.py"
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    with pytest.MonkeyPatch.context() as mp:
        if importlib.util.find_spec("meshoptimizer") is None:
            mp.setitem(sys.modules, "meshoptimizer", types.ModuleType("meshoptimizer"))
        spec.loader.exec_module(mod)
    return mod


_MOD = _fortose()
synektika_kommatia = _MOD.synektika_kommatia
omades_ogkon = _MOD.omades_ogkon


def _fyllaraki(x0: float, z: float) -> dict:
    # bbox σε εκατοστά (C4D): πλάκα 1,5 εκ. πλάτους, πάχους 1 εκ., ύψους 4 εκ.
    return {"bb": [x0, 0.0, z, x0 + 1.5, 1.0, z + 4.0], "k": f"{x0:g}/{z:g}"}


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


def test_dyo_rola_idio_onoma_dyo_ogkoi() -> None:
    """Η ίδια διαδρομή δίνει δύο όγκους με ίδια διαδρομή (άρα ίδια n / p / kod) αλλά ξένα μεταξύ τους 'k'."""
    gp = "ΚΟΥΦΩΜΑΤΑ/F3-03/ΡΟΛΟ"
    ogkoi = omades_ogkon({gp: _rolo(0.0) + _rolo(1850.0), "ΚΟΥΦΩΜΑΤΑ/F1-01/ΡΟΛΟ": _rolo(500.0)}, 1.0)
    assert len(ogkoi) == 3
    idia = [c for g, c in ogkoi if g == gp]
    assert len(idia) == 2  # δύο όγκοι, όχι ένας των 22 φυλλαρακίων
    k = [{x["k"] for x in c} for c in idia]
    assert len(k[0]) == len(k[1]) == 11 and not k[0] & k[1]
