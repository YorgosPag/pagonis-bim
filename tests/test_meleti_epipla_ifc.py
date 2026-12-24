"""ΜΕΛ-ΕΠΙΠ-IFC (#448): έπιπλα από το IFC (IfcFurniture + Pagonis_Epiplo) στην κάτοψη μελέτης.

Μόνο συνθετικό IFC στο tmp_path (το μοντέλο του `test_meleti_akiniton`). Κανένα αρχείο μοντέλου στο git.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.spatial
import pytest
from shapely.geometry import Polygon

from pagonis_bim.ids import elegxos
from pagonis_bim.meleti import kanones as kn
from pagonis_bim.meleti.paragogi import (
    PSET_EPIPLOU,
    diavase,
    ektelese,
    meleti_akinitou,
    parametroi,
    zwnes_epiplon_ifc,
)
from test_meleti_akiniton import AK, ALLAGES, Z, _montelo, _pset

IDS = Path(__file__).resolve().parents[1] / "ids" / "EPIPLA.ids"
NTOULAPA = "ΝΤΟΥΛΑΠΑ_ΑΝΟΙΓΟΜΕΝΗ_55x140"
KREVATI = "ΚΡΕΒΑΤΙ_160_ΔΙΠΛΟ"


def _epiplo(m: Any, onoma: str, k: tuple[float, float, float, float, float, float], idiotites: dict[str, Any]) -> Any:
    e = m.stoixeio("IfcFurniture", onoma, "02", [k])
    if idiotites:
        timi = {
            n: (m.f.createIfcIdentifier(v) if n == "Kwdikos" else m.f.createIfcReal(v) if n.endswith("_cm") else v)
            for n, v in idiotites.items()
        }
        _pset(m, e, PSET_EPIPLOU, timi)
    return e


def _me_epipla(plires: bool = True) -> Any:
    """Το υπνοδωμάτιο (x 5,1–8, y 0–4) με ντουλάπα στον ανατολικό τοίχο και κρεβάτι· τα άλλα δωμάτια χωρίς έπιπλα."""
    m = _montelo()
    nt = {"Kwdikos": NTOULAPA, "Anoigma": "ΑΝΟΙΓΟΜΕΝΗ", "Fora": "ΔΕΞΙΑ", "Y0_cm": 0.0, "Y1_cm": 240.0}
    if not plires:
        nt = {"Anoigma": "ΑΝΟΙΓΟΜΕΝΗ"}
    ntoulapa = _epiplo(m, "Ντουλάπα", (7.45, 0.5, Z, 8.0, 1.9, Z + 2.4), nt)
    # η ντουλάπα ανήκει στο υπνοδωμάτιο ρητά (IfcRelContainedInSpatialStructure)· το κρεβάτι μόνο γεωμετρικά
    xwros = next(s for s in m.f.by_type("IfcSpace") if s.Name == "ΥΠΝΟΔΩΜΑΤΙΟ")
    ifcopenshell.api.spatial.assign_container(m.f, products=[ntoulapa], relating_structure=xwros)
    kr = {"Kwdikos": KREVATI, "Anoigma": "ΚΑΜΙΑ", "Y0_cm": 0.0, "Y1_cm": 50.0}
    _epiplo(m, "Κρεβάτι", (5.6, 1.95, Z, 7.2, 3.95, Z + 0.5), kr)
    return m


@pytest.fixture(scope="module")
def ifc(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _me_epipla().grapse(tmp_path_factory.mktemp("ifc_ep") / "synthetiko.ifc")


def _meleti(ifc: Path) -> dict[str, Any]:
    par = parametroi(ALLAGES)
    m = diavase(ifcopenshell.open(str(ifc)), par, nimata=1)
    return meleti_akinitou(m, AK, par).dedomena


def test_ta_dyo_epipla_tou_ifc(ifc: Path) -> None:
    d = _meleti(ifc)
    assert sorted(e["n"] for e in d["epipla"]) == sorted([NTOULAPA, KREVATI])
    assert {e["xwros"] for e in d["epipla"]} == {"ΥΠΝΟΔΩΜΑΤΙΟ"}
    nt = next(e for e in d["epipla"] if e["n"] == NTOULAPA)
    assert (nt["anoigma"], nt["fora"], nt["y0"], nt["y1"]) == ("ΑΝΟΙΓΟΜΕΝΗ", "ΔΕΞΙΑ", 0.0, 240.0)
    assert Polygon(nt["p"]).area == pytest.approx(55 * 140, rel=0.01)
    assert d["paragogi"]["epipla_ifc"] == [r["id"] for r in d["rooms"] if r["name"] == "ΥΠΝΟΔΩΜΑΤΙΟ"]
    assert not [r for r in d["res"] if r[0] == "ΠΡΟΣΟΧΗ" and "έπιπλο" in r[1]]


def test_me_kanones_mono_ta_epipla_tou_ifc_sto_ypnodwmatio(ifc: Path, tmp_path: Path) -> None:
    ap = ektelese(ifc, tmp_path / "ex", par=parametroi(ALLAGES), akinita=[AK], nimata=1, kanones=kn.diavase())
    d = ap.meletes[0].dedomena
    ypn = [e for e in d["epipla"] if e["xwros"] == "ΥΠΝΟΔΩΜΑΤΙΟ"]
    assert sorted(e["n"] for e in ypn) == sorted([NTOULAPA, KREVATI])
    # τα άλλα δωμάτια (χωρίς IfcFurniture) παίρνουν την αυτόματη πρόταση
    assert {"ΣΑΛΟΝΙ – ΚΟΥΖΙΝΑ", "ΛΟΥΤΡΟ"} <= {e["xwros"] for e in d["epipla"]}
    # η ζώνη της ντουλάπας μπροστά από την ελεύθερη πλευρά (δυτικά, 90 εκ.) και τα φύλλα της
    zwnh = next(z for z in d["zwnes"] if z["n"].startswith("ΖΩΝΗ_ΝΤΟΥΛΑΠΑ_ΑΝΟΙΓΟΜΕΝΗ"))
    x0, _, x1, _ = Polygon(zwnh["p"]).bounds
    assert (x0, x1) == pytest.approx((655.0, 745.0), abs=0.5)
    assert any(f["n"] == NTOULAPA for f in d["fylla_ntoulapas"])


def test_xwris_epipla_idia_exodos(tmp_path: Path) -> None:
    """Χωρίς IfcFurniture: καμία αλλαγή στη σελίδα (ούτε κλειδί epipla_ifc)."""
    ifc = _montelo().grapse(tmp_path / "a.ifc")
    d = _meleti(ifc)
    assert d["epipla"] == [] and "epipla_ifc" not in d["paragogi"]


def test_xwris_kwdiko_prosoxh(tmp_path: Path) -> None:
    ifc = _me_epipla(plires=False).grapse(tmp_path / "a.ifc")
    d = _meleti(ifc)
    prosoxh = [r[1] for r in d["res"] if r[0] == "ΠΡΟΣΟΧΗ"]
    assert any("Ντουλάπα" in r and "Kwdikos" in r and "από το IFC" in r for r in prosoxh)
    assert any("Fora" in r for r in prosoxh) and any("Y0_cm" in r for r in prosoxh)
    nt = next(e for e in d["epipla"] if e["n"] == "Ντουλάπα")
    assert (nt["y0"], nt["y1"]) == (0.0, 240.0)  # από τη γεωμετρία


def test_zwnes_mono_gia_typous_me_zwnh() -> None:
    d = {
        "rooms": [{"id": "Υ1", "name": "Υ", "p": [[0, 0], [300, 0], [300, 400], [0, 400]]}],
        "epipla": [
            {"n": NTOULAPA, "xwros": "Υ", "p": [[245, 50], [300, 50], [300, 190], [245, 190]], "protasi": "x"},
            {"n": "ΑΓΝΩΣΤΟ", "xwros": "Υ", "p": [[0, 0], [10, 0], [10, 10], [0, 10]]},
        ],
    }
    zw = zwnes_epiplon_ifc(d, kn.diavase(), 100.0)
    assert len(zw) == 1 and zw[0]["xwros"] == "Υ1"
    assert Polygon(zw[0]["p"]).bounds == pytest.approx((155.0, 50.0, 245.0, 190.0))


def test_ids_epipla(ifc: Path, tmp_path: Path) -> None:
    r = elegxos(ifc, IDS).dedomena
    assert r["pigi_ids"]["ekdosi"] == "1.0" and r["synopsi"]["prodiagrafes"] == 2
    apot = {p["onoma"][:3]: (p["efarmosima"], p["apotyxies"]) for p in r["prodiagrafes"]}
    assert apot == {"E01": (2, 0), "E02": (1, 0)}
    leipsi = _me_epipla(plires=False).grapse(tmp_path / "b.ifc")
    r2 = elegxos(leipsi, IDS).dedomena
    apot2 = {p["onoma"][:3]: (p["efarmosima"], p["apotyxies"]) for p in r2["prodiagrafes"]}
    assert apot2 == {"E01": (2, 1), "E02": (1, 1)}
