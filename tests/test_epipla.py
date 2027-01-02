"""ΕΠΙΠ-01 φάση 1: πίνακας block → κλάση (μία δοκιμή ανά γραμμή), συνθετικό DXF + IFC → νέο IFC με έπιπλα, χώρους,
φρεάτιο δύο ορόφων, ένδειξη PROTASI, IDS, ντετερμινισμός (κανένα .dxf / .ifc στο git: όλα στο tmp_path)."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import ezdxf
import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.geom
import ifcopenshell.util.element
import ifcopenshell.util.placement
import pytest
from jsonschema import Draft202012Validator

from pagonis_bim.cli import main
from pagonis_bim.epipla import PINAKAS, PROTASI, einai_freatio, epipla, kanoniko, sxhma, vres
from pagonis_bim.ids import elegxos as ids_elegxos

IDS = Path(__file__).resolve().parents[1] / "src" / "pagonis_bim" / "epipla" / "sxhmata" / "epipla.ids"

# δείγματα ονομάτων block ανά γραμμή του πίνακα (ελληνικά με τόνους, λατινικά, αγγλικά)
DEIGMATA = {
    "neroxytis": ["Νεροχύτης διπλός", "NEROXYTIS_80"],
    "epiplo_niptira": ["ΕΠΙΠΛΟ_ΝΙΠΤΗΡΑ", "Έπιπλο νιπτήρα 80", "VANITY_80"],
    "niptiras": ["ΝΙΠΤΗΡΑΣ_60", "lavabo-1"],
    "lekani": ["Λεκάνη WC", "TOILET_SUSPENDED"],
    "mpinte": ["Μπιντέ", "BIDET"],
    "ntouziera": ["Ντουζιέρα 90x90", "SHOWER_TRAY"],
    "mpaniera": ["Μπανιέρα 170", "BATHTUB"],
    "kouzina": ["ΚΟΥΖΙΝΑ_Γ", "KITCHEN_ISLAND"],
    "krevati": ["Κρεβάτι διπλό", "KREVATI_MONO", "BED_160"],
    "ntoulapa": ["ΝΤΟΥΛΑΠΑ 120", "WARDROBE"],
    "kanapes": ["Καναπές 3θ", "SOFA"],
    "trapezi": ["Τραπέζι φαγητού", "TABLE_6"],
    "karekla": ["Καρέκλα", "CHAIR"],
    "grafeio": ["Γραφείο εργασίας", "DESK_140"],
}


def test_kathe_grammi_exei_deigma() -> None:
    assert sorted(DEIGMATA) == sorted(g.kodikos for g in PINAKAS)
    assert len({g.kodikos for g in PINAKAS}) == len(PINAKAS)


@pytest.mark.parametrize("grammi", PINAKAS, ids=lambda g: g.kodikos)
def test_grammi_pinaka(grammi: Any) -> None:
    for onoma in DEIGMATA[grammi.kodikos]:
        assert vres(onoma) == grammi, onoma
    assert grammi.klasi in {"IfcFurniture", "IfcSanitaryTerminal"}
    assert (grammi.typos == "USERDEFINED") == (grammi.object_type is not None)
    assert 0 < grammi.ypsos_m <= 3.0
    schema = ifcopenshell.schema_by_name("IFC4X3_ADD2")
    typoi = schema.declaration_by_name(grammi.klasi).attribute_by_index(8).type_of_attribute().declared_type()
    assert grammi.typos in typoi.enumeration_items()


def test_epiplo_niptira_einai_epiplo() -> None:
    """Το έπιπλο που φέρει τον νιπτήρα δεν γράφεται ως είδος υγιεινής."""
    onomata = ("ΕΠΙΠΛΟ_ΝΙΠΤΗΡΑ", "ΝΙΠΤΗΡΑΣ_50")
    assert [g.klasi for n in onomata if (g := vres(n))] == ["IfcFurniture", "IfcSanitaryTerminal"]


def test_agnosto_kai_freatio() -> None:
    assert vres("ΓΛΑΣΤΡΑ") is None
    assert kanoniko("Κρεβάτι-διπλό 160") == "ΚΡΕΒΑΤΙΔΙΠΛΟ160"
    assert einai_freatio("ΦΡΕΑΤΙΟ_ΣΤ-Λ3") and einai_freatio("A-SHAFT") and not einai_freatio("A-WALL")


def _dxf(diadromi: Path, *, insunits: int = 4) -> Path:
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = insunits
    for onoma, (w, h) in {
        "KREVATI_DIPLO": (1600, 2000),
        "NTOULAPA_120": (1200, 600),
        "Νιπτήρας": (600, 450),
        "ΓΛΑΣΤΡΑ": (400, 400),
        "ΦΡΕΑΤΙΟ_ΣΤΛ3": (500, 500),
        "KENO_BLOCK": (0, 0),
    }.items():
        blk = doc.blocks.new(onoma)
        if w:
            blk.add_lwpolyline([(0, 0), (w, 0), (w, h), (0, h)], close=True)
    msp = doc.modelspace()
    msp.add_blockref("KREVATI_DIPLO", (1000, 1000), dxfattribs={"rotation": 90})
    msp.add_blockref("NTOULAPA_120", (500, 3000))
    msp.add_blockref("Νιπτήρας", (4500, 1000))
    msp.add_blockref("ΓΛΑΣΤΡΑ", (2000, 2000))
    msp.add_blockref("KENO_BLOCK", (2500, 2500))
    msp.add_blockref("KREVATI_DIPLO", (7000, 4000))  # εκτός χώρου
    msp.add_blockref("ΦΡΕΑΤΙΟ_ΣΤΛ3", (7000, 500))
    msp.add_lwpolyline(
        [(6500, 2000), (7000, 2000), (7000, 2500), (6500, 2500)], close=True, dxfattribs={"layer": "ΦΡΕΑΤΙΑ"}
    )
    msp.add_lwpolyline([(0, 0), (100, 0), (100, 100)], close=True, dxfattribs={"layer": "A-WALL"})
    doc.saveas(diadromi)
    return diadromi


def _kouti(f: Any, ctx: Any, x0: float, y0: float, x1: float, y1: float, z0: float, h: float) -> Any:
    """Κουτί σε mm, με απόλυτη τοποθέτηση."""
    pts = [f.createIfcCartesianPoint(p) for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0))]
    prof = f.createIfcArbitraryClosedProfileDef("AREA", None, f.createIfcPolyline(pts))
    pos = f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, z0)))
    solid = f.createIfcExtrudedAreaSolid(prof, pos, f.createIfcDirection((0.0, 0.0, 1.0)), h)
    rep = f.createIfcShapeRepresentation(ctx, "Body", "SweptSolid", [solid])
    return f.createIfcProductDefinitionShape(None, None, [rep])


def _ifc(diadromi: Path) -> Path:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    api = ifcopenshell.api
    ergo = api.root.create_entity(f, ifc_class="IfcProject", name="EPIP")
    api.unit.assign_unit(f)  # mm
    model = api.context.add_context(f, context_type="Model")
    ctx = api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)

    def topos(z: float) -> Any:
        return f.createIfcLocalPlacement(None, f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, z))))

    orofoi = []
    for onoma, z in (("02", 3000.0), ("01", 0.0)):
        o = api.root.create_entity(f, ifc_class="IfcBuildingStorey", name=onoma)
        o.ObjectPlacement = topos(z)
        api.aggregate.assign_object(f, products=[o], relating_object=ktirio)
        orofoi.append(o)
    o2, o1 = orofoi
    for onoma, oria in (("Υπνοδωμάτιο", (0, 0, 4000, 4000)), ("Λουτρό", (4000, 0, 6000, 3000))):
        sp = api.root.create_entity(f, ifc_class="IfcSpace", name=onoma)
        sp.ObjectPlacement = topos(0.0)
        sp.Representation = _kouti(f, ctx, *oria, 0.0, 2800.0)
        api.aggregate.assign_object(f, products=[sp], relating_object=o1)
    for onoma, orofos, z in (("Πλάκα 01", o1, -200.0), ("Πλάκα 02", o2, 2800.0)):
        pl = api.root.create_entity(f, ifc_class="IfcSlab", name=onoma, predefined_type="FLOOR")
        pl.ObjectPlacement = topos(0.0)
        pl.Representation = _kouti(f, ctx, 0, 0, 8000, 6000, z, 200.0)
        api.spatial.assign_container(f, products=[pl], relating_structure=orofos)
    f.write(str(diadromi))
    return diadromi


@pytest.fixture
def eisodoi(tmp_path: Path) -> tuple[Path, Path]:
    return _dxf(tmp_path / "katopsi.dxf"), _ifc(tmp_path / "montelo.ifc")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_epipla_se_ifc(eisodoi: tuple[Path, Path], tmp_path: Path) -> None:
    dxf, ifc = eisodoi
    prin = _sha(ifc)
    ap = epipla(dxf, ifc, tmp_path / "exodos", orofos="01")
    assert _sha(ifc) == prin  # το IFC εισόδου μόνο διαβάζεται
    d = ap.anafora
    assert not list(Draft202012Validator(sxhma()).iter_errors(d))
    assert d["agnosta"] == [{"block": "KENO_BLOCK", "plithos": 1}, {"block": "ΓΛΑΣΤΡΑ", "plithos": 1}]
    assert d["ana_xoro"] == {
        "Λουτρό": {"IfcSanitaryTerminal": 1},
        "Υπνοδωμάτιο": {"IfcFurniture": 2},
        "—": {"IfcFurniture": 1},
    }
    assert d["dxf"]["md5"] == hashlib.md5(dxf.read_bytes(), usedforsecurity=False).hexdigest()

    f = ifcopenshell.open(str(ap.arxeio))
    ana_block = {e["block"] + ("*" if e["xoros"] is None else ""): f.by_guid(e["global_id"]) for e in d["epipla"]}
    krevati, ntoulapa, niptiras = ana_block["KREVATI_DIPLO"], ana_block["NTOULAPA_120"], ana_block["Νιπτήρας"]
    assert (krevati.is_a(), krevati.PredefinedType) == ("IfcFurniture", "BED")
    assert (ntoulapa.PredefinedType, ntoulapa.ObjectType) == ("USERDEFINED", "Ντουλάπα")
    assert (niptiras.is_a(), niptiras.PredefinedType) == ("IfcSanitaryTerminal", "WASHHANDBASIN")
    for el, xoros in ((krevati, "Υπνοδωμάτιο"), (ntoulapa, "Υπνοδωμάτιο"), (niptiras, "Λουτρό")):
        assert ifcopenshell.util.element.get_container(el).Name == xoros
        ps = ifcopenshell.util.element.get_pset(el, "PGN_Meleti")
        assert ps["Katastasi"] == PROTASI and d["dxf"]["md5"] in ps["Pigi"]
    assert ifcopenshell.util.element.get_container(ana_block["KREVATI_DIPLO*"]).Name == "01"
    # θέση με ανοχή 1 cm, στροφή 90° → κάτοψη x ∈ [-1, 1], y ∈ [1, 2,6]
    m = ifcopenshell.util.placement.get_local_placement(krevati.ObjectPlacement)
    assert abs(m[0][3] / 1000 - 1.0) < 0.01 and abs(m[1][3] / 1000 - 1.0) < 0.01
    s = ifcopenshell.geom.settings()
    s.set("use-world-coords", True)
    v = ifcopenshell.geom.create_shape(s, krevati).geometry.verts
    xs, ys, zs = v[0::3], v[1::3], v[2::3]
    assert [round(min(xs), 2), round(max(xs), 2), round(min(ys), 2), round(max(ys), 2)] == [-1.0, 1.0, 1.0, 2.6]
    assert (round(min(zs), 2), round(max(zs), 2)) == (0.0, 0.5)

    # φρεάτια: δύο (block + πολυγραμμή), ένα IfcSpace ανά όροφο, άνοιγμα μόνο στην πλάκα του 02
    assert [fr["onoma"] for fr in d["freatia"]] == ["ΦΡΕΑΤΙΑ", "ΦΡΕΑΤΙΟ_ΣΤΛ3"]
    plaka2 = next(p for p in f.by_type("IfcSlab") if p.Name == "Πλάκα 02")
    for fr in d["freatia"]:
        assert fr["plakes"] == [plaka2.GlobalId] and fr["embado_m2"] == 0.25
        orofoi = sorted(f.by_guid(g).Decomposes[0].RelatingObject.Name for g in fr["xoroi"])
        assert orofoi == ["01", "02"]
        assert all(f.by_guid(g).ObjectType == "Φρεάτιο" for g in fr["xoroi"])
    assert len(plaka2.HasOpenings) == 2
    for ex in plaka2.HasOpenings:
        ps = ifcopenshell.util.element.get_psets(ex.RelatedOpeningElement)["PGN_Meleti"]
        assert ps["Katastasi"] == "PROTASI"
    v = ifcopenshell.geom.create_shape(s, plaka2.HasOpenings[0].RelatedOpeningElement).geometry.verts
    assert round(min(v[2::3]), 2) == 2.79 and round(max(v[2::3]), 2) == 3.01


def test_ids_kai_ntetermenismos(eisodoi: tuple[Path, Path], tmp_path: Path) -> None:
    dxf, ifc = eisodoi
    a = epipla(dxf, ifc, tmp_path / "a", orofos="01")
    b = epipla(dxf, ifc, tmp_path / "b", orofos="01")
    assert _sha(a.arxeio) == _sha(b.arxeio) and a.periexomeno == b.periexomeno
    ids = ids_elegxos(a.arxeio, IDS).dedomena
    apotyxies = {k: s for k, s in ids["stoixeia"].items() if s["elleipseis"]}
    exo = next(e["global_id"] for e in a.anafora["epipla"] if e["xoros"] is None)
    assert list(apotyxies) == [exo]  # μόνο το έπιπλο χωρίς χώρο
    assert a.anafora["xoris_xoro"] == [exo]


def test_lathi(eisodoi: tuple[Path, Path], tmp_path: Path) -> None:
    dxf, ifc = eisodoi
    with pytest.raises(ValueError, match="--orofos"):
        epipla(dxf, ifc, tmp_path / "x")
    with pytest.raises(ValueError, match="δεν υπάρχει όροφος"):
        epipla(dxf, ifc, tmp_path / "x", orofos="99")
    with pytest.raises(FileNotFoundError):
        epipla(tmp_path / "leipei.dxf", ifc, tmp_path / "x", orofos="01")
    xoris = _dxf(tmp_path / "xoris.dxf", insunits=0)
    with pytest.raises(ValueError, match="monada-dxf"):
        epipla(xoris, ifc, tmp_path / "x", orofos="01")
    cm = epipla(xoris, ifc, tmp_path / "cm", orofos="01", monada_dxf="cm").anafora
    assert cm["dxf"]["monada_m"] == 0.01  # 10 φορές μεγαλύτερο: τα φρεάτια πέφτουν έξω από τις πλάκες
    assert [fr["plakes"] for fr in cm["freatia"]] == [[], []]
    xalasmeno = tmp_path / "xalasmeno.dxf"
    xalasmeno.write_text("όχι DXF", encoding="utf-8")
    with pytest.raises(ValueError, match="DXF"):
        epipla(xalasmeno, ifc, tmp_path / "x", orofos="01")


def test_cli(eisodoi: tuple[Path, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    dxf, ifc = eisodoi
    exodos = tmp_path / "cli"
    assert main(["epipla", str(dxf), str(ifc), str(exodos), "--orofos", "01"]) == 0
    assert (exodos / "montelo_epipla.ifc").is_file() and (exodos / "epipla.json").is_file()
    out = capsys.readouterr().out
    assert "χώρος Λουτρό: IfcSanitaryTerminal 1" in out and "ΓΛΑΣΤΡΑ ×1" in out
    assert main(["epipla", str(dxf), str(ifc), str(exodos)]) == 2
    assert "--orofos" in capsys.readouterr().err


def test_arnisi_exodou_kato_apo_public(eisodoi: tuple[Path, Path], tmp_path: Path) -> None:
    dxf, ifc = eisodoi
    with pytest.raises(ValueError, match="public"):
        epipla(dxf, ifc, tmp_path / "public" / "x", orofos="01")


def test_vres_oloklires_lexeis() -> None:
    from pagonis_bim.epipla.pinakas import vres

    assert vres("BEDSIDE") is None and vres("ARMCHAIR") is None
    assert vres("BED_01") is not None and vres("BED_01").kodikos == "krevati"  # type: ignore[union-attr]
    assert vres("armchair-chair") is not None and vres("Krevati1") is not None


def test_ids_ergou_d09_d11_stin_exodo(eisodoi: tuple[Path, Path], tmp_path: Path) -> None:
    """Το IDS του έργου (ids/PLIROTITA.ids, D09–D11) πάνω στην έξοδο: κόβεται μόνο το έπιπλο χωρίς χώρο."""
    dxf, ifc = eisodoi
    a = epipla(dxf, ifc, tmp_path / "a", orofos="01")
    ergou = Path(__file__).resolve().parents[1] / "ids" / "PLIROTITA.ids"
    d = ids_elegxos(a.arxeio, ergou).dedomena
    ana = {p["onoma"][:3]: p for p in d["prodiagrafes"]}
    assert ana["D09"]["apotyxies"] == 1 and ana["D10"]["apotyxies"] == 0 and ana["D11"]["apotyxies"] == 0
    # 3 έπιπλα (το ένα εκτός χώρου), 1 νιπτήρας, 2 φρεάτια × 2 ορόφους
    assert (ana["D09"]["efarmosima"], ana["D10"]["efarmosima"], ana["D11"]["efarmosima"]) == (3, 1, 4)
