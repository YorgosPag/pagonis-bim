"""GLB-ΑΠΟΘ-01: η αποθήκη πλεγμάτων αλλάζει μόνο τον χρόνο, ποτέ το αποτέλεσμα του `glb-orofon`.

Εδώ η απλοποίηση είναι ψεύτικη (το meshoptimizer δεν είναι εξάρτηση του repository)· το `test_apl01_apothiki.py`
κάνει την ίδια σύγκριση με την πραγματική, όπου υπάρχει το meshoptimizer.
"""

from __future__ import annotations

import types
from pathlib import Path
from typing import Any

import pytest

np = pytest.importorskip("numpy")

from pagonis_bim.glb_orofon import apothiki as ap  # noqa: E402
from pagonis_bim.glb_orofon import orofoi as pg  # noqa: E402


def _plegma(n: int = 400, dx: float = 0.0) -> tuple[Any, Any]:
    P = np.arange(n * 9, dtype=np.float32).reshape(-1, 3)
    P[:, 0] += dx
    return P, np.arange(n * 3, dtype=np.uint32).reshape(-1, 3)


@pytest.fixture()
def mod(tmp_path: Path) -> types.ModuleType:
    m = types.ModuleType("pseftikos")
    m.__file__ = str(tmp_path / "pseftikos.py")
    Path(m.__file__).write_text("# 1\n", encoding="utf-8")
    m.SETTINGS = {"SIMPL_MIN_TRIS": 200, "SLOPPY_MIN_TRIS": 300, "SIMPL_ERR_CM": 0.5, "DROP": []}  # type: ignore[attr-defined]
    m.kliseis = 0  # type: ignore[attr-defined]

    def aplopoiisi(P: Any, I: Any, S: Any, cnt: Any, orio: float, kouf: bool = False, sl: bool = False) -> Any:  # noqa: E741
        m.kliseis += 1  # type: ignore[attr-defined]
        cnt["simpl"] = cnt.get("simpl", 0) + 1
        cnt["haus_max_kouf"] = max(cnt.get("haus_max_kouf", 0.0), orio / 2)
        return I[::2]

    m.aplopoiisi = aplopoiisi  # type: ignore[attr-defined]
    return m


def _trexe(mod: Any, arxeio: Path, *args: Any) -> tuple[Any, dict[str, Any], ap.Metrisi]:
    cnt: dict[str, Any] = {}
    with ap.me_apothiki(mod, arxeio) as m:
        apot = mod.aplopoiisi(*args[:2], mod.SETTINGS, cnt, *args[2:])
    return apot, cnt, m


def test_deuteri_fora_etoimo_kai_idio(mod: Any, tmp_path: Path) -> None:
    prototypi, db = mod.aplopoiisi, tmp_path / "a.sqlite"
    P, I = _plegma()  # noqa: E741
    a, cnt_a, m_a = _trexe(mod, db, P, I, 0.1, True)
    b, cnt_b, m_b = _trexe(mod, db, P, I, 0.1, True)
    assert mod.kliseis == 1 and (m_a.nea, m_a.etoima, m_b.nea, m_b.etoima) == (1, 0, 0, 1)
    assert a.dtype == b.dtype and np.array_equal(a, b) and b.flags.writeable
    assert cnt_a == cnt_b == {"simpl": 1, "haus_max_kouf": 0.05}
    assert mod.aplopoiisi is prototypi


def test_kathe_allagi_ksanaypologizetai(mod: Any, tmp_path: Path) -> None:
    db = tmp_path / "a.sqlite"
    P, I = _plegma()  # noqa: E741
    _trexe(mod, db, P, I, 0.1, True)
    assert _trexe(mod, db, _plegma(dx=0.001)[0], I, 0.1, True)[2].nea == 1  # γεωμετρία
    assert _trexe(mod, db, P, I[::-1], 0.1, True)[2].nea == 1  # τρίγωνα
    assert _trexe(mod, db, P, I, 0.5, True)[2].nea == 1  # όριο απόκλισης
    assert _trexe(mod, db, P, I, 0.1, False)[2].nea == 1  # κέλυφος αντί για κούφωμα
    mod.SETTINGS["DROP"] = ["ΧΕΡΟΥΛΙ"]
    assert _trexe(mod, db, P, I, 0.1, True)[2].etoima == 1  # το DROP δεν αγγίζει την απλοποίηση
    mod.SETTINGS["SIMPL_ERR_CM"] = 0.4
    assert _trexe(mod, db, P, I, 0.1, True)[2].nea == 1  # ρύθμιση
    Path(mod.__file__).write_text("# 2\n", encoding="utf-8")
    assert _trexe(mod, db, P, I, 0.1, True)[2].nea == 1  # κώδικας του παραγωγού


def test_metrites_athroizontai_kai_megisto(mod: Any, tmp_path: Path) -> None:
    db = tmp_path / "a.sqlite"
    for _ in range(2):  # πρώτα υπολογισμός, μετά από την αποθήκη
        cnt: dict[str, Any] = {}
        with ap.me_apothiki(mod, db):
            for dx, orio in ((0.0, 0.5), (1.0, 0.1)):
                mod.aplopoiisi(*_plegma(dx=dx), mod.SETTINGS, cnt, orio, True)
        assert cnt == {"simpl": 2, "haus_max_kouf": 0.25}


def test_mikra_plegmata_ektos_kai_epanafora_se_sfalma(mod: Any, tmp_path: Path) -> None:
    prototypi, db = mod.aplopoiisi, tmp_path / "a.sqlite"
    m = _trexe(mod, db, *_plegma(12), 0.1)[2]
    assert (m.nea, m.etoima) == (0, 0)
    with pytest.raises(KeyError), ap.me_apothiki(mod, db):
        raise KeyError
    assert mod.aplopoiisi is prototypi


@pytest.mark.parametrize("pou", ["in/a.sqlite", "out/a.sqlite", "public/a.sqlite"])
def test_apagorevmenes_theseis(mod: Any, tmp_path: Path, pou: str) -> None:
    ei = tmp_path / "in"
    ei.mkdir()
    for onoma in pg.EISODOI:
        (ei / onoma).write_bytes(b"{}")
    with pytest.raises(ValueError):
        pg.paragogi(ei, tmp_path / "out", paragogos=mod, apothiki=tmp_path / pou)
