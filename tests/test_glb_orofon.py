"""GLB-ΜΕΝΤ-01 (#341): οι μεντεσέδες μπαίνουν στα GLB των ορόφων ως features, τα άλλα μικροεξαρτήματα όχι.

Ο παραγωγός (`vendor/claude_bim/montelo_3d_glb.py`) τρέχει πραγματικά σε συνθετική είσοδο (φύλλο + μεντεσές + χερούλι).
Το meshoptimizer δεν είναι εξάρτηση του repository: όταν λείπει, μπαίνει κενό module μόνο για τη φόρτωση (τα στοιχεία
εδώ έχουν 12 τρίγωνα, κάτω από κάθε όριο απλοποίησης, οπότε δεν καλείται).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import types
from pathlib import Path
from typing import Any

import pytest

np = pytest.importorskip("numpy")

from pagonis_bim.entoles import glb_orofon as entoli  # noqa: E402
from pagonis_bim.glb_orofon import orofoi as pg  # noqa: E402


@pytest.fixture()
def paragogos(monkeypatch: pytest.MonkeyPatch) -> types.ModuleType:
    if importlib.util.find_spec("meshoptimizer") is None:
        monkeypatch.setitem(sys.modules, "meshoptimizer", types.ModuleType("meshoptimizer"))
    return pg.fortose_paragogo()


def _kouti(bb: list[float]) -> tuple[Any, Any]:
    x0, y0, z0, x1, y1, z1 = bb
    P = np.array(
        [
            [x0, y0, z0],
            [x1, y0, z0],
            [x1, y1, z0],
            [x0, y1, z0],
            [x0, y0, z1],
            [x1, y0, z1],
            [x1, y1, z1],
            [x0, y1, z1],
        ],
        np.float32,
    )
    I = np.array(  # noqa: E741
        [
            [0, 2, 1],
            [0, 3, 2],
            [4, 5, 6],
            [4, 6, 7],
            [0, 1, 5],
            [0, 5, 4],
            [3, 7, 6],
            [3, 6, 2],
            [0, 4, 7],
            [0, 7, 3],
            [1, 2, 6],
            [1, 6, 5],
        ],
        np.uint32,
    )
    return P, I


# συντεταγμένες C4D σε εκ. (X, Y πάνω, Z)· 1ος όροφος: Y από 0 ως 300
FYLLO = [4900.0, 10.0, 3700.0, 4904.0, 220.0, 3780.0]
MENTESES = [4898.0, 180.0, 3698.0, 4900.0, 190.0, 3702.0]  # αγγίζει την πλευρά X = 4900 του φύλλου
XEROULI = [4904.0, 100.0, 3770.0, 4906.0, 102.0, 3778.0]


def _eisodos(fakelos: Path) -> Path:
    fakelos.mkdir()
    objs, bin_ = [], b""
    for i, (n, bb, gid) in enumerate(
        [
            ("ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_1", FYLLO, "0FYLLO000000000000000A"),
            ("ΜΕΝΤΕΣΕΣ_ΕΠΑΝΩ", MENTESES, "0MENTESES0000000000000"),
            ("ΧΕΡΟΥΛΙ_1", XEROULI, "0XEROULI00000000000000"),
        ]
    ):
        P, I = _kouti(bb)  # noqa: E741
        off = len(bin_)
        bin_ += P.tobytes()
        ioff = len(bin_)
        bin_ += I.tobytes()
        objs.append(
            {
                "n": n,
                "p": f"ΟΡΟΦΟΣ_1/ΚΟΥΦΩΜΑ_Α1/{n}",
                "ly": "ΚΟΥΦΩΜΑΤΑ",
                "mat": "ΑΛΟΥΜΙΝΙΟ",
                "ud": {},
                "k": i,
                "seg": [[off, 8, ioff, 12, None]],
                "bb": bb,
                "nt": 12,
                "f": 1,
                "gid": gid,
            }
        )
    M = {
        "eggrafo": "ΔΟΚΙΜΗ.ifc",
        "xronos": "2026-12-23",
        "allages_prin": 0,
        "objs": objs,
        "layers": {"ΚΟΥΦΩΜΑΤΑ": {"col": [0.2, 0.5, 0.9]}},
        "mats": {"ΑΛΟΥΜΙΝΙΟ": {"col": [0.8, 0.8, 0.8]}},
    }
    (fakelos / "montelo_3d.json").write_text(json.dumps(M, ensure_ascii=False), encoding="utf-8")
    (fakelos / "montelo_3d.bin").write_bytes(bin_)
    return fakelos


def _fts(exodos: Path) -> dict[str, dict[str, Any]]:
    return {ft["n"]: ft for ft in pg.features((exodos / "montelo_3d_1.glb").read_bytes())}


def test_menteses_mesa_xerouli_exo(tmp_path: Path, paragogos: types.ModuleType) -> None:
    ei = _eisodos(tmp_path / "in")
    ap = pg.paragogi(ei, tmp_path / "out", paragogos=paragogos).anafora
    fts = _fts(tmp_path / "out")
    assert set(fts) == {"ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_1", "ΜΕΝΤΕΣΕΣ_ΕΠΑΝΩ"}  # το χερούλι μένει έξω (§82.6)
    m = fts["ΜΕΝΤΕΣΕΣ_ΕΠΑΝΩ"]
    assert m["gid"] == "0MENTESES0000000000000" and m["t"] == 12
    # το κουτί του μεντεσέ (μ., συντεταγμένες σελίδας) αγγίζει το κουτί του φύλλου
    f, b = fts["ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_1"]["bb"], m["bb"]
    assert all(b[k] <= f[k + 3] + 1e-3 and f[k] <= b[k + 3] + 1e-3 for k in range(3))
    assert ap["glb"] == [
        {"arxeio": "montelo_3d_1.glb", "features": 2, "kratithikan": {"ΜΕΝΤΕΣΕΣ": {"plithos": 1, "me_gid": 1}}}
    ]
    assert "ΜΕΝΤΕΣΕΣ" not in ap["drop"] and "ΧΕΡΟΥΛΙ" in ap["drop"]
    assert set(ap["eisodos"]) == {"montelo_3d.json", "montelo_3d.bin"}
    # οι ρυθμίσεις του παραγωγού ξαναγίνονται όπως ήταν
    assert "ΜΕΝΤΕΣΕΣ" in paragogos.SETTINGS["DROP"]


def test_xoris_kratise_opos_o_paragogos(tmp_path: Path, paragogos: types.ModuleType) -> None:
    pg.paragogi(_eisodos(tmp_path / "in"), tmp_path / "out", kratise=(), paragogos=paragogos)
    assert set(_fts(tmp_path / "out")) == {"ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_1"}


def test_idia_eisodos_idia_glb(tmp_path: Path, paragogos: types.ModuleType) -> None:
    ei = _eisodos(tmp_path / "in")
    pg.paragogi(ei, tmp_path / "a", paragogos=paragogos)
    pg.paragogi(ei, tmp_path / "b", paragogos=paragogos)
    for onoma in ("montelo_3d_1.glb", "montelo_3d_index.json", "glb_orofon.json"):
        assert (tmp_path / "a" / onoma).read_bytes() == (tmp_path / "b" / onoma).read_bytes()


def test_agnosto_prothema() -> None:
    with pytest.raises(ValueError, match="ΜΕΝΤΕΣΕ"):
        pg.drop_xoris(["ΧΕΡΟΥΛΙ", "ΜΕΝΤΕΣΕΣ"], ["ΜΕΝΤΕΣΕ"])
    assert pg.drop_xoris(["ΧΕΡΟΥΛΙ", "ΜΕΝΤΕΣΕΣ"], ["ΜΕΝΤΕΣΕΣ"]) == ["ΧΕΡΟΥΛΙ"]


@pytest.mark.parametrize("exodos", ["in/sub", "public/glb"])
def test_apagorevmenes_exodoi(tmp_path: Path, paragogos: types.ModuleType, exodos: str) -> None:
    ei = _eisodos(tmp_path / "in")
    with pytest.raises(ValueError):
        pg.paragogi(ei, tmp_path / exodos, paragogos=paragogos)


def test_leipei_eisodos(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match=r"montelo_3d\.json"):
        pg.paragogi(tmp_path, tmp_path / "out")


def test_oxi_glb() -> None:
    with pytest.raises(ValueError):
        pg.features(b"\x00" * 24)


def test_entoli(
    tmp_path: Path, paragogos: types.ModuleType, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(pg, "fortose_paragogo", lambda: paragogos)
    p = argparse.ArgumentParser()
    entoli.parser(p.add_subparsers())
    a = p.parse_args(["glb-orofon", str(_eisodos(tmp_path / "in")), str(tmp_path / "out")])
    assert entoli.trexe(a) == 0
    assert "montelo_3d_1.glb: 2 features · ΜΕΝΤΕΣΕΣ 1 (gid 1)" in capsys.readouterr().out
    a = p.parse_args(["glb-orofon", str(tmp_path / "den_yparxei"), str(tmp_path / "out2")])
    assert entoli.trexe(a) == 2


# GLB-ΜΕΝΤ-02 (pagonis-elegxoi#528): οι παραγωγοί του vendor δεν γυρίζουν πίσω (Κ-108, #467).
# 1.4 = στρώση Δωμάτια + όγκοι ανά κομμάτι· 1.3 = οπές αφαιρούνται από τους φορείς (ΟΠΗ-GLB-01, #335).
ELAXISTES_EKDOSEIS = {"montelo_3d_glb.py": (1, 8), "ifc_se_montelo3d.py": (1, 3)}


def _ekdosi(arxeio: Path) -> tuple[int, ...]:
    import re

    m = re.search(r"^EKDOSI = '(\d+(?:\.\d+)*)", arxeio.read_text(encoding="utf-8"), re.M)
    assert m, f"χωρίς EKDOSI: {arxeio.name}"
    return tuple(int(x) for x in m.group(1).split("."))


@pytest.mark.parametrize("onoma", sorted(ELAXISTES_EKDOSEIS))
def test_ekdoseis_vendor_oxi_piso(onoma: str) -> None:
    assert _ekdosi(pg.VENDOR_GLB.parent / onoma) >= ELAXISTES_EKDOSEIS[onoma]


def test_paragogos_fortonei_ton_vendor(paragogos: types.ModuleType) -> None:
    """Το glb-orofon φορτώνει το αρχείο του vendor (όχι αντίγραφο από το _CLAUDE)."""
    assert Path(paragogos.__file__).resolve() == pg.VENDOR_GLB
    assert _ekdosi(pg.VENDOR_GLB) >= ELAXISTES_EKDOSEIS["montelo_3d_glb.py"]
