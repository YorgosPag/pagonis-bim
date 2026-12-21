"""ΑΠΛ-01 (#214): μέτρηση της απλοποίησης του GLB σε καμπύλη επιφάνεια (συνθετικός ημικύλινδρος).

Μετρά την απλοποίηση του `vendor/claude_bim/montelo_3d_glb.py` (`simplify`, meshopt `SIMPLIFY_ERROR_ABSOLUTE`, χωρίς
`LOCK_BORDER`) με την απόσταση Hausdorff του `pagonis_bim.apoklisi`: τρίγωνα και απόκλιση πριν / μετά, και με
`LOCK_BORDER` για σύγκριση. Θέλει το πραγματικό meshoptimizer. Αυτό δεν είναι εξάρτηση του repository: όπου λείπει
(τοπικά, κύριο CI) το τεστ παραλείπεται. Τρέχει στη χωριστή εργασία `.github/workflows/apl01.yml`.
"""

from __future__ import annotations

import importlib.util
import math
import types
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
mo = pytest.importorskip("meshoptimizer")

from pagonis_bim.apoklisi.apoklisi import apoklisi_epifaneion  # noqa: E402

RIZA = Path(__file__).resolve().parents[1]
AKTINA_CM, MIKOS_CM, TMIMATA = 50.0, 100.0, 64  # ημικύκλιο Ø1,00 μ., μήκος 1,00 μ., 64 τμήματα (≈ 1,2 χιλ. βέλος)


def _fortose() -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(
        "montelo_3d_glb", RIZA / "vendor" / "claude_bim" / "montelo_3d_glb.py"
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


GLB = _fortose()


def _imikylindros(kleistos: bool) -> tuple[np.ndarray, np.ndarray]:
    """Ημικύλινδρος σε εκ. (όπως η είσοδος του C4D), κορυφές ενωμένες. kleistos: με βάση και δύο καπάκια."""
    gonies = np.linspace(0.0, math.pi, TMIMATA + 1)
    P = [[AKTINA_CM * math.cos(g), AKTINA_CM * math.sin(g), z] for z in (0.0, MIKOS_CM) for g in gonies]
    n = TMIMATA + 1
    T = []
    for i in range(TMIMATA):
        a, b, c, d = i, i + 1, n + i, n + i + 1
        T += [[a, c, b], [b, c, d]]
    if kleistos:
        for z in (0.0, MIKOS_CM):  # κέντρα των καπακιών: δείκτες 2n, 2n + 1
            P.append([0.0, 0.0, z])
        for i in range(TMIMATA):
            T += [[2 * n, i + 1, i], [2 * n + 1, n + i, n + i + 1]]
        T += [[0, n, 2 * n], [2 * n, n, 2 * n + 1], [TMIMATA, 2 * n, n + TMIMATA], [n + TMIMATA, 2 * n, 2 * n + 1]]
    return np.asarray(P, dtype=np.float32), np.asarray(T, dtype=np.uint32)


def _trigona_m(P: np.ndarray, T: np.ndarray) -> np.ndarray:
    return np.asarray(P, dtype=np.float64)[np.asarray(T, dtype=np.int64)] / 100.0


def _me_lock_border(P: np.ndarray, T: np.ndarray, err_cm: float) -> np.ndarray:
    idx = np.ascontiguousarray(T.reshape(-1), dtype=np.uint32)
    dst = np.zeros_like(idx)
    epiloges = mo.SIMPLIFY_ERROR_ABSOLUTE | mo.SIMPLIFY_LOCK_BORDER
    n = mo.simplify(dst, idx, np.ascontiguousarray(P, dtype=np.float32), target_index_count=0, target_error=err_cm,
                    options=epiloges)  # fmt: skip
    return T if n < 3 else dst[:n].reshape(-1, 3)


def _metrisi(P: np.ndarray, T: np.ndarray, T2: np.ndarray) -> tuple[int, int, float]:
    h = apoklisi_epifaneion(_trigona_m(P, T), _trigona_m(P, T2), vima=0.01)
    assert h is not None
    return len(T), len(T2), h * 100.0


@pytest.mark.parametrize("kleistos", [True, False], ids=["kleistos", "anoiktos"])
def test_imikylindros_apoklisi_mesa_sto_orio(kleistos: bool, capsys: pytest.CaptureFixture[str]) -> None:
    """Η σημερινή απλοποίηση (SIMPL_ERR_CM, χωρίς LOCK_BORDER) και με LOCK_BORDER: απόκλιση Hausdorff ≤ 2 × όριο."""
    P, T = _imikylindros(kleistos)
    err = GLB.SETTINGS["SIMPL_ERR_CM"]
    simera = _metrisi(P, T, GLB.simplify(P, T, err))
    lock = _metrisi(P, T, _me_lock_border(P, T, err))
    with capsys.disabled():
        for onoma, (prin, meta, h) in (("σήμερα", simera), ("LOCK_BORDER", lock)):
            print(
                f"\nΑΠΛ-01 {'κλειστός' if kleistos else 'ανοιχτός'} {onoma}: {prin}→{meta} τρίγωνα, "
                f"Hausdorff {h:.3f} εκ."
            )
    for _prin, meta, h in (simera, lock):
        assert meta >= 2
        assert h <= 2 * err, f"απόκλιση {h:.3f} εκ. > {2 * err} εκ."
    assert simera[1] < simera[0], "το meshoptimizer απλοποίησε (η μέτρηση δεν είναι κενή)"
