"""ΜΕΛ-IFC.1α: σύγκριση χειροποίητου και παραγόμενου αρχείου μελέτης (#72)."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from pagonis_bim.meleti import ARXEIO, epikyrosi, grapse, sygkrise, sygkrise_arxeia
from pagonis_bim.meleti.sygkrisi import _kleidi_listas, _pedio

XEIROPOIITO: dict[str, Any] = {
    "vorras_deg": 12.5,
    "rooms": [
        {"id": "Χ1", "name": "Σαλόνι", "area": 24.31, "poly": [[0, 0], [5.2, 0], [5.2, 4.675]]},
        {"id": "Χ2", "name": "Κουζίνα", "area": 9.8, "poly": [[5.2, 0], [7.9, 0]]},
    ],
    "walls": [{"a": [0, 0], "b": [5.2, 0], "t": 0.25}, {"a": [5.2, 0], "b": [5.2, 4.675], "t": 0.1}],
    "krisimes": True,
}


def _paragomeno() -> dict[str, Any]:
    p = copy.deepcopy(XEIROPOIITO)
    p["rooms"].reverse()  # η σειρά δεν μετράει όταν υπάρχει κλειδί
    return p


def test_idia_entos_anoxis() -> None:
    p = _paragomeno()
    p["rooms"][1]["area"] = 24.32  # 0,01 τ.μ.: μέσα στην ανοχή
    p["walls"][0]["t"] = 0.2549
    a = sygkrise(XEIROPOIITO, p)
    assert a.idia
    assert a.dedomena["idia_fylla"] == 28  # όλα τα φύλλα: 1 + 9 + 7 + 10 + 1
    assert a.dedomena["ana_pedio"] == {}


def test_diafores_ana_eidos() -> None:
    p = _paragomeno()
    p["rooms"][1]["area"] = 24.5
    p["rooms"][0]["name"] = "Κουζίνα-τραπεζαρία"
    p["rooms"].append({"id": "Χ3", "area": 3.0})
    del p["walls"][1]
    p["vorras_deg"] = "12.5"
    p["krisimes"] = 1  # bool ≠ αριθμός
    p["etics"] = []
    a = sygkrise(XEIROPOIITO, p)
    assert not a.idia
    ana = {(d["diadromi"], d["eidos"]): d for d in a.dedomena["diafores"]}
    assert ana[("$.rooms[id=Χ1].area", "timi")]["apoklisi"] == pytest.approx(0.19)
    assert ana[("$.rooms[id=Χ2].name", "timi")]["paragomeno"] == "Κουζίνα-τραπεζαρία"
    assert ana[("$.rooms[id=Χ3]", "mono_paragomeno")]["paragomeno"] == "object"
    assert ana[("$.walls[1]", "mono_xeiropoiito")]["xeiropoiito"] == "object"
    assert ana[("$.vorras_deg", "typos")]["paragomeno"] == "string"
    assert ana[("$.krisimes", "typos")]["xeiropoiito"] == "boolean"
    assert ana[("$.etics", "mono_paragomeno")]["paragomeno"] == "array"
    assert a.dedomena["ana_pedio"] == {
        "etics": {"mono_paragomeno": 1},
        "krisimes": {"typos": 1},
        "rooms": {"mono_paragomeno": 1, "timi": 2},
        "vorras_deg": {"typos": 1},
        "walls": {"mono_xeiropoiito": 1},
    }
    assert [d["diadromi"] for d in a.dedomena["diafores"]] == sorted(d["diadromi"] for d in a.dedomena["diafores"])


def test_anoxi_rythmizetai_kai_elegxetai() -> None:
    p = _paragomeno()
    p["rooms"][1]["area"] = 24.32
    assert not sygkrise(XEIROPOIITO, p, anoxi=0.001).idia
    for kaki in (-0.1, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="ανοχή"):
            sygkrise(XEIROPOIITO, p, anoxi=kaki)


def test_kleidi_listas() -> None:
    assert _kleidi_listas([{"id": 1}], [{"id": 1}]) == "id"
    assert _kleidi_listas([{"global_id": "a", "id": 1}], [{"global_id": "a", "id": 2}]) == "global_id"
    assert _kleidi_listas([{"id": 1}, {"id": 1}], [{"id": 1}]) is None  # όχι μοναδικό
    assert _kleidi_listas([{"id": True}], [{"id": True}]) is None
    assert _kleidi_listas([{"id": 1}], [{"name": "x"}]) is None
    assert _kleidi_listas([1, 2], [1, 2]) is None
    assert _kleidi_listas([], [{"id": 1}]) is None


def test_listes_ana_thesi() -> None:
    a = sygkrise({"poly": [[0, 0], [1, 0]]}, {"poly": [[0, 0], [1, 0.5], [2, 0]]})
    diadromes = [(d["diadromi"], d["eidos"]) for d in a.dedomena["diafores"]]
    assert diadromes == [("$.poly[1][1]", "timi"), ("$.poly[2]", "mono_paragomeno")]
    assert sygkrise([1, "x", None], [1, "x", None]).idia


def test_pedio() -> None:
    assert _pedio("$.rooms[id=Χ1].area") == "rooms"
    assert _pedio("$.vorras_deg") == "vorras_deg"
    assert _pedio("$") == "$"
    assert sygkrise(1, 2).dedomena["ana_pedio"] == {"$": {"timi": 1}}


def test_ntetermismos_kai_metallaxeis_sxhmatos() -> None:
    p = _paragomeno()
    p["rooms"][0]["area"] = 10.0
    a1 = sygkrise(XEIROPOIITO, p)
    a2 = sygkrise(copy.deepcopy(XEIROPOIITO), copy.deepcopy(p))
    assert a1.periexomeno == a2.periexomeno
    assert epikyrosi(a1.dedomena) == []
    for metallaxi in (
        lambda d: d.update(ekdosi_sxhmatos=2),
        lambda d: d.update(anoxi=-1),
        lambda d: d.update(sha256_paragomenou="x"),
        lambda d: d["diafores"][0].update(eidos="allo"),
        lambda d: d["diafores"][0].pop("apoklisi"),
        lambda d: d["ana_pedio"].update(rooms={"allo": 1}),
        lambda d: d.update(peritto=1),
    ):
        d = copy.deepcopy(a1.dedomena)
        metallaxi(d)
        assert epikyrosi(d), metallaxi


def test_arxeia_kai_grapse(tmp_path: Path) -> None:
    x = tmp_path / "A-DI-2.03.json"
    p = tmp_path / "paragomeno.json"
    x.write_text(json.dumps(XEIROPOIITO, ensure_ascii=False), encoding="utf-8")
    p.write_text(json.dumps(_paragomeno(), ensure_ascii=False), encoding="utf-8")
    a = sygkrise_arxeia(x, p)
    assert a.idia
    arxeia = grapse(a, tmp_path / "exodos")
    assert [f.name for f in arxeia] == [ARXEIO, f"{ARXEIO}.sha256"]
    assert arxeia[0].read_bytes() == a.periexomeno
    assert arxeia[1].read_text(encoding="ascii") == f"{a.sha256}  {ARXEIO}\n"
    with pytest.raises(ValueError, match="public"):
        grapse(a, tmp_path / "Public" / "x")
