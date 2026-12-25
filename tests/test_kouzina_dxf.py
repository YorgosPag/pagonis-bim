"""ΚΟΥΖ-01 μέρος 1 (#530): κουζίνα από σκέτες γραμμές DXF → IfcFurniture σε νέο IFC.

Μόνο συνθετικά DXF / IFC στο tmp_path (κανένα αρχείο, όνομα ή συντεταγμένη έργου). Σενάρια: ευθεία με ανοιχτή άκρη
και κείμενο «ΝΕΡΟΧΥΤΗΣ», Γ με γωνία και κύκλους εστιών, σκάλα που δεν πιάνεται, ακίνητο χωρίς κουζίνα (προσοχή),
ντετερμινισμός (ίδια bytes), sha256 του DXF στην προέλευση.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import ezdxf
import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.group
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.unit
import ifcopenshell.util.element
import pytest
from jsonschema import Draft202012Validator

from pagonis_bim.cli import main
from pagonis_bim.epipla.kouzina_ektelesi import AGNOSTO, kouzines, sxhma, tairiazei
from pagonis_bim.epipla.kouzina_geometria import Parametroi, anagnorisi, rolos_keimenou


def _dxf(diadromi: Path, *, insunits: int = 6) -> Path:
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = insunits
    msp = doc.modelspace()

    def gr(a: tuple[float, float], b: tuple[float, float], layer: str) -> None:
        msp.add_line(a, b, dxfattribs={"layer": layer})

    # τοίχοι (εσωτερική παρειά)
    for a, b in (((0, 4), (5, 4)), ((0, 0), (0, 4)), ((6, 4), (11, 4)), ((6, 0), (6, 4)), ((0, 5), (5, 5))):
        gr(a, b, "A-WALL")
    # Δ1: ευθεία κουζίνα, ανοιχτή αριστερή άκρη (x = 1), κομμάτια 0,6 · 0,9 · 0,9 (μικροκενό 5 mm στο μέτωπο)
    gr((1.0, 3.4), (2.2, 3.4), "A-EQPM")
    gr((2.205, 3.4), (3.4, 3.4), "A-EQPM")
    for x in (1.0, 1.6, 2.5, 3.4):
        gr((x, 3.4), (x, 4.0), "A-EQPM")
    msp.add_text("ΝΕΡΟΧΥΤΗΣ", dxfattribs={"insert": (1.9, 3.7), "layer": "A-ANNO"})
    # Δ2: Γ στη γωνία (6, 4), layer με χρώμα (όπως ο 6ος όροφος της προμελέτης)
    gr((6.0, 3.4), (8.4, 3.4), "COLOR_68")
    gr((7.5, 3.4), (7.5, 4.0), "COLOR_68")
    gr((8.4, 3.4), (8.4, 4.0), "COLOR_68")
    gr((6.6, 4.0), (6.6, 1.6), "COLOR_68")
    gr((6.0, 2.5), (6.6, 2.5), "COLOR_68")
    gr((6.0, 1.6), (6.6, 1.6), "COLOR_68")
    for cx in (6.85, 7.25):
        msp.add_circle((cx, 3.7), 0.1, dxfattribs={"layer": "COLOR_68"})
    # Δ3: σκάλα στο ίδιο layer (πατήματα 1,0 m), όχι κουζίνα
    for i in range(6):
        y = 5.6 + 0.28 * i
        gr((1.0, y), (2.0, y), "A-EQPM")
    gr((1.0, 5.6), (1.0, 7.0), "A-EQPM")
    gr((2.0, 5.6), (2.0, 7.0), "A-EQPM")
    doc.saveas(diadromi)
    return diadromi


def _kouti(f: Any, ctx: Any, x0: float, y0: float, x1: float, y1: float) -> Any:
    pts = [f.createIfcCartesianPoint(p) for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0))]
    prof = f.createIfcArbitraryClosedProfileDef("AREA", None, f.createIfcPolyline(pts))
    pos = f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, 0.0)))
    solid = f.createIfcExtrudedAreaSolid(prof, pos, f.createIfcDirection((0.0, 0.0, 1.0)), 2800.0)
    rep = f.createIfcShapeRepresentation(ctx, "Body", "SweptSolid", [solid])
    return f.createIfcProductDefinitionShape(None, None, [rep])


def _ifc(diadromi: Path, *, d2: tuple[int, int, int, int] = (6000, 0, 11000, 4000)) -> Path:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    api = ifcopenshell.api
    ergo = api.root.create_entity(f, ifc_class="IfcProject", name="KOUZ")
    api.unit.assign_unit(f)  # mm
    model = api.context.add_context(f, context_type="Model")
    ctx = api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    orofos = api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
    orofos.ObjectPlacement = f.createIfcLocalPlacement(
        None, f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, 0.0)))
    )
    api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)
    for onoma, oria, akinito in (
        ("Σαλόνι Δ1", (0, 0, 5000, 4000), "Δ1"),
        ("Σαλόνι Δ2", d2, "Δ2"),
        ("Σαλόνι Δ3", (0, 5000, 5000, 9000), "Δ3"),
        # δωμάτιο μέσα στον χώρο του διαμερίσματος Δ1, σε ζώνη δωματίων (όχι ακινήτου), όπως στο μοντέλο
        ("Κουζίνα Δ1", (500, 2000, 4500, 4000), "δωμάτια Δ1"),
    ):
        sp = api.root.create_entity(f, ifc_class="IfcSpace", name=onoma)
        sp.ObjectPlacement = f.createIfcLocalPlacement(
            None, f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, 0.0)))
        )
        sp.Representation = _kouti(f, ctx, *oria)
        api.aggregate.assign_object(f, products=[sp], relating_object=orofos)
        z = api.root.create_entity(f, ifc_class="IfcZone", name=akinito)
        z.ObjectType = "ΔΩΜΑΤΙΑ_ΑΚΙΝΗΤΟΥ" if akinito.startswith("δωμάτια") else "AKINITO"
        api.group.assign_group(f, products=[sp], group=z)
    f.write(str(diadromi))
    return diadromi


@pytest.fixture
def eisodoi(tmp_path: Path) -> tuple[Path, Path]:
    return _dxf(tmp_path / "katopsi.dxf"), _ifc(tmp_path / "montelo.ifc")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_kouzines_se_ifc(eisodoi: tuple[Path, Path], tmp_path: Path) -> None:
    dxf, ifc = eisodoi
    prin = (_sha(dxf), _sha(ifc))
    ap = kouzines(dxf, ifc, tmp_path / "exodos")
    assert (_sha(dxf), _sha(ifc)) == prin  # μόνο ανάγνωση
    d = ap.anafora
    assert not list(Draft202012Validator(sxhma()).iter_errors(d))
    assert d["dxf"]["sha256"] == prin[0]

    k1, k2 = d["kouzines"]
    assert (k1["morfi"], k1["akinita"], k1["xoros"]) == ("ΕΥΘΕΙΑ", ["Δ1"], "Κουζίνα Δ1")
    assert [k["platos_m"] for k in k1["kommatia"]] == [0.6, 0.9, 0.9]
    assert [k["rolos"] for k in k1["kommatia"]] == [AGNOSTO, "ΝΕΡΟΧΥΤΗΣ", AGNOSTO]
    assert all(k["vathos_m"] == 0.6 for k in k1["kommatia"])

    assert (k2["morfi"], k2["akinita"]) == ("Γ", ["Δ2"])
    assert sorted(k["platos_m"] for k in k2["kommatia"]) == [0.6, 0.9, 0.9, 0.9, 0.9]
    assert sum(k["gonia"] for k in k2["kommatia"]) == 1
    assert [k["rolos"] for k in k2["kommatia"] if k["rolos"] != AGNOSTO] == ["ΕΣΤΙΕΣ"]
    assert k2["mikos_m"] == pytest.approx(4.2)

    # ονόματα του καταλόγου (#538 τα αναγνωρίζει από το πρόθεμα), το πλάτος σε εκ.
    assert [k["onoma"] for k in k1["kommatia"]] == ["ΚΟΥΖ_ΑΓΝΩΣΤΟ_60", "ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_90", "ΚΟΥΖ_ΑΓΝΩΣΤΟ_90"]
    onomata2 = [k["onoma"] for k in k2["kommatia"]]
    assert sum(n.startswith("ΚΟΥΖ_ΠΑΓΚΟΣ_ΓΩΝΙΑΣ_") for n in onomata2) == 1
    assert sum(n.startswith("ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ_") for n in onomata2) == 1

    assert d["diamerismata"] == [
        {"akinito": "Δ1", "kouzines": ["K01"], "katastasi": "ok"},
        {"akinito": "Δ2", "kouzines": ["K02"], "katastasi": "ok"},
        {
            "akinito": "Δ3",
            "kouzines": [],
            "katastasi": "prosoxi",
            "keimeno": "δεν αναγνωρίστηκε κουζίνα στο DXF· έλεγχος με το σχέδιο",
        },
    ]
    assert d["prosoxi"] == []
    assert len(d["pros_elegxo"]) == 1 and d["pros_elegxo"][0]["kommatia"] == 1  # η σκάλα

    f = ifcopenshell.open(str(ap.arxeio))
    epipla = f.by_type("IfcFurniture")
    assert len(epipla) == 8
    for el in epipla:
        assert (el.PredefinedType, el.ObjectType) == ("USERDEFINED", "Κουζίνα")
        ps = ifcopenshell.util.element.get_pset(el, "PGN_Meleti")
        assert ps["Katastasi"] == "PROTASI" and ps["Proelefsi"] == "PROMELETI"
        assert ps["Pigi"] == f"προμελέτη · katopsi.dxf · sha256:{prin[0]}"
        assert ifcopenshell.util.element.get_container(el).is_a("IfcSpace")


def test_idia_bytes(eisodoi: tuple[Path, Path], tmp_path: Path) -> None:
    dxf, ifc = eisodoi
    a = kouzines(dxf, ifc, tmp_path / "a")
    b = kouzines(dxf, ifc, tmp_path / "b")
    assert a.arxeio.read_bytes() == b.arxeio.read_bytes()
    assert a.periexomeno == b.periexomeno


def test_monada_mm(tmp_path: Path) -> None:
    """Ίδιο σχέδιο σε mm: ίδια κομμάτια (οι ανοχές είναι σε μέτρα)."""
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    msp.add_line((0, 4000), (5000, 4000), dxfattribs={"layer": "A-WALL"})
    msp.add_line((1000, 3400), (3400, 3400), dxfattribs={"layer": "A-EQPM"})
    for x in (1000, 2200, 3400):
        msp.add_line((x, 3400), (x, 4000), dxfattribs={"layer": "A-EQPM"})
    doc.saveas(tmp_path / "mm.dxf")
    d = kouzines(tmp_path / "mm.dxf", _ifc(tmp_path / "m.ifc"), tmp_path / "o").anafora
    assert [k["platos_m"] for k in d["kouzines"][0]["kommatia"]] == [1.2, 1.2]


def test_parametros_vathous() -> None:
    """Πάγκος 0,70 δεν πιάνεται με βάθος 0,60 ± 0,08· πιάνεται αν αλλάξει η παράμετρος."""
    toixoi = [((0.0, 0.7), (3.0, 0.7))]
    kouz = [((0.0, 0.0), (3.0, 0.0)), ((1.5, 0.0), (1.5, 0.7))]
    assert anagnorisi(kouz, toixoi, Parametroi())[0] == []
    kz, _ = anagnorisi(kouz, toixoi, Parametroi(vathos_m=0.70))
    assert [k.platos_m for k in kz[0].kommatia] == [1.5, 1.5]


def test_voithitika() -> None:
    assert tairiazei("a-wall-intr", ("A-WALL*",)) and not tairiazei("A-DOOR", ("A-WALL*",))
    assert rolos_keimenou("νεροχύτης 2 γούρνες") == "ΝΕΡΟΧΥΤΗΣ" and rolos_keimenou("ΚΑΝΑΠΕΣ") is None


def test_entoli(eisodoi: tuple[Path, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    dxf, ifc = eisodoi
    exodos = tmp_path / "ex"
    assert main(["kouzina-dxf", str(dxf), str(ifc), "--exodos", str(exodos)]) == 1  # Δ3 χωρίς κουζίνα
    assert (exodos / "montelo_kouzines.ifc").is_file() and (exodos / "kouzines.json").is_file()
    out = capsys.readouterr().out
    assert "2 κουζίνες" in out and "Δ3" in out
    # δεύτερη φορά χωρίς --force: άρνηση
    assert main(["kouzina-dxf", str(dxf), str(ifc), "--exodos", str(exodos)]) == 2
    assert main(["kouzina-dxf", str(dxf), str(ifc), "--exodos", str(tmp_path / "public")]) == 2


def test_tmima_mideniko() -> None:
    """Τμήμα μηδενικού μήκους (συμβαίνει στα DXF) αγνοείται, δεν ρίχνει την εντολή."""
    toixoi = [((0.0, 0.6), (3.0, 0.6)), ((1.0, 1.0), (1.0, 1.0))]
    kouz = [((0.0, 0.0), (3.0, 0.0)), ((1.5, 0.0), (1.5, 0.6)), ((2.0, 2.0), (2.0, 2.0))]
    kz, _ = anagnorisi(kouz, toixoi, Parametroi())
    assert [k.platos_m for k in kz[0].kommatia] == [1.5, 1.5]


def test_erker(tmp_path: Path) -> None:
    """Ο χώρος σταματά πριν από το σκέλος του Γ (έρκερ): η κουζίνα μένει ολόκληρη και πάει στον χώρο με τη
    μεγαλύτερη επικάλυψη, με το ακίνητό του."""
    dxf = _dxf(tmp_path / "katopsi.dxf")
    ifc = _ifc(tmp_path / "montelo.ifc", d2=(6000, 0, 11000, 3000))
    d = kouzines(dxf, ifc, tmp_path / "exodos").anafora
    k2 = d["kouzines"][1]
    assert (k2["morfi"], k2["xoros"], k2["akinita"]) == ("Γ", "Σαλόνι Δ2", ["Δ2"])
    assert len(k2["kommatia"]) == 5
    assert not [x for x in d["prosoxi"] if x["kouzina"] == "K02"]


def _anagnwrisi_538() -> tuple[str, ...] | None:
    """Τα προθέματα αναγνώρισης του ελέγχου κουζίνας (#538), αν υπάρχει ήδη στον κώδικα."""
    import json
    from importlib import resources

    try:
        kan = json.loads((resources.files("pagonis_bim.meleti") / "kanones_domation.json").read_text("utf-8"))
    except (ModuleNotFoundError, FileNotFoundError):
        return None

    def vres(x: Any) -> Any:
        if isinstance(x, dict):
            if "anagnwrisi" in x:
                return x["anagnwrisi"]
            for v in x.values():
                if (r := vres(v)) is not None:
                    return r
        return None

    r = vres(kan)
    if r is None:
        return None
    timi = r["timi"] if isinstance(r, dict) else r
    return tuple(str(v).upper() for v in timi)


def test_onomata_ston_elegxo_538(eisodoi: tuple[Path, Path], tmp_path: Path) -> None:
    """Κοινό τεστ #537 ↔ #538: κάθε κομμάτι της εξόδου αναγνωρίζεται ως έπιπλο κουζίνας από το όνομα."""
    anagnwrisi = _anagnwrisi_538() or ("ΚΟΥΖ_", "ΨΥΓΕΙΟ")
    dxf, ifc = eisodoi
    d = kouzines(dxf, ifc, tmp_path / "exodos").anafora
    onomata = [k["onoma"] for kz in d["kouzines"] for k in kz["kommatia"]]
    assert onomata
    assert all(any(a in n.upper() for a in anagnwrisi) for n in onomata), onomata
    f = ifcopenshell.open(str(tmp_path / "exodos" / d["exodos"]["arxeio"]))
    assert sorted(e.Name for e in f.by_type("IfcFurniture")) == sorted(onomata)
