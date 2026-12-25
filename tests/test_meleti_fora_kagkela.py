"""ΜΕΛ-IFC-2γ (#467): φορά πόρτας από OperationType + ObjectPlacement, κιγκλίδωμα με μέρη / σχήμα Π.

Μόνο συνθετικό IFC στο tmp_path· κανένα δεδομένο έργου.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.geometry
import ifcopenshell.api.root
import ifcopenshell.api.type
import numpy as np
import pytest

from pagonis_bim.meleti.paragogi import (
    Fora,
    _fylla_portas,
    _meri_kagkelon,
    apo_ifc_portas,
    diavase,
    fora_portas,
    meleti_akinitou,
    parametroi,
)
from test_meleti_akiniton import AK, ALLAGES, Z, _montelo
from test_symfiliosi import Mont

POR = {"diplo_onoma": "ΔΙΦΥΛΛ", "eisodos_onoma": "ΕΞΩΠΟΡΤΑ", "tmimata_toxou": 4, "dokimi_pleuras_cm": 30}
R = math.sqrt(0.5)
ORIZONTIA = [0.0, 0.0, 100.0, 0.0]


def _fora(op: str | None, gonia_moires: float) -> Fora:
    """Πόρτα στραμμένη κατά ``gonia_moires`` γύρω από τον Z: X = (cos, sin), Y = (−sin, cos)."""
    g = math.radians(gonia_moires)
    return Fora(op, (math.cos(g), math.sin(g)), (-math.sin(g), math.cos(g)))


def _ena(line: list[float], fora: Fora | None, rooms: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    fylla = _fylla_portas(line, rooms or [], False, POR, fora)
    assert len(fylla) == 1
    return fylla[0]


# ------------------------------------------------------------------------------------------------- φορά (μονάδα)


def test_left_menteses_aristera_anoigei_pros_y() -> None:
    a = _ena(ORIZONTIA, _fora("SINGLE_SWING_LEFT", 0))
    assert a["h"] == [0.0, 0.0]  # LEFT κοιτώντας προς +Y = προς τον −X
    assert a["c"] == [0.0, 100.0]  # ανοιχτό προς τον +Y


def test_right_menteses_dexia() -> None:
    a = _ena(ORIZONTIA, _fora("SINGLE_SWING_RIGHT", 0))
    assert a["h"] == [100.0, 0.0]
    assert a["c"] == [100.0, 100.0]


def test_strofi_180() -> None:
    """Στραμμένη 180°: ανοίγει προς τα κάτω (−z) και το LEFT πάει στο άλλο άκρο."""
    a = _ena(ORIZONTIA, _fora("SINGLE_SWING_LEFT", 180))
    assert a["h"] == [100.0, 0.0]
    assert a["c"] == [100.0, -100.0]
    b = _ena(ORIZONTIA, _fora("SINGLE_SWING_RIGHT", 180))
    assert b["h"] == [0.0, 0.0] and b["c"] == [0.0, -100.0]


def test_loxos_toixos() -> None:
    """Τοίχος στις 45°: η πλευρά από την προβολή του +Y στην κάθετο, ο μεντεσές από την προβολή στον X."""
    line = [0.0, 0.0, 100.0, 100.0]
    a = _ena(line, _fora("SINGLE_SWING_LEFT", 45))
    assert a["h"] == [0.0, 0.0]
    w = math.hypot(100, 100)
    assert a["c"] == [round(-w * R, 1), round(w * R, 1)]
    # ελαφρώς στραβή τοποθέτηση (50°) δίνει την ίδια πλευρά και τον ίδιο μεντεσέ
    assert _ena(line, _fora("SINGLE_SWING_LEFT", 50)) == a
    b = _ena(line, _fora("SINGLE_SWING_RIGHT", 45 + 180))
    assert b["h"] == [0.0, 0.0] and b["c"] == [round(w * R, 1), round(-w * R, 1)]


def test_xoris_operationtype_kanonas() -> None:
    """Χωρίς OperationType (ή NOTDEFINED): προς το μεγαλύτερο δωμάτιο, μεντεσές στην αρχή της γραμμής."""
    kato = [{"p": [[0, -500], [100, -500], [100, 0], [0, 0]]}]
    for fora in (None, Fora(None, (1.0, 0.0), (0.0, 1.0)), _fora("NOTDEFINED", 0)):
        a = _ena(ORIZONTIA, fora, kato)
        assert a["h"] == [0.0, 0.0] and a["c"] == [0.0, -100.0]
    assert apo_ifc_portas(Fora(None, (1.0, 0.0), (0.0, 1.0)), (1.0, 0.0)) is None


def test_y_parallilos_sti_grammi_kanonas() -> None:
    """+Y κατά μήκος της γραμμής (λάθος τοποθέτηση): δεν μαντεύουμε, ισχύει ο κανόνας."""
    assert apo_ifc_portas(_fora("SINGLE_SWING_LEFT", 90), (1.0, 0.0)) is None
    assert apo_ifc_portas(Fora("SINGLE_SWING_LEFT", None, None), (1.0, 0.0)) is None


def test_difylli_apo_operationtype() -> None:
    fylla = _fylla_portas(ORIZONTIA, [], False, POR, _fora("DOUBLE_DOOR_SINGLE_SWING", 180))
    assert [f["h"] for f in fylla] == [[0.0, 0.0], [100.0, 0.0]]
    assert all(f["c"][1] == -50.0 for f in fylla)
    # μονόφυλλη από το IFC, ακόμη κι αν το όνομα λέει δίφυλλη
    assert len(_fylla_portas(ORIZONTIA, [], True, POR, _fora("SINGLE_SWING_RIGHT", 0))) == 1


# ------------------------------------------------------------------------------------------ φορά (ανάγνωση IFC)


def _porta(m: Mont, onoma: str, op: str | None, op_typou: str | None) -> Any:
    e = m.stoixeio("IfcDoor", onoma, "02", [(0, 0, Z, 1, 0.1, Z + 2)])
    if op:
        e.OperationType = op
    if op_typou is not None:
        t = ifcopenshell.api.root.create_entity(m.f, ifc_class="IfcDoorType", name=f"T_{onoma}")
        t.OperationType = op_typou
        ifcopenshell.api.type.assign_type(m.f, related_objects=[e], relating_type=t)
    return e


def _strofi_180(m: Mont, e: Any, kentro: tuple[float, float] = (0.0, 0.0)) -> None:
    """Στροφή 180° γύρω από το ``kentro`` (κόσμος): ίδια γεωμετρία αν το κουτί είναι συμμετρικό εκεί."""
    mat = np.eye(4)
    mat[:2, :2] = [[-1, 0], [0, -1]]
    mat[:2, 3] = [2 * kentro[0], 2 * kentro[1]]
    ifcopenshell.api.geometry.edit_object_placement(m.f, product=e, matrix=mat, is_si=True)


def test_fora_portas_typos_prota() -> None:
    m = Mont([("02", Z)])
    assert fora_portas(_porta(m, "P1", "SINGLE_SWING_LEFT", "SINGLE_SWING_RIGHT")).operation == "SINGLE_SWING_RIGHT"
    assert fora_portas(_porta(m, "P2", "SINGLE_SWING_LEFT", "NOTDEFINED")).operation == "SINGLE_SWING_LEFT"
    assert fora_portas(_porta(m, "P3", None, None)).operation is None
    assert fora_portas(_porta(m, "P4", "USERDEFINED", None)).operation is None
    e = _porta(m, "P5", "SINGLE_SWING_LEFT", None)
    _strofi_180(m, e)
    f = fora_portas(e)
    assert f.x is not None and f.y is not None
    assert np.allclose(f.x, (-1, 0)) and np.allclose(f.y, (0, -1))


def _dedomena(m: Mont, tmp_path: Path) -> dict[str, Any]:
    ifc = m.grapse(tmp_path / "synthetiko.ifc")
    par = parametroi(ALLAGES)
    mo = diavase(ifcopenshell.open(str(ifc)), par, nimata=1)
    return meleti_akinitou(mo, AK, par, protypo={"hier": [["ΕΡΓΟ", "Δοκιμή"]]}, hmeromhnia="01/01/2026").dedomena


def test_ifc_ypertera_tou_kanona(tmp_path: Path) -> None:
    """Η μπαλκονόπορτα στραμμένη 180° (ίδια γεωμετρία) με OperationType ανοίγει προς τον εξώστη, όχι προς το
    μεγαλύτερο δωμάτιο, και χωρίς «πρόταση» στο res."""
    m = _montelo()
    e = next(d for d in m.f.by_type("IfcDoor") if d.Name == "ΜΠΑΛΚΟΝΟΠΟΡΤΑ_1")
    e.OperationType = "SINGLE_SWING_LEFT"
    _strofi_180(m, e, (2.5, -0.125))
    d = _dedomena(m, tmp_path)
    a = next(x for x in d["anoigmata"] if x["code"] == "ΜΠΑΛΚΟΝΟΠΟΡΤΑ_1")
    assert a["c"][1] < a["h"][1]  # προς τον εξώστη (νότια)
    assert a["h"][0] == 300.0  # LEFT κοιτώντας νότια = ανατολικό άκρο
    assert not any("ΜΠΑΛΚΟΝΟΠΟΡΤΑ_1" in r[1] and "πρόταση" in r[1] for r in d["res"])


def test_xoris_operationtype_protasi_sto_res(tmp_path: Path) -> None:
    d = _dedomena(_montelo(), tmp_path)
    assert any("ΜΠΑΛΚΟΝΟΠΟΡΤΑ_1" in r[1] and "πρόταση" in r[1] for r in d["res"])


# ------------------------------------------------------------------------------------------------ κιγκλίδωμα


def test_kagkelo_sximatos_p(tmp_path: Path) -> None:
    """Ένα IfcRailing σε σχήμα Π γύρω από τον εξώστη: τρία ορθογώνια, όχι το κουτί του."""
    m = _montelo(kagkelo=False)
    m.stoixeio(
        "IfcRailing",
        "KAGKELO_P",
        "02",
        [(0, -1.5, Z, 4, -1.45, Z + 1), (0, -1.45, Z, 0.05, -0.25, Z + 1), (3.95, -1.45, Z, 4, -0.25, Z + 1)],
    )
    d = _dedomena(m, tmp_path)
    assert sorted(d["parapets"]) == [
        [0.0, -150.0, 400.0, -145.0],
        [0.0, -145.0, 5.0, -25.0],
        [395.0, -145.0, 400.0, -25.0],
    ]


def _me_meri(m: Mont, onoma: str, geometria_gonea: bool) -> tuple[Any, list[Any]]:
    if geometria_gonea:
        g = m.stoixeio("IfcRailing", onoma, "02", [(0, -1.5, Z, 4, -1.45, Z + 1)])
    else:
        g = ifcopenshell.api.root.create_entity(m.f, ifc_class="IfcRailing", name=onoma)
    meri = [
        m.stoixeio("IfcMember", f"{onoma}_M1", "02", [(0, -1.5, Z, 2, -1.45, Z + 1)]),
        m.stoixeio("IfcMember", f"{onoma}_M2", "02", [(2, -1.5, Z, 4, -1.45, Z + 1)]),
        m.stoixeio("IfcRailing", f"{onoma}_R", "02", [(1, -1.5, Z, 3, -1.45, Z + 1)]),
    ]
    ifcopenshell.api.aggregate.assign_object(m.f, products=meri, relating_object=g)
    return g, meri


def test_meri_kagkelon_xoris_diplometrisi() -> None:
    m = Mont([("02", Z)])
    g1, _ = _me_meri(m, "ME_GEOMETRIA", True)
    _, meri = _me_meri(m, "XORIS_GEOMETRIA", False)
    ap = _meri_kagkelon(m.f)
    assert g1 in ap
    assert not any(str(x.Name).startswith("ME_GEOMETRIA_") for x in ap)  # γονέας με σχήμα ⇒ όχι τα μέρη του
    assert {x.id() for x in ap if str(x.Name).startswith("XORIS_GEOMETRIA")} == {x.id() for x in meri}
    assert len(ap) == len({x.id() for x in ap})


@pytest.mark.parametrize("geometria_gonea", [True, False])
def test_kagkelo_me_meri(tmp_path: Path, geometria_gonea: bool) -> None:
    """IfcRailing με μέρη (με ή χωρίς δικό του σχήμα): ένα ορθογώνιο, όχι διπλό."""
    m = _montelo(kagkelo=False)
    _me_meri(m, "KAGKELO", geometria_gonea)
    d = _dedomena(m, tmp_path)
    assert d["parapets"] == [[0.0, -150.0, 400.0, -145.0]]
    assert not any("κιγκλίδωμα" in r[1] for r in d["res"])
