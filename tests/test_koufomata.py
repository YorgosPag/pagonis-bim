"""ΣΧΕ-02: πίνακας κουφωμάτων από συνθετικό IFC (πόρτα, παράθυρο δύο φύλλων, μπαλκονόπορτα, κούφωμα χωρίς ιδιότητες)."""

from __future__ import annotations

import copy
import csv
import io
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.koufomata import ARXEIO, csv_bytes, dxf_bytes, epikyrosi, exagogi, grapse, svg_bytes, sxhma


def ftiaxe(diadromi: Path) -> Path:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="KO")
    ifcopenshell.api.unit.assign_unit(f)  # μήκος σε mm
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
    orofos.Elevation = 3000.0
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)

    def koufoma(klasi: str, onoma: str, platos: float, ypsos: float, z: float, **ipoloipa: Any) -> Any:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
        e.OverallWidth, e.OverallHeight = platos, ypsos
        for k, v in ipoloipa.items():
            setattr(e, k, v)
        m = np.eye(4)
        m[2, 3] = z  # μέτρα (το API μετατρέπει στις μονάδες του αρχείου)
        ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=m)
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
        return e

    p = koufoma("IfcDoor", "Π1", 900.0, 2100.0, 3.0, Tag="Π1", OperationType="SINGLE_SWING_LEFT")
    pf = f.createIfcDoorPanelProperties(Name="φύλλο", PanelDepth=40.0)
    f.createIfcRelDefinesByProperties(
        GlobalId=ifcopenshell.guid.new(), RelatedObjects=[p], RelatingPropertyDefinition=pf
    )
    w = koufoma("IfcWindow", "Θ1", 1500.0, 1200.0, 3.9, Tag="Θ1", PartitioningType="DOUBLE_PANEL_VERTICAL")
    for i in range(2):
        f.createIfcRelDefinesByProperties(
            GlobalId=ifcopenshell.guid.new(),
            RelatedObjects=[w],
            RelatingPropertyDefinition=f.createIfcWindowPanelProperties(Name=f"φύλλο{i}"),
        )
    ifcopenshell.api.material.assign_material(
        f, products=[w], type="IfcMaterial", material=ifcopenshell.api.material.add_material(f, name="Αλουμίνιο")
    )
    koufoma("IfcDoor", "ΜΠ1", 1200.0, 2300.0, 3.0, Tag="ΜΠ1", OperationType="DOUBLE_DOOR_SINGLE_SWING")
    koufoma("IfcWindow", "Χ", 0.0, 0.0, 0.0).OverallWidth = None
    arxeio = diadromi / "k.ifc"
    f.write(str(arxeio))
    return arxeio


@pytest.fixture
def ifc(tmp_path: Path) -> Path:
    return ftiaxe(tmp_path)


def test_stiles_kai_timis(ifc: Path) -> None:
    d = {g["kodikos"]: g for g in exagogi(ifc).dedomena["koufomata"]}
    p = d["Π1"]
    assert (p["platos_m"], p["ypsos_m"]) == (0.9, 2.1)
    assert (p["podia_m"], p["prekoi_m"]) == (0.0, 2.1)  # από τη στάθμη του ορόφου (3000 mm)
    assert (p["operation_type"], p["fora"], p["fylla"]) == ("SINGLE_SWING_LEFT", "aristera", 1)
    w = d["Θ1"]
    assert (w["podia_m"], w["fylla"], w["yliko_plaisiou"], w["orofos"]) == (0.9, 2, "Αλουμίνιο", "01")


def test_kouf_xoris_idiotites_kena_kai_anafora(ifc: Path) -> None:
    a = exagogi(ifc)
    x = next(g for g in a.dedomena["koufomata"] if g["kodikos"] == "Χ")
    assert x["platos_m"] is None and x["operation_type"] is None and x["fora"] is None
    assert any(s.startswith(f"KOUFOMA-LEIPEI {x['global_id']}: κενά πεδία") for s in a.dedomena["anafores"])


def test_ntetermin_kai_sxhma(ifc: Path) -> None:
    a, b = exagogi(ifc), exagogi(ifc)
    assert a.periexomeno == b.periexomeno and not epikyrosi(a.dedomena)
    assert csv_bytes(a) == csv_bytes(b) and dxf_bytes(a) == dxf_bytes(b) and svg_bytes(a, "Τ") == svg_bytes(b, "Τ")


def test_ntetermin_dxf_sha256(ifc: Path) -> None:
    import hashlib

    assert hashlib.sha256(dxf_bytes(exagogi(ifc))).hexdigest() == hashlib.sha256(dxf_bytes(exagogi(ifc))).hexdigest()


def test_mutations_sxhmatos(ifc: Path) -> None:
    d = exagogi(ifc).dedomena
    for allagi in (
        lambda x: x["koufomata"][0].update(klasi="IfcWall"),
        lambda x: x["koufomata"][0].update(fora="mesi"),
        lambda x: x["koufomata"][0].pop("global_id"),
        lambda x: x["koufomata"][0].update(platos_m="2"),
        lambda x: x.update(ekdosi_sxhmatos=2),
        lambda x: x.update(ekstra=1),
    ):
        m = copy.deepcopy(d)
        allagi(m)
        assert epikyrosi(m), allagi


def test_csv_kena_keli(ifc: Path) -> None:
    grammes = list(csv.reader(io.StringIO(csv_bytes(exagogi(ifc)).decode("utf-8-sig"))))
    assert grammes[0][0] == "kodikos" and len(grammes) == 5
    x = next(g for g in grammes[1:] if g[0] == "Χ")
    assert x[grammes[0].index("platos_m")] == ""


def test_grapse_kai_apagoreusi_public(ifc: Path, tmp_path: Path) -> None:
    a = exagogi(ifc)
    gr = grapse(a, tmp_path / "ex")
    assert [p.name for p in gr] == [ARXEIO, "koufomata.csv", "koufomata.dxf", "koufomata.svg", f"{ARXEIO}.sha256"]
    assert (tmp_path / "ex" / f"{ARXEIO}.sha256").read_text().startswith(a.sha256)
    with pytest.raises(ValueError, match="public"):
        grapse(a, tmp_path / "public" / "x")


def test_xoris_koufomata_kai_lathi(tmp_path: Path) -> None:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="E")
    p = tmp_path / "e.ifc"
    f.write(str(p))
    assert exagogi(p).dedomena["anafores"] == ["KOUFOMA-XORIS: το IFC δεν έχει IfcDoor ή IfcWindow"]
    with pytest.raises(FileNotFoundError):
        exagogi(tmp_path / "den.ifc")
    assert sxhma()["title"].startswith("Πίνακας")


def test_cli(ifc: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["koufomata", str(ifc), str(tmp_path / "o")]) == 0
    assert "κουφώματα 4" in capsys.readouterr().out
    assert main(["koufomata", str(tmp_path / "den.ifc"), str(tmp_path / "o")]) == 2
