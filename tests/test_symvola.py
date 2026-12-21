"""ΣΧΕ-02Β: σύμβολο πόρτας ανά κλίμακα από συνθετικό IFC (μόνο IfcDoor + Lining / Panel properties)."""

from __future__ import annotations

import copy
import math
from pathlib import Path
from typing import Any

import ezdxf
import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.unit
import numpy as np
import pytest

from pagonis_bim.koufomata.symvola import (
    PACHI,
    epikyrosi,
    exagogi,
    grapse,
    leptomereia,
    pachos_fyllou_sxediou,
    svg_bytes,
)


def _rel(f: Any, el: Any, p: Any) -> None:
    f.createIfcRelDefinesByProperties(
        GlobalId=ifcopenshell.guid.new(), RelatedObjects=[el], RelatingPropertyDefinition=p
    )


def _porta(f: Any, onoma: str, op: str | None, x: float, platos: float = 900.0, **idiotites: Any) -> Any:
    e = ifcopenshell.api.root.create_entity(f, ifc_class="IfcDoor", name=onoma)
    e.Tag, e.OverallWidth, e.OverallHeight, e.OperationType = onoma, platos, 2100.0, op
    m = np.eye(4)
    m[0, 3] = x
    ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=m)
    if idiotites.get("lining", True):
        _rel(
            f,
            e,
            f.createIfcDoorLiningProperties(
                GlobalId=ifcopenshell.guid.new(),
                LiningDepth=200.0,
                LiningThickness=50.0,
                LiningToPanelOffsetX=50.0,
                CasingThickness=70.0,
                CasingDepth=10.0,
            ),
        )
    for depth, width in idiotites.get("panels", [(40.0, 1.0)]):
        _rel(f, e, f.createIfcDoorPanelProperties(GlobalId=ifcopenshell.guid.new(), PanelDepth=depth, PanelWidth=width))
    return e


def ftiaxe(diadromi: Path) -> Path:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="SY")
    ifcopenshell.api.unit.assign_unit(f)  # χιλιοστά
    _porta(f, "Π1", "SINGLE_SWING_LEFT", 0.0)
    _porta(f, "Π2", "SINGLE_SWING_RIGHT", 2.0, panels=[(50.0, 1.0)])
    _porta(f, "Π3", "DOUBLE_DOOR_SINGLE_SWING", 4.0, platos=1500.0, panels=[(45.0, 0.5), (45.0, 0.5)])
    _porta(f, "Π4", "SLIDING_TO_LEFT", 7.0)
    _porta(f, "Π5", "SINGLE_SWING_LEFT", 9.0, lining=False, panels=[])
    _porta(f, "Π6", "DOUBLE_SWING_LEFT", 11.0)
    f.write(str(diadromi))
    return diadromi


@pytest.fixture
def ifc(tmp_path: Path) -> Path:
    return ftiaxe(tmp_path / "s.ifc")


def _ana(a: Any) -> dict[str, dict[str, Any]]:
    return {s["kodikos"]: s for s in a.dedomena["symvola"]}


def _eidi(s: dict[str, Any]) -> list[str]:
    return sorted(g["eidos"] for g in s["grammes"])


def test_leptomereia_ana_klimaka() -> None:
    assert [leptomereia(k) for k in (20, 50, 100, 200)] == ["leptomeres", "leptomeres", "meso", "aplo"]
    with pytest.raises(ValueError, match="1:75"):
        leptomereia(75)


def test_leptomeres_kasa_pervazia_fyllo_pachos(ifc: Path) -> None:
    s = _ana(exagogi(ifc, 50))
    assert _eidi(s["Π1"]) == ["anoigma"] * 2 + ["fyllo"] + ["kasa"] * 2 + ["pervazi"] * 4 + ["toxo"]
    for k in ("Π1", "Π2", "Π3"):  # κριτήριο 4: πάχος φύλλου = PanelDepth ±1 χλστ.
        assert pachos_fyllou_sxediou(s[k]) == pytest.approx(s[k]["pachos_fyllou_m"], abs=0.001)
    assert s["Π2"]["pachos_fyllou_m"] == 0.05


def test_meso_fyllo_apli_grammi(ifc: Path) -> None:
    s = _ana(exagogi(ifc, 100))
    assert _eidi(s["Π1"]) == ["anoigma", "anoigma", "fyllo", "toxo"]
    fyllo = next(g for g in s["Π1"]["grammes"] if g["eidos"] == "fyllo")
    assert not fyllo["kleisti"] and len(fyllo["simeia"]) == 2
    assert pachos_fyllou_sxediou(s["Π1"]) is None


def test_aplo_mono_anoigma_kai_toxo(ifc: Path) -> None:
    s = _ana(exagogi(ifc, 200))
    assert _eidi(s["Π1"]) == ["anoigma", "anoigma", "toxo"]


def test_toxo_panta_lepto(ifc: Path) -> None:
    for k in PACHI:
        for s in exagogi(ifc, k).dedomena["symvola"]:
            for g in s["grammes"]:
                assert g["pachos"] == (min(PACHI[k].values()) if g["eidos"] == "toxo" else max(PACHI[k].values()))


def test_fora_aristera_dexia_kai_aktina(ifc: Path) -> None:
    s = _ana(exagogi(ifc, 100))
    toxo_l = next(g for g in s["Π1"]["grammes"] if g["eidos"] == "toxo")["simeia"]
    toxo_r = next(g for g in s["Π2"]["grammes"] if g["eidos"] == "toxo")["simeia"]
    # Π1: μεντεσές αριστερά στο x=0,05· Π2 (x=2): μεντεσές δεξιά στο 2,85· ανοίγει προς +y (y=0,2)
    assert toxo_l[-1] == pytest.approx([0.05, 0.2 + 0.8], abs=1e-4)
    assert toxo_r[-1] == pytest.approx([2.85, 1.0], abs=1e-4)
    assert all(math.hypot(x - 0.05, y - 0.2) == pytest.approx(0.8, abs=1e-4) for x, y in toxo_l)


def test_difylli_kai_diplis_foras(ifc: Path) -> None:
    s = _ana(exagogi(ifc, 50))
    assert _eidi(s["Π3"]).count("fyllo") == 2 and _eidi(s["Π3"]).count("toxo") == 2
    assert _eidi(s["Π6"]).count("toxo") == 2  # δύο φορές: τόξο και από τις δύο πλευρές του τοίχου
    ys = [p[1] for g in s["Π6"]["grammes"] if g["eidos"] == "toxo" for p in g["simeia"]]
    assert min(ys) < 0 < max(ys)


def test_anafores_gia_ta_kena(ifc: Path) -> None:
    a = exagogi(ifc, 50)
    s = _ana(a)
    gid4, gid5 = s["Π4"]["global_id"], s["Π5"]["global_id"]
    assert _eidi(s["Π4"]) == ["anoigma"] * 2 + ["kasa"] * 2 + ["pervazi"] * 4
    assert (
        f"SYMVOLO-AGNOSTO {gid4}: OperationType SLIDING_TO_LEFT (μόνο οι παρειές του ανοίγματος)"
        in a.dedomena["anafores"]
    )
    anafores5 = [x for x in a.dedomena["anafores"] if gid5 in x]
    assert any("LiningDepth" in x for x in anafores5)
    assert any("LiningThickness" in x for x in anafores5)
    assert any("PanelDepth" in x for x in anafores5)
    assert _eidi(s["Π5"]) == ["anoigma", "anoigma", "fyllo", "toxo"]  # φύλλο απλή γραμμή, ποτέ εικασία πάχους


def test_xoris_platos_kai_xoris_portes(tmp_path: Path) -> None:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="SY")
    ifcopenshell.api.unit.assign_unit(f)
    keno = tmp_path / "keno.ifc"
    f.write(str(keno))
    assert exagogi(keno).dedomena["anafores"] == ["SYMVOLO-XORIS: το IFC δεν έχει IfcDoor"]
    e = ifcopenshell.api.root.create_entity(f, ifc_class="IfcDoor", name="X")
    f.write(str(keno))
    a = exagogi(keno)
    assert a.dedomena["symvola"] == []
    assert a.dedomena["anafores"] == [f"SYMVOLO-LEIPEI {e.GlobalId}: OverallWidth (καμία γεωμετρία συμβόλου)"]
    e.OverallWidth = 800.0
    f.write(str(keno))
    assert any("ObjectPlacement" in x for x in exagogi(keno).dedomena["anafores"])
    with pytest.raises(FileNotFoundError):
        exagogi(tmp_path / "den.ifc")


def test_sxhma_kai_metallaxeis(ifc: Path) -> None:
    a = exagogi(ifc, 50, anatheorisi="r1")
    assert epikyrosi(a.dedomena) == []
    for allagi in (
        lambda d: d.update(klimaka=75),
        lambda d: d.update(leptomereia="fine"),
        lambda d: d["symvola"][0]["grammes"][0].update(eidos="kati"),
        lambda d: d["symvola"][0]["grammes"][0].update(simeia=[[0.0, 0.0]]),
        lambda d: d["symvola"][0].update(global_id="x"),
        lambda d: d["pigi_ifc"].update(sha256="abc"),
        lambda d: d.update(peritto=1),
    ):
        d = copy.deepcopy(a.dedomena)
        allagi(d)
        assert epikyrosi(d), allagi


def test_ntetermin_svg_dxf_grapse(ifc: Path, tmp_path: Path) -> None:
    a, b = exagogi(ifc, 50), exagogi(ifc, 50)
    assert a.periexomeno == b.periexomeno and svg_bytes(a) == svg_bytes(b)
    arxeia1 = grapse(a, tmp_path / "o1")
    arxeia2 = grapse(b, tmp_path / "o2")
    assert [p.name for p in arxeia1] == [
        "symvola_1-50.json",
        "symvola_1-50.svg",
        "symvola_1-50.dxf",
        "symvola_1-50.json.sha256",
    ]
    assert [p.read_bytes() for p in arxeia1] == [p.read_bytes() for p in arxeia2]
    doc = ezdxf.readfile(str(arxeia1[2]))
    layers = {e.dxf.layer for e in doc.modelspace()}
    assert layers == {"A-DOOR", "A-DOOR-SWNG"}
    assert doc.layers.get("A-DOOR-SWNG").dxf.lineweight < doc.layers.get("A-DOOR").dxf.lineweight
    assert 'class="toxo"' in svg_bytes(a).decode("utf-8")
    with pytest.raises(ValueError, match="public"):
        grapse(a, tmp_path / "public" / "x")
