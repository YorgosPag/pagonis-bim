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
    assert d["layers"]["A-GRID"] == {"grammes": 4, "gemismata": 0, "keimena": 2}  # γραμμή + κύκλος ανά άξονα
    doc = ezdxf.read(__import__("io").StringIO(ap.dxf.decode("utf-8")))
    keimena = sorted(t.dxf.text for t in doc.modelspace().query('TEXT[layer=="A-GRID"]'))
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
