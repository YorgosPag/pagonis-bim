"""ΦΩΤ-02: πίνακας φωτιστικών από συνθετικό IFC (τύπος με Pset και πηγή φωτός, υπερίσχυση στοιχείου, κενά)."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.type
import ifcopenshell.api.unit
import pytest

from pagonis_bim.cli import main
from pagonis_bim.fotistika import ARXEIO, csv_bytes, epikyrosi, exagogi, grapse, html_bytes, md_bytes


def _pigi(f: Any, roi: float, kelvin: float) -> Any:
    thesi = f.create_entity(
        "IfcAxis2Placement3D", Location=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
    )
    return f.create_entity(
        "IfcLightSourceGoniometric",
        LightColour=f.create_entity("IfcColourRgb", Red=1.0, Green=1.0, Blue=1.0),
        Position=thesi,
        ColourTemperature=kelvin,
        LuminousFlux=roi,
        LightEmissionSource="LIGHTEMITTINGDIODE",
        LightDistributionDataSource=f.create_entity("IfcDocumentReference", Location="xoneyto.ldt"),
    )


def ftiaxe(diadromi: Path, *, me_fotistika: bool = True) -> Path:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="FOT")
    ifcopenshell.api.unit.assign_unit(f)
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
    orofos.Elevation = 3000.0
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)
    exostis = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSpace", name="Ε1")
    exostis.LongName = "Εξώστης Α1"
    ifcopenshell.api.aggregate.assign_object(f, products=[exostis], relating_object=orofos)

    if me_fotistika:
        typos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcLightFixtureType", name="=ΧΩΝΕΥΤΟ-LED")
        for onoma, idiotites in (
            ("Pset_LightFixtureTypeCommon", {"TotalWattage": 12.0, "NumberOfSources": 1}),
            ("Pset_ElectricalDeviceCommon", {"IP_Code": "IP65", "IK_Code": "IK08"}),
        ):
            ps = ifcopenshell.api.pset.add_pset(f, product=typos, name=onoma)
            ifcopenshell.api.pset.edit_pset(f, pset=ps, properties=idiotites)
        rep = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=model,
            RepresentationIdentifier="Lighting",
            RepresentationType="LightSource",
            Items=[_pigi(f, 900.0, 3000.0)],
        )
        typos.RepresentationMaps = [
            f.create_entity(
                "IfcRepresentationMap",
                MappingOrigin=f.create_entity(
                    "IfcAxis2Placement3D", Location=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
                ),
                MappedRepresentation=rep,
            )
        ]
        fot = []
        for i in (1, 2, 3):
            e = ifcopenshell.api.root.create_entity(f, ifc_class="IfcLightFixture", name=f"Φ{i}")
            e.Tag = f"Φ-0{i}"
            ifcopenshell.api.type.assign_type(f, related_objects=[e], relating_type=typos)
            ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=exostis)
            fot.append(e)
        # το στοιχείο υπερισχύει του τύπου
        ps = ifcopenshell.api.pset.add_pset(f, product=fot[2], name="Pset_LightFixtureTypeCommon")
        ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"TotalWattage": 15.0})
        # φωτιστικό χωρίς τύπο και χωρίς τίποτα, με δύο πηγές διαφορετικής θερμοκρασίας
        gymno = ifcopenshell.api.root.create_entity(f, ifc_class="IfcLightFixture", name="Φ-ΓΥΜΝΟ")
        ifcopenshell.api.spatial.assign_container(f, products=[gymno], relating_structure=orofos)
        gymno.Representation = f.create_entity(
            "IfcProductDefinitionShape",
            Representations=[
                f.create_entity(
                    "IfcShapeRepresentation",
                    ContextOfItems=model,
                    RepresentationIdentifier="Lighting",
                    RepresentationType="LightSource",
                    Items=[_pigi(f, 400.0, 3000.0), _pigi(f, 400.0, 4000.0)],
                )
            ],
        )
    p = diadromi / "fotistika.ifc"
    f.write(str(p))
    return p


def test_pinakas(tmp_path: Path) -> None:
    d = exagogi(ftiaxe(tmp_path), "P04").dedomena
    assert epikyrosi(d) == []
    g = {x["kodikos"]: x for x in d["fotistika"]}
    assert set(g) == {"Φ-01", "Φ-02", "Φ-03", "Φ-ΓΥΜΝΟ"}
    assert g["Φ-01"] | {"global_id": ""} == {
        "global_id": "",
        "kodikos": "Φ-01",
        "typos": "=ΧΩΝΕΥΤΟ-LED",
        "orofos": "01",
        "xoros": "Εξώστης Α1",
        "isxys_w": 12.0,
        "lamptires": 1,
        "roi_lm": 900.0,
        "thermokrasia_k": 3000.0,
        "ip": "IP65",
        "ik": "IK08",
    }
    assert g["Φ-03"]["isxys_w"] == 15.0
    assert g["Φ-ΓΥΜΝΟ"]["roi_lm"] == 800.0 and g["Φ-ΓΥΜΝΟ"]["thermokrasia_k"] is None
    assert g["Φ-ΓΥΜΝΟ"]["xoros"] is None and g["Φ-ΓΥΜΝΟ"]["orofos"] == "01"
    assert d["synopsi"] == [
        {"orofos": "01", "typos": "=ΧΩΝΕΥΤΟ-LED", "plithos": 3, "isxys_w": 39.0, "xoris_isxy": 0},
        {"orofos": "01", "typos": "—", "plithos": 1, "isxys_w": None, "xoris_isxy": 1},
    ]
    gid = g["Φ-ΓΥΜΝΟ"]["global_id"]
    assert f"FOT-LEIPEI {gid}: κενά πεδία isxys_w, ip" in d["anafores"]
    assert any(a.startswith(f"FOT-THERMOKRASIA {gid}") for a in d["anafores"])


def test_idio_ifc_idia_bytes(tmp_path: Path) -> None:
    p = ftiaxe(tmp_path)
    assert exagogi(p).periexomeno == exagogi(p).periexomeno


def test_xoris_fotistika(tmp_path: Path) -> None:
    d = exagogi(ftiaxe(tmp_path, me_fotistika=False)).dedomena
    assert d["fotistika"] == [] and d["synopsi"] == []
    assert d["anafores"] == ["FOT-XORIS: το IFC δεν έχει IfcLightFixture"]


def test_csv_md_grapse(tmp_path: Path) -> None:
    a = exagogi(ftiaxe(tmp_path), "P04")
    c = csv_bytes(a)
    assert c.startswith(b"\xef\xbb\xbf")
    grammes = list(csv.reader(io.StringIO(c[3:].decode("utf-8"))))
    assert grammes[0][0] == "kodikos" and len(grammes) == 5
    assert any(r[1] == "'=ΧΩΝΕΥΤΟ-LED" for r in grammes[1:])  # OWASP CSV injection
    md = md_bytes(a).decode("utf-8")
    assert "| 01 | =ΧΩΝΕΥΤΟ-LED | 3 | 39 | 0 |" in md and "αναθεώρηση P04" in md
    grammena = grapse(a, tmp_path / "ex")
    assert [p.name for p in grammena] == [
        ARXEIO,
        "fotistika.csv",
        "fotistika.md",
        "fotistika.html",
        f"{ARXEIO}.sha256",
    ]
    assert json.loads(grammena[0].read_text(encoding="utf-8")) == a.dedomena
    with pytest.raises(ValueError, match="public"):
        grapse(a, tmp_path / "public")


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    p = ftiaxe(tmp_path)
    assert main(["fotistika", str(p), str(tmp_path / "ex")]) == 0
    assert "φωτιστικά 4" in capsys.readouterr().out
    assert main(["fotistika", str(tmp_path / "den.ifc"), str(tmp_path / "ex")]) == 2


def _ftiaxe_kw(diadromi: Path) -> Path:
    """Ίδιο IFC, αλλά με μονάδα ισχύος kW (#116)."""
    p = ftiaxe(diadromi)
    f = ifcopenshell.open(str(p))
    monades = f.by_type("IfcUnitAssignment")[0]
    kw = f.create_entity("IfcSIUnit", UnitType="POWERUNIT", Prefix="KILO", Name="WATT")
    monades.Units = [*monades.Units, kw]
    for ps in f.by_type("IfcPropertySet"):
        for pr in ps.HasProperties:
            if pr.Name == "TotalWattage":
                pr.NominalValue = f.create_entity("IfcPowerMeasure", pr.NominalValue.wrappedValue / 1000.0)
    p2 = diadromi / "fotistika_kw.ifc"
    f.write(str(p2))
    return p2


def test_isxys_se_kw_metatrepetai_se_w(tmp_path: Path) -> None:
    w = {g["kodikos"]: g["isxys_w"] for g in exagogi(ftiaxe(tmp_path)).dedomena["fotistika"]}
    kw = {g["kodikos"]: g["isxys_w"] for g in exagogi(_ftiaxe_kw(tmp_path)).dedomena["fotistika"]}
    assert kw == w
    assert kw["Φ-01"] == pytest.approx(12.0)


def test_omada_xoris_isxy_den_deixnei_miden(tmp_path: Path) -> None:
    f = ifcopenshell.open(str(ftiaxe(tmp_path)))
    for ps in list(f.by_type("IfcPropertySet")):
        if ps.Name == "Pset_LightFixtureTypeCommon":
            for pr in list(ps.HasProperties):
                if pr.Name == "TotalWattage":
                    pr.NominalValue = None
    p = tmp_path / "xoris_isxy.ifc"
    f.write(str(p))
    a = exagogi(p)
    assert all(o["isxys_w"] is None for o in a.dedomena["synopsi"])
    assert "0 W" not in md_bytes(a).decode("utf-8")
    assert epikyrosi(a.dedomena) == []


def test_pigi_apo_typo_me_mapped_item_sto_stoixeio(tmp_path: Path) -> None:
    """Το στοιχείο έχει IfcMappedItem· η πηγή φωτός βρίσκεται μόνο στα RepresentationMaps του τύπου."""
    f = ifcopenshell.open(str(ftiaxe(tmp_path)))
    typos = f.by_type("IfcLightFixtureType")[0]
    rm = typos.RepresentationMaps[0]
    e = next(x for x in f.by_type("IfcLightFixture") if x.Tag == "Φ-01")
    mi = f.create_entity(
        "IfcMappedItem",
        MappingSource=rm,
        MappingTarget=f.create_entity(
            "IfcCartesianTransformationOperator3D",
            LocalOrigin=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0)),
        ),
    )
    e.Representation = f.create_entity(
        "IfcProductDefinitionShape",
        Representations=[
            f.create_entity(
                "IfcShapeRepresentation",
                ContextOfItems=rm.MappedRepresentation.ContextOfItems,
                RepresentationIdentifier="Body",
                RepresentationType="MappedRepresentation",
                Items=[mi],
            )
        ],
    )
    p = tmp_path / "mapped.ifc"
    f.write(str(p))
    g = next(x for x in exagogi(p).dedomena["fotistika"] if x["kodikos"] == "Φ-01")
    assert g["roi_lm"] == 900.0
    assert g["thermokrasia_k"] == 3000.0


def test_xoris_pigi_fotos_leipei_roi(tmp_path: Path) -> None:
    """#120: τη ροή δεν την ελέγχει το IDS (D08)· φωτιστικό χωρίς IfcLightSourceGoniometric βγάζει FOT-LEIPEI roi_lm."""
    f = ifcopenshell.open(str(ftiaxe(tmp_path)))
    typos = f.by_type("IfcLightFixtureType")[0]
    typos.RepresentationMaps = None
    p = tmp_path / "xoris_pigi.ifc"
    f.write(str(p))
    d = exagogi(p).dedomena
    g = next(x for x in d["fotistika"] if x["kodikos"] == "Φ-01")
    assert g["roi_lm"] is None and g["thermokrasia_k"] is None and g["isxys_w"] == 12.0
    assert f"FOT-LEIPEI {g['global_id']}: κενά πεδία roi_lm" in d["anafores"]


def test_xoros_apo_referenced_in_structures(tmp_path: Path) -> None:
    """#117: φωτιστικό στον όροφο, με αναφορά (IfcRelReferencedInSpatialStructure) στον εξώστη: ο χώρος βρίσκεται."""
    f = ifcopenshell.open(str(ftiaxe(tmp_path)))
    exostis = f.by_type("IfcSpace")[0]
    e = next(x for x in f.by_type("IfcLightFixture") if x.Name == "Φ-ΓΥΜΝΟ")
    assert not e.ReferencedInStructures and e.ContainedInStructure[0].RelatingStructure.is_a("IfcBuildingStorey")
    ifcopenshell.api.spatial.reference_structure(f, products=[e], relating_structure=exostis)
    p = tmp_path / "anafora.ifc"
    f.write(str(p))
    g = next(x for x in exagogi(p).dedomena["fotistika"] if x["kodikos"] == "Φ-ΓΥΜΝΟ")
    assert g["xoros"] == "Εξώστης Α1" and g["orofos"] == "01"


def test_html_gia_pdf(tmp_path: Path) -> None:
    """#116 / #109: σελίδα εκτύπωσης A4 οριζόντια, ένας πίνακας ανά όροφο, χωρίς νέα εξάρτηση."""
    p = ftiaxe(tmp_path)
    a = exagogi(p, "P04")
    h = html_bytes(a).decode("utf-8")
    assert h.startswith("<!DOCTYPE html>") and '<meta charset="utf-8">' in h
    assert "size: A4 landscape" in h and "αναθεώρηση P04" in h and a.dedomena["pigi_ifc"]["sha256"] in h
    assert h.count('<section class="orofos">') == 1 and "Όροφος 01" in h
    assert "&#x27;" not in h and "<td>=ΧΩΝΕΥΤΟ-LED</td>" in h  # HTML escape, όχι CSV
    assert '<td class="n">39</td>' in h and '<td>—</td><td class="n">1</td>' in h  # σύνοψη, ομάδα χωρίς ισχύ
    assert "FOT-LEIPEI" in h and "<th>Ροή (lm)</th>" in h and h.count("<th>") == 5 + 11
    assert html_bytes(exagogi(p, "P04")) == html_bytes(a)


def test_html_escape(tmp_path: Path) -> None:
    f = ifcopenshell.open(str(ftiaxe(tmp_path)))
    e = next(x for x in f.by_type("IfcLightFixture") if x.Tag == "Φ-01")
    e.Tag = "<b>Φ&1</b>"
    p = tmp_path / "escape.ifc"
    f.write(str(p))
    h = html_bytes(exagogi(p)).decode("utf-8")
    assert "<b>Φ&1</b>" not in h and "&lt;b&gt;Φ&amp;1&lt;/b&gt;" in h
