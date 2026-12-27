"""ΜΕΛ-IFC-2γ (#467): στοιχεία μελέτης από το IFC (Pagonis_MeletiAkinitou / Pagonis_MeletiErgou) και `ids/MELETI.ids`.

Μόνο συνθετικό IFC στο tmp_path· κανένα δεδομένο έργου.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.pset

from pagonis_bim.ids import elegxos
from pagonis_bim.meleti.paragogi import (
    PSET_MELETIS_AKINITOU,
    PSET_MELETIS_ERGOU,
    diavase,
    meleti_akinitou,
    parametroi,
    stoixeia_meletis,
)
from test_meleti_akiniton import AK, ALLAGES, _montelo
from test_symfiliosi import Mont

IDS = Path(__file__).resolve().parents[1] / "ids" / "MELETI.ids"
AKINITOU = {"Parallagh": "Π-δοκιμή", "Apofaseis": "Α-δοκιμή", "Ekdosi": "07", "ElegxeEnekrine": "Ε-δοκιμή"}
ERGOU = {"Meletitis": "Μ-δοκιμή", "Protypa": "Πρ-δοκιμή"}


def _pset(m: Mont, e: Any, onoma: str, times: dict[str, str]) -> None:
    ps = ifcopenshell.api.pset.add_pset(m.f, product=e, name=onoma)
    ifcopenshell.api.pset.edit_pset(m.f, pset=ps, properties=times)


def _akinito(m: Mont) -> Any:
    return next(s for s in m.f.by_type("IfcSpace") if s.ObjectType is None and s.Name == AK)


def _me_stoixeia(akinitou: dict[str, str] | None = AKINITOU, ergou: dict[str, str] | None = ERGOU) -> Mont:
    m = _montelo()
    if akinitou is not None:
        _pset(m, _akinito(m), PSET_MELETIS_AKINITOU, akinitou)
    if ergou is not None:
        _pset(m, m.f.by_type("IfcProject")[0], PSET_MELETIS_ERGOU, ergou)
    return m


def _dedomena(m: Mont, tmp_path: Path) -> dict[str, Any]:
    ifc = m.grapse(tmp_path / "synthetiko.ifc")
    par = parametroi(ALLAGES)
    mo = diavase(ifcopenshell.open(str(ifc)), par, nimata=1)
    return meleti_akinitou(mo, AK, par, hmeromhnia="01/01/2026").dedomena


def _pedio(d: dict[str, Any], etiketa: str) -> str:
    for f in d["fields"]:
        for i in (0, 2):
            if f[i] == etiketa:
                return str(f[i + 1])
    raise AssertionError(etiketa)


def test_stoixeia_apo_to_ifc(tmp_path: Path) -> None:
    d = _dedomena(_me_stoixeia(), tmp_path)
    assert d["parallagh"] == "Π-δοκιμή"
    assert d["ekdosh"] == "07"
    assert _pedio(d, "Έκδοση") == "07 · 01/01/2026"
    assert _pedio(d, "Συνέταξε") == "Μ-δοκιμή"
    assert _pedio(d, "Έλεγξε / ενέκρινε") == "Ε-δοκιμή"
    assert _pedio(d, "Αποφάσεις") == "Α-δοκιμή"
    assert _pedio(d, "Πρότυπα") == "Πρ-δοκιμή"
    assert not any("στοιχεία μελέτης" in r[1] for r in d["res"])


def test_xoris_stoixeia_keno_kai_res(tmp_path: Path) -> None:
    """Χωρίς τα Pset: κενά πεδία (καμία σταθερά στον κώδικα) και μία γραμμή στο res για κάθε ιδιότητα."""
    d = _dedomena(_me_stoixeia(None, None), tmp_path)
    assert d["parallagh"] == "" and d["ekdosh"] == ""
    assert _pedio(d, "Έκδοση") == "01/01/2026"
    assert _pedio(d, "Συνέταξε") == "" and _pedio(d, "Πρότυπα") == ""
    leipoun = [r for r in d["res"] if "στοιχεία μελέτης" in r[1]]
    assert len(leipoun) == 6 and all(r[0] == "ΠΡΟΣΟΧΗ" for r in leipoun)
    assert any(f"{PSET_MELETIS_ERGOU}.Meletitis (IfcProject)" in r[1] for r in leipoun)


def test_merika_leipoun() -> None:
    m = _me_stoixeia({"Ekdosi": "02", "Parallagh": "  "}, {"Meletitis": "Μ"})
    times, elleipsi = stoixeia_meletis(_akinito(m), m.f)
    assert times["ekdosi"] == "02" and times["meletitis"] == "Μ"
    assert times["parallagh"] == ""  # μόνο κενά = λείπει
    assert sorted(x.split("λείπει ")[1].split(" ")[0] for x in elleipsi) == [
        f"{PSET_MELETIS_AKINITOU}.Apofaseis",
        f"{PSET_MELETIS_AKINITOU}.ElegxeEnekrine",
        f"{PSET_MELETIS_AKINITOU}.Parallagh",
        f"{PSET_MELETIS_ERGOU}.Protypa",
    ]


def _lista(m: Mont, e: Any, onoma: str, idiotita: str, times: list[str]) -> None:
    ps = ifcopenshell.api.pset.add_pset(m.f, product=e, name=onoma)
    v = [m.f.create_entity("IfcText", x) for x in times]
    ps.HasProperties = [m.f.create_entity("IfcPropertyListValue", Name=idiotita, ListValues=v)]


def test_lista_timon_ginetai_ena_keimeno(tmp_path: Path) -> None:
    """Ιδιότητα με πολλές τιμές (IfcPropertyListValue): καθαρό κείμενο στην πινακίδα, χωρίς αγκύλες και εισαγωγικά."""
    m = _me_stoixeia(None, None)
    _lista(m, _akinito(m), PSET_MELETIS_AKINITOU, "Apofaseis", ["πρώτη απόφαση", " ", "δεύτερη απόφαση"])
    _lista(m, m.f.by_type("IfcProject")[0], PSET_MELETIS_ERGOU, "Protypa", [" "])
    d = _dedomena(m, tmp_path)
    assert _pedio(d, "Αποφάσεις") == "πρώτη απόφαση · δεύτερη απόφαση"
    assert _pedio(d, "Πρότυπα") == ""  # λίστα μόνο με κενά = λείπει
    assert any(f"{PSET_MELETIS_ERGOU}.Protypa" in r[1] for r in d["res"])


def test_xoris_arxeio() -> None:
    m = _me_stoixeia(None, None)
    times, elleipsi = stoixeia_meletis(_akinito(m), None)
    assert set(times.values()) == {""} and len(elleipsi) == 6


# ---------------------------------------------------------------------------------------------------- IDS


def _apot(m: Mont, tmp_path: Path) -> dict[str, tuple[int, int]]:
    r = elegxos(m.grapse(tmp_path / "ids.ifc"), IDS)
    return {p["onoma"][:3]: (p["efarmosima"], p["apotyxies"]) for p in r.dedomena["prodiagrafes"]}


def test_ids_plires(tmp_path: Path) -> None:
    assert _apot(_me_stoixeia(), tmp_path) == {"M01": (1, 0), "M02": (1, 0)}


def test_ids_xoris_stoixeia_pernaei(tmp_path: Path) -> None:
    """Προαιρετικά σε αυτή τη φάση: χωρίς τα Pset δεν αποτυγχάνει τίποτα."""
    ap = _apot(_me_stoixeia(None, None), tmp_path)
    assert ap["M01"][1] == 0 and ap["M02"] == (0, 0)


def test_ids_misos_pset_akinitou_apotygxanei(tmp_path: Path) -> None:
    ap = _apot(_me_stoixeia({"Ekdosi": "01"}, ERGOU), tmp_path)
    assert ap["M02"] == (1, 1)
