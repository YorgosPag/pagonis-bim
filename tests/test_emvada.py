"""ΕΜΒ-01: εμβαδά από συνθετικό IFC με δύο χώρους και γνωστά εμβαδά (κανένα αρχείο μοντέλου στο git)."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.group
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.unit
import pytest

from pagonis_bim.cli import main
from pagonis_bim.emvada import ARXEIO, epikyrosi, exagogi, grapse, sxhma


def ftiaxe(diadromi: Path) -> Path:
    """Όροφος «01»: χώρος Χ1 (4 × 5 = 20,00 μ² από γεωμετρία), χώρος Χ2 (NetFloorArea 12,34 στο μοντέλο, χωρίς
    γεωμετρία), χώρος Χ3 (τίποτα)· Χ1 και Χ2 στο ακίνητο «Α1»· Χ1 και Χ3 και στην πυροζώνη «ΠΥΡ-0»."""
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="EM")
    ifcopenshell.api.unit.assign_unit(f)
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    ctx = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    oikopedo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSite", name="O")
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
    ifcopenshell.api.aggregate.assign_object(f, products=[oikopedo], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=oikopedo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)

    x1 = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSpace", name="Χ1")
    x1.LongName = "Σαλόνι"
    x2 = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSpace", name="Χ2")
    x3 = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSpace", name="Χ3")
    rep = ifcopenshell.api.geometry.add_wall_representation(f, context=ctx, length=4.0, height=3.0, thickness=5.0)
    ifcopenshell.api.geometry.assign_representation(f, product=x1, representation=rep)
    ifcopenshell.api.geometry.edit_object_placement(f, product=x1)
    q = ifcopenshell.api.pset.add_qto(f, product=x2, name="Qto_SpaceBaseQuantities")
    ifcopenshell.api.pset.edit_qto(f, qto=q, properties={"NetFloorArea": 12.34})
    ifcopenshell.api.aggregate.assign_object(f, products=[x1, x2, x3], relating_object=orofos)
    z = ifcopenshell.api.root.create_entity(f, ifc_class="IfcZone", name="Α1")
    z.ObjectType = "AKINITO"
    ifcopenshell.api.group.assign_group(f, products=[x1, x2], group=z)
    pyrozoni = ifcopenshell.api.root.create_entity(f, ifc_class="IfcZone", name="ΠΥΡ-0")  # πριν από το «Α1» αλφαβητικά
    pyrozoni.ObjectType = "FIRESAFETY"
    ifcopenshell.api.group.assign_group(f, products=[x1, x3], group=pyrozoni)
    f.write(str(diadromi))
    return diadromi


def _xoros(res: Any, onoma: str) -> dict[str, Any]:
    return next(x for x in res.dedomena["xoroi"] if x["onoma"] == onoma)


def _timi(x: dict[str, Any], orismos: str) -> dict[str, Any]:
    return next(t for t in x["emvada"] if t["orismos"] == orismos)


def test_katharo_apo_geometria_kai_apo_qto(tmp_path: Path) -> None:
    res = exagogi(ftiaxe(tmp_path / "a.ifc"))
    k1 = _timi(_xoros(res, "Χ1"), "katharo_xorou_din277")
    assert k1["timi_m2"] == pytest.approx(20.0, abs=0.01) and k1["pigi"] == "ypologismos"
    k2 = _timi(_xoros(res, "Χ2"), "katharo_xorou_din277")
    assert k2 == {
        "orismos": "katharo_xorou_din277",
        "timi_m2": 12.34,
        "pigi": "qto",
        "methodos": "Qto_SpaceBaseQuantities.NetFloorArea",
    }
    k3 = _timi(_xoros(res, "Χ3"), "katharo_xorou_din277")
    assert k3["timi_m2"] is None and k3["pigi"] == "leipei"


def test_kathe_timi_exei_orismo_kai_oi_alloi_den_ypologizontai(tmp_path: Path) -> None:
    res = exagogi(ftiaxe(tmp_path / "a.ifc"))
    for x in res.dedomena["xoroi"]:
        assert [t["orismos"] for t in x["emvada"]] == ["nok_domisi", "emporiko_k083", "katharo_xorou_din277"]
        assert _timi(x, "nok_domisi")["timi_m2"] is None and _timi(x, "emporiko_k083")["timi_m2"] is None
    assert any(a.startswith("EMVADA-EMPORIKO-LEIPEI") for a in res.dedomena["anafores"])


def test_ana_akinito_athroisma_kai_xoris_akinito(tmp_path: Path) -> None:
    res = exagogi(ftiaxe(tmp_path / "a.ifc"))
    ak = {a["akinito"]: a for a in res.dedomena["ana_akinito"]}
    assert set(ak) == {"Α1", None}
    din = next(e for e in ak["Α1"]["emvada"] if e["orismos"] == "katharo_xorou_din277")
    assert din["synolo_m2"] == pytest.approx(32.34, abs=0.01) and din["xoroi_xoris_timi"] == 0
    assert ak[None]["xoroi"] == 1 and ak[None]["emvada"][2]["xoroi_xoris_timi"] == 1


def test_pyrozoni_den_einai_akinito(tmp_path: Path) -> None:
    res = exagogi(ftiaxe(tmp_path / "a.ifc"))
    assert _xoros(res, "Χ1")["akinito"] == "Α1" and _xoros(res, "Χ3")["akinito"] is None
    assert not any(a.startswith("EMVADA-AKINITO") for a in res.dedomena["anafores"])


def test_akinito_diplo_kai_xoris_simansi(tmp_path: Path) -> None:
    ifc = ftiaxe(tmp_path / "a.ifc")
    f = ifcopenshell.open(str(ifc))
    x1 = next(x for x in f.by_type("IfcSpace") if x.Name == "Χ1")
    z2 = ifcopenshell.api.root.create_entity(f, ifc_class="IfcZone", name="Α2")
    z2.LongName = " akinito "
    ifcopenshell.api.group.assign_group(f, products=[x1], group=z2)
    f.write(str(ifc))
    res = exagogi(ifc)
    assert _xoros(res, "Χ1")["akinito"] == "Α1"
    assert f"EMVADA-AKINITO-DIPLO {x1.GlobalId}: ο χώρος ανήκει σε 2 ακίνητα (Α1, Α2)" in res.dedomena["anafores"]
    for z in f.by_type("IfcZone"):
        z.ObjectType = z.LongName = None
    f.write(str(ifc))
    res = exagogi(ifc)
    assert all(x["akinito"] is None for x in res.dedomena["xoroi"])
    assert any(a.startswith("EMVADA-AKINITO-XORIS-SIMANSI: 3 IfcZone") for a in res.dedomena["anafores"])


def test_orofos_kai_perigrafi(tmp_path: Path) -> None:
    x = _xoros(exagogi(ftiaxe(tmp_path / "a.ifc")), "Χ1")
    assert x["orofos"] == "01" and x["perigrafi"] == "Σαλόνι" and x["akinito"] == "Α1"


def test_ntetermpinismos_kai_sha256(tmp_path: Path) -> None:
    ifc = ftiaxe(tmp_path / "a.ifc")
    a, b = exagogi(ifc), exagogi(ifc)
    assert a.periexomeno == b.periexomeno
    arxeia = grapse(a, tmp_path / "ex")
    assert arxeia[0].name == ARXEIO
    assert arxeia[1].read_text(encoding="ascii").split()[0] == a.sha256
    assert epikyrosi(json.loads(arxeia[0].read_text(encoding="utf-8"))) == []


def test_mutaseis_sxhmatos(tmp_path: Path) -> None:
    d = exagogi(ftiaxe(tmp_path / "a.ifc")).dedomena
    kakos = copy.deepcopy(d)
    kakos["xoroi"][0]["emvada"][0]["orismos"] = "allo"
    assert epikyrosi(kakos)
    kakos = copy.deepcopy(d)
    kakos["xoroi"][0]["emvada"].pop()
    assert epikyrosi(kakos)
    kakos = copy.deepcopy(d)
    kakos["ekdosi_orismon"] = "1"
    assert epikyrosi(kakos)
    assert sxhma()["$defs"]["orismos"]["enum"] == ["nok_domisi", "emporiko_k083", "katharo_xorou_din277"]


def test_xoris_xorous_anafora(tmp_path: Path) -> None:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="K")
    f.write(str(tmp_path / "k.ifc"))
    res = exagogi(tmp_path / "k.ifc")
    assert res.dedomena["xoroi"] == [] and res.dedomena["anafores"][0].startswith("EMVADA-XOROI-LEIPOUN")


def test_apousia_arxeiou_kai_public(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        exagogi(tmp_path / "den_yparxei.ifc")
    res = exagogi(ftiaxe(tmp_path / "a.ifc"))
    with pytest.raises(ValueError, match="public"):
        grapse(res, tmp_path / "public" / "x")


def test_cli_emvada(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = ftiaxe(tmp_path / "a.ifc")
    assert main(["emvada", str(ifc), str(tmp_path / "ex")]) == 0
    assert "katharo_xorou_din277" in capsys.readouterr().out
    assert main(["emvada", str(tmp_path / "den.ifc"), str(tmp_path / "ex2")]) == 2


def test_zoni_idioktisias_elliniko_akinito() -> None:
    from types import SimpleNamespace

    from pagonis_bim.emvada.exagogi import zoni_idioktisias

    for t in ("ΑΚΙΝΗΤΟ", "Ακίνητο", " ακινητο ", "AKINITO", "akinito"):
        assert zoni_idioktisias(SimpleNamespace(ObjectType=t, LongName=None))
    assert not zoni_idioktisias(SimpleNamespace(ObjectType="ΑΚΙΝΗΤΑ", LongName="Χώρος"))


def test_domatia_den_metroun(tmp_path: Path) -> None:
    """ΔΩΜ-02: τα δωμάτια (IfcSpace «ΔΩΜΑΤΙΟ») δεν είναι ακίνητα· τα εμβαδά τα αγνοούν."""
    a = ftiaxe(tmp_path / "a.ifc")
    f = ifcopenshell.open(str(a))
    d = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSpace", name="Α1-01")
    d.ObjectType = "ΔΩΜΑΤΙΟ"
    q = ifcopenshell.api.pset.add_qto(f, product=d, name="Qto_SpaceBaseQuantities")
    ifcopenshell.api.pset.edit_qto(f, qto=q, properties={"NetFloorArea": 99.0})
    b = tmp_path / "b.ifc"
    f.write(str(b))
    assert sorted(x["onoma"] for x in exagogi(b).dedomena["xoroi"]) == ["Χ1", "Χ2", "Χ3"]
