"""ΚΟΥΦ-01 #193: ονοματοδοσία μερών κουφώματος — αναφορά, πρόταση, διόρθωση σε νέο IFC."""

from __future__ import annotations

import json
from pathlib import Path

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.root
import ifcopenshell.api.unit
import pytest

from pagonis_bim.cli import main
from pagonis_bim.koufomata import onomata


def ftiaxe(diadromi: Path) -> Path:
    f = ifcopenshell.file(schema="IFC4X3")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="KO")
    ifcopenshell.api.unit.assign_unit(f)

    def ftiaxe_kouf(klasi: str, onoma: str, tag: str | None, meri: list[tuple[str, str]]) -> list[object]:
        k = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
        k.Tag = tag
        mm = [ifcopenshell.api.root.create_entity(f, ifc_class=c, name=n) for c, n in meri]
        if mm:
            ifcopenshell.api.aggregate.assign_object(f, products=mm, relating_object=k)
        return mm

    ftiaxe_kouf(
        "IfcWindow",
        "F3-03",
        "F3-03",
        [
            ("IfcBuildingElementProxy", "ΤΕΛΑΡΟ"),
            ("IfcBuildingElementProxy", "ΦΥΛΛΑΡΑΚΙΑ.1"),
            ("IfcBuildingElementProxy", "ΦΥΛΛΑΡΑΚΙΑ.2"),
            ("IfcBuildingElementProxy", "ΤΕΛΑΡΟ_F3-07"),
        ],
    )
    ftiaxe_kouf("IfcDoor", "Θ1-01", None, [("IfcBuildingElementProxy", "Θ1-01_ΦΥΛΛΟ")])
    ftiaxe_kouf("IfcWindow", "Παράθυρο", None, [("IfcBuildingElementProxy", "ΤΕΛΑΡΟ")])
    ftiaxe_kouf("IfcWindow", "F3-03", "F3-03", [])
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingElementProxy", name="ΤΕΛΑΡΟ.5")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcWall", name="Τοίχος")
    a = diadromi / "k.ifc"
    f.write(str(a))
    return a


@pytest.fixture
def ifc(tmp_path: Path) -> Path:
    return ftiaxe(tmp_path)


def test_rolos_kai_kodikos() -> None:
    assert onomata.rolos("ΦΥΛΛΑΡΑΚΙΑ.1") == "ΦΥΛΛΑΡΑΚΙΑ"
    assert onomata.rolos("ΤΕΛΑΡΟ_2") == "ΤΕΛΑΡΟ"
    assert onomata.rolos("ΤΕΛΑΡΟ") == "ΤΕΛΑΡΟ"
    assert onomata.rolos(".1") == ".1"


def test_evrimata(ifc: Path) -> None:
    d = onomata.elegxos_arxeiou(ifcopenshell.open(str(ifc)))
    ana = d["synopsi"]["ana_kodiko"]
    assert ana == {
        "KOUF-ONOMA-ASYMFONO": 1,
        "KOUF-ONOMA-IDIOS-KODIKOS": 1,
        "KOUF-ONOMA-MEROS": 3,
        "KOUF-ONOMA-ORFANO": 1,
        "KOUF-ONOMA-XORIS-KODIKO": 1,
    }
    protaseis = sorted(e["protasi"] for e in d["evrimata"] if e.get("protasi"))
    assert protaseis == ["F3-03_ΤΕΛΑΡΟ", "F3-03_ΦΥΛΛΑΡΑΚΙΑ_01", "F3-03_ΦΥΛΛΑΡΑΚΙΑ_02"]
    assert d["synopsi"]["sfalmata"] == 6 and d["synopsi"]["proeidopoiiseis"] == 1


def test_anafora_nea_arxeia_kai_stathera(ifc: Path, tmp_path: Path) -> None:
    ap, grammena = onomata.anafora(ifc, tmp_path / "ex")
    assert [p.name for p in grammena] == [onomata.ARXEIO, onomata.ARXEIO_MD]
    assert "F3-03_ΤΕΛΑΡΟ" in grammena[1].read_text(encoding="utf-8")
    ap2, _ = onomata.anafora(ifc, tmp_path / "ex2")
    assert ap.periexomeno == ap2.periexomeno
    assert json.loads(grammena[0].read_bytes())["eisodos"]["sha256"] == ap.anafora["eisodos"]["sha256"]
    with pytest.raises(ValueError, match="υπάρχει ήδη"):
        onomata.anafora(ifc, tmp_path / "ex")
    onomata.anafora(ifc, tmp_path / "ex", antikatastasi=True)


def test_anafora_refuses_public(ifc: Path, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="public"):
        onomata.anafora(ifc, tmp_path / "public" / "x")
    with pytest.raises(FileNotFoundError):
        onomata.anafora(tmp_path / "den.ifc", tmp_path / "ex")


def test_diorthosi(ifc: Path, tmp_path: Path) -> None:
    prin_bytes = ifc.read_bytes()
    exodos = tmp_path / "neo.ifc"
    ap = onomata.diorthosi(ifc, exodos)
    assert ifc.read_bytes() == prin_bytes
    assert ap.anafora["synopsi"]["metonomasies"] == 3
    f = ifcopenshell.open(str(exodos))
    onomata_meron = sorted(str(e.Name) for e in f.by_type("IfcBuildingElementProxy"))
    assert "F3-03_ΤΕΛΑΡΟ" in onomata_meron and "F3-03_ΦΥΛΛΑΡΑΚΙΑ_02" in onomata_meron
    assert ap.anafora["synopsi"]["evrimata_prin_meta"]["KOUF-ONOMA-MEROS"] == [3, 0]
    assert ap.anafora["synopsi"]["evrimata_prin_meta"]["KOUF-ONOMA-ASYMFONO"] == [1, 1]
    with pytest.raises(ValueError, match="υπάρχει ήδη"):
        onomata.diorthosi(ifc, exodos)
    with pytest.raises(ValueError, match="ίδιο αρχείο"):
        onomata.diorthosi(ifc, ifc, antikatastasi=True)
    with pytest.raises(ValueError, match="public"):
        onomata.diorthosi(ifc, tmp_path / "public" / "n.ifc")


def test_cli(ifc: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["koufomata-onomata", str(ifc), str(tmp_path / "ex")]) == 0
    assert "προτάσεις 3" in capsys.readouterr().out
    assert main(["koufomata-onomata", str(ifc), str(tmp_path / "ex")]) == 2
    neo = tmp_path / "n.ifc"
    assert main(["koufomata-onomata", str(ifc), str(neo), "--diorthosi"]) == 0
    assert "μετονομασίες μερών 3" in capsys.readouterr().out
    assert (tmp_path / "n.onomata.json").is_file()
    assert main(["koufomata-onomata", str(ifc), str(neo), "--diorthosi"]) == 2
