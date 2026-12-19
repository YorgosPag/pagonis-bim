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
from pagonis_bim.fotistika import ARXEIO, csv_bytes, epikyrosi, exagogi, grapse, md_bytes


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
        {"orofos": "01", "typos": "—", "plithos": 1, "isxys_w": 0.0, "xoris_isxy": 1},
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
    assert [p.name for p in grammena] == [ARXEIO, "fotistika.csv", "fotistika.md", f"{ARXEIO}.sha256"]
    assert json.loads(grammena[0].read_text(encoding="utf-8")) == a.dedomena
    with pytest.raises(ValueError, match="public"):
        grapse(a, tmp_path / "public")


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    p = ftiaxe(tmp_path)
    assert main(["fotistika", str(p), str(tmp_path / "ex")]) == 0
    assert "φωτιστικά 4" in capsys.readouterr().out
    assert main(["fotistika", str(tmp_path / "den.ifc"), str(tmp_path / "ex")]) == 2
