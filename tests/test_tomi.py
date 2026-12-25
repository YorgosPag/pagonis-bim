"""ΤΟΜ-02.1: τομές IFC → DXF / SVG / JSON. Συνθετικό IFC 4.3 (τοίχος με παράθυρο, κολόνα, πλάκα, δύο όροφοι,
άγνωστη κλάση),
ισοδυναμία όψης ΤΟΜ-01 και παραμέτρων, ντετερμινισμός, και μεταλλάξεις σχήματος / πίνακα που βγαίνουν κόκκινες."""

from __future__ import annotations

import copy
import hashlib
import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import ezdxf
import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.feature
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.util.representation
import numpy as np
import pytest
from shapely.geometry import MultiPolygon, Polygon, box

from pagonis_bim import cli
from pagonis_bim.tomi import (
    Orismos,
    apo_arxeio,
    apo_opsi,
    apo_parametrous,
    epikyrosi,
    grapse,
    sxhma,
    tome,
)
from pagonis_bim.tomi import geometria as geo
from pagonis_bim.tomi import pinakas as pk
from pagonis_bim.tomi.ekdosi import PACHI_ANA_KLIMAKA, XARAKTIRISTIKA, Zichnos, dxf_bytes, pachos, svg_bytes
from pagonis_bim.tomi.orismos import epikyrosi as epikyrosi_orismou


def _kouti(f: Any, ctx: Any, el: Any, x: float, y: float, z: float, dx: float, dy: float, dz: float) -> None:
    """Ορθογώνιο παραλληλεπίπεδο dx × dy × dz (μ.) με γωνία στο (x, y, z) (μ.)."""
    rep = ifcopenshell.api.geometry.add_wall_representation(f, context=ctx, length=dx, height=dz, thickness=dy)
    ifcopenshell.api.geometry.assign_representation(f, product=el, representation=rep)
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    ifcopenshell.api.geometry.edit_object_placement(f, product=el, matrix=m)


def _ylika(f: Any, onoma: str, kategoria: str | None, *stoixeia: Any) -> None:
    yliko = ifcopenshell.api.material.add_material(f, name=onoma, category=kategoria)
    ifcopenshell.api.material.assign_material(f, products=list(stoixeia), material=yliko)


def ftiaxe_ifc(diadromi: Path, *, me_isexternal: bool | None = None, z_ktiriou: float = 0.0) -> Path:
    """z_ktiriou (μ.): κατακόρυφη θέση του IfcBuilding· τα στοιχεία ανεβαίνουν κατά το ίδιο ύψος στον κόσμο."""
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="TOM dokimi")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    ctx = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )

    def kouti(el: Any, x: float, y: float, z: float, dx: float, dy: float, dz: float) -> None:
        _kouti(f, ctx, el, x, y, z + z_ktiriou, dx, dy, dz)

    oikopedo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSite", name="Oikopedo")
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="Ktirio")
    ifcopenshell.api.aggregate.assign_object(f, products=[oikopedo], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=oikopedo)
    if z_ktiriou:
        m = np.eye(4)
        m[2, 3] = z_ktiriou
        ifcopenshell.api.geometry.edit_object_placement(f, product=ktirio, matrix=m)
    orofoi = []
    for onoma, ypsos_mm in (("01", 0.0), ("02", 3000.0)):
        o = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name=onoma)
        o.Elevation = ypsos_mm
        ifcopenshell.api.aggregate.assign_object(f, products=[o], relating_object=ktirio)
        orofoi.append(o)
    o1 = orofoi[0]

    def stoixeio(klasi: str, onoma: str, typos: str | None = None) -> Any:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, predefined_type=typos, name=onoma)
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=o1)
        return e

    toixos = stoixeio("IfcWall", "Toixos", "STANDARD")
    kouti(toixos, 0.0, 0.0, 0.0, 4.0, 0.25, 3.0)
    _ylika(f, "Toublo", "ΤΟΙΧ_ΤΟΥΒΛΟ", toixos)
    anoigma = ifcopenshell.api.root.create_entity(f, ifc_class="IfcOpeningElement", name="Anoigma")
    kouti(anoigma, 1.4, -0.1, 0.9, 1.2, 0.45, 1.2)
    ifcopenshell.api.feature.add_feature(f, feature=anoigma, element=toixos)
    if me_isexternal is not None:
        ps = ifcopenshell.api.pset.add_pset(f, product=toixos, name="Pset_WallCommon")
        ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"IsExternal": me_isexternal})
    parathyro = stoixeio("IfcWindow", "Parathyro")
    kasa = ifcopenshell.api.root.create_entity(f, ifc_class="IfcMember", predefined_type="STILE", name="Kasa")
    ifcopenshell.api.aggregate.assign_object(f, products=[kasa], relating_object=parathyro)
    kouti(kasa, 1.4, 0.05, 0.9, 1.2, 0.1, 0.1)
    kolona = stoixeio("IfcColumn", "Kolona", "COLUMN")
    kouti(kolona, 1.8, 1.0, 0.0, 0.4, 0.4, 3.0)
    _ylika(f, "Skyrodema", "ΦΕΡ_ΣΚΥΡΟΔΕΜΑ", kolona)
    plaka = stoixeio("IfcSlab", "Plaka", "FLOOR")
    kouti(plaka, 0.0, 0.0, 2.8, 4.0, 3.0, 0.2)
    _ylika(f, "Skyrodema plakas", "concrete", plaka)
    agnosto = stoixeio("IfcBuildingElementProxy", "Agnosto")
    kouti(agnosto, 1.9, 2.0, 0.0, 0.2, 0.2, 0.5)
    exartima = stoixeio("IfcDiscreteAccessory", "Exartima")
    kouti(exartima, 1.9, 2.5, 0.0, 0.2, 0.2, 0.2)
    diadromi = Path(diadromi)
    f.write(str(diadromi))
    return diadromi


@pytest.fixture(scope="module")
def ifc(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return ftiaxe_ifc(tmp_path_factory.mktemp("tomi_ifc") / "dokimi.ifc")


ORISMOS = apo_parametrous("x", 2.0, "+", 5.0, "A-A")


def test_synthetiki_tomi_layers_gemismata_staxmes(ifc: Path) -> None:
    ap = tome(ifc, ORISMOS)
    d = ap.dedomena
    assert epikyrosi(d) == []
    layers = {s["layer"] for s in d["stoixeia"].values()}
    # τοίχος χωρίς IsExternal και πάχος 0,25 → PRTY· κάσα του παραθύρου παίρνει το layer του γονέα· κολόνα, πλάκα
    assert layers == {"A-WALL-PRTY", "A-GLAZ", "S-COLS", "S-SLAB", "A-ANNO-UNKN-IfcBuildingElementProxy"}
    por_onoma = {s["onoma"]: s for s in d["stoixeia"].values()}
    assert por_onoma["Toixos"]["gemisma"] == "gkri"
    assert por_onoma["Kolona"]["gemisma"] == "mavro"
    assert por_onoma["Plaka"]["gemisma"] == "mavro"
    assert por_onoma["Kasa"]["gemisma"] == "xoris"
    # το άνοιγμα (z 0,9–2,1) αφαιρείται: 0,25 × (3 − 1,2) μέτρα
    assert por_onoma["Toixos"]["emvado_tomis_m2"] == pytest.approx(0.25 * 1.8)
    assert por_onoma["Kolona"]["emvado_tomis_m2"] == pytest.approx(0.4 * 3.0)
    assert por_onoma["Plaka"]["emvado_tomis_m2"] == pytest.approx(3.0 * 0.2)
    assert d["layers"]["A-WALL-PATT"]["gemismata"] == 2  # δύο κομμάτια τοίχου (κάτω / πάνω από το άνοιγμα)
    assert d["layers"]["S-COLS-PATT"]["gemismata"] == 1
    assert d["layers"]["S-SLAB-PATT"]["gemismata"] == 1
    assert "A-GLAZ-PATT" not in d["layers"]
    assert d["agnosta"] == {"IfcBuildingElementProxy": {"sto_montelo": 1, "tememena": 1}}
    assert d["paraleipseis"] == {"IfcDiscreteAccessory": {"aitia": "μικροεξάρτημα (Κ-082 §6)", "plithos": 1}}
    assert [(s["keimeno"], s["ypsometro_m"]) for s in d["staxmes"]] == [("±0,00", 0.0), ("+3,00", 3.0)]
    koufomata = d["plaisio"].pop("koufomata")  # λεπτομέρειες: test_tomi_etiketes_koufomaton
    assert [(k["etiketa"], k["pigi"]) for k in koufomata] == [("Parathyro", "name")]
    assert d["plaisio"] == {
        "titlos": f"ΤΟΜΗ {ORISMOS.onoma} · 1:{ORISMOS.klimaka}",
        "alysida_cm": [300],
        "synolo_cm": 300,
        "kanavos": [],
        "etiketes_koufomaton": {"thesi": "pano", "apostasi_mm": 2.0, "ypsos_keimenou_mm": 2.5},
    }
    kodikoi = {a["kodikos"] for a in d["anafores"]}
    assert "ELLEIPEI-ISEXTERNAL" in kodikoi and "A-FLOR-BALC" in kodikoi
    assert "XORIS-KANAVO" in kodikoi  # το συνθετικό IFC δεν έχει IfcGrid


def test_dxf_periexomeno(ifc: Path) -> None:
    ap = tome(ifc, ORISMOS)
    doc = ezdxf.read(__import__("io").StringIO(ap.dxf.decode("utf-8")))
    assert doc.dxfversion == "AC1032"  # R2018
    assert doc.header["$INSUNITS"] == 6
    assert doc.styles.has_entry("GR-ARIAL")
    msp = doc.modelspace()
    xrisimopoiimena = {e.dxf.layer for e in msp}
    ypoloipa = {layer.dxf.name for layer in doc.layers} - {"0", "Defpoints"}
    assert ypoloipa == xrisimopoiimena  # κανένα άδειο layer
    for e in msp.query("LWPOLYLINE"):
        assert e.closed or e.dxf.layer in {"A-ANNO-ELEV", "A-SECT-MBND", "A-ANNO-DIMS"}  # στάθμες, «πίσω», διαστάσεις
        assert e.dxf.get("color", 256) == 256  # ByLayer
    layers_hatch = {h.dxf.layer for h in msp.query("HATCH")}
    assert layers_hatch == {"A-WALL-PATT", "S-COLS-PATT", "S-SLAB-PATT"}
    assert {t.dxf.layer for t in msp.query("TEXT")} == {"A-ANNO-ELEV", "A-ANNO-DIMS", "A-ANNO-TTLB", "A-ANNO-IDEN"}
    stathmes = [
        t.dxf.text for t in sorted(msp.query("TEXT"), key=lambda t: t.dxf.insert.y) if t.dxf.layer == "A-ANNO-ELEV"
    ]
    assert stathmes == ["±0,00", "+3,00"]
    assert [t.dxf.text for t in msp.query("TEXT") if t.dxf.layer == "A-ANNO-DIMS"] == ["300"]
    assert [t.dxf.text for t in msp.query("TEXT") if t.dxf.layer == "A-ANNO-TTLB"] == [
        f"ΤΟΜΗ {ORISMOS.onoma} · 1:{ORISMOS.klimaka}"
    ]
    # τα γεμίσματα πίσω από τις γραμμές: ο πίνακας σειράς έχει τα handles των HATCH
    xd = msp.block_record.get_extension_dict() if msp.block_record.has_extension_dict else None
    assert xd is not None and "ACAD_SORTENTS" in xd


def test_synonimi_dxf_idio_apo_opsi_kai_parametrous(ifc: Path) -> None:
    opsi = {
        "v": 1,
        "onoma": "A-A",
        "tomi": {"katheti": "x"},
        "bcf": {
            "orthogonal_camera": {},
            "clipping_planes": [
                {"location": {"x": 2.0, "y": 0.0, "z": 0.0}, "direction": {"x": 1.0, "y": 0.0, "z": 0.0}},
                {"location": {"x": 0.0, "y": 0.0, "z": 9.0}, "direction": {"x": 0.0, "y": 0.0, "z": 1.0}},
            ],
        },
    }
    a = tome(ifc, apo_opsi(opsi))
    b = tome(ifc, apo_parametrous("x", 2.0, "+", 5.0, "A-A"))
    assert a.dxf == b.dxf and a.svg == b.svg
    assert a.dedomena["stoixeia"] == b.dedomena["stoixeia"]


def test_antistrofi_foras_kai_axonas_y(ifc: Path) -> None:
    thetiki = tome(ifc, apo_parametrous("x", 2.0, "+", 5.0, "T"))
    arnitiki = tome(ifc, apo_parametrous("x", 2.0, "-", 5.0, "T"))
    ex = {s["onoma"]: s["emvado_tomis_m2"] for s in thetiki.dedomena["stoixeia"].values()}
    ey = {s["onoma"]: s["emvado_tomis_m2"] for s in arnitiki.dedomena["stoixeia"].values()}
    assert ex == ey  # ίδια τομή, καθρεφτισμένη (θεατής από την άλλη μεριά)
    assert thetiki.dxf != arnitiki.dxf
    kata_y = tome(ifc, apo_parametrous("y", 0.1, "+", 5.0, "Y"))
    onomata = {s["onoma"] for s in kata_y.dedomena["stoixeia"].values()}
    assert "Toixos" in onomata and "Kasa" in onomata and "Kolona" not in onomata


def test_ntetermınismos(ifc: Path, tmp_path: Path) -> None:
    a = tome(ifc, ORISMOS)
    time.sleep(1.1)
    b = tome(ifc, ORISMOS)
    assert a.dxf == b.dxf and a.svg == b.svg and a.json == b.json
    assert a.sha256 == b.sha256 == hashlib.sha256(a.json).hexdigest()
    grammena = grapse(a, tmp_path / "ex")
    assert [p.name for p in grammena] == ["tomi_A-A.dxf", "tomi_A-A.svg", "tomi_A-A.json", "tomi_A-A.json.sha256"]
    assert grammena[3].read_text(encoding="ascii") == f"{a.sha256}  tomi_A-A.json\n"
    assert a.dedomena["exodos"]["dxf"]["sha256"] == hashlib.sha256(grammena[0].read_bytes()).hexdigest()
    assert "<svg" in grammena[1].read_text(encoding="utf-8")
    assert "A-WALL-PATT" in grammena[1].read_text(encoding="utf-8")


def test_isexternal_exo_kai_exo_false(tmp_path: Path) -> None:
    exo = tome(ftiaxe_ifc(tmp_path / "e.ifc", me_isexternal=True), ORISMOS)
    mesa = tome(ftiaxe_ifc(tmp_path / "m.ifc", me_isexternal=False), ORISMOS)
    assert {s["layer"] for s in exo.dedomena["stoixeia"].values() if s["onoma"] == "Toixos"} == {"A-WALL-EXTR"}
    assert {s["layer"] for s in mesa.dedomena["stoixeia"].values() if s["onoma"] == "Toixos"} == {"A-WALL-PRTY"}
    assert "ELLEIPEI-ISEXTERNAL" not in {a["kodikos"] for a in exo.dedomena["anafores"]}


def test_tomi_pou_den_kovei_tipota(ifc: Path) -> None:
    ap = tome(ifc, apo_parametrous("x", 50.0, "+", 5.0, "KENO"))
    assert ap.dedomena["stoixeia"] == {} and ap.dedomena["layers"] == {} and ap.dedomena["staxmes"] == []
    assert b"<svg" in ap.svg and epikyrosi(ap.dedomena) == []
    doc = ezdxf.read(__import__("io").StringIO(ap.dxf.decode("utf-8")))
    assert len(doc.modelspace()) == 0


def test_oria_kopsimo_kata_x(ifc: Path) -> None:
    orismos = Orismos("O", (2.0, 0.0, 0.0), (1.0, 0.0, 0.0), oria=(0.0, 0.5))
    ap = tome(ifc, orismos)
    # x = (p − L)·r με r = z × n = (0, 1, 0): το y του κόσμου [0, 0,5] κρατά μόνο ένα κομμάτι του τοίχου
    assert {s["onoma"] for s in ap.dedomena["stoixeia"].values()} == {"Toixos", "Kasa", "Plaka"}
    assert ap.dedomena["orismos"]["oria"] == {"min": 0.0, "max": 0.5}


# ---- πίνακας layers ----------------------------------------------------------------------------------------------

ANAMENOMENOS: dict[tuple[str, str], str] = {
    ("IfcColumn", "*"): "S-COLS",
    ("IfcWall", "SHEAR"): "S-WALL",
    ("IfcWall", "RETAININGWALL"): "S-WALL",
    ("IfcWall", "PARAPET"): "A-FLOR-HRAL",
    ("IfcWall", "PARTITIONING"): "A-WALL-INTR",
    ("IfcWall", "*"): "@TOIXOS",
    ("IfcBeam", "*"): "S-BEAM",
    ("IfcSlab", "ROOF"): "A-ROOF",
    ("IfcSlab", "*"): "S-SLAB",
    ("IfcRoof", "*"): "A-ROOF",
    ("IfcRailing", "*"): "A-FLOR-HRAL",
    ("IfcStair", "*"): "A-FLOR-STRS",
    ("IfcStairFlight", "*"): "A-FLOR-STRS",
    ("IfcWindow", "*"): "A-GLAZ",
    ("IfcDoor", "*"): "A-DOOR",
    ("IfcCovering", "INSULATION"): "A-WALL-INSL",
    ("IfcCovering", "CLADDING"): "@MONOSI",
    ("IfcCovering", "FLOORING"): "A-FLOR-OTLN",
}


def diaforetika(pinakas: tuple[tuple[str, str, str], ...]) -> list[str]:
    ex = {(k, t): lyr for k, t, lyr in pinakas}
    return sorted(
        f"{k}: {ex.get(k)} ≠ {ANAMENOMENOS.get(k)}"
        for k in ex.keys() | ANAMENOMENOS.keys()
        if ex.get(k) != ANAMENOMENOS.get(k)
    )


def test_pinakas_ypologizei_kathe_grammi() -> None:
    assert diaforetika(pk.PINAKAS) == []
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    for klasi, typos, layer in pk.PINAKAS:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, predefined_type=None if typos == "*" else typos)
        assert pk.taxinomisi(e).layer == layer, (klasi, typos)


def test_metallaxi_pinaka_kokkini() -> None:
    allagmeni = tuple((k, t, "S-COLS" if k == "IfcBeam" else lyr) for k, t, lyr in pk.PINAKAS)
    assert diaforetika(allagmeni) != []
    elleipei = tuple(r for r in pk.PINAKAS if r[0] != "IfcDoor")
    assert diaforetika(elleipei) != []


def test_paraleipseis_agnosta_kai_goneas() -> None:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    nea = ifcopenshell.api.root.create_entity
    assert pk.taxinomisi(nea(f, ifc_class="IfcDiscreteAccessory")).paraleipsi
    assert pk.taxinomisi(nea(f, ifc_class="IfcLightFixture")).paraleipsi
    assert pk.taxinomisi(nea(f, ifc_class="IfcOpeningElement")).paraleipsi
    assert pk.taxinomisi(nea(f, ifc_class="IfcMember", predefined_type="STILE")).agnosto == "IfcMember"
    skala = nea(f, ifc_class="IfcStair")
    skali = nea(f, ifc_class="IfcBuildingElementPart")
    ifcopenshell.api.aggregate.assign_object(f, products=[skali], relating_object=skala)
    assert pk.taxinomisi(skali).layer == "A-FLOR-STRS"
    pomolo = nea(f, ifc_class="IfcDiscreteAccessory")
    pyli = nea(f, ifc_class="IfcDoor")
    ifcopenshell.api.aggregate.assign_object(f, products=[pomolo], relating_object=pyli)
    assert pk.taxinomisi(pomolo).paraleipsi  # η παράλειψη νικά τον κανόνα γονέα


@pytest.mark.parametrize(
    ("kategories", "anamenomeno"),
    [
        (["ΦΕΡ_ΣΚΥΡΟΔΕΜΑ"], "mavro"),
        (["concrete"], "mavro"),
        (["ΤΟΙΧ_ΤΟΥΒΛΟ"], "gkri"),
        (["brick"], "gkri"),
        (["ΜΟΝ_XPS"], "xoris"),
        (["steel"], "mavro"),  # ISO 128-3: χάλυβας μαύρο
        (["wood"], "xoris"),
        (["ΤΟΙΧ_ΧΡΩΜΑ", "ΦΕΡ_ΣΕΝΑΖ"], "mavro"),
        (["κάτι_άγνωστο"], "agnosto"),
        (["ΜΟΝ_XPS", "κάτι_άγνωστο"], "agnosto"),
        (None, "agnosto"),
    ],
)
def test_pinakas_ylikon(kategories: list[str] | None, anamenomeno: str) -> None:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    e = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWall")
    if kategories:
        mset = ifcopenshell.api.material.add_material_set(f, name="Sinthesi", set_type="IfcMaterialLayerSet")
        for i, k in enumerate(kategories):
            y = ifcopenshell.api.material.add_material(f, name=f"Y{i}", category=k)
            ifcopenshell.api.material.add_layer(f, layer_set=mset, material=y)
        ifcopenshell.api.material.assign_material(f, products=[e], type="IfcMaterialLayerSet", material=mset)
    assert pk.gemisma(e) == anamenomeno
    assert pk.einai_monosi(e) == (bool(kategories) and kategories[0].startswith("ΜΟΝ"))


def test_layer_gemismatos_kai_thelei_gemisma() -> None:
    assert pk.layer_gemismatos("S-COLS", "mavro") == "S-COLS-PATT"
    assert pk.layer_gemismatos("A-WALL-PRTY", "gkri") == "A-WALL-PATT"
    assert pk.layer_gemismatos("A-WALL-PRTY", "xoris") is None
    assert pk.thelei_gemisma("S-BEAM") and pk.thelei_gemisma("A-WALL-EXTR")
    assert not pk.thelei_gemisma("A-DOOR") and not pk.thelei_gemisma("A-GLAZ")


# ---- σχήματα και μεταλλάξεις -------------------------------------------------------------------------------------


def _metallaxeis(d: dict[str, Any]) -> list[Callable[[dict[str, Any]], None]]:
    def xoris_kleidi(x: dict[str, Any]) -> None:
        del x["pigi_ifc"]

    def kakos_sha(x: dict[str, Any]) -> None:
        x["pigi_ifc"]["sha256"] = "xyz"

    def kakos_typos(x: dict[str, Any]) -> None:
        x["layers"]["S-COLS"]["grammes"] = "πολλές"

    def agnosto_pedio(x: dict[str, Any]) -> None:
        x["kati_allo"] = 1

    def kakos_gemisma(x: dict[str, Any]) -> None:
        next(iter(x["stoixeia"].values()))["gemisma"] = "roz"

    def ekdosi(x: dict[str, Any]) -> None:
        x["ekdosi_sxhmatos"] = 1

    def kakia_anatheorisi(x: dict[str, Any]) -> None:
        x["katastasi"]["anatheorisi"] = "C01"

    def dimosieumeno(x: dict[str, Any]) -> None:
        x["katastasi"]["kodikos"] = "A1"

    def xoris_piso(x: dict[str, Any]) -> None:
        del x["piso"]

    def allo_layer_piso(x: dict[str, Any]) -> None:
        x["piso"]["layer"] = "A-WALL-EXTR"

    def arnitiko_emvado(x: dict[str, Any]) -> None:
        next(iter(x["stoixeia"].values()))["emvado_tomis_m2"] = -1

    return [
        xoris_kleidi,
        kakos_sha,
        kakos_typos,
        agnosto_pedio,
        kakos_gemisma,
        ekdosi,
        arnitiko_emvado,
        kakia_anatheorisi,
        dimosieumeno,
        xoris_piso,
        allo_layer_piso,
    ]


def test_sxhma_apotelesmatos_metallaxeis(ifc: Path) -> None:
    d = tome(ifc, ORISMOS).dedomena
    assert epikyrosi(d) == []
    for metallaxi in _metallaxeis(d):
        kako = copy.deepcopy(d)
        metallaxi(kako)
        assert epikyrosi(kako) != [], metallaxi.__name__
    assert sxhma()["$schema"].endswith("2020-12/schema")


def test_sxhma_orismou_metallaxeis() -> None:
    egkyro = ORISMOS.se_dict()
    assert epikyrosi_orismou(egkyro) == []
    for kleidi, timi in (("vathos", 0), ("klimaka", 0), ("onoma", ""), ("ekdosi_sxhmatos", 2), ("kati", 1)):
        kako = {**copy.deepcopy(egkyro), kleidi: timi}
        assert epikyrosi_orismou(kako) != [], kleidi
    kako = copy.deepcopy(egkyro)
    del kako["epipedo"]["direction"]
    assert epikyrosi_orismou(kako) != []


def test_apotelesma_pou_den_ikanopoiei_to_sxhma_den_grafetai(ifc: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from pagonis_bim.tomi import tomi as modulo

    monkeypatch.setattr(modulo, "EKDOSI_SXHMATOS", 3)
    with pytest.raises(ValueError, match="σχήμα"):
        tome(ifc, ORISMOS)


# ---- ορισμός: λάθη εισόδου ---------------------------------------------------------------------------------------


def test_orismos_arxeio_kai_lathi(tmp_path: Path) -> None:
    p = tmp_path / "o.json"
    p.write_bytes(ORISMOS.bytes())
    o, pigi = apo_arxeio(p)
    assert o == ORISMOS and pigi["arxeio"] == "o.json" and pigi["sha256"] == hashlib.sha256(p.read_bytes()).hexdigest()
    o2, _ = apo_arxeio(p, 50)
    assert o2.klimaka == 50 and o2.location == ORISMOS.location
    with pytest.raises(FileNotFoundError):
        apo_arxeio(tmp_path / "den_yparxei.json")
    kako = tmp_path / "k.json"
    kako.write_text("όχι json", encoding="utf-8")
    with pytest.raises(ValueError, match="JSON"):
        apo_arxeio(kako)
    kako.write_text("[1]", encoding="utf-8")
    with pytest.raises(ValueError, match="αντικείμενο"):
        apo_arxeio(kako)
    kako.write_text(json.dumps({"onoma": "x"}), encoding="utf-8")
    with pytest.raises(ValueError, match="σχήμα"):
        apo_arxeio(kako)
    orizontia = ORISMOS.se_dict()
    orizontia["epipedo"]["direction"] = {"x": 0.0, "y": 0.0, "z": 1.0}
    kako.write_text(json.dumps(orizontia), encoding="utf-8")
    with pytest.raises(ValueError, match="κατακόρυφη"):
        apo_arxeio(kako)
    miden = ORISMOS.se_dict()
    miden["epipedo"]["direction"] = {"x": 0.0, "y": 0.0, "z": 0.0}
    kako.write_text(json.dumps(miden), encoding="utf-8")
    with pytest.raises(ValueError, match="μηδενικό"):
        apo_arxeio(kako)
    oria = ORISMOS.se_dict()
    oria["oria"] = {"min": 2.0, "max": 1.0}
    kako.write_text(json.dumps(oria), encoding="utf-8")
    with pytest.raises(ValueError, match="όρια"):
        apo_arxeio(kako)


def test_orismos_opsi_arxeio_kai_parametroi_lathi(tmp_path: Path) -> None:
    opsi = {
        "onoma": "Β-Β",
        "bcf": {"clipping_planes": [{"location": {"x": 1, "y": 2, "z": 3}, "direction": {"x": 0, "y": -2, "z": 0}}]},
    }
    p = tmp_path / "opsi.json"
    p.write_text(json.dumps(opsi), encoding="utf-8")
    o, _ = apo_arxeio(p)
    assert o.onoma == "Β-Β" and o.direction == (0.0, -1.0, 0.0) and o.location == (1.0, 2.0, 3.0)
    with pytest.raises(ValueError, match="ΕΝΑ"):
        apo_opsi({"bcf": {"clipping_planes": []}})
    with pytest.raises(ValueError, match="ΕΝΑ"):
        apo_opsi({})
    with pytest.raises(ValueError, match="άξονας"):
        apo_parametrous("z", 0, "+", 1, "A")
    with pytest.raises(ValueError, match="φορά"):
        apo_parametrous("x", 0, "*", 1, "A")


# ---- γεωμετρία και έξοδοι ----------------------------------------------------------------------------------------


def test_geometria_koilo_kouti_exei_trypa() -> None:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")  # μόνο για τυπικότητα· το κούφωμα χτίζεται με πλέγμα
    assert f is not None
    kor = np.array([(x, y, z) for z in (0, 3) for y in (0, 1) for x in (0, 1)], dtype=float)
    ext = geo.tmimata_tomis(  # κανένα τρίγωνο → κενό
        kor, np.zeros((0, 3), dtype=np.int64), (0.5, 0.0, 0.0), (1.0, 0.0, 0.0)
    )
    assert len(ext) == 0 and geo.polygona_apo_tmimata(ext) is None

    # δακτύλιος: εξωτερικό 4×4 με τρύπα 2×2 → εμβαδό 12 (άρτιο-περιττό)
    def tetragono(a: float, b: float) -> list[Any]:
        return [((a, a), (b, a)), ((b, a), (b, b)), ((b, b), (a, b)), ((a, b), (a, a))]

    tm = np.array(tetragono(0, 4) + tetragono(1, 3), dtype=float)
    g = geo.polygona_apo_tmimata(tm)
    assert isinstance(g, Polygon) and g.area == pytest.approx(12.0) and len(g.interiors) == 1


def test_geometria_kopi_oriou_kai_pachos() -> None:
    p = box(0, 0, 4, 1)
    assert geo.kopi_oriou(p, None) is p
    k = geo.kopi_oriou(p, (1.0, 2.0))
    assert k is not None and k.area == pytest.approx(1.0)
    assert geo.kopi_oriou(p, (10.0, 11.0)) is None
    # ένα όριο που αγγίζει μόνο την άκρη δεν δίνει πολύγωνο
    assert geo.kopi_oriou(p, (4.0, 5.0)) is None
    mp = MultiPolygon([box(0, 0, 1, 1), box(3, 0, 4, 1)])
    kk = geo.kopi_oriou(mp, (0.5, 3.5))
    assert kk is not None and kk.area == pytest.approx(1.0)
    assert [x.bounds[0] for x in geo.polygona(mp)] == [0.0, 3.0]
    koryfes = np.array([(0, 0, 0), (4, 0, 0), (4, 0.3, 0), (0, 0.3, 0)], dtype=float)
    assert geo.pachos_kataskevis(koryfes) == pytest.approx(0.3)
    assert geo.pachos_kataskevis(np.array([(0, 0, 0), (1, 0, 0)], dtype=float)) == 0.0
    assert geo.dexia((1.0, 0.0, 0.0)) == (-0.0, 1.0, 0.0)


def test_svg_dxf_xoris_stoixeia() -> None:
    z = Zichnos(klimaka=100)
    assert b"<svg" in svg_bytes(z, "κενό <&>") and b"&lt;&amp;&gt;" in svg_bytes(z, "κενό <&>")
    assert ezdxf.read(__import__("io").StringIO(dxf_bytes(z).decode("utf-8"))) is not None


# ---- ΤΟΜ-02.1β -----------------------------------------------------------------------------------------------------


def test_dapeda_flooring_se_a_flor_otln() -> None:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    nea = ifcopenshell.api.root.create_entity
    assert pk.taxinomisi(nea(f, ifc_class="IfcCovering", predefined_type="FLOORING")).layer == "A-FLOR-OTLN"
    for typos in ("MOLDING", "COPING", "MEMBRANE"):  # ό,τι άλλο μένει άγνωστο
        k = pk.taxinomisi(nea(f, ifc_class="IfcCovering", predefined_type=typos))
        assert k.layer is None and k.agnosto == "IfcCovering"
    assert pk.taxinomisi(nea(f, ifc_class="IfcMember")).agnosto == "IfcMember"
    xoris = tuple(r for r in pk.PINAKAS if r[1] != "FLOORING")
    assert diaforetika(xoris) != []  # μετάλλαξη: χωρίς τη γραμμή το τεστ του πίνακα βγαίνει κόκκινο
    assert "A-FLOR-OTLN" in XARAKTIRISTIKA


@pytest.mark.parametrize(
    ("klimaka", "klasi", "anamenomeno"),
    [(100, "N", 18), (100, "W", 35), (100, "X", 70), (50, "N", 25), (50, "W", 50), (50, "X", 100)],
)
def test_pachi_grammon_iso_128_2(klimaka: int, klasi: str, anamenomeno: int) -> None:
    assert pachos(klasi, klimaka) == anamenomeno


def test_pachi_alli_klimaka_dinei_sfalma(ifc: Path) -> None:
    assert set(PACHI_ANA_KLIMAKA) == {50, 100}
    with pytest.raises(ValueError, match="1:75"):
        pachos("N", 75)
    with pytest.raises(ValueError, match="1:75"):
        tome(ifc, apo_parametrous("x", 2.0, "+", 5.0, "A-A", klimaka=75))
    with pytest.raises(ValueError, match="1:200"):
        dxf_bytes(Zichnos(klimaka=200, grammes=[("S-COLS", "g", box(0, 0, 1, 1))]))


def test_pachi_grammon_ana_klimaka_se_dxf_kai_svg(ifc: Path) -> None:
    ap100 = tome(ifc, ORISMOS)
    ap50 = tome(ifc, apo_parametrous("x", 2.0, "+", 5.0, "A-A", klimaka=50))
    lw = {}
    for k, ap in ((100, ap100), (50, ap50)):
        doc = ezdxf.read(__import__("io").StringIO(ap.dxf.decode("utf-8")))
        lw[k] = {la.dxf.name: la.dxf.lineweight for la in doc.layers}
    assert lw[100]["S-COLS"] == 70 and lw[50]["S-COLS"] == 100  # Extra wide: τομή σκυροδέματος
    assert lw[100]["A-WALL-PRTY"] == 35 and lw[50]["A-WALL-PRTY"] == 50  # Wide
    assert lw[100]["A-GLAZ"] == 18 and lw[50]["A-GLAZ"] == 25  # Narrow
    assert b'stroke-width="0.7"' in ap100.svg and b'stroke-width="1"' in ap50.svg


def test_chalyvas_mavro_gemisma() -> None:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    e = ifcopenshell.api.root.create_entity(f, ifc_class="IfcColumn")
    _ylika(f, "Chalyvas", "steel", e)
    assert pk.gemisma(e) == pk.GEMISMA_MAVRO
    e2 = ifcopenshell.api.root.create_entity(f, ifc_class="IfcColumn")
    _ylika(f, "Xylo", "wood", e2)
    assert pk.gemisma(e2) == pk.GEMISMA_XORIS


def test_staxmes_me_ktirio_metatopismeno_kata_z(tmp_path: Path) -> None:
    ap0 = tome(ftiaxe_ifc(tmp_path / "a.ifc"), ORISMOS)
    ap1 = tome(ftiaxe_ifc(tmp_path / "b.ifc", z_ktiriou=1.5), ORISMOS)
    s0, s1 = ap0.dedomena["staxmes"], ap1.dedomena["staxmes"]
    assert [(s["keimeno"], s["ypsometro_m"]) for s in s0] == [("±0,00", 0.0), ("+3,00", 3.0)]
    # το σύμβολο πέφτει στο Z του κόσμου (Elevation + θέση κτιρίου), το κείμενο μένει σχετικό
    assert [(s["keimeno"], s["ypsometro_m"], s["sxetiko_m"]) for s in s1] == [
        ("±0,00", 1.5, 0.0),
        ("+3,00", 4.5, 3.0),
    ]


# ---- εντολή ------------------------------------------------------------------------------------------------------


def test_cli_axonas_kai_arxeio(ifc: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ex1, ex2 = tmp_path / "e1", tmp_path / "e2"
    assert cli.main(["tomi", str(ifc), "--axonas", "x", "--thesi", "2", "--fora", "+", "--vathos", "5", str(ex1)]) == 0
    out = capsys.readouterr().out
    assert "S-COLS" in out and "άγνωστο IfcBuildingElementProxy" in out
    o = tmp_path / "o.json"
    o.write_bytes(ORISMOS.bytes())
    assert cli.main(["tomi", str(ifc), str(o), str(ex2), "--klimaka", "50"]) == 0
    assert (ex1 / "tomi_A-A.dxf").read_bytes() != (
        ex2 / "tomi_A-A.dxf"
    ).read_bytes()  # άλλη κλίμακα → άλλο ύψος κειμένου
    assert json.loads((ex2 / "tomi_A-A.json").read_text(encoding="utf-8"))["orismos"]["klimaka"] == 50


@pytest.mark.parametrize(
    "args",
    [
        ["IFC", "--axonas", "x", "--thesi", "1", "--fora", "+", "--vathos", "1", "EX1", "EX2"],
        ["IFC", "--axonas", "x", "--thesi", "1", "EX"],
        ["IFC", "EX"],
        ["IFC", "den_yparxei.json", "EX"],
        ["den_yparxei.ifc", "--axonas", "x", "--thesi", "1", "--fora", "+", "--vathos", "1", "EX"],
        ["IFC", "--axonas", "x", "--thesi", "1", "--fora", "+", "--vathos", "1", "PUB"],
    ],
)
def test_cli_lathi_dinoun_2(args: list[str], ifc: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    antikatastasi = {"IFC": str(ifc), "EX": str(tmp_path / "ex"), "PUB": str(tmp_path / "public" / "x")}
    seira = [antikatastasi.get(a, a) for a in args]
    assert cli.main(["tomi", *seira]) == 2
    assert "✗ tomi" in capsys.readouterr().err


# ---- ΤΟΜ-02.2: ό,τι φαίνεται πίσω από την τομή (A-SECT-MBND) ------------------------------------------------------


def _ftiaxe_ifc_piso(diadromi: Path) -> Path:
    """Το συνθετικό μοντέλο + τέσσερα «κουτιά» γύρω από το επίπεδο x = 2 (n = +x: φαίνεται το x < 2)."""
    f = ifcopenshell.open(str(ftiaxe_ifc(diadromi.with_name("vasi.ifc"))))
    ctx = ifcopenshell.util.representation.get_context(f, "Model", "Body", "MODEL_VIEW")
    orofos = f.by_type("IfcBuildingStorey")[0]
    for onoma, x, y, z, dx, dy, dz in (
        ("Piso", -3.0, 5.0, 0.0, 0.3, 0.3, 2.0),  # πίσω, μέσα στο βάθος 5 ⇒ φαίνεται (x τομής 5…5,3)
        ("Makria", -20.0, 6.0, 0.0, 0.3, 0.3, 2.0),  # πίσω, πέρα από το βάθος ⇒ όχι (6…6,3)
        ("Brosta", 4.0, 7.0, 0.0, 0.3, 0.3, 2.0),  # μπροστά από το επίπεδο ⇒ όχι (7…7,3)
        ("Kryfo", -1.0, 1.1, 0.5, 0.2, 0.2, 0.5),  # πίσω από το υποστύλωμα ⇒ κρυμμένο (1,1…1,3)
    ):
        e = ifcopenshell.api.root.create_entity(f, ifc_class="IfcColumn", name=onoma, predefined_type="COLUMN")
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
        _kouti(f, ctx, e, x, y, z, dx, dy, dz)
        _ylika(f, f"Σκυρόδεμα {onoma}", "concrete", e)
    f.write(str(diadromi))
    return diadromi


@pytest.fixture(scope="module")
def ifc_piso(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _ftiaxe_ifc_piso(tmp_path_factory.mktemp("tomi_piso") / "piso.ifc")


def _akmes(ap: Any) -> list[list[tuple[float, float]]]:
    doc = ezdxf.read(__import__("io").StringIO(ap.dxf.decode("utf-8")))
    return [
        [(float(x), float(y)) for x, y, *_ in e.get_points()]
        for e in doc.modelspace().query("LWPOLYLINE")
        if e.dxf.layer == "A-SECT-MBND"
    ]


def _yparxei(akmes: list[list[tuple[float, float]]], xmin: float, xmax: float) -> bool:
    return any(xmin - 1e-9 <= x <= xmax + 1e-9 for a in akmes for x, _y in a)


def test_piso_orato_vathos_mprosta_kai_krymmeno(ifc_piso: Path) -> None:
    ap = tome(ifc_piso, ORISMOS)
    akmes = _akmes(ap)
    assert akmes and all(len(a) >= 2 for a in akmes)
    assert _yparxei(akmes, 5.0, 5.3)  # πίσω, μέσα στο βάθος
    assert not _yparxei(akmes, 5.31, 6.3)  # πέρα από το βάθος των 5 μ.
    assert not _yparxei(akmes, 6.31, 7.3)  # μπροστά από το επίπεδο
    assert not any(1.1 - 1e-9 <= x <= 1.3 + 1e-9 and 0.5 - 1e-9 <= y <= 1.0 + 1e-9 for a in akmes for x, y in a)
    piso = ap.dedomena["piso"]
    assert piso["layer"] == "A-SECT-MBND" and piso["vathos_m"] == 5.0
    assert piso["grammes"] == len(akmes) == ap.dedomena["layers"]["A-SECT-MBND"]["grammes"]
    assert piso["mikos_m"] > 0
    assert 'data-layer="A-SECT-MBND"' in ap.svg.decode("utf-8")
    makrya = tome(ifc_piso, apo_parametrous("x", 2.0, "+", 25.0, "A-A"))
    assert _yparxei(_akmes(makrya), 6.0, 6.3)  # με βάθος 25 μ. φαίνεται και το μακρινό


def test_piso_midenikh_epikalypsi_me_tin_tomi(ifc_piso: Path) -> None:
    from shapely.geometry import LineString
    from shapely.ops import unary_union

    ap = tome(ifc_piso, ORISMOS)
    doc = ezdxf.read(__import__("io").StringIO(ap.dxf.decode("utf-8")))
    oria_tomis = unary_union(
        [
            LineString([*((float(x), float(y)) for x, y, *_ in e.get_points()), tuple(e.get_points()[0][:2])])
            for e in doc.modelspace().query("LWPOLYLINE")
            if e.closed and e.dxf.layer not in {"A-ANNO-ELEV"}
        ]
    )
    for a in _akmes(ap):
        assert LineString(a).intersection(oria_tomis.buffer(0.0009)).length < 1e-6  # ανοχή 1 χιλ.


@pytest.mark.parametrize(
    ("axonas", "fora", "anamenomeno"),
    [("x", "-", (-7.3, -7.0)), ("y", "+", (0.8, 1.0)), ("y", "-", (-3.0, -2.7))],
)
def test_piso_alles_fores(ifc_piso: Path, axonas: str, fora: str, anamenomeno: tuple[float, float]) -> None:
    ap = tome(ifc_piso, apo_parametrous(axonas, 2.0, fora, 5.0, "B-B"))
    assert _yparxei(_akmes(ap), *anamenomeno)


def test_piso_ntetermınismos_kai_mnimi(ifc_piso: Path) -> None:
    from pagonis_bim.tomi import piso

    assert tome(ifc_piso, ORISMOS).dxf == tome(ifc_piso, ORISMOS).dxf
    f = ifcopenshell.open(str(ifc_piso))
    prin = len(list(f))
    stoixeia = [e for e in f.by_type("IfcColumn")]
    keimeno = piso.svg_hlr(f, stoixeia, (2.0, 0.0, 0.0), (1.0, 0.0, 0.0), 5.0)
    assert 'class="projection"' in keimeno
    assert len(list(f)) == prin and not f.by_type("IfcAnnotation")  # το σχέδιο ζει μόνο όσο τρέχει


def test_piso_akraies_periptoseis() -> None:
    from pagonis_bim.tomi import piso

    assert piso.grammes_piso(None, [], (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), 5.0, [], None) == []
    assert piso.grammes_piso(None, [object()], (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), 0.0, [], None) == []
    assert piso.tmimata_provolis("<svg/>") == []
    assert piso.katharisma([], [], None) == []
    with pytest.raises(ValueError, match="matrix3"):
        piso.tmimata_provolis('<svg><g class="projection"><path d="M 0,0 L 1,1"/></g></svg>')
    svg = (
        '<svg><g ifc:matrix3="[[1000,0,100],[0,1000,200],[0,0,1]]">'
        '<g class="projection"><path d="M 100,200 L 1100,200 L 1100,200 L 1100,-800"/></g></g></svg>'
    )
    tm = piso.tmimata_provolis(svg)
    assert tm == [((0.0, 0.0), (1.0, 0.0)), ((1.0, 0.0), (1.0, 1.0))]
    kopi = piso.katharisma(tm, [box(0.9, -1.0, 2.0, 2.0)], (-1.0, 0.5))
    assert [list(g.coords) for g in kopi] == [[(0.0, 0.0), (0.5, 0.0)]]
    assert piso.katharisma([((0.0, 0.0), (0.0005, 0.0))], [], None) == []  # κάτω από 1 χιλ.


def test_anatheorisi_katastasi(ifc: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert tome(ifc, ORISMOS).dedomena["katastasi"] == {"kodikos": "S0", "anatheorisi": "P01"}
    assert tome(ifc, ORISMOS, None, "P07").dedomena["katastasi"] == {"kodikos": "S0", "anatheorisi": "P07"}
    for kako in ("C01", "P1", "p01", "P001"):
        with pytest.raises(ValueError, match="αναθεώρηση"):
            tome(ifc, ORISMOS, None, kako)
    vasi = ["tomi", str(ifc), "--axonas", "x", "--thesi", "2", "--fora", "+", "--vathos", "5"]
    assert cli.main([*vasi, str(tmp_path / "a"), "--anatheorisi", "P02"]) == 0
    assert "S0/P02" in capsys.readouterr().out
    assert (
        json.loads((tmp_path / "a" / "tomi_A-A.json").read_text(encoding="utf-8"))["katastasi"]["anatheorisi"] == "P02"
    )
    assert cli.main([*vasi, str(tmp_path / "b"), "--anatheorisi", "X9"]) == 2
    assert "αναθεώρηση" in capsys.readouterr().err
