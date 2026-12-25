"""ΤΟΜ-02.3: κάναβος στην τομή από το IfcGrid (συνθετικά δεδομένα): διασταύρωση με το επίπεδο, ετικέτες, ευρήματα."""

from __future__ import annotations

from pathlib import Path

import ezdxf
import ifcopenshell
import pytest

from pagonis_bim.tomi import apo_parametrous, tome
from pagonis_bim.tomi.kanavos import axones_kosmou, tomes_kanavou
from test_tomi import ftiaxe_ifc

ORISMOS = apo_parametrous("x", 2.0, "+", 5.0, "A-A")


def _me_kanavo(f: ifcopenshell.file, axones: list[tuple[str, tuple[float, float], tuple[float, float]]]) -> None:
    mm = 1000.0  # το συνθετικό IFC έχει μονάδα μήκους το mm· οι άξονες δίνονται σε μέτρα και γράφονται σε mm

    def axonas(etiketa: str, a: tuple[float, float], b: tuple[float, float]) -> ifcopenshell.entity_instance:
        pa, pb = (f.createIfcCartesianPoint((p[0] * mm, p[1] * mm)) for p in (a, b))
        return f.createIfcGridAxis(etiketa, f.createIfcPolyline([pa, pb]), True)

    thesi = f.createIfcLocalPlacement(None, f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, 0.0))))
    f.createIfcGrid(
        ifcopenshell.guid.new(), None, "Kanavos", None, None, thesi, None, [axonas(*a) for a in axones], [], None
    )


def _ifc_me_kanavo(tmp_path: Path, axones: list[tuple[str, tuple[float, float], tuple[float, float]]]) -> Path:
    arxeio = ftiaxe_ifc(tmp_path / "a.ifc")
    f = ifcopenshell.open(str(arxeio))
    _me_kanavo(f, axones)
    f.write(str(arxeio))
    return arxeio


AXONES = [
    ("1", (-1.0, 0.5), (5.0, 0.5)),  # διασταυρώνει το επίπεδο x = 2 στο y = 0,5
    ("2", (-1.0, 2.5), (5.0, 2.5)),  # διασταυρώνει στο y = 2,5
    ("B", (3.0, -1.0), (3.0, 4.0)),  # παράλληλος στην τομή (x = 3): όχι
    ("C", (3.0, 3.5), (5.0, 3.5)),  # ολόκληρος μετά το επίπεδο: όχι
]


def test_tomes_kanavou_mono_oi_diastavroumenoi() -> None:
    tomes = tomes_kanavou(AXONES, ORISMOS.location, ORISMOS.direction, None)
    assert tomes == [("1", 0.5), ("2", 2.5)]
    assert tomes_kanavou(AXONES, ORISMOS.location, ORISMOS.direction, (1.0, 3.0)) == [("2", 2.5)]  # όρια τομής


def test_tomi_me_kanavo(tmp_path: Path) -> None:
    ap = tome(_ifc_me_kanavo(tmp_path, AXONES), ORISMOS)
    d = ap.dedomena
    assert d["plaisio"]["kanavos"] == [{"etiketa": "1", "x_m": 0.5}, {"etiketa": "2", "x_m": 2.5}]
    assert "XORIS-KANAVO" not in {a["kodikos"] for a in d["anafores"]}
    assert d["layers"]["A-GRID"] == {"grammes": 2, "gemismata": 0, "keimena": 0}  # μία γραμμή ανά άξονα
    assert d["layers"]["A-GRID-IDEN"] == {"grammes": 2, "gemismata": 0, "keimena": 2}  # ένας κύκλος + ετικέτα ανά άξονα
    doc = ezdxf.read(__import__("io").StringIO(ap.dxf.decode("utf-8")))
    keimena = sorted(t.dxf.text for t in doc.modelspace().query('TEXT[layer=="A-GRID-IDEN"]'))
    assert keimena == ["1", "2"]
    assert tome(_ifc_me_kanavo(tmp_path, AXONES), ORISMOS).dxf == ap.dxf  # ίδιο IFC ⇒ ίδια bytes


def test_kanavos_xoris_diastavrosi(tmp_path: Path) -> None:
    ap = tome(_ifc_me_kanavo(tmp_path, [AXONES[2], AXONES[3]]), ORISMOS)
    kodikoi = {a["kodikos"]: a["plithos"] for a in ap.dedomena["anafores"]}
    assert kodikoi["KANAVOS-XORIS-DIASTAVROSI"] == 2
    assert ap.dedomena["plaisio"]["kanavos"] == []


def test_axones_kosmou_apo_to_ifc(tmp_path: Path) -> None:
    f = ifcopenshell.open(str(_ifc_me_kanavo(tmp_path, AXONES)))
    axones, plithos, agnostoi = axones_kosmou(f)
    assert (plithos, agnostoi) == (1, 0)
    assert len(axones) == len(AXONES)
    assert [(e, tuple(round(v, 6) for v in a), tuple(round(v, 6) for v in b)) for e, a, b in sorted(axones)] == sorted(
        AXONES
    )


@pytest.mark.parametrize("kanavos", [False])
def test_xoris_plaisio_xoris_kanavo(tmp_path: Path, kanavos: bool) -> None:
    ap = tome(_ifc_me_kanavo(tmp_path, AXONES), ORISMOS, plaisio=kanavos)
    assert "plaisio" not in ap.dedomena
    assert "A-GRID" not in ap.dedomena["layers"]


def test_diplotypoi_axones_enas_ana_thesi(tmp_path: Path) -> None:
    arxeio = _ifc_me_kanavo(tmp_path, AXONES)
    f = ifcopenshell.open(str(arxeio))
    _me_kanavo(f, AXONES)  # δεύτερος IfcGrid με ίδιους άξονες (ένας ανά όροφο)
    f.write(str(arxeio))
    ap = tome(arxeio, ORISMOS)
    assert ap.dedomena["plaisio"]["kanavos"] == [{"etiketa": "1", "x_m": 0.5}, {"etiketa": "2", "x_m": 2.5}]
    assert ap.dedomena["layers"]["A-GRID"]["grammes"] == 2
    assert ap.dedomena["layers"]["A-GRID-IDEN"]["keimena"] == 2


def test_anochi_taytotitas_kai_diaforetiki_thesi(tmp_path: Path) -> None:
    gyro = [("1", (-1.0, 0.5), (5.0, 0.5)), ("1", (-1.0, 0.5004), (5.0, 0.5004))]
    assert tomes_kanavou(gyro, ORISMOS.location, ORISMOS.direction, None) == [("1", 0.5)]  # εντός 1 χιλ.
    assert tomes_kanavou(gyro, ORISMOS.location, ORISMOS.direction, None, anochi_m=0.0001) == [
        ("1", 0.5),
        ("1", 0.5004),
    ]
    allou = [*AXONES[:1], ("1", (-1.0, 2.5), (5.0, 2.5))]  # ίδια ετικέτα, άλλη θέση: μένουν και τα δύο
    ap = tome(_ifc_me_kanavo(tmp_path, allou), ORISMOS)
    assert [k["x_m"] for k in ap.dedomena["plaisio"]["kanavos"]] == [0.5, 2.5]
    kodikoi = {a["kodikos"]: a["plithos"] for a in ap.dedomena["anafores"]}
    assert kodikoi["KANAVOS-ETIKETA-DIAFORETIKI-THESI"] == 2


def test_typos_grammis_kai_kleistos_kyklos(tmp_path: Path) -> None:
    ap = tome(_ifc_me_kanavo(tmp_path, AXONES), ORISMOS)
    doc = ezdxf.read(__import__("io").StringIO(ap.dxf.decode("utf-8")))
    assert doc.layers.get("A-GRID").dxf.linetype == "ISO04"
    assert doc.layers.get("A-GRID-IDEN").dxf.linetype == "Continuous"
    typos = doc.linetypes.get("ISO04")
    assert len(typos.pattern_tags.tags) >= 4  # παύλα, κενό, τελεία, κενό
    kykloi = list(doc.modelspace().query('LWPOLYLINE[layer=="A-GRID-IDEN"]'))
    assert len(kykloi) == 2 and all(k.closed and len(k) == 32 for k in kykloi)
    assert all(e.dxf.color == 256 for e in kykloi)  # ByLayer
    svg = ap.svg.decode("utf-8")
    assert svg.count('stroke-dasharray="24 3 0.5 3"') == 2 and 'data-layer="A-GRID-IDEN"' in svg


@pytest.mark.parametrize("fora", ["+", "-"])
def test_fora_metoxis_allazei_proshimo(tmp_path: Path, fora: str) -> None:
    orismos = apo_parametrous("x", 2.0, fora, 5.0, "A-A")
    tomes = dict(tomes_kanavou(AXONES, orismos.location, orismos.direction, None))
    assert tomes == ({"1": 0.5, "2": 2.5} if fora == "+" else {"1": -0.5, "2": -2.5})
    ap = tome(_ifc_me_kanavo(tmp_path, AXONES), orismos)
    assert {k["etiketa"]: k["x_m"] for k in ap.dedomena["plaisio"]["kanavos"]} == tomes


def test_metatopismenos_kai_strammenos_igrid(tmp_path: Path) -> None:
    arxeio = ftiaxe_ifc(tmp_path / "b.ifc")
    f = ifcopenshell.open(str(arxeio))
    mm = 1000.0
    pa, pb = (f.createIfcCartesianPoint(p) for p in ((0.0, -1.0 * mm), (0.0, 4.0 * mm)))  # τοπικός άξονας Y
    axonas = f.createIfcGridAxis("Y1", f.createIfcPolyline([pa, pb]), True)
    # τοπικό (0, y) → κόσμος: στροφή 90° (x' = -y) και μετατόπιση (2,0): ο άξονας γίνεται οριζόντιος στο y = 0
    ax = f.createIfcAxis2Placement3D(
        f.createIfcCartesianPoint((2.0 * mm, 0.0, 0.0)),
        None,
        f.createIfcDirection((0.0, 1.0, 0.0)),  # τοπικό X → κόσμου Y
    )
    f.createIfcGrid(
        ifcopenshell.guid.new(), None, "K", None, None, f.createIfcLocalPlacement(None, ax), None, [axonas], [], None
    )
    f.write(str(arxeio))
    axones, _, _ = axones_kosmou(ifcopenshell.open(str(arxeio)))
    (_, a, b) = axones[0]
    assert a == pytest.approx((3.0, 0.0), abs=1e-6) or a == pytest.approx((1.0, 0.0), abs=1e-6)  # x' = ∓y + 2
    assert b[1] == pytest.approx(0.0, abs=1e-6) and {round(a[0], 6), round(b[0], 6)} == {3.0, -2.0}


def test_axonas_ifcline_kai_agnosti_kampyli(tmp_path: Path) -> None:
    arxeio = ftiaxe_ifc(tmp_path / "c.ifc")
    f = ifcopenshell.open(str(arxeio))
    mm = 1000.0
    grammi = f.createIfcLine(
        f.createIfcCartesianPoint((-1.0 * mm, 0.5 * mm)), f.createIfcVector(f.createIfcDirection((1.0, 0.0)), 6.0 * mm)
    )
    kyklos = f.createIfcCircle(f.createIfcAxis2Placement2D(f.createIfcCartesianPoint((0.0, 0.0)), None), 1.0 * mm)
    axones = [f.createIfcGridAxis("L", grammi, True), f.createIfcGridAxis("K", kyklos, True)]
    thesi = f.createIfcLocalPlacement(None, f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, 0.0))))
    f.createIfcGrid(ifcopenshell.guid.new(), None, "Kanavos", None, None, thesi, None, axones, [], None)
    f.write(str(arxeio))
    ap = tome(arxeio, ORISMOS)
    assert ap.dedomena["plaisio"]["kanavos"] == [{"etiketa": "L", "x_m": 0.5}]
    kodikoi = {a["kodikos"]: a["plithos"] for a in ap.dedomena["anafores"]}
    assert kodikoi["KANAVOS-AXONAS-AGNOSTOS"] == 1
