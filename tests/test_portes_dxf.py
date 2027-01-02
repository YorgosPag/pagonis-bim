"""ΠΡΟΣΒ-01 μέρος 1, `portes-dxf`: τόξα πορτών DXF ↔ IfcDoor (μόνο συνθετικά IFC / DXF στο tmp_path)."""

from __future__ import annotations

import dataclasses
import hashlib
import json
from pathlib import Path
from typing import Any

import ifcopenshell.api.aggregate
import ifcopenshell.api.geometry
import ifcopenshell.api.root
import numpy as np
import pytest
from ezdxf.filemanagement import new as neo_dxf
from ezdxf.filemanagement import readfile

from pagonis_bim.cli import main
from pagonis_bim.koufomata import apografi as ap
from pagonis_bim.koufomata import portes_dxf as pd
from pagonis_bim.plegma import plegmata
from test_koufomata_apografi import Mont

PROTYPO = r"^F(\d+)\.dxf$"


def _porta(m: Mont, onoma: str, x0: float, platos: float, tag: str) -> None:
    """Μονόφυλλη πόρτα με μέρη: μεντεσέδες στο x0, χερούλι προς +y (ανοίγει προς ΣΑΛΟΝΙ)."""
    d = m.stoixeio("IfcDoor", onoma, [], tag=tag)
    x1 = x0 + platos
    m.stoixeio("IfcMember", f"ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_{tag}", [(x0, 0.05, 0, x1, 0.15, 2.1)], gonios=d)
    m.stoixeio("IfcDiscreteAccessory", f"ΜΕΝΤΕΣΕΣ_ΕΠΑΝΩ_{tag}", [(x0, 0.15, 1.8, x0 + 0.03, 0.18, 1.9)], gonios=d)
    m.stoixeio("IfcDiscreteAccessory", f"ΜΕΝΤΕΣΕΣ_ΚΑΤΩ_{tag}", [(x0, 0.15, 0.3, x0 + 0.03, 0.18, 0.4)], gonios=d)
    m.stoixeio("IfcDiscreteAccessory", f"ΧΕΡΟΥΛΙ_{tag}", [(x1 - 0.1, 0.15, 1.0, x1 - 0.05, 0.2, 1.1)], gonios=d)


def _ergo(tmp_path: Path) -> tuple[Path, Path, Path]:
    m = Mont()
    m.stoixeio("IfcWall", "ΤΟΙΧΟΣ", [(0, 0, 0, 17, 0.2, 3)])
    m.stoixeio("IfcSpace", "ΣΑΛΟΝΙ", [(0, 0.2, 0, 17, 5, 0.01)])
    m.stoixeio("IfcSpace", "ΕΞΩ", [(0, -5, 0, 17, 0, 0.01)])
    _porta(m, "ΠΟΡΤΑ_ΣΩΣΤΗ", 1.0, 0.9, "Π1")
    _porta(m, "ΠΟΡΤΑ_ΠΛΑΤΟΣ", 3.0, 0.9, "Π2")
    _porta(m, "ΠΟΡΤΑ_ΧΩΡΙΣ_ΤΟΞΟ", 5.0, 0.9, "Π3")
    _porta(m, "ΠΟΡΤΑ_ΜΕΤΑΤΟΠΙΣΜΕΝΗ", 10.0, 0.9, "Π4")
    _porta(m, "ΠΟΡΤΑ_ΦΟΡΑ", 13.0, 0.9, "Π5")
    m.stoixeio("IfcWindow", "ΠΑΡΑΘΥΡΟ", [(15.0, 0.05, 1.0, 16.0, 0.15, 2.2)], tag="Π6")
    ifc = m.grapse(tmp_path / "m.ifc")

    dx = tmp_path / "dxf"
    dx.mkdir()
    d = neo_dxf()
    msp = d.modelspace()
    msp.add_arc((1.0, 0.2), 0.9, 0, 90, dxfattribs={"layer": "A-DOOR"})  # σωστή
    msp.add_arc((3.0, 0.2), 0.8, 0, 90, dxfattribs={"layer": "A-DOOR"})  # άλλο πλάτος
    msp.add_arc((8.0, 0.2), 0.9, 0, 90, dxfattribs={"layer": "A-DOOR"})  # λείπει από το μοντέλο
    msp.add_arc((11.3, 0.2), 0.9, 0, 90, dxfattribs={"layer": "A-DOOR"})  # 0,40 μ. έξω από την Π4
    msp.add_arc((13.0, 0.0), 0.9, 270, 360, dxfattribs={"layer": "A-DOOR"})  # ανοίγει προς ΕΞΩ
    msp.add_arc((15.0, 0.2), 0.5, 0, 90, dxfattribs={"layer": "A-GLAZ"})  # παράθυρο: αγνοείται
    msp.add_arc((8.0, 0.2), 0.9, 0, 90, dxfattribs={"layer": "A-DOOR-2"})  # ίδιο τόξο δεύτερη φορά: μετρά μία
    d.saveas(dx / "F1.dxf")
    isxyon = tmp_path / "ISXYON.sha256"
    isxyon.write_text(f"{hashlib.sha256((dx / 'F1.dxf').read_bytes()).hexdigest()}  F1.dxf\n", encoding="utf-8")
    return ifc, dx, isxyon


def _ana_eidos(sy: pd.Sygkrisi) -> dict[str, list[pd.Eyrima]]:
    res: dict[str, list[pd.Eyrima]] = {}
    for e in sy.eyrimata:
        res.setdefault(e.eidos, []).append(e)
    return res


def test_ena_evrima_ana_eidos(tmp_path: Path) -> None:
    ifc, dx, isxyon = _ergo(tmp_path)
    sy = pd.sygkrine(ifc, dx, isxyon, protypo=PROTYPO)
    e = _ana_eidos(sy)
    assert sy.metrisi() == {
        pd.E_LEIPEI: 1,
        pd.E_PERISSEYEI: 1,
        pd.E_ALLI_THESI: 1,
        pd.E_PLATOS: 1,
        pd.E_FORA: 1,
        pd.E_AGNOSTI_FORA: 0,
        pd.E_EKTOS: 0,
        pd.E_DEN_SYGKRITHIKE: 0,
    }
    assert e[pd.E_PERISSEYEI][0].tag == "Π3"
    assert e[pd.E_PLATOS][0].tag == "Π2" and e[pd.E_PLATOS][0].platos_dxf == pytest.approx(0.8)
    assert e[pd.E_ALLI_THESI][0].tag == "Π4" and e[pd.E_ALLI_THESI][0].apostasi == pytest.approx(0.4, abs=0.01)
    assert e[pd.E_FORA][0].tag == "Π5" and "ΕΞΩ" in e[pd.E_FORA][0].fora_dxf
    assert 7.9 < e[pd.E_LEIPEI][0].x < 8.9
    assert all(x.tag != "Π1" for x in sy.eyrimata)  # η σωστή πόρτα δεν δίνει εύρημα
    assert sy.portes == 5 and sy.toxa == 7  # 7 τόξα στο DXF, το διπλό μετρά μία φορά στα ευρήματα
    p = sy.pigies[0]
    assert (p.orofos, p.arxeio, p.sha256) == ("01", "F1.dxf", hashlib.sha256((dx / "F1.dxf").read_bytes()).hexdigest())
    assert p.imerominia.endswith("+00:00")


def test_anoxes_einai_parametroi(tmp_path: Path) -> None:
    ifc, dx, isxyon = _ergo(tmp_path)
    # μεγαλύτερη ανοχή πλάτους: η Π2 περνά· μικρότερη ανοχή θέσης: η Π4 γίνεται «λείπει» + «περισσεύει»
    sy = pd.sygkrine(ifc, dx, isxyon, protypo=PROTYPO, anoxes=pd.Anoxes(platos=0.15, thesi=0.2))
    m = sy.metrisi()
    assert (m[pd.E_PLATOS], m[pd.E_ALLI_THESI], m[pd.E_LEIPEI], m[pd.E_PERISSEYEI]) == (0, 0, 2, 2)


def test_stroseis_einai_parametros(tmp_path: Path) -> None:
    """Εξαγωγή με στρώσεις από το χρώμα: με άλλες στρώσεις δεν διαβάζεται κανένα τόξο, όλες οι πόρτες «περισσεύουν»."""
    ifc, dx, isxyon = _ergo(tmp_path)
    sy = pd.sygkrine(ifc, dx, isxyon, protypo=PROTYPO, stroseis=("COLOR_41",))
    assert (sy.toxa, sy.metrisi()[pd.E_PERISSEYEI], sy.stroseis) == (0, 5, ("COLOR_41",))
    sy = pd.sygkrine(ifc, dx, isxyon, protypo=PROTYPO, stroseis=("a-door",))
    assert sy.toxa == 6 and json.loads(pd.json_bytes(sy))["stroseis_dxf"] == ["a-door"]


def test_dyo_monofylles_den_einai_difylli(tmp_path: Path) -> None:
    """Δύο γειτονικές μονόφυλλες με μεντεσέδες στη μέση (0,30 μ.) πέφτουν στο ίδιο άνοιγμα του IFC: η πόρτα κρατά
    ένα τόξο, το άλλο μετρά «λείπει», όχι «πλάτος 1,60».
    Πραγματική δίφυλλη (μεντεσέδες σε απόσταση 2 × 0,80) μένει μία."""
    m = Mont()
    m.stoixeio("IfcWall", "ΤΟΙΧΟΣ", [(0, 0, 0, 10, 0.2, 3)])
    m.stoixeio("IfcSpace", "ΣΑΛΟΝΙ", [(0, 0.2, 0, 10, 5, 0.01)])
    _porta(m, "ΠΟΡΤΑ_ΜΕΣΗ", 1.0, 1.1, "Π1")
    _porta(m, "ΠΟΡΤΑ_ΔΙΦΥΛΛΗ", 5.0, 1.6, "Π2")
    ifc = m.grapse(tmp_path / "m.ifc")
    dx = tmp_path / "dxf"
    dx.mkdir()
    d = neo_dxf()
    msp = d.modelspace()
    msp.add_arc((1.40, 0.2), 0.8, 90, 180, dxfattribs={"layer": "A-DOOR"})  # προς −x
    msp.add_arc((1.70, 0.2), 0.8, 0, 90, dxfattribs={"layer": "A-DOOR"})  # προς +x
    msp.add_arc((5.0, 0.2), 0.8, 0, 90, dxfattribs={"layer": "A-DOOR"})  # δίφυλλη: αριστερό φύλλο
    msp.add_arc((6.6, 0.2), 0.8, 90, 180, dxfattribs={"layer": "A-DOOR"})  # δίφυλλη: δεξί φύλλο
    d.saveas(dx / "F1.dxf")
    isxyon = tmp_path / "ISXYON.sha256"
    isxyon.write_text(f"{hashlib.sha256((dx / 'F1.dxf').read_bytes()).hexdigest()}  F1.dxf\n", encoding="utf-8")
    sy = pd.sygkrine(ifc, dx, isxyon, protypo=PROTYPO, perioxi=(None, None, None, None))
    e = _ana_eidos(sy)
    assert all(x.platos_dxf != pytest.approx(1.6) for x in e.get(pd.E_PLATOS, []) if x.tag == "Π1")
    assert len(e.get(pd.E_LEIPEI, [])) + len(e.get(pd.E_ALLI_THESI, [])) == 1
    assert all(x.tag != "Π2" for x in e.get(pd.E_PLATOS, []))  # η δίφυλλη 2 × 0,80 = 1,60 ταιριάζει


def test_perioxi_sygkrisis(tmp_path: Path) -> None:
    """Δεύτερο κτίριο στο ίδιο DXF: τα τόξα του γράφονται «εκτός μοντέλου», όχι «λείπει», και δεν σβήνονται."""
    ifc, dx, isxyon = _ergo(tmp_path)
    d = readfile(dx / "F1.dxf")
    d.modelspace().add_arc((40.0, 0.2), 0.9, 0, 90, dxfattribs={"layer": "A-DOOR"})  # άλλο κτίριο
    d.saveas(dx / "F1.dxf")
    isxyon.write_text(f"{hashlib.sha256((dx / 'F1.dxf').read_bytes()).hexdigest()}  F1.dxf\n", encoding="utf-8")
    sy = pd.sygkrine(ifc, dx, isxyon, protypo=PROTYPO)
    m = sy.metrisi()
    assert (m[pd.E_LEIPEI], m[pd.E_EKTOS]) == (1, 1)
    assert "περίγραμμα μοντέλου" in pd.md_bytes(sy).decode("utf-8")
    # ρητή περιοχή: όλο το x < 50 ⇒ το τόξο μετρά ως «λείπει»
    sy = pd.sygkrine(ifc, dx, isxyon, protypo=PROTYPO, perioxi=(None, None, 50.0, None))
    assert (sy.metrisi()[pd.E_LEIPEI], sy.metrisi()[pd.E_EKTOS]) == (2, 0)
    # στενή περιοχή x < 9: οι πόρτες του μοντέλου πέρα από αυτή δεν βρίσκουν τόξο, τα τόξα τους είναι εκτός
    sy = pd.sygkrine(ifc, dx, isxyon, protypo=PROTYPO, perioxi=(None, None, 9.0, None))
    assert sy.metrisi()[pd.E_EKTOS] == 4  # Π4, Π5, παράθυρο, άλλο κτίριο
    assert json.loads(pd.json_bytes(sy))["perioxi"] == [None, None, 9.0, None]


def test_perioxi_apo_entoli(tmp_path: Path) -> None:
    ifc, dx, isxyon = _ergo(tmp_path)
    args = ["portes-dxf", str(ifc), str(dx), str(tmp_path / "o"), "--isxyon", str(isxyon), "--dxf-protypo", PROTYPO]
    assert main([*args, "--perioxi", ",,9,"]) == 0
    d = json.loads((tmp_path / "o" / pd.ARXEIO_JSON).read_text(encoding="utf-8"))
    assert d["perioxi"] == [None, None, 9.0, None] and d["metrisi"][pd.E_EKTOS] == 3
    assert main([*args, "--perioxi", "1,2,3", "--force"]) == 2
    assert main([*args, "--perioxi", "α,,,", "--force"]) == 2


def test_perigramma_arnitiko_apo_entoli(tmp_path: Path) -> None:
    """Αρνητικό --perigramma απορρίπτεται όπως οι υπόλοιπες ανοχές (#544)."""
    ifc, dx, isxyon = _ergo(tmp_path)
    args = ["portes-dxf", str(ifc), str(dx), str(tmp_path / "o"), "--isxyon", str(isxyon), "--dxf-protypo", PROTYPO]
    assert main([*args, "--perigramma", "-1", "--force"]) == 2


def _orofos(m: Mont, onoma: str) -> Any:
    """Δεύτερος, κενός όροφος στο συνθετικό IFC."""
    o = ifcopenshell.api.root.create_entity(m.f, ifc_class="IfcBuildingStorey", name=onoma)
    kt = m.f.by_type("IfcBuilding")[0]
    ifcopenshell.api.aggregate.assign_object(m.f, products=[o], relating_object=kt)
    ifcopenshell.api.geometry.edit_object_placement(m.f, product=o, matrix=np.eye(4), is_si=True)
    return o


def _dxf(dx: Path, onomata: list[str]) -> Path:
    """Ίδιο DXF με ένα τόξο για κάθε όνομα, και το αρχείο ισχύουσας πηγής τους."""
    dx.mkdir()
    grammes = []
    for onoma in onomata:
        d = neo_dxf()
        d.modelspace().add_arc((1.0, 0.2), 0.9, 0, 90, dxfattribs={"layer": "A-DOOR"})
        d.saveas(dx / onoma)
        grammes.append(f"{hashlib.sha256((dx / onoma).read_bytes()).hexdigest()}  {onoma}\n")
    isxyon = dx.parent / "ISXYON.sha256"
    isxyon.write_text("".join(grammes), encoding="utf-8")
    return isxyon


def test_orofos_me_onoma_pou_den_einai_arithmos(tmp_path: Path) -> None:
    """Όροφος «ΔΩΜΑ» με πόρτα: γράφεται «δεν συγκρίθηκε» με τον λόγο."""
    m = Mont()
    m.stoixeio("IfcWall", "ΤΟΙΧΟΣ", [(0, 0, 0, 10, 0.2, 3)])
    m.stoixeio("IfcSpace", "ΣΑΛΟΝΙ", [(0, 0.2, 0, 10, 5, 0.01)])
    _porta(m, "ΠΟΡΤΑ_01", 1.0, 0.9, "Π1")
    m.orofos = _orofos(m, "ΔΩΜΑ")
    _porta(m, "ΠΟΡΤΑ_ΔΩΜΑ", 1.0, 0.9, "Π9")
    ifc = m.grapse(tmp_path / "m.ifc")
    sy = pd.sygkrine(ifc, tmp_path / "dxf", _dxf(tmp_path / "dxf", ["F1.dxf"]), protypo=PROTYPO)
    [e] = _ana_eidos(sy)[pd.E_DEN_SYGKRITHIKE]
    assert e.orofos == "ΔΩΜΑ" and "δεν είναι αριθμός" in e.leptomeries
    assert e.leptomeries in pd.md_bytes(sy).decode("utf-8")


def test_dxf_gia_orofo_xoris_koufomata(tmp_path: Path) -> None:
    """Ο όροφος 09 υπάρχει στο IFC χωρίς κουφώματα, ο 08 δεν υπάρχει: άλλο μήνυμα για τον καθένα."""
    m = Mont()
    m.stoixeio("IfcWall", "ΤΟΙΧΟΣ", [(0, 0, 0, 10, 0.2, 3)])
    m.stoixeio("IfcSpace", "ΣΑΛΟΝΙ", [(0, 0.2, 0, 10, 5, 0.01)])
    _porta(m, "ΠΟΡΤΑ_01", 1.0, 0.9, "Π1")
    _orofos(m, "09")
    ifc = m.grapse(tmp_path / "m.ifc")
    isxyon = _dxf(tmp_path / "dxf", ["F1.dxf", "F8.dxf", "F9.dxf"])
    sy = pd.sygkrine(ifc, tmp_path / "dxf", isxyon, protypo=PROTYPO)
    minimata = {e.tag: e.leptomeries for e in _ana_eidos(sy)[pd.E_DEN_SYGKRITHIKE]}
    assert minimata == {
        "F8.dxf": "DXF «F8.dxf» χωρίς όροφο IFC 8",
        "F9.dxf": "DXF «F9.dxf»: ο όροφος IFC «09» δεν έχει κουφώματα",
    }


def test_koufoma_xoris_onoma_orofou_exei_logo() -> None:
    assert "χωρίς όνομα" in pd._logos_xoris_arithmo(" ")
    assert pd._arithmos_orofou("-01") == -1 and pd._arithmos_orofou("ΔΩΜΑ") is None


def test_orofos_ifc_xoris_dxf(tmp_path: Path) -> None:
    """Όροφος του IFC χωρίς αρχείο DXF: γράφεται εύρημα «δεν συγκρίθηκε», δεν παραλείπεται σιωπηλά (#544)."""
    m = Mont()
    m.stoixeio("IfcWall", "ΤΟΙΧΟΣ", [(0, 0, 0, 10, 0.2, 3)])
    m.stoixeio("IfcSpace", "ΣΑΛΟΝΙ", [(0, 0.2, 0, 10, 5, 0.01)])
    _porta(m, "ΠΟΡΤΑ_01", 1.0, 0.9, "Π1")
    kt = m.f.by_type("IfcBuilding")[0]
    orofos_09 = ifcopenshell.api.root.create_entity(m.f, ifc_class="IfcBuildingStorey", name="09")
    ifcopenshell.api.aggregate.assign_object(m.f, products=[orofos_09], relating_object=kt)
    ifcopenshell.api.geometry.edit_object_placement(m.f, product=orofos_09, matrix=np.eye(4), is_si=True)
    m.orofos = orofos_09
    _porta(m, "ΠΟΡΤΑ_09", 1.0, 0.9, "Π9")
    ifc = m.grapse(tmp_path / "m.ifc")

    dx = tmp_path / "dxf"
    dx.mkdir()
    d = neo_dxf()
    d.modelspace().add_arc((1.0, 0.2), 0.9, 0, 90, dxfattribs={"layer": "A-DOOR"})
    d.saveas(dx / "F1.dxf")
    isxyon = tmp_path / "ISXYON.sha256"
    isxyon.write_text(f"{hashlib.sha256((dx / 'F1.dxf').read_bytes()).hexdigest()}  F1.dxf\n", encoding="utf-8")

    sy = pd.sygkrine(ifc, dx, isxyon, protypo=PROTYPO)
    e = _ana_eidos(sy)
    xoris = [x for x in e.get(pd.E_DEN_SYGKRITHIKE, []) if x.orofos == "09"]
    assert len(xoris) == 1 and "DXF" in xoris[0].leptomeries
    assert "## Όροφοι χωρίς αντιστοιχία" in pd.md_bytes(sy).decode("utf-8")


def _tris_orofoi(tmp_path: Path) -> Path:
    """Όροφοι 01, 02 και ΔΩΜΑ με τοίχο, χώρους και πόρτα· ο 03 με πόρτα χωρίς καμία γεωμετρία."""
    m = Mont()
    orofoi = {"01": m.orofos, **{o: _orofos(m, o) for o in ("02", "ΔΩΜΑ", "03")}}
    for o in ("01", "02", "ΔΩΜΑ"):
        m.orofos = orofoi[o]
        m.stoixeio("IfcWall", f"ΤΟΙΧΟΣ_{o}", [(0, 0, 0, 10, 0.2, 3)])
        m.stoixeio("IfcStair", f"ΣΚΑΛΑ_{o}", [(7, 1, 0, 8, 3, 1)])
        m.stoixeio("IfcSpace", f"ΣΑΛΟΝΙ_{o}", [(0, 0.2, 0, 10, 5, 0.01)])
        m.stoixeio("IfcSpace", f"ΕΞΩ_{o}", [(0, -5, 0, 10, 0, 0.01)])
        _porta(m, f"ΠΟΡΤΑ_{o}", 1.0, 0.9, f"Π_{o}")
        m.stoixeio("IfcWindow", f"ΠΑΡΑΘΥΡΟ_{o}", [(4.0, 0.05, 1.0, 5.0, 0.15, 2.2)], tag=f"Κ_{o}")
    m.orofos = orofoi["03"]
    m.stoixeio("IfcDoor", "ΠΟΡΤΑ_03", [], tag="Π_03")
    return m.grapse(tmp_path / "m.ifc")


def test_geometria_mono_gia_orofous_me_dxf(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """DXF μόνο για τον 01: ένα πέρασμα γεωμετρίας, κάθε στοιχείο μία φορά, μόνο κουφώματα και χώροι του 01."""
    ifc = _tris_orofoi(tmp_path)
    perasmata: list[list[Any]] = []

    def katagrafi(f: Any, stoixeia: list[Any], **kw: Any) -> Any:
        perasmata.append(stoixeia)
        return plegmata(f, stoixeia, **kw)

    monkeypatch.setattr("pagonis_bim.koufomata.apografi.plegmata", katagrafi)
    sy = pd.sygkrine(ifc, tmp_path / "dxf", _dxf(tmp_path / "dxf", ["F1.dxf"]), protypo=PROTYPO)
    [stoixeia] = perasmata
    assert sorted(e.Name for e in stoixeia) == sorted(
        [
            "ΠΟΡΤΑ_01",
            "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_Π_01",
            "ΜΕΝΤΕΣΕΣ_ΕΠΑΝΩ_Π_01",
            "ΜΕΝΤΕΣΕΣ_ΚΑΤΩ_Π_01",
            "ΧΕΡΟΥΛΙ_Π_01",
            "ΠΑΡΑΘΥΡΟ_01",
            "ΣΑΛΟΝΙ_01",
            "ΕΞΩ_01",
        ]
    )
    # η αναφορά κρατά τα μηνύματα για τους ορόφους χωρίς DXF· ο 03 δεν έχει κούφωμα με γεωμετρία, όπως και πριν
    assert (sy.portes, sy.toxa) == (1, 1)
    assert [(e.eidos, e.orofos) for e in sy.eyrimata] == [
        (pd.E_DEN_SYGKRITHIKE, "02"),
        (pd.E_DEN_SYGKRITHIKE, "ΔΩΜΑ"),
    ]


def test_koufomata_orofon_idia_me_tin_apografi(tmp_path: Path) -> None:
    """Τα κουφώματα του ζητούμενου ορόφου βγαίνουν ίδια με την πλήρη απογραφή, εκτός από τον τοίχο (δεν ζητείται)."""
    ifc = _tris_orofoi(tmp_path)
    ola = ap.apografi(ifc)
    a = ap.koufomata_orofon(ifc, lambda onoma: onoma == "02")
    assert a.ifc_sha256 == ola.ifc_sha256 and set(a.orofoi) == set(ola.orofoi) == {"01", "02", "ΔΩΜΑ"}
    assert a.orofoi["01"] == a.orofoi["ΔΩΜΑ"] == [] and a.orofoi_ifc == ["01", "02", "03", "ΔΩΜΑ"]
    anamenomena = [dataclasses.replace(k, toixos="", toixos_gid="") for k in ola.orofoi["02"].koufomata]
    assert a.orofoi["02"] == anamenomena and len(anamenomena) == 2
    assert set(anamenomena[0].xoroi.values()) == {"ΣΑΛΟΝΙ_02", "ΕΞΩ_02"}


def test_dxf_xoris_orofo_ifc(tmp_path: Path) -> None:
    """DXF δηλωμένο για όροφο χωρίς αντίστοιχο όροφο IFC: γράφεται εύρημα «δεν συγκρίθηκε» (#544)."""
    ifc, dx, isxyon = _ergo(tmp_path)
    d = neo_dxf()
    d.modelspace().add_arc((1.0, 0.2), 0.9, 0, 90, dxfattribs={"layer": "A-DOOR"})
    d.saveas(dx / "F9.dxf")
    isxyon.write_text(
        isxyon.read_text(encoding="utf-8") + f"{hashlib.sha256((dx / 'F9.dxf').read_bytes()).hexdigest()}  F9.dxf\n",
        encoding="utf-8",
    )
    sy = pd.sygkrine(ifc, dx, isxyon, protypo=PROTYPO)
    e = _ana_eidos(sy)
    xoris = [x for x in e.get(pd.E_DEN_SYGKRITHIKE, []) if x.tag == "F9.dxf"]
    assert len(xoris) == 1 and xoris[0].orofos == "9" and "IFC" in xoris[0].leptomeries


def test_stasi_se_allo_sxedio(tmp_path: Path) -> None:
    ifc, dx, isxyon = _ergo(tmp_path)
    isxyon.write_text(f"{'0' * 64}  F1.dxf\n", encoding="utf-8")
    with pytest.raises(ValueError, match="άλλο αρχείο από το ισχύον"):
        pd.sygkrine(ifc, dx, isxyon, protypo=PROTYPO)
    isxyon.write_text(f"{'0' * 64}  F9.dxf\n", encoding="utf-8")
    with pytest.raises(ValueError, match="δεν είναι δηλωμένο") as e:
        pd.sygkrine(ifc, dx, isxyon, protypo=PROTYPO)
    assert "F9.dxf: δηλώνεται ως ισχύον αλλά δεν βρέθηκε" in str(e.value)
    isxyon.write_text("όχι sha\n", encoding="utf-8")
    with pytest.raises(ValueError, match="γραμμή 1"):
        pd.sygkrine(ifc, dx, isxyon, protypo=PROTYPO)


def test_entoli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc, dx, isxyon = _ergo(tmp_path)
    out = tmp_path / "out"
    args = ["portes-dxf", str(ifc), str(dx), str(out), "--isxyon", str(isxyon), "--dxf-protypo", PROTYPO]
    assert main(args) == 0
    assert "λείπει 1" in capsys.readouterr().out
    d = json.loads((out / pd.ARXEIO_JSON).read_text(encoding="utf-8"))
    assert d["pigies_dxf"][0]["arxeio"] == "F1.dxf" and d["metrisi"][pd.E_PERISSEYEI] == 1
    assert (out / pd.ARXEIO_CSV).read_bytes().startswith(b"\xef\xbb\xbf")
    assert "F1.dxf" in (out / pd.ARXEIO_MD).read_text(encoding="utf-8")
    assert main(args) == 2  # υπάρχει ήδη
    isxyon.write_text(f"{'1' * 64}  F1.dxf\n", encoding="utf-8")
    assert main([*args, "--force"]) == 2
    assert "δεν είναι η ισχύουσα" in capsys.readouterr().err
