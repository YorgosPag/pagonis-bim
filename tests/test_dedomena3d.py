"""ΣΥΓ-Δ: δεδομένα IFC για το 3D. Συνθετικό IFC (κανένα αρχείο μοντέλου στο git) με κάναβο, έγγραφο, TrueNorth,
IfcMapConversion, Pset και Qto· και το μικρό IFC του BLD-02, που δεν έχει τίποτα από αυτά."""

from __future__ import annotations

import copy
import hashlib
import importlib
import json
import math
import re
import shutil
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.document
import ifcopenshell.api.georeference
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.guid
import pytest
from jsonschema import Draft202012Validator

from pagonis_bim.cli import main
from pagonis_bim.dedomena3d import INDEX, epikyrosi, exagogi, grapse, kleidi_orofou, sxhma
from pagonis_bim.dokimes_ergaleion import mikro_ifc

monada = importlib.import_module("pagonis_bim.dedomena3d.exagogi")  # το όνομα «exagogi» του πακέτου είναι η συνάρτηση
GONIA_VORA = 12.5  # μοίρες, αριστερόστροφα από τον +Y


def _neo(f: Any, klasi: str, onoma: str, **alla: Any) -> Any:
    return ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma, **alla)


def _axonas(f: Any, etiketa: str, a: tuple[float, float], b: tuple[float, float], *, idia_fora: bool = True) -> Any:
    grammi = f.create_entity(
        "IfcPolyline", Points=[f.create_entity("IfcCartesianPoint", Coordinates=p) for p in (a, b)]
    )
    return f.create_entity("IfcGridAxis", AxisTag=etiketa, AxisCurve=grammi, SameSense=idia_fora)


def ftiaxe_plires(diadromi: Path, *, me_true_north: bool = True, me_xoris_orofo: bool = False) -> Path:
    """Κτίριο με ορόφους «00», «01», «RF»: τοίχος με Pset + Qto + έγγραφο, χώρος, μέρος τοίχου, κάναβος, γεωαναφορά."""
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = _neo(f, "IfcProject", "SYG-D dokimi")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    ifcopenshell.api.context.add_context(f, context_type="Plan")
    if me_true_north:
        r = math.radians(GONIA_VORA)
        model.TrueNorth = f.create_entity("IfcDirection", DirectionRatios=(-math.sin(r), math.cos(r)))
    oikopedo = _neo(f, "IfcSite", "ΟΙΚΟΠΕΔΟ")
    oikopedo.RefElevation = 102150.0
    oikopedo.RefLatitude = (40, 41, 1, 234680)
    oikopedo.RefLongitude = (22, 54, 41, 427360)
    ktirio = _neo(f, "IfcBuilding", "Κτίριο")
    ifcopenshell.api.aggregate.assign_object(f, products=[oikopedo], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=oikopedo)
    orofoi = {}
    for onoma, stathmi in (("RF", 6000.0), ("00", -3000.0), ("01", 0.0)):  # σκόπιμα ανακατεμένοι
        o = _neo(f, "IfcBuildingStorey", onoma)
        o.Elevation = stathmi
        o.LongName = f"Όροφος {onoma}"
        ifcopenshell.api.aggregate.assign_object(f, products=[o], relating_object=ktirio)
        orofoi[onoma] = o

    ifcopenshell.api.georeference.add_georeferencing(f)
    ifcopenshell.api.georeference.edit_georeferencing(
        f,
        projected_crs={"Name": "EPSG:2100"},
        coordinate_operation={
            "Eastings": 407868.8133,
            "Northings": 4503926.5657,
            "OrthogonalHeight": 102.15,
            "XAxisAbscissa": math.cos(math.radians(-0.2)),
            "XAxisOrdinate": math.sin(math.radians(-0.2)),
            "Scale": 0.001,
        },
    )

    toixos = _neo(f, "IfcWall", "Τοίχος 01", predefined_type="STANDARD")
    ifcopenshell.api.spatial.assign_container(f, products=[toixos], relating_structure=orofoi["01"])
    pset = ifcopenshell.api.pset.add_pset(f, product=toixos, name="Pset_WallCommon")
    ifcopenshell.api.pset.edit_pset(f, pset=pset, properties={"LoadBearing": True, "Reference": "Τ1"})
    pgh = ifcopenshell.api.pset.add_pset(f, product=toixos, name="PGH_Στοιχείο")
    ifcopenshell.api.pset.edit_pset(f, pset=pgh, properties={"PGH_ID": "A-01", "Αύξων": 7})
    qto = ifcopenshell.api.pset.add_qto(f, product=toixos, name="Qto_WallBaseQuantities")
    ifcopenshell.api.pset.edit_qto(f, qto=qto, properties={"Length": 5000.0, "NetSideArea": 15.0})
    meros = _neo(f, "IfcBuildingElementPart", "Στρώση")  # χωρίς δική του ένταξη: όροφος μέσω του τοίχου
    ifcopenshell.api.aggregate.assign_object(f, products=[meros], relating_object=toixos)
    xoros = _neo(f, "IfcSpace", "Χ-01")  # οι χώροι δεν «περιέχονται»: είναι μέρη του ορόφου
    ifcopenshell.api.aggregate.assign_object(f, products=[xoros], relating_object=orofoi["01"])
    qx = ifcopenshell.api.pset.add_qto(f, product=xoros, name="Qto_SpaceBaseQuantities")
    ifcopenshell.api.pset.edit_qto(f, qto=qx, properties={"GrossFloorArea": 20.25})
    dokos = _neo(f, "IfcBeam", "Δοκός δώματος")
    ifcopenshell.api.spatial.assign_container(f, products=[dokos], relating_structure=orofoi["RF"])
    if me_xoris_orofo:
        _neo(f, "IfcColumn", "Ορφανό")

    pliroforia = ifcopenshell.api.document.add_information(f)
    ifcopenshell.api.document.edit_information(
        f, information=pliroforia, attributes={"Identification": "ΤΕΥ-01", "Name": "Τεύχος", "Purpose": "Στατικά"}
    )
    anafora = ifcopenshell.api.document.add_reference(f, information=pliroforia)
    ifcopenshell.api.document.edit_reference(
        f,
        reference=anafora,
        attributes={"Identification": "ΤΕΥ-01/σ.3", "Name": "Σελίδα 3", "Location": "https://example.invalid/t.pdf"},
    )
    ifcopenshell.api.document.assign_document(f, products=[toixos, xoros], document=anafora)
    f.create_entity("IfcDocumentReference", Location="https://example.invalid/asyndeto.pdf", Name="Ασύνδετο")

    kanavos = _neo(f, "IfcGrid", "Κάναβος")
    kanavos.UAxes = [_axonas(f, "A", (0.0, 0.0), (0.0, 10000.0)), _axonas(f, "B", (5000.0, 0.0), (5000.0, 10000.0))]
    kanavos.VAxes = [_axonas(f, "1", (0.0, 2000.0), (5000.0, 2000.0), idia_fora=False)]
    eftheia = f.create_entity(
        "IfcLine",
        Pnt=f.create_entity("IfcCartesianPoint", Coordinates=(1000.0, 0.0)),
        Dir=f.create_entity(
            "IfcVector", Orientation=f.create_entity("IfcDirection", DirectionRatios=(0.0, 2.0)), Magnitude=4000.0
        ),
    )
    kyklos = f.create_entity(
        "IfcCircle",
        Position=f.create_entity(
            "IfcAxis2Placement2D", Location=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0))
        ),
        Radius=3000.0,
    )
    kanavos.WAxes = [
        f.create_entity("IfcGridAxis", AxisTag="Λ", AxisCurve=eftheia, SameSense=True),
        f.create_entity("IfcGridAxis", AxisTag="Κ", AxisCurve=kyklos, SameSense=True),
    ]
    ifcopenshell.api.spatial.assign_container(f, products=[kanavos], relating_structure=orofoi["00"])

    for i, inst in enumerate(sorted(f.by_type("IfcRoot"), key=lambda e: e.id())):
        inst.GlobalId = ifcopenshell.guid.compress(hashlib.md5(f"syg-d:{i}".encode()).hexdigest())
    f.header.file_name.time_stamp = "2026-12-17T00:00:00"
    diadromi.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(diadromi))
    return diadromi


@pytest.fixture(scope="module")
def plires(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return ftiaxe_plires(tmp_path_factory.mktemp("syg_d") / "plires.ifc")


def _orofos(ap: Any, kleidi: str) -> dict[str, Any]:
    d: dict[str, Any] = json.loads(ap.arxeia[f"dedomena_3d_{kleidi}.json"])
    return d


def _ena(stoixeia: dict[str, Any], klasi: str) -> tuple[str, dict[str, Any]]:
    ((gid, s),) = [(g, s) for g, s in stoixeia.items() if s["klasi"] == klasi]
    return gid, s


def test_ta_sxhmata_einai_egkyra_draft_2020_12() -> None:
    for eidos in ("orofos", "index"):
        Draft202012Validator.check_schema(sxhma(eidos))
    with pytest.raises(KeyError):
        sxhma("allo")


@pytest.mark.parametrize(
    ("onoma", "kleidi"), [("00", "0"), ("06", "6"), ("RF", "st"), (" rf ", "st"), ("Ισόγειο", "o3"), (None, "o3")]
)
def test_kleidi_orofou_opos_ta_glb(onoma: str | None, kleidi: str) -> None:
    assert kleidi_orofou(onoma, 3) == kleidi


def test_orofoi_kata_stathmi_me_bytes_kai_sha256(plires: Path) -> None:
    ap = exagogi(plires, "P99")
    orofoi = ap.index["orofoi"]
    assert [(o["id"], o["onoma"], o["stathmi_m"]) for o in orofoi] == [
        ("0", "00", -3.0),
        ("1", "01", 0.0),
        ("st", "RF", 6.0),
    ]
    assert [o["stoixeia"] for o in orofoi] == [0, 3, 1]
    for o in orofoi:
        periexomeno = ap.arxeia[o["arxeio"]]
        assert o["arxeio"] == f"dedomena_3d_{o['id']}.json"
        assert (o["bytes"], o["sha256"]) == (len(periexomeno), hashlib.sha256(periexomeno).hexdigest())
        assert epikyrosi("orofos", json.loads(periexomeno)) == []
    assert epikyrosi("index", ap.index) == []
    assert json.loads(ap.arxeia[INDEX]) == ap.index
    pigi = ap.index["pigi_ifc"]
    assert pigi["arxeio"] == "plires.ifc" and pigi["anatheorisi"] == "P99" and pigi["schema"] == "IFC4X3_ADD2"
    assert pigi["md5"] == hashlib.md5(plires.read_bytes()).hexdigest()
    assert pigi["sha256"] == hashlib.sha256(plires.read_bytes()).hexdigest()
    assert pigi["bytes"] == plires.stat().st_size
    assert _orofos(ap, "1")["pigi_ifc_md5"] == pigi["md5"]
    assert ap.index["monades"] == {
        "mikos_se_m": 0.001,
        "mikos": "MILLIMETRE",
        "emvado": "SQUARE_METRE",
        "ogkos": "CUBIC_METRE",
    }


def test_idiotites_ana_global_id(plires: Path) -> None:
    ap = exagogi(plires)
    stoixeia = _orofos(ap, "1")["stoixeia"]
    assert sorted(s["klasi"] for s in stoixeia.values()) == ["IfcBuildingElementPart", "IfcSpace", "IfcWall"]
    assert list(stoixeia) == sorted(stoixeia)
    _, toixos = _ena(stoixeia, "IfcWall")
    assert toixos["onoma"] == "Τοίχος 01" and toixos["typos"] == "STANDARD"
    assert toixos["psets"] == {
        "Pset_WallCommon": {"LoadBearing": True, "Reference": "Τ1"},
        "PGH_Στοιχείο": {"PGH_ID": "A-01", "Αύξων": 7},
    }
    assert toixos["qtos"] == {"Qto_WallBaseQuantities": {"Length": 5000.0, "NetSideArea": 15.0}}
    _, xoros = _ena(stoixeia, "IfcSpace")
    assert xoros["psets"] == {} and xoros["qtos"] == {"Qto_SpaceBaseQuantities": {"GrossFloorArea": 20.25}}
    _, meros = _ena(stoixeia, "IfcBuildingElementPart")
    assert meros["psets"] == {} and meros["eggrafa"] == []
    assert _ena(_orofos(ap, "st")["stoixeia"], "IfcBeam")[1]["onoma"] == "Δοκός δώματος"
    assert _orofos(ap, "0")["stoixeia"] == {}


def test_eggrafa_kai_syndesi_me_stoixeia(plires: Path) -> None:
    ap = exagogi(plires)
    stoixeia = _orofos(ap, "1")["stoixeia"]
    gid_toixou, toixos = _ena(stoixeia, "IfcWall")
    gid_xorou, xoros = _ena(stoixeia, "IfcSpace")
    asyndeto, tefxos, selida = ap.index["eggrafa"]  # ταξινόμηση κατά ταυτότητα: η κενή πρώτη
    (ergo,) = ifcopenshell.open(str(plires)).by_type("IfcProject")
    assert (tefxos["kleidi"], tefxos["eidos"], tefxos["skopos"]) == ("E002", "IfcDocumentInformation", "Στατικά")
    assert tefxos["stoixeia"] == [ergo.GlobalId], "έγγραφο του έργου, όχι στοιχείου"
    assert (asyndeto["kleidi"], asyndeto["onoma"], asyndeto["stoixeia"], asyndeto["eggrafo"]) == (
        "E001",
        "Ασύνδετο",
        [],
        None,
    )
    assert selida == {
        "kleidi": "E003",
        "eidos": "IfcDocumentReference",
        "tautotita": "ΤΕΥ-01/σ.3",
        "onoma": "Σελίδα 3",
        "perigrafi": None,
        "topothesia": "https://example.invalid/t.pdf",
        "skopos": None,
        "eggrafo": {
            "eidos": "IfcDocumentInformation",
            "tautotita": "ΤΕΥ-01",
            "onoma": "Τεύχος",
            "perigrafi": None,
            "topothesia": None,
            "eggrafo": None,
            "skopos": "Στατικά",
        },
        "stoixeia": sorted([gid_toixou, gid_xorou]),
    }
    assert toixos["eggrafa"] == ["E003"] and xoros["eggrafa"] == ["E003"]


def test_kanavos_se_syntetagmenes_selidas(plires: Path) -> None:
    (kanavos,) = exagogi(plires).index["kanavos"]
    assert kanavos["onoma"] == "Κάναβος" and kanavos["orofos"] == "0"
    axones = {a["etiketa"]: a for a in kanavos["axones"]}
    assert [(a["etiketa"], a["omada"]) for a in kanavos["axones"]] == [
        ("A", "U"),
        ("B", "U"),
        ("1", "V"),
        ("Λ", "W"),
        ("Κ", "W"),
    ]
    # σελίδα: x = x_ifc, y = z_ifc, z = −y_ifc, σε μέτρα
    assert (axones["B"]["arxi"], axones["B"]["telos"]) == ([5.0, 0.0, 0.0], [5.0, 0.0, -10.0])
    assert (axones["1"]["arxi"], axones["1"]["telos"]) == ([5.0, 0.0, -2.0], [0.0, 0.0, -2.0]), "SameSense = false"
    assert (axones["Λ"]["arxi"], axones["Λ"]["telos"], axones["Λ"]["kampyli"]) == (
        [1.0, 0.0, 0.0],
        [1.0, 0.0, -4.0],
        "IfcLine",
    )
    assert (axones["Κ"]["arxi"], axones["Κ"]["telos"], axones["Κ"]["kampyli"]) == (None, None, "IfcCircle")
    assert not re.search(r"-0\.0(?![0-9])", exagogi(plires).arxeia[INDEX].decode("utf-8")), "κανένα «−0.0»"


def test_voras_apo_true_north_me_anoxi_0_1_moiras(plires: Path) -> None:
    d = exagogi(plires).index
    v = d["voras"]
    assert v["pigi"] == "TrueNorth"
    assert abs(v["gonia_moires"] - GONIA_VORA) < 0.1
    r = math.radians(GONIA_VORA)
    assert v["true_north"] == pytest.approx([-math.sin(r), math.cos(r)])
    assert v["dianysma_ifc"] == pytest.approx([-math.sin(r), math.cos(r)], abs=1e-6)
    assert v["dianysma_selidas"] == pytest.approx([-math.sin(r), -math.cos(r)], abs=1e-6)
    g = d["geoanafora"]
    assert (g["crs"], g["anatolika"], g["voreia"], g["ypsometro"], g["klimaka"]) == (
        "EPSG:2100",
        407868.8133,
        4503926.5657,
        102.15,
        0.001,
    )
    assert g["strofi_moires"] == pytest.approx(-0.2, abs=1e-6)
    assert d["oikopedo"]["onoma"] == "ΟΙΚΟΠΕΔΟ" and d["oikopedo"]["ref_elevation_m"] == 102.15
    assert d["oikopedo"]["geo_platos"] == pytest.approx(40 + 41 / 60 + 1.23468 / 3600, abs=1e-9)
    assert d["oikopedo"]["geo_mikos"] == pytest.approx(22 + 54 / 60 + 41.42736 / 3600, abs=1e-9)


def test_voras_apo_map_conversion_otan_leipei_to_true_north(tmp_path: Path) -> None:
    v = exagogi(ftiaxe_plires(tmp_path / "xoris_tn.ifc", me_true_north=False)).index["voras"]
    assert v["pigi"] == "MapConversion" and v["true_north"] is None
    # ο άξονας X του μοντέλου είναι στραμμένος −0,2° στον χάρτη ⇒ ο βορράς του χάρτη είναι +0,2° από τον +Y
    assert v["gonia_moires"] == pytest.approx(0.2, abs=1e-6)
    assert v["dianysma_selidas"] == pytest.approx(
        [-math.sin(math.radians(0.2)), -math.cos(math.radians(0.2))], abs=1e-6
    )


def test_ifc_xoris_kanavo_eggrafa_vora_dinei_kena_oxi_sfalma(tmp_path: Path) -> None:
    ap = exagogi(mikro_ifc.ftiaxe(tmp_path / "mikro.ifc"))
    d = ap.index
    assert d["kanavos"] == [] and d["eggrafa"] == [] and d["geoanafora"] is None
    assert d["voras"] == {
        "pigi": "axonas_Y",
        "true_north": None,
        "dianysma_ifc": [0.0, 1.0],
        "dianysma_selidas": [0.0, -1.0],
        "gonia_moires": 0.0,
    }
    assert d["oikopedo"]["ref_elevation_m"] is None and d["oikopedo"]["geo_platos"] is None
    assert d["pigi_ifc"]["anatheorisi"] is None
    (orofos,) = d["orofoi"]
    assert (orofos["id"], orofos["stoixeia"]) == ("o0", 1), "όνομα ορόφου εκτός «00…RF» → o<θέση>"
    (toixos,) = _orofos(ap, "o0")["stoixeia"].values()
    assert {k: v for k, v in toixos.items() if k not in ("ylika", "posotites", "taxinomisi")} == {
        "klasi": "IfcWall",
        "onoma": "Toixos 01",
        "typos": "STANDARD",
        "psets": {},
        "qtos": {},
        "eggrafa": [],
    }
    assert toixos["ylika"]["strosis"] == [] and toixos["taxinomisi"] == []  # ΔΕΔ-02: χωρίς υλικό ⇒ κενά


def test_stoixeio_xoris_orofo_pigainei_sto_xo(tmp_path: Path) -> None:
    ap = exagogi(ftiaxe_plires(tmp_path / "orfano.ifc", me_xoris_orofo=True))
    teleftaios = ap.index["orofoi"][-1]
    assert (teleftaios["id"], teleftaios["global_id"], teleftaios["stathmi_m"], teleftaios["stoixeia"]) == (
        "xo",
        None,
        None,
        1,
    )
    assert _ena(_orofos(ap, "xo")["stoixeia"], "IfcColumn")[1]["onoma"] == "Ορφανό"


def test_idio_ifc_idia_bytes(tmp_path: Path) -> None:
    proto = ftiaxe_plires(tmp_path / "a" / "m.ifc")
    (tmp_path / "b").mkdir()
    a = exagogi(proto, "P01")
    b = exagogi(Path(shutil.copy(proto, tmp_path / "b" / "m.ifc")), "P01")
    assert a.arxeia == b.arxeia, "ντετερμινιστικό: ίδιο περιεχόμενο σε κάθε εκτέλεση"


def test_times_idiotiton_se_kathari_json() -> None:
    assert monada._timi({"a": (1, float("inf")), 2: [None, True, 1.5, "κ"]}) == {
        "a": [1, None],
        "2": [None, True, 1.5, "κ"],
    }
    assert monada._timi(Path("x")) == "x", "ό,τι δεν είναι JSON γίνεται κείμενο"
    assert monada._moires(None) is None and monada._moires((40, 30)) == 40.5


def test_dipla_kleidia_orofon_kai_ifc_pou_leipei(tmp_path: Path) -> None:
    f = ifcopenshell.open(str(ftiaxe_plires(tmp_path / "m.ifc")))
    next(o for o in f.by_type("IfcBuildingStorey") if o.Name == "01").Name = "0"
    f.write(str(tmp_path / "dipla.ifc"))
    with pytest.raises(ValueError, match="ίδιο κλειδί"):
        exagogi(tmp_path / "dipla.ifc")
    with pytest.raises(FileNotFoundError):
        exagogi(tmp_path / "den_yparxei.ifc")


def test_exodos_ektos_sxhmatos_den_pernaei(plires: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(monada, "EKDOSI_SXHMATOS", 2)
    with pytest.raises(ValueError, match="δεν ταιριάζει με το σχήμα"):
        exagogi(plires)


@pytest.mark.parametrize(
    ("eidos", "allagi", "minima"),
    [
        ("index", lambda d: d["orofoi"][0].pop("sha256"), "sha256"),
        ("index", lambda d: d["orofoi"][0].update(sha256="ABC"), "does not match"),
        ("index", lambda d: d["voras"].update(pigi="pyxida"), "is not one of"),
        ("index", lambda d: d.update(neo_pedio=1), "Additional properties"),
        ("index", lambda d: d["kanavos"][0]["axones"][0].update(arxi=[1.0, 2.0]), "is not valid"),
        ("index", lambda d: d["eggrafa"][0].update(kleidi="1"), "does not match"),
        ("orofos", lambda d: d["stoixeia"].update(kontoGid={}), "kontoGid"),
        ("orofos", lambda d: next(iter(d["stoixeia"].values())).pop("psets"), "psets"),
        ("orofos", lambda d: next(iter(d["stoixeia"].values()))["psets"].update(P={"id": 1}), "should not be valid"),
        ("orofos", lambda d: d.update(pigi_ifc_md5="x"), "does not match"),
    ],
)
def test_metallaxeis_tou_sxhmatos_einai_kokkines(plires: Path, eidos: str, allagi: Any, minima: str) -> None:
    ap = exagogi(plires)
    d = copy.deepcopy(ap.index) if eidos == "index" else _orofos(ap, "1")
    assert epikyrosi(eidos, d) == []
    allagi(d)
    evrimata = epikyrosi(eidos, d)
    assert evrimata and any(minima in e for e in evrimata), evrimata


def test_grapse_kai_arnisi_public(plires: Path, tmp_path: Path) -> None:
    ap = exagogi(plires)
    grammena = grapse(ap, tmp_path / "vasi")
    assert [p.name for p in grammena] == [
        "dedomena_3d_0.json",
        "dedomena_3d_1.json",
        "dedomena_3d_st.json",
        "ylika_synolo.json",
        INDEX,
    ]
    assert all(p.read_bytes() == ap.arxeia[p.name] for p in grammena)
    with pytest.raises(ValueError, match="public"):
        grapse(ap, tmp_path / "Public" / "v3")
    assert not (tmp_path / "Public").exists()


def test_entoli_dedomena3d(plires: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["dedomena3d", str(plires), str(tmp_path / "exodos"), "--anatheorisi", "P03"]) == 0
    exodos = capsys.readouterr().out
    assert "dedomena_3d_1.json: 3 στοιχεία" in exodos and "βορράς από TrueNorth" in exodos
    index = json.loads((tmp_path / "exodos" / INDEX).read_text(encoding="utf-8"))
    assert index["pigi_ifc"]["anatheorisi"] == "P03" and epikyrosi("index", index) == []
    assert main(["dedomena3d", str(tmp_path / "den_yparxei.ifc"), str(tmp_path / "x")]) == 2
    assert main(["dedomena3d", str(plires), str(tmp_path / "public")]) == 2
    assert "✗ dedomena3d" in capsys.readouterr().err
