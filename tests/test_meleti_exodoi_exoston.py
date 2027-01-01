"""#545: κάθε εξώστης όπου βγάζει πόρτα του ακινήτου μπαίνει στη μελέτη, με τις πόρτες του.

Μόνο συνθετικό IFC στο tmp_path· κανένα δεδομένο έργου.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.guid
import pytest
from shapely.geometry import Polygon, box

from pagonis_bim.meleti.paragogi import diavase, meleti_akinitou, parametroi
from test_meleti_akiniton import AK, ALLAGES, GEITONAS, Z, _montelo
from test_meleti_teliko_dapedo import _emvadon, _xoros
from test_symfiliosi import Mont

DEYTERI = (5, -0.75, 8, -0.25)  # 1,5 τ.μ., χωριστή από την πλάκα του _montelo (0, -1.5, 4, -0.25)
TOY_GEITONA = (7.5, -1.5, 14, -0.25)  # κυρίως μπροστά στον γείτονα


def _plaka(m: Mont, k: tuple[float, float, float, float]) -> None:
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_2_09", "02", [(k[0], k[1], Z - 0.2, k[2], k[3], Z)])


def _koufoma(m: Mont, x0: float, x1: float, klasi: str = "IfcDoor") -> str:
    """Κούφωμα στη νότια όψη· το GlobalId του."""
    return str(m.stoixeio(klasi, f"ΚΟΥΦΩΜΑ_{x0}", "02", [(x0, -0.2, Z, x1, -0.05, Z + 2.4)]).GlobalId)


def _mpalkonoporta(m: Mont) -> str:
    return next(str(e.GlobalId) for e in m.f.by_type("IfcDoor") if e.Name == "ΜΠΑΛΚΟΝΟΠΟΡΤΑ_1")


def _orio(m: Mont, xoros: str, porta: str) -> None:
    m.f.create_entity(
        "IfcRelSpaceBoundary",
        GlobalId=ifcopenshell.guid.new(),
        RelatingSpace=next(x for x in m.f.by_type("IfcSpace") if x.Name == xoros),
        RelatedBuildingElement=m.f.by_guid(porta),
        PhysicalOrVirtualBoundary="PHYSICAL",
        InternalOrExternalBoundary="EXTERNAL",
    )


def _meleti(tmp_path: Path, m: Mont, kod: str = AK) -> dict[str, Any]:
    p = parametroi(ALLAGES)
    f = ifcopenshell.open(str(m.grapse(tmp_path / "s.ifc")))
    return meleti_akinitou(diavase(f, p, nimata=1), kod, p).dedomena


def _elleipseis(d: dict[str, Any]) -> list[str]:
    return [x for x in d["paragogi"]["elleipsi"] if x.startswith("εξώστης:")]


def test_exodos_se_dyo_exostes(tmp_path: Path) -> None:
    m = _montelo()
    _plaka(m, DEYTERI)
    m.stoixeio("IfcRailing", "ΤΖΑΜΙ_2_09", "02", [(5, -0.75, Z, 8, -0.7, Z + 1)])
    porta = _koufoma(m, 6, 7)
    d = _meleti(tmp_path, m)
    assert [(e["area"], e["portes"]) for e in d["exostes"]] == [(5.0, [_mpalkonoporta(m)]), (1.5, [porta])]
    assert Polygon(d["exostes"][1]["p"]).equals(box(500, -75, 800, -25))
    assert Polygon(d["balc_p"]).equals(box(0, -150, 400, -25)) and d["balc"] == [0.0, -150.0, 400.0, -25.0]
    assert [500.0, -75.0, 800.0, -70.0] in d["parapets"]
    assert _emvadon(d).endswith("εξώστες (2) 6,50 τ.μ.")
    assert _elleipseis(d) == []


@pytest.mark.parametrize("klasi", [None, "IfcWindow"])
def test_deyteros_xoris_exodo_grafetai(tmp_path: Path, klasi: str | None) -> None:
    """Το παράθυρο δεν είναι έξοδος· ο εξώστης δεν μετρά, αλλά δεν χάνεται σιωπηλά."""
    m = _montelo()
    _plaka(m, DEYTERI)
    if klasi:
        _koufoma(m, 6, 7, klasi)
    d = _meleti(tmp_path, m)
    assert "exostes" not in d and _emvadon(d).endswith("εξώστης 5,00 τ.μ.")
    (el,) = _elleipseis(d)
    assert "δεν έχουν πόρτα" in el and "1,50 τ.μ." in el


def test_xoris_kamia_porta_menei_o_kyrios(tmp_path: Path) -> None:
    m = _montelo()
    _plaka(m, DEYTERI)
    m.f.remove(m.f.by_guid(_mpalkonoporta(m)))
    d = _meleti(tmp_path, m)
    assert Polygon(d["balc_p"]).equals(box(0, -150, 400, -25)) and "exostes" not in d
    assert len(_elleipseis(d)) == 1


def test_koinos_me_geitona(tmp_path: Path) -> None:
    """Η πλάκα είναι κυρίως του γείτονα, όμως βγάζει εκεί και δική μας πόρτα· μετρά στα δύο ακίνητα."""
    m = _montelo()
    _plaka(m, TOY_GEITONA)
    _koufoma(m, 10, 11)  # του γείτονα
    assert "exostes" not in _meleti(tmp_path, m)
    diki = _koufoma(m, 7.5, 7.95)
    d = _meleti(tmp_path, m)
    assert [(e["area"], e["portes"]) for e in d["exostes"]] == [(5.0, [_mpalkonoporta(m)]), (8.12, [diki])]
    # ο κύριος εξώστης μένει ο δικός μας, αν και ο κοινός είναι μεγαλύτερος
    assert Polygon(d["balc_p"]).equals(box(0, -150, 400, -25)) and d["balc"] == [0.0, -150.0, 400.0, -25.0]
    (el,) = _elleipseis(d)
    assert "κοινός με άλλο ακίνητο" in el and "8,12 τ.μ." in el
    g = _meleti(tmp_path, m, GEITONAS)
    assert Polygon(g["balc_p"]).equals(box(750, -150, 1400, -25)) and "exostes" not in g


def test_koinos_pou_akoumpa_ton_diko_mas(tmp_path: Path) -> None:
    """Η πλάκα μπροστά στον γείτονα συνεχίζει τη δική μας: ο κύριος μένει ίδιος και τίποτα δεν μετρά δύο φορές."""
    m = _montelo()
    _plaka(m, (4, -1.5, 7.6, -0.25))  # συνεχίζει τη δική μας και πατά 0,10 μ. πάνω στην πλάκα του γείτονα
    _plaka(m, TOY_GEITONA)
    prin = _meleti(tmp_path, m)
    assert "exostes" not in prin and Polygon(prin["balc_p"]).equals(box(0, -150, 760, -25))
    diki = _koufoma(m, 7.65, 7.95)
    d = _meleti(tmp_path, m)
    assert d["balc"] == prin["balc"] and d["balc_p"] == prin["balc_p"]
    assert [(e["area"], e["portes"]) for e in d["exostes"]] == [(9.5, [_mpalkonoporta(m)]), (8.0, [diki])]


def test_orio_xorou_proigeitai(tmp_path: Path) -> None:
    """Ο χώρος δηλώνει την πόρτα του, αν και η γεωμετρία δεν τη φτάνει· πόρτα του γείτονα στο όριο δεν γράφεται."""
    m = _montelo()
    _xoros(m, "ΕΞΩΣΤΗΣ", (0, -1.5, 4, -0.25))
    _xoros(m, "ΕΞΩΣΤΗΣ", (6, -1.25, 8, -0.25))
    porta, geitona = _koufoma(m, 4.6, 5.4), _koufoma(m, 10, 11)
    d = _meleti(tmp_path, m)
    assert [e["portes"] for e in d["exostes"]] == [[_mpalkonoporta(m)], []]
    assert any("μετρούν, χωρίς πόρτα" in x and "2,00 τ.μ." in x for x in _elleipseis(d))
    assert any("χωρίς εξώστη στο μοντέλο: 1" in x for x in _elleipseis(d))
    for gid in (porta, geitona):
        _orio(m, "ΕΞΩΣΤΗΣ (6, -1.25, 8, -0.25)", gid)
    d = _meleti(tmp_path, m)
    assert [e["portes"] for e in d["exostes"]] == [[_mpalkonoporta(m)], [porta]]
    assert _elleipseis(d) == []
