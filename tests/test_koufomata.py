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
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.type
import ifcopenshell.api.unit
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.koufomata import ARXEIO, csv_bytes, dxf_bytes, epikyrosi, exagogi, grapse, html_bytes, svg_bytes, sxhma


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


def test_ntetermin_grapse_se_dyo_fakelous(ifc: Path, tmp_path: Path) -> None:
    a = exagogi(ifc)
    g1, g2 = grapse(a, tmp_path / "x1"), grapse(exagogi(ifc), tmp_path / "x2")
    assert [p.read_bytes() for p in g1] == [p.read_bytes() for p in g2]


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


@pytest.mark.parametrize("arxi", ["=", "+", "-", "@", "\t", "\r"])
def test_csv_injection_pliris_lista_owasp(ifc: Path, arxi: str) -> None:
    res = exagogi(ifc)
    res.dedomena["koufomata"][0]["kodikos"] = arxi + "X"
    grammes = list(csv.reader(io.StringIO(csv_bytes(res).decode("utf-8-sig"), newline="")))
    assert grammes[1][0] == "'" + arxi + "X"


def test_grapse_kai_apagoreusi_public(ifc: Path, tmp_path: Path) -> None:
    a = exagogi(ifc)
    gr = grapse(a, tmp_path / "ex")
    assert [p.name for p in gr] == [
        ARXEIO,
        "koufomata.csv",
        "koufomata.dxf",
        "koufomata.svg",
        "koufomata.html",
        f"{ARXEIO}.sha256",
    ]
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


def _z(z: float) -> Any:
    m = np.eye(4)
    m[2, 3] = z
    return m


def _mikro_ktirio(z_ktiriou: float = 0.0) -> tuple[Any, Any, Any]:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="KO")
    ifcopenshell.api.unit.assign_unit(f)
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
    orofos.Elevation = 0.0
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)
    for e, z in ((ktirio, z_ktiriou), (orofos, 0.0)):
        ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=_z(z))
    return f, ktirio, orofos


def _thira(f: Any, orofos: Any, z: float, klasi: str = "IfcDoor", container: bool = True) -> Any:
    e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name="Κ")
    e.OverallWidth, e.OverallHeight = 900.0, 2100.0
    ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=_z(z))
    if container:
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
    return e


def _grapse_ifc(f: Any, tmp_path: Path) -> list[dict[str, Any]]:
    p = tmp_path / "m.ifc"
    f.write(str(p))
    return list(exagogi(p).dedomena["koufomata"])


def test_podia_apo_thesi_orofou_ktirio_se_z_1_5(tmp_path: Path) -> None:
    """Κτίριο και όροφος στο απόλυτο z = 1,5 μ. (Elevation = 0): η ποδιά μετριέται από τη θέση του ορόφου."""
    f, _ktirio, orofos = _mikro_ktirio(z_ktiriou=1.5)
    ifcopenshell.api.geometry.edit_object_placement(f, product=orofos, matrix=_z(1.5))
    e = _thira(f, orofos, 1.6)
    (g,) = _grapse_ifc(f, tmp_path)
    assert e.is_a("IfcDoor") and g["podia_m"] == 0.1 and g["prekoi_m"] == 2.2


def test_fylla_override_stoixeiou_kai_typou_xoris_diplometrisi(tmp_path: Path) -> None:
    f, _k, orofos = _mikro_ktirio()
    e = _thira(f, orofos, 0.0)
    typos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcDoorType", name="Τ")
    typos.HasPropertySets = [f.createIfcDoorPanelProperties(Name="a"), f.createIfcDoorPanelProperties(Name="b")]
    ifcopenshell.api.type.assign_type(f, related_objects=[e], relating_type=typos)
    assert _grapse_ifc(f, tmp_path)[0]["fylla"] == 2  # μόνο του τύπου
    f.createIfcRelDefinesByProperties(
        GlobalId=ifcopenshell.guid.new(),
        RelatedObjects=[e],
        RelatingPropertyDefinition=f.createIfcDoorPanelProperties(Name="δικό"),
    )
    assert _grapse_ifc(f, tmp_path)[0]["fylla"] == 1  # ισχύει του στοιχείου


def test_orofos_via_anoigmatos(tmp_path: Path) -> None:
    f, _ktirio, orofos = _mikro_ktirio()
    toichos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWall", name="Τ")
    ifcopenshell.api.spatial.assign_container(f, products=[toichos], relating_structure=orofos)
    anoigma = ifcopenshell.api.root.create_entity(f, ifc_class="IfcOpeningElement", name="Ο")
    e = _thira(f, orofos, 0.0, container=False)
    f.createIfcRelVoidsElement(
        GlobalId=ifcopenshell.guid.new(), RelatingBuildingElement=toichos, RelatedOpeningElement=anoigma
    )
    f.createIfcRelFillsElement(
        GlobalId=ifcopenshell.guid.new(), RelatingOpeningElement=anoigma, RelatedBuildingElement=e
    )
    assert _grapse_ifc(f, tmp_path)[0]["orofos"] == "01"


def test_xoros_apo_space_boundary(tmp_path: Path) -> None:
    f, _k, orofos = _mikro_ktirio()
    e = _thira(f, orofos, 0.0)
    xoros = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSpace", name="Σαλόνι")
    f.createIfcRelSpaceBoundary(GlobalId=ifcopenshell.guid.new(), RelatingSpace=xoros, RelatedBuildingElement=e)
    assert _grapse_ifc(f, tmp_path)[0]["xoros"] == "Σαλόνι"


def test_yalopinakas_se_yliko_me_dyo_syntatika(tmp_path: Path) -> None:
    f, _k, orofos = _mikro_ktirio()
    e = _thira(f, orofos, 0.0, "IfcWindow")
    s = ifcopenshell.api.material.add_material_set(f, name="Σ", set_type="IfcMaterialConstituentSet")
    for onoma in ("Αλουμίνιο", "Glazing 4-16-4"):
        ifcopenshell.api.material.add_constituent(
            f, constituent_set=s, material=ifcopenshell.api.material.add_material(f, name=onoma)
        )
    ifcopenshell.api.material.assign_material(f, products=[e], type="IfcMaterialConstituentSet", material=s)
    g = _grapse_ifc(f, tmp_path)[0]
    assert (g["yliko_plaisiou"], g["yalopinakas"]) == ("Αλουμίνιο", "Glazing 4-16-4")


def test_mpalkonoporta_fora_null(ifc: Path) -> None:
    g = next(g for g in exagogi(ifc).dedomena["koufomata"] if g["kodikos"] == "ΜΠ1")
    assert g["operation_type"] == "DOUBLE_DOOR_SINGLE_SWING" and g["fora"] is None


def test_csv_injection_mono_sto_csv(tmp_path: Path) -> None:
    f, _k, orofos = _mikro_ktirio()
    e = _thira(f, orofos, 0.0)
    e.Tag = "=1+1"
    p = tmp_path / "m.ifc"
    f.write(str(p))
    a = exagogi(p)
    assert a.dedomena["koufomata"][0]["kodikos"] == "=1+1"
    assert "'=1+1" in csv_bytes(a).decode("utf-8-sig")


def test_html_ektyposi_ana_orofo(ifc: Path) -> None:
    """#65 «PDF»: σελίδα εκτύπωσης A4 οριζόντια, σύνοψη ανά όροφο και ένας πίνακας ανά όροφο, ντετερμινιστική."""
    a = exagogi(ifc, "P04")
    h = html_bytes(a).decode("utf-8")
    assert h == html_bytes(exagogi(ifc, "P04")).decode("utf-8")
    assert "size: A4 landscape" in h and a.dedomena["pigi_ifc"]["sha256"] in h and "αναθεώρηση P04" in h
    orofoi = {str(g["orofos"] or "—") for g in a.dedomena["koufomata"]}
    assert h.count('<section class="orofos">') == len(orofoi)
    assert h.count("<tbody>") == len(orofoi) + 1  # σύνοψη + ένας ανά όροφο
    for g in a.dedomena["koufomata"]:
        assert g["global_id"] in h
    portes = sum(1 for g in a.dedomena["koufomata"] if g["klasi"] == "IfcDoor")
    parathyra = sum(1 for g in a.dedomena["koufomata"] if g["klasi"] == "IfcWindow")
    assert portes and parathyra and f'<td class="n">{portes}</td>' in h and f'<td class="n">{parathyra}</td>' in h
    assert "<td>—</td>" in h  # κούφωμα χωρίς ιδιότητες: κενό, ποτέ εικασία


def test_html_diafygi_keimenou(ifc: Path) -> None:
    a = exagogi(ifc)
    g = dict(a.dedomena["koufomata"][0], kodikos='<script>alert("x")</script>')
    b = type(a)(dedomena={**a.dedomena, "koufomata": [g]}, periexomeno=a.periexomeno)
    h = html_bytes(b).decode("utf-8")
    assert "<script>" not in h and "&lt;script&gt;" in h


def test_uw_kai_en12207_apo_pset_kai_typo(tmp_path: Path) -> None:
    f, _k, orofos = _mikro_ktirio()
    e = _thira(f, orofos, 0.0, "IfcWindow")
    ifcopenshell.api.pset.edit_pset(
        f,
        pset=ifcopenshell.api.pset.add_pset(f, product=e, name="Pset_WindowCommon"),
        properties={"ThermalTransmittance": 1.4},
    )
    typos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWindowType", name="Τ")
    ifcopenshell.api.type.assign_type(f, related_objects=[e], relating_type=typos)
    ifcopenshell.api.pset.edit_pset(
        f,
        pset=ifcopenshell.api.pset.add_pset(f, product=typos, name="Pset_Ypsilis"),
        properties={"AirTightnessClass": "4"},
    )
    g = _grapse_ifc(f, tmp_path)[0]
    assert (g["uw_w_m2k"], g["diarroi_en12207"]) == (1.4, "4")


def test_uw_kai_en12207_kena_xoris_idiotites(ifc: Path) -> None:
    for g in exagogi(ifc).dedomena["koufomata"]:
        assert g["uw_w_m2k"] is None and g["diarroi_en12207"] is None


def test_csv_telos_grammis_crlf_rfc4180(ifc: Path) -> None:
    keimeno = csv_bytes(exagogi(ifc)).decode("utf-8-sig")
    assert keimeno.endswith("\r\n") and "\n" not in keimeno.replace("\r\n", "")
