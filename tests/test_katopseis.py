"""ΚΑΤΟΨ-DWG-01 `katopseis-dxf`: κατόψεις DXF ανά όροφο από το IFC (μόνο συνθετικά IFC, φτιαγμένα στο tmp_path)."""

from __future__ import annotations

import json
from math import hypot
from pathlib import Path
from typing import Any

import ezdxf
import ifcopenshell.api.aggregate
import ifcopenshell.api.geometry
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.guid
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.katopseis import ARXEIO_ANAFORAS, exagage, latinika, onoma_arxeiou
from pagonis_bim.katopseis import sxedio as sx
from pagonis_bim.katopseis.ifc import Orofos, diavase
from pagonis_bim.symfiliosi import dxf as dxf_anagnosi
from pagonis_bim.symfiliosi import symfiliose
from test_symfiliosi import Mont, _perimetros, _plegma

OROFOI = [("00", 0.0), ("01", 3.0), ("RF", 6.0)]


def _xoros(m: Mont, onoma: str, orofos: str, k: tuple[float, float, float, float, float, float]) -> None:
    """`IfcSpace` συναθροισμένος στον όροφο (το `Mont.stoixeio` τον θα τον έβαζε ως περιεχόμενο)."""
    f = m.f
    e = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSpace", name=onoma)
    e.LongName = onoma
    ifcopenshell.api.aggregate.assign_object(f, products=[e], relating_object=m.orofoi[orofos])
    ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=np.eye(4), is_si=False)
    v, tri = _plegma([k])
    fs = f.create_entity(
        "IfcTriangulatedFaceSet",
        Coordinates=f.create_entity("IfcCartesianPointList3D", CoordList=v.tolist()),
        Closed=True,
        CoordIndex=(tri + 1).tolist(),
    )
    rep = f.create_entity(
        "IfcShapeRepresentation",
        ContextOfItems=m.soma,
        RepresentationIdentifier="Body",
        RepresentationType="Tessellation",
        Items=[fs],
    )
    ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)


def _senario(tmp: Path) -> Path:
    """Κουτί 10 × 8 μ. ανά όροφο: περιμετρικοί τοίχοι (ο νότιος με παράθυρο), εσωτερικός με πόρτα, κολόνα, τοιχίο,
    στηθαίο, πλάκα με εξώστη, σκάλα, χώρος."""
    tmp.mkdir(parents=True, exist_ok=True)
    m = Mont(OROFOI)
    for o, z in OROFOI[:2]:
        _, b, d, a = _perimetros(0, 0, 10, 8)
        # νότιος τοίχος με παράθυρο x 2..3,5 (ποδιά 0,90, πρέκι 2,20)
        m.stoixeio(
            "IfcWall",
            f"WN{o}",
            o,
            [
                (0, 0, z, 2, 0.2, z + 2.8),
                (3.5, 0, z, 10, 0.2, z + 2.8),
                (2, 0, z, 3.5, 0.2, z + 0.9),
                (2, 0, z + 2.2, 3.5, 0.2, z + 2.8),
            ],
        )
        for i, t in enumerate((b, d, a)):
            m.stoixeio("IfcWall", f"W{o}{i}", o, [(t[0], t[1], z, t[2], t[3], z + 2.8)])
        # εσωτερικός με άνοιγμα πόρτας y 3..4 (πρέκι από 2,20)
        m.stoixeio(
            "IfcWall",
            f"WE{o}",
            o,
            [(4.9, 0.2, z, 5.1, 3, z + 2.8), (4.9, 4, z, 5.1, 7.8, z + 2.8), (4.9, 3, z + 2.2, 5.1, 4, z + 2.8)],
        )
        m.stoixeio("IfcWall", f"WS{o}", o, [(7, 3, z, 7.25, 5, z + 2.8)], predefined_type="SHEAR")
        m.stoixeio("IfcColumn", f"C{o}", o, [(8, 6, z, 8.4, 6.4, z + 2.8)])
        m.stoixeio("IfcWall", f"WP{o}", o, [(6, 1, z, 6.1, 2.5, z + 1.0)], predefined_type="PARAPET")  # χαμηλός
        p = m.stoixeio("IfcDoor", f"D{o}", o, [(4.92, 3.0, z, 5.08, 4.0, z + 2.2)])
        p.OperationType = "SINGLE_SWING_LEFT"
        m.stoixeio("IfcWindow", f"P{o}", o, [(2, 0.05, z + 0.9, 3.5, 0.15, z + 2.2)])
        m.stoixeio("IfcSlab", f"S{o}", o, [(0, -1.5, z + 2.8, 10, 8, z + 3.0)], predefined_type="FLOOR")
        m.stoixeio(
            "IfcStair", f"K{o}", o, [(5.5, 6, z + 0.18 * i, 6.5, 6.3 + 0.3 * i, z + 0.18 * (i + 1)) for i in range(5)]
        )
        m.stoixeio("IfcFlowTerminal", f"F{o}", o, [(1, 1, z + 2.5, 1.2, 1.2, z + 2.6)])  # δεν σχεδιάζεται
        _xoros(m, f"Σαλόνι {o}", o, (0.2, 0.2, z, 4.9, 7.8, z + 2.8))
    return m.grapse(tmp / "m.ifc")


@pytest.fixture(scope="module")
def exodos(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path, Any]:
    t = tmp_path_factory.mktemp("katops")
    ifc = _senario(t / "s")
    ex = t / "dxf"
    return ifc, ex, exagage(ifc, ex, png=True, nimata=1)


def test_round_trip_symfiliosi_xoris_diafores(exodos: tuple[Path, Path, Any], tmp_path: Path) -> None:
    """Η `symfiliosi` πάνω στα DXF που βγήκαν από το ίδιο IFC: 0 διαφορές τομής."""
    ifc, ex, _ = exodos
    mit = tmp_path / "mitroo.json"
    mit.write_text(json.dumps({"diafores": []}), encoding="utf-8")
    a = symfiliose(ex, ifc, mit, tmp_path / "symf", tre3imo_id="Τ1", imerominia="2026-12-21")
    assert a.anafora["evrimata"] == []
    assert a.anafora["tre3imo"]["synola"]["evrimata"] == 0
    assert len(a.mitroo["tre3imata"][0]["piges"]["dwg"]) == 2


def test_arxeia_kai_anafora(exodos: tuple[Path, Path, Any]) -> None:
    _, ex, ap = exodos
    assert sorted(p.name for p in ex.iterdir()) == sorted(
        [
            "A-FP00_m.dxf",
            "A-FP00_m.png",
            "A-FP01_m.dxf",
            "A-FP01_m.png",
            "A-FP-RF_m.dxf",
            "A-FP-RF_m.png",
            ARXEIO_ANAFORAS,
        ]
    )
    an = json.loads((ex / ARXEIO_ANAFORAS).read_text(encoding="utf-8"))
    assert an == ap.anafora
    assert [o["orofos"] for o in an["orofoi"]] == ["00", "01", "RF"]
    assert an["ifc"]["arxeio"] == "m.ifc" and len(an["ifc"]["sha256"]) == 64
    assert an["den_sxediastikan"] == {"IfcFlowTerminal": 2}
    o0 = an["orofoi"][0]
    assert o0["ypsi_tomis"] == [1.1037, 1.7037]
    assert o0["plithos"]["portes"] == 1 and o0["plithos"]["parathyra"] == 1
    assert o0["plithos"]["skales"] == 1 and o0["plithos"]["xoroi"] == 1
    assert o0["plithos"]["toixoi_provoli"] == 1  # το χαμηλό στηθαίο
    assert (ex / "A-FP00_m.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_stroseis_kai_ontotites(exodos: tuple[Path, Path, Any]) -> None:
    _, ex, _ = exodos
    d = ezdxf.readfile(ex / "A-FP00_m.dxf")
    assert d.dxfversion == "AC1032" and d.header["$INSUNITS"] == 6
    lay = d.layers.get("A-WALL-PATT")
    assert lay.color == 252
    assert d.layers.get("S-COLS").color == 1
    msp = d.modelspace()
    ana: dict[str, set[str]] = {}
    for e in msp:
        ana.setdefault(e.dxf.layer, set()).add(e.dxftype())
    assert ana["A-WALL-PATT"] == {"HATCH"} and ana["A-WALL-PATT-50"] == {"HATCH"}
    assert ana["S-COLS-PATT"] == {"HATCH"} and ana["S-COLS-PATT-50"] == {"HATCH"}
    assert {"LINE", "ARC", "LWPOLYLINE"} <= ana["A-DOOR"]
    assert ana["A-GLAZ-SILL"] == {"LINE"}
    for s in ("A-WALL", "S-COLS", "A-FLOR-STRS", "A-FLOR-STRS-OTLN", "A-FLOR-OVHD"):
        assert s in ana, s
    # η πλάκα του ορόφου (εδώ ο 01 πατά στην πλάκα του 00) στο A-FLOR-BALC
    assert {e.dxf.layer for e in ezdxf.readfile(ex / "A-FP01_m.dxf").modelspace()} >= {"A-FLOR-BALC"}
    assert ana["A-AREA"] == {"TEXT"} and ana["A-AREA-IDEN"] == {"TEXT"} and ana["G-ANNO-TITL"] == {"TEXT"}
    keimena = [e.dxf.text for e in msp.query("TEXT")]
    assert "Σαλόνι 00" in keimena and any(k.startswith("Ε = ") and "τ.μ." in k for k in keimena)
    pattern = [h.dxf.pattern_name for h in msp.query("HATCH") if h.dxf.layer.endswith("-50")]
    assert set(pattern) == {"PGH-TOUVLO", "PGH-SKYRODEMA"}
    # σκυρόδεμα και τούβλο γέρνουν αντίθετα, όπως σε κάθε άλλο σχέδιο· οι τιμές είναι του κοινού πίνακα
    grammes = {
        h.dxf.pattern_name: [
            (round(g.angle), round(hypot(*g.offset), 4), len(g.dash_length_items)) for g in h.pattern.lines
        ]
        for h in msp.query("HATCH")
        if h.pattern is not None
    }
    assert grammes == {"PGH-SKYRODEMA": [(45, 0.16, 0), (45, 0.16, 2)], "PGH-TOUVLO": [(135, 0.1, 0)]}
    assert all(h.dxf.solid_fill for h in msp.query("HATCH") if not h.dxf.layer.endswith("-50"))
    # η κολόνα και το τοιχίο στο S-COLS-PATT (όπως τα διαβάζει η συμφιλίωση)
    k = dxf_anagnosi.diavase(ex / "A-FP00_m.dxf")
    feronta = sum(g.area for g in k.gemismata["S-COLS-PATT"])
    assert feronta == pytest.approx(0.4 * 0.4 + 0.25 * 2, abs=1e-3)


def test_porta_toxo_kai_fora() -> None:
    """Πόρτα στον άξονα y: φύλλο από τον μεντεσέ, τόξο 90° προς τον χώρο."""
    st = _stoixeio("IfcDoor", (4.92, 3.0, 0, 5.08, 4.0, 2.2))
    k = sx.Katopsi(Orofos("00", 0.0), [1.1037])
    xoros = _box(0, 0, 4.9, 8)
    sx._porta(k, st, xoros)
    assert len(k.toxa) == 1
    t = k.toxa[0]
    assert t.aktina == pytest.approx(1.0, abs=1e-6)
    assert (t.telos - t.arxi) % 360 == pytest.approx(90.0)
    assert t.kentro[0] < 4.95  # ο μεντεσές στην πλευρά του χώρου (δυτικά)
    # δίφυλλη (> 1,40 μ.): δύο τόξα
    k2 = sx.Katopsi(Orofos("00", 0.0), [1.1037])
    sx._porta(k2, _stoixeio("IfcDoor", (0, 0, 0, 1.8, 0.1, 2.2)), _box(0, 0, 0, 0))
    assert len(k2.toxa) == 2
    # συρόμενη: χωρίς τόξο
    k3 = sx.Katopsi(Orofos("00", 0.0), [1.1037])
    sx._porta(k3, _stoixeio("IfcDoor", (0, 0, 0, 1.0, 0.1, 2.2), "SLIDING_TO_LEFT"), _box(0, 0, 0, 0))
    assert not k3.toxa and len(k3.grammes) == 3
    # «πόρτα» με όλες τις πόρτες του ορόφου σε ένα στοιχείο: μόνο αποτύπωμα, χωρίς σύμβολο, στην αναφορά
    k4 = sx.Katopsi(Orofos("00", 0.0), [1.1037])
    sx._porta(k4, _stoixeio("IfcDoor", (0, 0, 0, 1.0, 0.1, 2.2), extra=[(9, 5, 0, 10, 5.1, 2.2)]), _box(0, 0, 0, 0))
    assert not k4.toxa and k4.xoris_symvolo == ["X"] and k4.plithos == {"portes_xoris_symvolo": 1}
    assert {g.stroma for g in k4.grammes} == {sx.S_PORTA} and len(k4.grammes) == 2


def _box(x0: float, y0: float, x1: float, y1: float) -> Any:
    from shapely.geometry import Polygon, box

    return box(x0, y0, x1, y1) if x1 > x0 else Polygon()


def _stoixeio(
    klasi: str, k: tuple[float, ...], op: str | None = None, extra: list[tuple[float, ...]] | None = None
) -> Any:
    from pagonis_bim.katopseis.ifc import Stoixeio

    pl = _plegma([k, *(extra or [])])  # type: ignore[list-item]
    return Stoixeio("X", klasi, None, "x", op, np.eye(4), [(klasi, pl)], pl)


@pytest.mark.parametrize("kata_y", [True, False])
def test_tzami_me_anoixto_plegma_den_xanetai(kata_y: bool) -> None:
    """#556: τζάμι με δύο φύλλα που ακουμπούν και μία όψη που λείπει."""
    from pagonis_bim.katopseis.ifc import Stoixeio

    def kouti(p0: float, p1: float) -> tuple[float, ...]:
        return (p0, 0.0, 0.1, p1, 3.0, 1.3) if kata_y else (0.0, p0, 0.1, 3.0, p1, 1.3)

    v, f = _plegma([kouti(0.0, 0.01), kouti(0.01, 0.02)])  # type: ignore[list-item]
    axonas = 0 if kata_y else 1
    exo = np.isclose(v[f][:, :, axonas], 0.02).all(1)
    assert exo.sum() == 2
    pl = (v, f[~exo])
    k = sx.Katopsi(Orofos("1", 0.0), [1.2037, 1.7037])
    sx._loipa(k, Stoixeio("G", "IfcRailing", None, "x", None, np.eye(4), [("IfcRailing", pl)], pl), 0.0, 3.0)
    xy = np.array([p for g in k.grammes if g.stroma == "A-FLOR-HRAL" for p in g.simeia])
    assert np.ptp(xy[:, 1 if kata_y else 0]) == pytest.approx(3.0, abs=0.002)
    assert k.keni_tomi == (["G"] if kata_y else []) and k.plithos["loipa_tomi"] == 1


def test_kleista_me_keno_kai_mikta_stin_tomi() -> None:
    """#556: κλειστά κομμάτια κάτω και πάνω από την τομή μένουν έξω· σε μικτό στοιχείο μπαίνει και το ανοιχτό τζάμι."""
    from pagonis_bim.katopseis.ifc import Stoixeio

    def sxediase(pl: Any) -> Any:
        k = sx.Katopsi(Orofos("1", 0.0), [1.2037, 1.7037])
        sx._loipa(k, Stoixeio("G", "IfcRailing", None, "x", None, np.eye(4), [("IfcRailing", pl)], pl), 0.0, 3.0)
        return k

    keno = sxediase(_plegma([(0, 0, 0, 0.5, 0.5, 0.3), (0, 0, 2.0, 3, 3, 2.2)]))
    assert not keno.grammes and not keno.keni_tomi
    v, f = _plegma([(0, 0, 0.1, 0.01, 3, 1.3), (0.01, 0, 0.1, 0.02, 3, 1.3), (0, 5, 0, 0.1, 5.1, 1.3)])
    orizontia = np.ptp(v[f][:, :, 2], axis=1) < 1e-9
    exo = np.isclose(v[f][:, :, 0], 0.02).all(1)
    for leipei in (exo, exo | (orizontia & (v[f][:, :, 1].max(1) < 4))):
        mikto = sxediase((v, f[~leipei]))
        y = np.array([p[1] for g in mikto.grammes for p in g.simeia])
        assert (
            mikto.keni_tomi == ["G"]
            and y.min() == pytest.approx(0, abs=0.002)
            and y.max() == pytest.approx(5.1, abs=0.002)
        )


def test_onomata_arxeion() -> None:
    assert onoma_arxeiou(Orofos("5", 12.0), Path("Μοντέλο.ifc")) == "A-FP05_Montelo.dxf"
    assert onoma_arxeiou(Orofos("05", 12.0), Path("DOKIMASTIKO A.ifc")) == "A-FP05_DOKIMASTIKO_A.dxf"
    # ελληνικά ονόματα → λατινικά (#405): δύο ελληνικοί όροφοι δεν δίνουν πια το ίδιο αρχείο
    assert onoma_arxeiou(Orofos("Δώμα", 18.0), Path("m.ifc")) == "A-FP-Doma_m.dxf"
    assert onoma_arxeiou(Orofos("Υπόγειο", -3.0), Path("m.ifc")) == "A-FP-Ypogeio_m.dxf"
    assert onoma_arxeiou(Orofos("Ισόγειο", 3.0), Path("m.ifc")) == "A-FP-Isogeio_m.dxf"
    assert onoma_arxeiou(Orofos("Ευρύχωρο 1ος", 3.0), Path("m.ifc")) == "A-FP-Evrychoro-1os_m.dxf"
    assert onoma_arxeiou(Orofos("★", 3.0), Path("m.ifc")) == "A-FP-X_m.dxf"
    assert latinika("Πιλοτή γγ ΟΥ") == "Piloti ng Ou"
    assert onoma_arxeiou(Orofos("Level 2", 3.0), Path("m.ifc")) == "A-FP-Level-2_m.dxf"


def test_diavasi_montelou(exodos: tuple[Path, Path, Any]) -> None:
    m = diavase(exodos[0], nimata=1)
    assert [o.onoma for o in m.orofoi] == ["00", "01", "RF"]
    assert len(m.xoroi) == 2
    assert {s.klasi for s in m.stoixeia} >= {"IfcWall", "IfcColumn", "IfcDoor", "IfcWindow", "IfcSlab", "IfcStair"}


def test_domatia_den_mpainoun_stin_katopsi(tmp_path: Path) -> None:
    """ΔΩΜ-02: τα δωμάτια (IfcSpace «ΔΩΜΑΤΙΟ») δεν γράφονται ως χώροι ακινήτων στην κάτοψη."""
    m = Mont(OROFOI)
    m.stoixeio("IfcWall", "W", "00", [(0, 0, 0, 10, 0.2, 2.8)])
    _xoros(m, "Σαλόνι", "00", (0.2, 0.2, 0, 4.9, 7.8, 2.8))
    _xoros(m, "Α1-01", "00", (0.2, 0.2, 0, 4.9, 7.8, 2.8))
    next(s for s in m.f.by_type("IfcSpace") if s.Name == "Α1-01").ObjectType = "ΔΩΜΑΤΙΟ"
    ifc = m.grapse(tmp_path / "d.ifc")
    assert [x.onoma for x in diavase(ifc, nimata=1).xoroi] == ["Σαλόνι"]


def test_toixos_me_meri_den_gemizei_stis_portes(tmp_path: Path) -> None:
    """Τοίχος χωρίς δικό του σώμα, με μέρος που έχει `IfcOpeningElement`: η τομή μένει κενή στο άνοιγμα."""
    m = Mont(OROFOI)
    meros = m.stoixeio("IfcWall", "W.01", "00", [(0, 0, 0, 10, 0.2, 2.8)])
    porta = m.stoixeio("IfcDoor", "D", "00", [(3, 0.05, 0, 4, 0.1, 2.2)])
    opi = m.stoixeio("IfcBuildingElementProxy", "OPI", "00", [(3, -0.01, 0, 4, 0.21, 2.2)])
    f = m.f
    anoigma = ifcopenshell.api.root.create_entity(f, ifc_class="IfcOpeningElement", name="OPI")
    anoigma.ObjectPlacement, anoigma.Representation = opi.ObjectPlacement, opi.Representation
    opi.Representation = None
    f.create_entity("IfcRelVoidsElement", ifcopenshell.guid.new(), None, None, None, meros, anoigma)
    f.create_entity("IfcRelFillsElement", ifcopenshell.guid.new(), None, None, None, anoigma, porta)
    gonios = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWall", name="W")
    ifcopenshell.api.spatial.assign_container(f, products=[gonios], relating_structure=m.orofoi["00"])
    ifcopenshell.api.aggregate.assign_object(f, products=[meros], relating_object=gonios)
    mt = diavase(m.grapse(tmp_path / "t.ifc"), nimata=1)
    w = next(s for s in mt.stoixeia if s.onoma == "W")
    assert [k for k, _ in w.plegmata] == ["IfcWall"]
    k = sx.katopsi(mt, 0)
    assert sum(g.g.area for g in k.gemismata) == pytest.approx(9 * 0.2, abs=1e-3)


def test_meri_skalas_xoris_gonea(tmp_path: Path) -> None:
    """Κορυφαία IfcBuildingElementPart με ObjectType της παραμέτρου σχεδιάζονται ως σκάλα."""
    m = Mont(OROFOI)
    m.stoixeio("IfcWall", "W", "00", [(0, 0, 0, 10, 0.2, 2.8)])
    p1 = m.stoixeio("IfcBuildingElementPart", "P1", "00", [(5.5, 6, 0.0, 6.5, 6.3, 0.18)])
    p1.ObjectType = "ΣΚΑΛΙ"
    p2 = m.stoixeio("IfcBuildingElementPart", "P2", "00", [(1, 1, 0.0, 2, 1.3, 0.18)])
    p2.ObjectType = "ΑΛΛΟ"
    ifc = m.grapse(tmp_path / "p.ifc")
    mt = diavase(ifc, nimata=1)
    assert sorted(str(s.antikeimeno) for s in mt.stoixeia if s.klasi == "IfcBuildingElementPart") == ["ΑΛΛΟ", "ΣΚΑΛΙ"]
    k = sx.katopsi(mt, 0)
    assert k.plithos["skales"] == 1
    assert {g.stroma for g in k.grammes} >= {sx.S_SKALA_OTLN}
    k2 = sx.katopsi(mt, 0, meri_skalas=("ΑΛΛΟ", "ΣΚΑΛΙ"))
    assert k2.plithos["skales"] == 2
    assert sx.katopsi(mt, 0, meri_skalas=()).plithos.get("skales", 0) == 0
    # αναφορά: η τιμή της παραμέτρου γράφεται και τα σκαλιά δεν μετριούνται στα «δεν σχεδιάστηκαν»
    an = exagage(ifc, tmp_path / "a", montelo=mt).anafora
    assert an["meri_skalas"] == ["ΣΚΑΛΙ"]
    assert an["den_sxediastikan"] == {"IfcBuildingElementPart": 1}
    an2 = exagage(ifc, tmp_path / "b", montelo=mt, meri_skalas=()).anafora
    assert an2["meri_skalas"] == []
    assert an2["den_sxediastikan"] == {"IfcBuildingElementPart": 2}


def test_kanones_exodou(tmp_path: Path, exodos: tuple[Path, Path, Any]) -> None:
    ifc = exodos[0]
    ex = tmp_path / "ex"
    exagage(ifc, ex, nimata=1)
    with pytest.raises(ValueError, match="--force"):
        exagage(ifc, ex, nimata=1)
    exagage(ifc, ex, nimata=1, force=True)
    with pytest.raises(ValueError):
        exagage(ifc, tmp_path / "y", ypsi=(0.0,))


def test_entoli(tmp_path: Path, exodos: tuple[Path, Path, Any], capsys: pytest.CaptureFixture[str]) -> None:
    ifc = exodos[0]
    ex = tmp_path / "ex"
    assert main(["katopseis-dxf", str(ifc), str(ex), "--ypsi", "1.10/1.70", "--nimata", "1"]) == 0
    out = capsys.readouterr().out
    assert "A-FP00_m.dxf" in out and "3 κατόψεις" in out
    assert main(["katopseis-dxf", str(ifc), str(ex), "--nimata", "1"]) == 2
    assert "--force" in capsys.readouterr().err
    assert main(["katopseis-dxf", str(ifc), str(ex), "--nimata", "1", "--force", "--ypsi", "1,2"]) == 0
    # άρνηση: φάκελος public, μέσα σε git, έξοδος = αρχείο, IFC που λείπει
    assert main(["katopseis-dxf", str(ifc), str(tmp_path / "public" / "x")]) == 2
    (tmp_path / "repo" / ".git").mkdir(parents=True)
    assert main(["katopseis-dxf", str(ifc), str(tmp_path / "repo" / "k")]) == 2
    assert main(["katopseis-dxf", str(ifc), str(ifc)]) == 2
    assert main(["katopseis-dxf", str(tmp_path / "den.ifc"), str(tmp_path / "e")]) == 2
    err = capsys.readouterr().err
    assert "public" in err and "git" in err and "✗" in err
    for kako in ("α", "-1", "0/1.7"):
        with pytest.raises(SystemExit):
            main(["katopseis-dxf", str(ifc), str(tmp_path / "e"), "--ypsi", kako])
