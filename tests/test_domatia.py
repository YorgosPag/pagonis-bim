"""ΔΩΜ-01 `domatia`: δωμάτια ως IfcSpace από τοίχους και ετικέτες κάτοψης (μόνο συνθετικά IFC / DXF στο tmp_path)."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.geometry
import ifcopenshell.api.group
import ifcopenshell.api.root
import ifcopenshell.util.element as uel
import numpy as np
import pytest
from ezdxf.filemanagement import new as neo_dxf
from shapely.geometry import Point, box

from pagonis_bim.cli import main
from pagonis_bim.domatia import ARXEIO_ANAFORAS, ARXEIO_CSV, ARXEIO_MD, KATALIXI_YPOPSIFIOU, ektelese
from pagonis_bim.domatia import perioxes as pe
from pagonis_bim.domatia.anagnosi import diavase_etiketes, diavase_ifc
from pagonis_bim.domatia.exodoi import STILES, eikona, pinakas_csv, pinakas_md
from pagonis_bim.domatia.grafi import (
    OBJECTTYPE_DOMATIOU,
    OBJECTTYPE_ZONIS,
    apotyposma_nok,
    einai_domatio,
    grapse,
    guid,
)
from pagonis_bim.entoles.domatia import elegxos_exodou
from pagonis_bim.symfiliosi.geometria import enosi
from test_symfiliosi import Mont, _perimetros, _plegma

# ------------------------------------------------------------------ συνθετικό σενάριο

OROFOI = [("00", 0.0), ("01", 3.0), ("02", 6.0)]
ESOT_KATO = (4.9, 0.2, 5.1, 3.0)  # εσωτερικός τοίχος, κάτω κομμάτι
ESOT_PANO = (4.9, 4.0, 5.1, 7.8)  # πάνω κομμάτι· ανάμεσα πόρτα (y 3..4)


def _xoros(m: Mont, onoma: str, orofos: str, k: tuple[float, ...], objecttype: str | None = None) -> Any:
    """`IfcSpace` (ακίνητο του ΝΟΚ) συναθροισμένος στον όροφο, με τριγωνικό σώμα."""
    f = m.f
    e = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSpace", name=onoma)
    e.LongName = f"Ακίνητο {onoma}"
    e.ObjectType = objecttype
    ifcopenshell.api.aggregate.assign_object(f, products=[e], relating_object=m.orofoi[orofos])
    ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=np.eye(4), is_si=False)
    v, tri = _plegma([k])  # type: ignore[list-item]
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
    return e


def _montelo(me_porta: bool = True) -> Mont:
    """Όροφος 01: κουτί 10 × 8 μ. με εσωτερικό τοίχο και πόρτα, πλάκες δαπέδου / οροφής, ένα ακίνητο (ΝΟΚ) σε ζώνη.
    Όροφος 00: μόνο τοίχοι (χωρίς κάτοψη DXF → παραλείπεται)."""
    m = Mont(OROFOI)
    for i, (x0, y0, x1, y1) in enumerate([*_perimetros(0, 0, 10, 8), ESOT_KATO, ESOT_PANO]):
        m.stoixeio("IfcWall", f"T01-{i}", "01", [(x0, y0, 3.0, x1, y1, 5.8)])
    for i, (x0, y0, x1, y1) in enumerate(_perimetros(0, 0, 10, 8)):
        m.stoixeio("IfcWall", f"T00-{i}", "00", [(x0, y0, 0.0, x1, y1, 2.8)])
    if me_porta:
        m.stoixeio("IfcDoor", "P01", "01", [(4.92, 3.0, 3.0, 5.08, 4.0, 5.1)])
    m.stoixeio("IfcSlab", "S-dapedo", "01", [(0, 0, 2.8, 10, 8, 3.0)])
    m.stoixeio("IfcSlab", "S-orofi", "02", [(0, 0, 5.8, 10, 8, 6.0)])
    a = _xoros(m, "Α1", "01", (0, 0, 3.0, 10, 8, 5.8))
    h = _xoros(m, "Η1", "01", (10, 0, 3.0, 12, 8, 3.1), objecttype="ΗΜΙΥΠΑΙΘΡΙΟΣ")
    z = ifcopenshell.api.root.create_entity(m.f, ifc_class="IfcZone", name="ΑΚ Α1")
    z.ObjectType = "ΑΚΙΝΗΤΟ"
    ifcopenshell.api.group.assign_group(m.f, products=[a, h], group=z)
    return m


def _dxf(p: Path, etiketes: list[tuple[str, float, float]], mtext: bool = False) -> Path:
    d = neo_dxf("R2018")
    msp = d.modelspace()
    for k, x, y in etiketes:
        if mtext:
            msp.add_mtext(k, dxfattribs={"layer": "A-AREA-IDEN", "insert": (x, y)})
        else:
            msp.add_text(k, dxfattribs={"layer": "A-AREA-IDEN", "insert": (x, y)})
    msp.add_text("ΑΓΝΟΕΙΤΑΙ", dxfattribs={"layer": "A-ANNO", "insert": (2, 2)})
    p.parent.mkdir(parents=True, exist_ok=True)
    d.saveas(p)
    return p


ETIKETES = [("ΣΑΛΟΝΙ", 2.0, 4.0), ("ΚΟΥΖΙΝΑ", 7.0, 4.0), ("ΑΛΛΟ ΚΤΙΡΙΟ", 40.0, 40.0)]


@pytest.fixture
def senario(tmp_path: Path) -> tuple[Path, Path]:
    (tmp_path / "ifc").mkdir()
    ifc = _montelo().grapse(tmp_path / "ifc" / "mont.ifc")
    dxf = tmp_path / "dxf"
    _dxf(dxf / "A-FP01_kat.dxf", ETIKETES)
    return ifc, dxf


# ------------------------------------------------------------------ γέφυρες / κλειστές περιοχές


def test_gefyra_eytheia_mexri_orio() -> None:
    a, b = box(0, 0, 3, 0.2), box(4, 0, 7, 0.2)
    gf = pe.gefyres(enosi([a, b]), [a, b])
    assert len(gf) == 2  # από τα δύο άκρα που κοιτάζονται
    assert all(abs(g.area - 0.2) < 1e-6 for g in gf)
    # 3 μ. κενό στην ίδια ευθεία: πάνω από το όριο → καμία γέφυρα
    c = box(6, 0, 9, 0.2)
    assert pe.gefyres(enosi([a, c]), [a, c]) == []


def test_gefyra_pros_katheto_mono_os_porta() -> None:
    a = box(0, 0, 0.2, 5)
    kontino, makrino = box(1.0, 2, 5, 2.2), box(1.5, 2, 5, 2.2)
    assert len(pe.gefyres(enosi([a, kontino]), [a, kontino])) == 1  # 0,8 μ. ≤ 1,10
    assert pe.gefyres(enosi([a, makrino]), [a, makrino]) == []  # 1,3 μ. > 1,10 προς κάθετο τοίχο


def test_gefyra_anoixti_gonia() -> None:
    a, b = box(0, 0, 0.2, 4), box(0.8, 4.5, 4, 4.7)
    gf = pe.gefyres(enosi([a, b]), [a, b])
    assert len(gf) == 1
    assert gf[0].distance(a) < 1e-6 and gf[0].distance(b) < 1e-6
    # μακριά γωνία: τίποτα
    c = box(2.5, 6.0, 6, 6.2)
    assert pe.gefyres(enosi([a, c]), [a, c]) == []


def test_gefyra_agnoei_xontro_toixoma() -> None:
    a = box(0, 0, 3, 1.0)  # «τοίχος» 1 μ. πάχος: όχι τοίχος
    assert pe.gefyres(a, [a]) == []


def _toixoi() -> list[Any]:
    return [box(*t) for t in [*_perimetros(0, 0, 10, 8), ESOT_KATO, ESOT_PANO]]


def test_kleistes_me_kai_xoris_gefyres() -> None:
    t = _toixoi()
    s = enosi(t)
    xoris = pe.kleistes("01", s)
    assert len(xoris.domatia) == 1 and xoris.gefyres == []
    me = pe.kleistes("01", s, toixoi=t)
    assert len(me.domatia) == 2 and len(me.gefyres) >= 1
    assert sorted(round(d.emvado, 1) for d in me.domatia) == [35.7, 35.7]  # 4,7 × 7,6
    assert me.kelyfos.covers(Point(5, 4))
    mikra = pe.kleistes("01", s, toixoi=t, elax=100.0)
    assert mikra.domatia == [] and len(mikra.mikra) == 2
    assert pe.kleistes("01", box(0, 0, 0, 0)).domatia == []


def test_antistoixise() -> None:
    t = _toixoi()
    p = pe.kleistes("01", enosi(t), toixoi=t)
    an = pe.antistoixise(
        p,
        [("ΣΑΛΟΝΙ", 2, 4), ("ΧΟΛ", 2, 6), ("ΚΟΥΖΙΝΑ", 7, 4), ("ΣΤΟΝ ΤΟΙΧΟ", 0.1, 4), ("ΕΞΩ", 50, 50), ("ΑΥΛΗ", 11, 4)],
        ktirio=box(0, 0, 12, 8),
    )
    aris = next(d for d in p.domatia if d.poly.covers(Point(2, 4)))
    assert aris.etiketes == ["ΧΟΛ", "ΣΑΛΟΝΙ"]  # από πάνω προς τα κάτω
    assert aris.onoma == "ΧΟΛ / ΣΑΛΟΝΙ"
    assert an.syxonevmena == [aris]
    assert [k for k, _, _ in an.xoris_kleisimo] == ["ΣΤΟΝ ΤΟΙΧΟ", "ΑΥΛΗ"]  # η αυλή μέσα στο ακίνητο
    assert an.ektos == 1
    # χωρίς ktirio η «ΑΥΛΗ» είναι έξω
    p2 = pe.kleistes("01", enosi(t), toixoi=t)
    assert pe.antistoixise(p2, [("ΑΥΛΗ", 11, 4)]).ektos == 1
    p3 = pe.kleistes("01", enosi(t), toixoi=t, elax=100.0)
    assert [k for k, _, _ in pe.antistoixise(p3, [("ΣΑΛΟΝΙ", 2, 4)]).se_mikra] == ["ΣΑΛΟΝΙ"]


def test_akinito_arithmisi_ypsi() -> None:
    d = pe.Domatio("01", box(0, 0, 4, 4))
    assert pe.akinito(d, [("Α1", box(0, 0, 3, 4)), ("Α2", box(3, 0, 10, 4))]) == "Α1"
    assert pe.akinito(d, [("Α1", box(0, 0, 1, 4))]) is None  # 25 % < 50 %
    assert pe.akinito(pe.Domatio("01", box(0, 0, 0, 0)), [("Α1", box(0, 0, 1, 1))]) is None

    dom = [pe.Domatio("01", box(x, y, x + 2, y + 2)) for x, y in [(8, 0), (0, 8), (8, 8), (0, 0)]]
    dom.append(pe.Domatio("01", box(20, 20, 22, 22), akinito="Α5"))
    pe.arithmise(dom)
    ar = {(round(d.poly.bounds[0]), round(d.poly.bounds[1])): d.arithmos for d in dom}
    assert ar == {(0, 8): "01-Κ-01", (8, 8): "01-Κ-02", (0, 0): "01-Κ-03", (8, 0): "01-Κ-04", (20, 20): "Α5-01"}

    plakes = [(2.8, 3.0, box(0, 0, 10, 10)), (5.8, 6.0, box(0, 0, 10, 10))]
    d = pe.Domatio("01", box(1, 1, 3, 3))
    pe.ypsi(d, 3.0, 6.0, plakes)
    assert (d.dapedo, d.orofi, d.pigi_ypsous) == (3.0, 5.8, "πλάκα")
    assert abs(d.ypsos - 2.8) < 1e-9
    d = pe.Domatio("01", box(20, 20, 21, 21))
    pe.ypsi(d, 3.0, 6.0, plakes)
    assert (d.dapedo, d.orofi, d.pigi_ypsous) == (3.0, 6.0, "στάθμη επόμενου ορόφου")
    # φρεάτιο: η μόνη πλάκα από πάνω είναι πολλούς ορόφους ψηλότερα → μένει στον όροφό του
    d = pe.Domatio("01", box(1, 1, 2, 2))
    pe.ypsi(d, 3.0, 6.0, [(2.8, 3.0, box(0, 0, 3, 3)), (20.8, 21.0, box(0, 0, 3, 3))])
    assert (d.orofi, d.pigi_ypsous) == (6.0, "στάθμη επόμενου ορόφου")
    pe.ypsi(d, 3.0, None, [])
    assert d.orofi == 6.0 and d.pigi_ypsous.startswith("χωρίς πλάκα")


# ------------------------------------------------------------------ ανάγνωση


def test_diavase_etiketes(tmp_path: Path) -> None:
    p = _dxf(tmp_path / "a.dxf", [("ΣΑΛΟΝΙ", 1, 2), ("  ΥΠΝΟΔΩΜΑΤΙΟ   1 ", 3, 4)])
    et = diavase_etiketes(p)
    assert [(e.keimeno, e.x, e.y) for e in et] == [("ΣΑΛΟΝΙ", 1.0, 2.0), ("ΥΠΝΟΔΩΜΑΤΙΟ 1", 3.0, 4.0)]
    q = _dxf(tmp_path / "b.dxf", [("ΚΟΥΖΙΝΑ", 5, 6)], mtext=True)
    assert [(e.keimeno, e.x, e.y, e.strosi) for e in diavase_etiketes(q)] == [("ΚΟΥΖΙΝΑ", 5.0, 6.0, "A-AREA-IDEN")]


def test_diavase_ifc() -> None:
    f = _montelo().f
    d = diavase_ifc(f, nimata=1)
    assert d.klimaka == 1.0
    assert [o.onoma for o in d.orofoi] == ["00", "01", "02"]
    assert len(d.toixoi["01"]) == 6 and len(d.toixoi["00"]) == 4
    assert d.sterea["01"].covers(Point(5.0, 3.5))  # η πόρτα κλείνει το άνοιγμα
    assert [(a.kodikos, a.orofos) for a in d.akinita] == [("Α1", "01")]  # μόνο τα ακίνητα (ObjectType κενό)
    assert sorted((p.zmin, p.zmax) for p in d.plakes) == [(2.8, 3.0), (5.8, 6.0)]
    assert d.anafores == []


def test_koufoma_me_apithanes_diastaseis_anaferetai() -> None:
    m = _montelo(me_porta=False)
    m.stoixeio("IfcDoor", "P-ola", "01", [(1.0, 1.0, 3.0, 4.0, 4.0, 5.0)])
    d = diavase_ifc(m.f, nimata=1)
    assert len(d.anafores) == 1 and "DOM-KOUFOMA-SYNTHETO" in d.anafores[0]


# ------------------------------------------------------------------ εγγραφή και ΝΟΚ


def _domatia_senariou() -> list[pe.Domatio]:
    a = pe.Domatio("01", box(0.2, 0.2, 4.9, 7.8), ["ΣΑΛΟΝΙ"], "Α1", "Α1-01", 3.0, 5.8, "πλάκα")
    b = pe.Domatio("01", box(5.1, 0.2, 9.8, 7.8), [], None, "01-Κ-01", 3.0, 6.0, "στάθμη επόμενου ορόφου")
    return [a, b]


def test_grapse_xoris_allagi_nok() -> None:
    f = _montelo().f
    prin = apotyposma_nok(f)
    assert prin[1:] == (2, 1)
    ana = grapse(f, _domatia_senariou(), sha_pigis="abc", pigi="δοκιμή", klimaka=1.0)
    assert apotyposma_nok(f) == prin
    assert [s.Name for s in ana["01"]] == ["Α1-01", "01-Κ-01"]
    sp = ana["01"][0]
    assert sp.ObjectType == OBJECTTYPE_DOMATIOU and sp.PredefinedType == "INTERNAL"
    assert sp.CompositionType == "ELEMENT" and sp.LongName == "ΣΑΛΟΝΙ"
    assert sp.GlobalId == guid("abc", "01", "Α1-01")
    assert ana["01"][1].LongName == pe.XORIS_ETIKETA
    assert uel.get_aggregate(sp).Name == "01"
    q = uel.get_psets(sp)
    assert abs(q["Qto_SpaceBaseQuantities"]["NetFloorArea"] - 4.7 * 7.6) < 1e-6
    assert abs(q["Qto_SpaceBaseQuantities"]["Height"] - 2.8) < 1e-6
    assert q["PGH_Δωμάτιο"]["Κωδικός_ακινήτου"] == "Α1"
    assert {k: v for k, v in q["Pset_SpaceCommon"].items() if k != "id"} == {
        "Reference": "Α1-01",
        "Category": "ΔΙΑΜΟΝΗ",
        "IsExternal": False,
    }
    assert abs(q["Qto_SpaceBaseQuantities"]["NetPerimeter"] - 2 * (4.7 + 7.6)) < 1e-3
    assert abs(q["Qto_SpaceBaseQuantities"]["NetVolume"] - 4.7 * 7.6 * 2.8) < 1e-3
    assert uel.get_psets(ana["01"][1])["Pset_SpaceCommon"]["Category"] == "ΛΟΙΠΑ"
    rep = sp.Representation.Representations[0]
    assert rep.RepresentationType == "SweptSolid" and abs(rep.Items[0].Depth - 2.8) < 1e-6
    zones = [z for z in f.by_type("IfcZone") if z.ObjectType == OBJECTTYPE_ZONIS]
    assert [(z.Name, [o.Name for r in z.IsGroupedBy for o in r.RelatedObjects]) for z in zones] == [
        ("ΔΩΜΑΤΙΑ Α1", ["Α1-01"]),
        ("ΚΟΙΝΟΧΡΗΣΤΑ", ["01-Κ-01"]),  # δωμάτιο χωρίς ακίνητο → κοινή ζώνη
    ]
    assert sum(1 for s in f.by_type("IfcSpace") if einai_domatio(s)) == 2
    with pytest.raises(ValueError, match="ήδη δωμάτια"):
        grapse(f, _domatia_senariou(), sha_pigis="abc", pigi="δοκιμή", klimaka=1.0)


def test_apotyposma_nok_piani_allagi() -> None:
    f = _montelo().f
    prin = apotyposma_nok(f)
    a = next(s for s in f.by_type("IfcSpace") if s.Name == "Α1")
    a.LongName = "άλλο"
    assert apotyposma_nok(f)[0] != prin[0]


# ------------------------------------------------------------------ έξοδοι


def test_exodoi() -> None:
    dom = _domatia_senariou()
    rows = list(csv.reader(io.StringIO(pinakas_csv(dom))))
    assert tuple(rows[0]) == STILES and len(rows) == 3
    assert rows[1][2:4] == ["Α1-01", "ΣΑΛΟΝΙ"] and rows[2][STILES.index("ετικέτα_DWG")] == pe.XORIS_ETIKETA
    anafora = {
        "ifc": "m.ifc",
        "sha256_ifc": "0" * 64,
        "nok": {"prin": "a" * 64, "meta": "a" * 64, "idio": True},
        "orofoi": [
            {
                "orofos": "01",
                "domatia": 2,
                "xoris_etiketa": 1,
                "syxonevmena": [{"arithmos": "Α1-01", "etiketes": ["Α", "Β|Γ"]}],
                "xoris_kleisimo": [{"keimeno": "ΧΟΛ", "x": 1.0, "y": 2.0}],
            }
        ],
        "paraleiftikan": ["00"],
    }
    md = pinakas_md(dom, anafora)
    assert "ΣΑΛΟΝΙ" in md and "ΧΟΛ" in md and "Β\\|Γ" in md and "00" in md
    png = eikona(enosi(_toixoi()), [box(4.9, 3, 5.1, 4)], dom, [("ΣΑΛΟΝΙ", 2, 4), ("ΕΞΩ", 30, 30)])
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    assert eikona(box(0, 0, 0, 0), [], [], [])[:4] == b"\x89PNG"


# ------------------------------------------------------------------ όλη η ροή και εντολή


def test_ektelese(senario: tuple[Path, Path], tmp_path: Path) -> None:
    ifc, dxf = senario
    sha = ifc.read_bytes()
    out = tmp_path / "anafores" / "domatia"
    ap = ektelese(ifc, dxf, out, nimata=1)
    assert ifc.read_bytes() == sha  # το αρχικό δεν αλλάζει
    assert sorted(d.onoma for d in ap.domatia) == ["ΚΟΥΖΙΝΑ", "ΣΑΛΟΝΙ"]
    assert all(d.akinito == "Α1" for d in ap.domatia)
    assert all(abs(d.ypsos - 2.8) < 1e-6 for d in ap.domatia)
    an = json.loads((out / ARXEIO_ANAFORAS).read_text(encoding="utf-8"))
    assert an["nok"]["idio"] is True and an["nok"]["xoroi_nok"] == 2
    assert an["paraleiftikan"] == ["00", "02"]
    assert an["orofoi"][0]["etiketes_ektos_ktiriou"] == 1
    for onoma in (ARXEIO_CSV, ARXEIO_MD, "domatia_orofos_01.png", f"mont{KATALIXI_YPOPSIFIOU}"):
        assert (out / onoma).is_file()
    g = ifcopenshell.open(str(out / f"mont{KATALIXI_YPOPSIFIOU}"))
    assert sorted(s.LongName for s in g.by_type("IfcSpace") if einai_domatio(s)) == ["ΚΟΥΖΙΝΑ", "ΣΑΛΟΝΙ"]
    assert apotyposma_nok(g) == apotyposma_nok(ifcopenshell.open(str(ifc)))
    with pytest.raises(FileExistsError):
        ektelese(ifc, dxf, out, nimata=1)
    ektelese(ifc, dxf, out, nimata=1, force=True)


def test_entoli(senario: tuple[Path, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc, dxf = senario
    out = tmp_path / "exodos"
    assert main(["domatia", str(ifc), str(dxf), str(out), "--nimata", "1"]) == 0
    s = capsys.readouterr().out
    assert "όροφος 01: 2 δωμάτια" in s and "ΝΟΚ: 2 χώροι / 1 ζώνες" in s
    assert main(["domatia", str(ifc), str(dxf), str(out), "--nimata", "1"]) == 2  # υπάρχει ήδη
    assert main(["domatia", str(tmp_path / "den.ifc"), str(dxf), str(out)]) == 2
    assert main(["domatia", str(ifc), str(dxf), str(ifc.parent)]) == 2  # δίπλα στο IFC
    assert "✗" in capsys.readouterr().err


def test_elegxos_exodou(tmp_path: Path) -> None:
    ifc = tmp_path / "m" / "a.ifc"
    ifc.parent.mkdir()
    ifc.write_text("x", encoding="utf-8")
    elegxos_exodou(ifc, tmp_path / "anafores")
    for kakos, minyma in [
        (ifc, "φάκελος"),
        (tmp_path / "public" / "x", "public"),
        (tmp_path / "10_SHARED" / "x", "10_SHARED"),
        (ifc.parent, "δίπλα"),
    ]:
        with pytest.raises(ValueError, match=minyma):
            elegxos_exodou(ifc, kakos)
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    with pytest.raises(ValueError, match="git"):
        elegxos_exodou(ifc, repo / "out")


def test_exoterikoi_xoroi() -> None:
    from pagonis_bim.domatia.katigoria import einai_exoterikos

    assert all(
        einai_exoterikos(x)
        for x in ("ΗΜΙΥΠΑΙΘΡΙΟΣ", "Εξώστης", "ΜΠΑΛΚΟΝΙ", "ΔΩΜΑ", "Δώμα ΣΤ", "ΒΕΡΑΝΤΑ", "ΤΑΡΑΤΣΑ", "Ταράτσα Β")
    )
    assert not any(einai_exoterikos(x) for x in (None, "", "ΔΩΜΑΤΙΟ", "ΣΑΛΟΝΙ", "ΥΠΝΟΔΩΜΑΤΙΟ"))
    # η ταράτσα μόνο ως πρώτη λέξη: αυτοί είναι κλειστοί χώροι
    assert not any(einai_exoterikos(x) for x in ("ΑΠΟΘΗΚΗ ΤΑΡΑΤΣΑΣ", "Κλιμακοστάσιο ταράτσας"))


def test_arithmisi_mezonetas_synexizei_apo_orofo_se_orofo() -> None:
    """ΔΩΜ-03: το «<ακίνητο>-NN» συνεχίζει από όροφο σε όροφο· κανένα όνομα δεν επαναλαμβάνεται στο κτίριο."""
    dom = [
        pe.Domatio("01", box(0, 0, 2, 2), akinito="Α1"),
        pe.Domatio("01", box(10, 0, 12, 2), akinito="Α1"),
        pe.Domatio("01", box(5, 5, 7, 7)),
        pe.Domatio("02", box(10, 0, 12, 2), akinito="Α1"),
        pe.Domatio("02", box(0, 0, 2, 2), akinito="Α1"),
        pe.Domatio("02", box(5, 5, 7, 7)),
    ]
    pe.arithmise(dom)
    assert [d.arithmos for d in dom] == ["Α1-01", "Α1-02", "01-Κ-01", "Α1-04", "Α1-03", "02-Κ-01"]
    assert len({d.arithmos for d in dom}) == len(dom)
