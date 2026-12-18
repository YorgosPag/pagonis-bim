"""ΣΥΓ-09: έλεγχος πληρότητας κατά buildingSMART IDS 1.0 (ifctester). Συνθετικό IFC και συνθετικό IDS, φτιαγμένα μέσα
στο τεστ (κανένα αρχείο μοντέλου στο git): στοιχείο που περνά, στοιχείο που αποτυγχάνει, προδιαγραφή χωρίς εφαρμογή,
απαγορευτική προδιαγραφή, προδιαγραφή για άλλη έκδοση IFC, οντότητα χωρίς GlobalId."""

from __future__ import annotations

import copy
import hashlib
import importlib
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.material
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.unit
import pytest
from ifctester import facet
from ifctester import ids as ifc_ids
from jsonschema import Draft202012Validator

from pagonis_bim.cli import main
from pagonis_bim.ids import ARXEIO, elegxos, epikyrosi, grapse, sxhma

monada = importlib.import_module("pagonis_bim.ids.elegxos")  # το όνομα «elegxos» του πακέτου είναι η συνάρτηση


def ftiaxe_ifc(diadromi: Path) -> Path:
    """Τοίχος Τ1 με Pset_WallCommon.FireRating, τοίχος Τ2 χωρίς, δοκός Δ1, υλικό «Σκυρόδεμα» (χωρίς GlobalId)."""
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="SYG-09 dokimi")
    ifcopenshell.api.unit.assign_unit(f)
    t1 = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWall", name="Τ1")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcWall", name="Τ2")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcBeam", name="Δ1")
    ifcopenshell.api.material.add_material(f, name="Σκυρόδεμα")
    pset = ifcopenshell.api.pset.add_pset(f, product=t1, name="Pset_WallCommon")
    ifcopenshell.api.pset.edit_pset(f, pset=pset, properties={"FireRating": "REI60"})
    f.write(str(diadromi))
    return diadromi


def _spec(onoma: str, klasi: str, **alla: Any) -> Any:
    alla.setdefault("ifcVersion", ["IFC4X3_ADD2"])
    s = ifc_ids.Specification(name=onoma, **alla)
    s.applicability.append(facet.Entity(name=klasi))
    return s


def ftiaxe_ids(diadromi: Path) -> Path:
    kanones = ifc_ids.Ids(title="Απαιτήσεις δοκιμής", version="1.0", date="2026-12-18")
    s1 = _spec("Πυραντίσταση τοίχων", "IFCWALL", minOccurs=1, description="EN 13501-2", instructions="Pset_WallCommon")
    s1.requirements.append(
        facet.Property(
            propertySet="Pset_WallCommon", baseName="FireRating", dataType="IFCLABEL", cardinality="required"
        )
    )
    s1.requirements.append(facet.Attribute(name="Name"))
    s2 = _spec("Πλάκες (καμία στο μοντέλο)", "IFCSLAB")
    s2.requirements.append(facet.Attribute(name="Name"))
    s3 = _spec("Χωρίς δοκούς", "IFCBEAM", minOccurs=0, maxOccurs=0)
    s4 = _spec("Μόνο για IFC2X3", "IFCWALL", ifcVersion=["IFC2X3"])
    s4.requirements.append(facet.Attribute(name="Description"))
    s5 = _spec("Υλικά με όνομα", "IFCMATERIAL")
    s5.requirements.append(facet.Attribute(name="Name"))
    s6 = _spec("Υποχρεωτικές στέγες", "IFCROOF", minOccurs=1)
    s6.requirements.append(facet.Attribute(name="Name"))
    kanones.specifications.extend([s1, s2, s3, s4, s5, s6])
    assert kanones.to_xml(str(diadromi))
    return diadromi


@pytest.fixture
def arxeia(tmp_path: Path) -> tuple[Path, Path]:
    return ftiaxe_ifc(tmp_path / "montelo.ifc"), ftiaxe_ids(tmp_path / "kanones.ids")


@pytest.fixture
def apotelesma(arxeia: tuple[Path, Path]) -> dict[str, Any]:
    return elegxos(*arxeia, anatheorisi="P05").dedomena


def _gid(f: ifcopenshell.file, onoma: str) -> str:
    return str(next(e.GlobalId for e in f.by_type("IfcRoot") if e.Name == onoma))


def test_sxhma_einai_egkyro_draft_2020_12() -> None:
    Draft202012Validator.check_schema(sxhma())


def test_prodiagrafes_kai_synopsi(apotelesma: dict[str, Any]) -> None:
    p = {x["onoma"]: x for x in apotelesma["prodiagrafes"]}
    assert [x["kodikos"] for x in apotelesma["prodiagrafes"]] == [f"S00{i}" for i in range(1, 7)]
    tixoi = p["Πυραντίσταση τοίχων"]
    assert (tixoi["katastasi"], tixoi["plithikotita"], tixoi["efarmosima"], tixoi["epityxeis"], tixoi["apotyxies"]) == (
        "apotyxia",
        "required",
        2,
        1,
        1,
    )
    assert (tixoi["perigrafi"], tixoi["odigies"]) == ("EN 13501-2", "Pset_WallCommon")
    # σειρά του αρχείου IDS· το XSD του IDS 1.0 βάζει τα attribute πριν από τα property
    assert [(a["kodikos"], a["eidos"], a["katastasi"], a["apotyxies"]) for a in tixoi["apaitiseis"]] == [
        ("S001-A01", "Attribute", "epityxia", 0),
        ("S001-A02", "Property", "apotyxia", 1),
    ]
    assert (p["Πλάκες (καμία στο μοντέλο)"]["katastasi"], p["Πλάκες (καμία στο μοντέλο)"]["efarmosima"]) == (
        "epityxia",
        0,
    )
    assert (p["Χωρίς δοκούς"]["plithikotita"], p["Χωρίς δοκούς"]["katastasi"]) == ("prohibited", "apotyxia")
    assert p["Μόνο για IFC2X3"]["katastasi"] == "den_efarmozetai"
    assert p["Μόνο για IFC2X3"]["apaitiseis"][0]["katastasi"] == "den_efarmozetai"
    assert p["Υποχρεωτικές στέγες"]["katastasi"] == "apotyxia"  # required χωρίς κανένα στοιχείο
    assert apotelesma["synopsi"] == {
        "katastasi": "apotyxia",
        "prodiagrafes": 6,
        "epityxeis": 2,
        "apotyxies": 3,
        "den_efarmozontai": 1,
        "stoixeia": 4,
        "stoixeia_me_elleipseis": 2,
    }


def test_apotelesma_ana_globalid(arxeia: tuple[Path, Path], apotelesma: dict[str, Any]) -> None:
    f = ifcopenshell.open(str(arxeia[0]))
    st = apotelesma["stoixeia"]
    t1, t2, d1 = st[_gid(f, "Τ1")], st[_gid(f, "Τ2")], st[_gid(f, "Δ1")]
    assert (t1["klasi"], t1["onoma"], t1["katastasi"], t1["prodiagrafes"], t1["elleipseis"]) == (
        "IfcWall",
        "Τ1",
        "epityxia",
        ["S001"],
        [],
    )
    assert t2["katastasi"] == "apotyxia"
    assert [(e["prodiagrafi"], e["apaitisi"]) for e in t2["elleipseis"]] == [("S001", "S001-A02")]
    assert t2["elleipseis"][0]["aitia"]
    assert d1["elleipseis"] == [{"prodiagrafi": "S003", "apaitisi": None, "aitia": monada.AITIA_APAGOREYSIS}]
    yliko = next(e for e in f.by_type("IfcMaterial"))
    assert st[f"#{yliko.id()}"] == {
        "klasi": "IfcMaterial",
        "onoma": "Σκυρόδεμα",
        "katastasi": "epityxia",
        "prodiagrafes": ["S005"],
        "elleipseis": [],
    }


def test_piges_kai_ergaleio(arxeia: tuple[Path, Path], apotelesma: dict[str, Any]) -> None:
    ifc, kanones = arxeia
    assert apotelesma["protypo"] == "buildingSMART IDS 1.0"
    assert apotelesma["ergaleio"] == {"onoma": "ifctester", "ekdosi": "0.9.0", "adeia": "LGPL-3.0-or-later"}
    pi = apotelesma["pigi_ifc"]
    assert (pi["arxeio"], pi["anatheorisi"], pi["sxhma"], pi["bytes"]) == (
        "montelo.ifc",
        "P05",
        "IFC4X3_ADD2",
        ifc.stat().st_size,
    )
    assert pi["sha256"] == hashlib.sha256(ifc.read_bytes()).hexdigest()
    assert pi["md5"] == hashlib.md5(ifc.read_bytes()).hexdigest()
    pd = apotelesma["pigi_ids"]
    assert (pd["titlos"], pd["ekdosi"], pd["imerominia"]) == ("Απαιτήσεις δοκιμής", "1.0", "2026-12-18")
    assert pd["sha256"] == hashlib.sha256(kanones.read_bytes()).hexdigest()


def test_ntetermenistiko_kai_grapse(arxeia: tuple[Path, Path], tmp_path: Path) -> None:
    a = elegxos(*arxeia)
    b = elegxos(*arxeia)
    assert a.periexomeno == b.periexomeno
    grammena = grapse(a, tmp_path / "exodos")
    assert [g.name for g in grammena] == [ARXEIO, f"{ARXEIO}.sha256"]
    assert grammena[0].read_bytes() == a.periexomeno
    assert grammena[1].read_text(encoding="ascii") == f"{hashlib.sha256(a.periexomeno).hexdigest()}  {ARXEIO}\n"
    assert json.loads(a.periexomeno) == a.dedomena
    assert epikyrosi(a.dedomena) == []


def test_arneitai_public(arxeia: tuple[Path, Path], tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="public"):
        grapse(elegxos(*arxeia), tmp_path / "Public" / "v3")
    assert not (tmp_path / "Public").exists()


def test_lathos_eisodoi(arxeia: tuple[Path, Path], tmp_path: Path) -> None:
    ifc, kanones = arxeia
    with pytest.raises(FileNotFoundError, match="IFC"):
        elegxos(tmp_path / "den_yparxei.ifc", kanones)
    with pytest.raises(FileNotFoundError, match="IDS"):
        elegxos(ifc, tmp_path / "den_yparxei.ids")
    oxi_xml = tmp_path / "oxi_xml.ids"
    oxi_xml.write_text("αυτό δεν είναι XML", encoding="utf-8")
    with pytest.raises(ValueError, match="IDS"):
        elegxos(ifc, oxi_xml)
    oxi_ids = tmp_path / "oxi_ids.ids"
    oxi_ids.write_text(
        '<?xml version="1.0"?><ids xmlns="http://standards.buildingsmart.org/IDS"><info/></ids>', encoding="utf-8"
    )
    with pytest.raises(ValueError, match=r"IDS 1\.0"):
        elegxos(ifc, oxi_ids)
    oxi_ifc = tmp_path / "oxi.ifc"
    oxi_ifc.write_text("όχι IFC", encoding="utf-8")
    with pytest.raises(ValueError, match="IFC"):
        elegxos(oxi_ifc, kanones)


def _allagi(d: dict[str, Any], diadromi: tuple[Any, ...], timi: Any) -> dict[str, Any]:
    neo = copy.deepcopy(d)
    stoxos: Any = neo
    for k in diadromi[:-1]:
        stoxos = stoxos[k] if not isinstance(k, str) or not k.startswith("@") else next(iter(stoxos.values()))
    if timi is KAMIA:
        del stoxos[diadromi[-1]]
    else:
        stoxos[diadromi[-1]] = timi
    return neo


KAMIA = object()
METALLAXEIS = [
    (("ekdosi_sxhmatos",), 2),
    (("protypo",), "IDS 0.9"),
    (("ergaleio", "onoma"), "allo"),
    (("pigi_ifc", "sha256"), "x" * 64),
    (("pigi_ifc", "peritto"), 1),
    (("pigi_ids", "titlos"), KAMIA),
    (("synopsi", "katastasi"), "isos"),
    (("synopsi", "stoixeia"), -1),
    (("prodiagrafes", 0, "kodikos"), "X1"),
    (("prodiagrafes", 0, "plithikotita"), "ίσως"),
    (("prodiagrafes", 0, "ekdoseis_ifc"), ["IFC5"]),
    (("prodiagrafes", 0, "apaitiseis", 0, "eidos"), "Geometry"),
    (("stoixeia", "@", "katastasi"), "den_efarmozetai"),
    (("stoixeia", "@", "elleipseis"), [{"prodiagrafi": "S001", "apaitisi": "A1", "aitia": "x"}]),
    (
        ("stoixeia", "λάθος-κλειδί"),
        {"klasi": "IfcWall", "onoma": None, "katastasi": "epityxia", "prodiagrafes": ["S001"], "elleipseis": []},
    ),
]


@pytest.mark.parametrize(("diadromi", "timi"), METALLAXEIS, ids=[".".join(map(str, m[0])) for m in METALLAXEIS])
def test_metallaxeis_sxhmatos_kokkines(apotelesma: dict[str, Any], diadromi: tuple[Any, ...], timi: Any) -> None:
    assert epikyrosi(apotelesma) == []
    assert epikyrosi(_allagi(apotelesma, diadromi, timi)) != []


def test_ektos_sxhmatos_den_grafetai(arxeia: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(monada, "PROTYPO", "IDS 0.9")
    with pytest.raises(ValueError, match="σχήμα"):
        elegxos(*arxeia)


def test_cli(arxeia: tuple[Path, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc, kanones = arxeia
    exodos = tmp_path / "exodos_cli"
    assert main(["ids", str(ifc), str(kanones), str(exodos), "--anatheorisi", "P05"]) == 0
    out = capsys.readouterr().out
    assert "S001 apotyxia: Πυραντίσταση τοίχων" in out
    assert "προδιαγραφές 2/6 επιτυχείς" in out
    assert (exodos / ARXEIO).is_file()
    assert main(["ids", str(ifc), str(tmp_path / "den_yparxei.ids"), str(exodos)]) == 2
    assert "✗ ids:" in capsys.readouterr().err
