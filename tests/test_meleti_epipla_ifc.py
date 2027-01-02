"""ΜΕΛ-ΕΠΙΠ-IFC (#448): έπιπλα από το IFC (IfcFurniture + Pagonis_Epiplo) στην κάτοψη μελέτης.

Μόνο συνθετικό IFC στο tmp_path (το μοντέλο του `test_meleti_akiniton`). Κανένα αρχείο μοντέλου στο git.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.spatial
import pytest
from shapely.geometry import Polygon

from pagonis_bim.ids import elegxos
from pagonis_bim.meleti import elegxoi
from pagonis_bim.meleti import kanones as kn
from pagonis_bim.meleti.paragogi import (
    PSET_EPIPLOU,
    _zwnh_mprosta,
    diavase,
    ektelese,
    meleti_akinitou,
    parametroi,
    typos_kanonon,
    zwnes_epiplon_ifc,
)
from pagonis_bim.meleti.prothema import typos_onomatos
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
    xoris = parametroi(ALLAGES)["keimena"]["xoris_epiplosi"]
    assert [r for r in d["res"] if r[1] == xoris] == [] and xoris not in d["apofash"]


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


def _orth(x0: float, y0: float, x1: float, y1: float) -> list[list[float]]:
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def _zwnes(rooms: list[dict[str, Any]], epipla: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return zwnes_epiplon_ifc({"rooms": rooms, "epipla": epipla}, kn.diavase(), 100.0)


def test_lekanh_zwnh_mprosta_75x75_xwris_pseftikh_sygkroush() -> None:
    """Λεκάνη 40×70 με πλάτη στον τοίχο y=0: ζώνη 75×75 μπροστά (όχι στο πλάι), ο νιπτήρας δίπλα δεν συγκρούεται."""
    rooms = [{"id": "W1", "name": "WC", "katigoria": "ΛΟΥΤΡΟ/WC", "p": _orth(0, 0, 250, 200)}]
    epipla = [
        {"n": "ΛΕΚΑΝΗ_ΚΡΕΜΑΣΤΗ_40x70", "xwros": "WC", "p": _orth(100, 0, 140, 70), "y0": 0, "y1": 40},
        {"n": "ΝΙΠΤΗΡΑΣ_50x40", "xwros": "WC", "p": _orth(10, 0, 60, 40), "y0": 0, "y1": 85},
    ]
    zw = _zwnes(rooms, epipla)
    lek = next(z for z in zw if z["n"].startswith("ΖΩΝΗ_ΛΕΚΑΝΗ"))
    assert lek["n"] == "ΖΩΝΗ_ΛΕΚΑΝΗ_ΚΡΕΜΑΣΤΗ 75×75"
    assert Polygon(lek["p"]).bounds == pytest.approx((82.5, 70.0, 157.5, 145.0))
    d = {"rooms": rooms, "epipla": epipla, "zwnes": zw, "anoigmata": [], "portes_syskeywn": [], "res": []}
    d["summary"] = {"SYGKROUSEIS": 0, "PROSOXH": 0}
    assert not [e for e in elegxoi.elegxe(d).evrimata if e.k == elegxoi.SYGKROUSI]


def test_psygeio_porta_syskeyhs() -> None:
    """Ψυγείο 60×65 (Kwdikos με διαστάσεις): ζώνη από τα ``stasi`` και μία πόρτα στα ``portes_syskeywn``."""
    rooms = [{"id": "K1", "name": "ΚΟΥΖΙΝΑ", "katigoria": "ΚΟΥΖΙΝΑ", "p": _orth(0, 0, 300, 300)}]
    epipla = [{"n": "ΨΥΓΕΙΟ_60x65", "xwros": "ΚΟΥΖΙΝΑ", "p": _orth(100, 0, 160, 65), "y0": 0, "y1": 200}]
    zw = _zwnes(rooms, epipla)
    assert [z["n"] for z in zw] == ["ΖΩΝΗ_ΨΥΓΕΙΟ 90"]
    assert Polygon(zw[0]["p"]).bounds == pytest.approx((100.0, 65.0, 160.0, 155.0))
    d = {"rooms": rooms, "epipla": epipla, "zwnes": zw, "anoigmata": [], "portes_syskeywn": [], "res": []}
    d["summary"] = {"SYGKROUSEIS": 0, "PROSOXH": 0}
    assert [p["n"] for p in elegxoi.elegxe(d).portes_syskeywn] == ["πόρτα ΨΥΓΕΙΟ_60x65"]


@pytest.mark.parametrize(
    ("onoma", "katigoria", "platos", "vathos", "zwnh"),
    [
        ("ΝΤΟΥΖΙΕΡΑ_80x80", "ΛΟΥΤΡΟ/WC", 80, 80, 75),
        ("ΠΛΥΝΤΗΡΙΟ_SLIM_60x45", "ΛΟΥΤΡΟ/WC", 60, 45, 90),
        ("ΠΛΥΝΤΗΡΙΟ_ΡΟΥΧΩΝ_60", "ΚΟΥΖΙΝΑ", 60, 60, 90),
        ("ΚΑΝΑΠΕΣ_3", "ΚΟΥΖΙΝΑ", 185, 85, 45),
    ],
)
def test_zwnh_mprosta_ana_eidos(onoma: str, katigoria: str, platos: int, vathos: int, zwnh: int) -> None:
    """Είδος με πλάτη στη μέση του τοίχου y=0: η ζώνη του έχει το πλάτος του και το βάθος των κανόνων, μπροστά του."""
    rooms = [{"id": "X1", "name": "Χ", "katigoria": katigoria, "p": _orth(0, 0, 400, 300)}]
    epipla = [{"n": onoma, "xwros": "Χ", "p": _orth(100, 0, 100 + platos, vathos), "y0": 0, "y1": 85}]
    (z,) = _zwnes(rooms, epipla)
    assert z["n"].startswith("ΖΩΝΗ_") and z["xwros"] == "X1"
    assert Polygon(z["p"]).bounds == pytest.approx((100.0, vathos, 100.0 + platos, vathos + zwnh))


@pytest.mark.parametrize(
    ("onoma", "vathos", "porta"),
    [("ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ_60", 60, 50), ("ΚΟΥΖ_ΠΛΥΝΤΗΡΙΟ_ΠΙΑΤΩΝ_60", 60, 60), ("ΨΥΓΕΙΟ_60x65", 65, 60)],
)
def test_porta_syskeyhs_mprosta_me_vathos_kanonwn(onoma: str, vathos: int, porta: int) -> None:
    """Η πόρτα κάθε συσκευής ανοίγει μπροστά της, σε όλο το πλάτος της και ως το βάθος ``porta`` των κανόνων."""
    rooms = [{"id": "K1", "name": "ΚΟΥΖΙΝΑ", "katigoria": "ΚΟΥΖΙΝΑ", "p": _orth(0, 0, 400, 300)}]
    epipla = [{"n": onoma, "xwros": "ΚΟΥΖΙΝΑ", "p": _orth(100, 0, 160, vathos), "y0": 0, "y1": 90}]
    d: dict[str, Any] = {"rooms": rooms, "epipla": epipla, "zwnes": _zwnes(rooms, epipla), "anoigmata": []}
    d |= {"portes_syskeywn": [], "res": [], "summary": {"SYGKROUSEIS": 0, "PROSOXH": 0}}
    (p,) = elegxoi.elegxe(d).portes_syskeywn
    assert p["n"] == f"πόρτα {onoma}"
    assert Polygon(p["p"]).bounds == pytest.approx((100.0, vathos, 160.0, vathos + porta))


def test_psygeiothiki_den_pairnei_porta_syskeyhs() -> None:
    """#461: ``ΨΥΓΕΙΟΘΗΚΗ_X`` με ζώνη δίπλα του δεν είναι ψυγείο: καμία πόρτα στα ``portes_syskeywn``
    (κλειδώνει τον κανόνα ολόκληρης λέξης στους ελέγχους, όχι μόνο στην παραγωγή ζωνών)."""
    rooms = [{"id": "K1", "name": "ΚΟΥΖΙΝΑ", "katigoria": "ΚΟΥΖΙΝΑ", "p": _orth(0, 0, 300, 300)}]
    epipla = [{"n": "ΨΥΓΕΙΟΘΗΚΗ_X", "xwros": "ΚΟΥΖΙΝΑ", "p": _orth(100, 0, 160, 65)}]
    zwnes = [{"n": "ΖΩΝΗ_ΨΥΓΕΙΟΘΗΚΗ 90", "xwros": "K1", "p": _orth(100, 65, 160, 155)}]
    d = {"rooms": rooms, "epipla": epipla, "zwnes": zwnes, "anoigmata": [], "portes_syskeywn": [], "res": []}
    d["summary"] = {"SYGKROUSEIS": 0, "PROSOXH": 0}
    assert elegxoi.elegxe(d).portes_syskeywn == []
    # αντίθετο παράδειγμα: το ψυγείο με την ίδια ζώνη παίρνει πόρτα
    epipla[0]["n"] = "ΨΥΓΕΙΟ_60x65"
    zwnes[0]["n"] = "ΖΩΝΗ_ΨΥΓΕΙΟ 90"
    assert [p["n"] for p in elegxoi.elegxe(d).portes_syskeywn] == ["πόρτα ΨΥΓΕΙΟ_60x65"]


def test_dwmatia_me_idio_onoma() -> None:
    """Δύο υπνοδωμάτια με το ίδιο όνομα: η ζώνη πάει στο δωμάτιο που περιέχει το έπιπλο (#444), όχι στο τελευταίο."""
    rooms = [
        {"id": "Y1", "name": "Υ", "p": _orth(0, 0, 300, 400)},
        {"id": "Y2", "name": "Υ", "p": _orth(400, 0, 700, 400)},
    ]
    epipla = [{"n": NTOULAPA, "xwros": "Υ", "p": [[245, 50], [300, 50], [300, 190], [245, 190]]}]
    zw = _zwnes(rooms, epipla)
    assert len(zw) == 1 and zw[0]["xwros"] == "Y1"
    assert Polygon(zw[0]["p"]).bounds == pytest.approx((155.0, 50.0, 245.0, 190.0))


@pytest.mark.parametrize("seira", [0, 1, 2, 3])
def test_ntoulapa_se_gwnia(seira: int) -> None:
    """Ντουλάπα 55×140 στη γωνία (x=300, y=0): πλάτη ο μακρύς τοίχος (βάθος 55 του τύπου), όποια κι αν είναι η σειρά."""
    rooms = [{"id": "Y1", "name": "Υ", "p": _orth(0, 0, 300, 400)}]
    p = [[245, 0], [300, 0], [300, 140], [245, 140]]
    zw = _zwnes(rooms, [{"n": NTOULAPA, "xwros": "Υ", "p": p[seira:] + p[:seira]}])
    assert Polygon(zw[0]["p"]).bounds == pytest.approx((155.0, 0.0, 245.0, 140.0))


@pytest.mark.parametrize("seira", [0, 1, 2, 3])
def test_lekanh_se_gwnia(seira: int) -> None:
    """Λεκάνη 40×70 στη γωνία (0, 0): δύο πλευρές στον τοίχο· πλάτη η 40άρα (``platos`` του τύπου), ζώνη μπροστά."""
    rooms = [{"id": "W1", "name": "WC", "p": _orth(0, 0, 250, 200)}]
    p = _orth(0, 0, 40, 70)
    zw = _zwnes(rooms, [{"n": "ΛΕΚΑΝΗ_ΚΡΕΜΑΣΤΗ_40x70", "xwros": "WC", "p": p[seira:] + p[:seira]}])
    assert Polygon(zw[0]["p"]).bounds == pytest.approx((0.0, 70.0, 57.5, 145.0))


def test_tetragwno_anexartito_apo_seira() -> None:
    """Τετράγωνο έπιπλο σε γωνία: ίδια ζώνη για κάθε σειρά κορυφών."""
    rooms = [{"id": "Y1", "name": "Υ", "p": _orth(0, 0, 300, 400)}]
    p = [[240, 0], [300, 0], [300, 60], [240, 60]]
    oria = {
        tuple(
            round(v, 3)
            for v in Polygon(_zwnes(rooms, [{"n": NTOULAPA, "xwros": "Υ", "p": p[i:] + p[:i]}])[0]["p"]).bounds
        )
        for i in range(4)
    }
    assert len(oria) == 1


def test_ids_epipla(ifc: Path, tmp_path: Path) -> None:
    r = elegxos(ifc, IDS).dedomena
    assert r["pigi_ids"]["ekdosi"] == "1.0" and r["synopsi"]["prodiagrafes"] == 2
    apot = {p["onoma"][:3]: (p["efarmosima"], p["apotyxies"]) for p in r["prodiagrafes"]}
    assert apot == {"E01": (2, 0), "E02": (1, 0)}
    leipsi = _me_epipla(plires=False).grapse(tmp_path / "b.ifc")
    r2 = elegxos(leipsi, IDS).dedomena
    apot2 = {p["onoma"][:3]: (p["efarmosima"], p["apotyxies"]) for p in r2["prodiagrafes"]}
    assert apot2 == {"E01": (2, 1), "E02": (1, 1)}


@pytest.mark.parametrize(
    ("n", "anamenetai"),
    [
        ("ΨΥΓΕΙΟ_60x65", "ΨΥΓΕΙΟ"),
        ("ΨΥΓΕΙΟ", "ΨΥΓΕΙΟ"),
        ("ΚΑΝΑΠΕΣ_2_ΘΕΣΙΟΣ", "ΚΑΝΑΠΕΣ_2"),
        ("ΚΑΝΑΠΕΣ_210", "ΚΑΝΑΠΕΣ"),
        ("ΨΥΓΕΙΟΘΗΚΗ_X", None),
        ("ΨΥΓΕΙΟΘΗΚΗ", None),
    ],
)
def test_typos_onomatos_olokliri_lexi(n: str, anamenetai: str | None) -> None:
    """#448: το όνομα τύπου ταιριάζει ως ολόκληρη λέξη (ως το ``_``), το μακρύτερο κερδίζει."""
    assert typos_onomatos(n, ["ΨΥΓΕΙΟ", "ΚΑΝΑΠΕΣ", "ΚΑΝΑΠΕΣ_2"]) == anamenetai


def test_typos_kanonon_oxi_psygeiothiki() -> None:
    """#448: ``ΨΥΓΕΙΟΘΗΚΗ_X`` δεν παίρνει τη ζώνη του ψυγείου· ``ΨΥΓΕΙΟ_60x65`` την παίρνει."""
    typoi = [{"n": "ΨΥΓΕΙΟ", "zwnh": 90}, {"n": "ΚΑΝΑΠΕΣ_2"}]
    assert typos_kanonon("ΨΥΓΕΙΟΘΗΚΗ_X", typoi) is None
    assert typos_kanonon("ΚΑΝΑΠΕΣ_210", typoi) is None
    assert typos_kanonon("ΨΥΓΕΙΟ_60x65", typoi) == typoi[0]


@pytest.mark.parametrize(
    ("gwnia", "anamenetai"),
    [
        ((0, 0), (60.0, 0.0, 110.0, 60.0)),
        ((240, 0), (240.0, 60.0, 300.0, 110.0)),
        ((240, 240), (240.0, 190.0, 300.0, 240.0)),
        ((0, 240), (60.0, 240.0, 110.0, 300.0)),
    ],
)
def test_isopalia_gwnias_apo_geometria(gwnia: tuple[float, float], anamenetai: tuple[float, ...]) -> None:
    """#461: τετράγωνο 60×60 σε κάθε γωνία, τύπος χωρίς ``platos`` / ``vathos``: όλα τα κριτήρια ίσα, αποφασίζει το
    μέσο της πλάτης (πρώτα το μικρότερο x, μετά το μικρότερο y). Η ζώνη γράφεται ρητά ανά γωνία· αν το κλειδί χάσει
    τα x / y, η γωνία (240, 0) αλλάζει πλευρά."""
    x0, y0 = gwnia
    q = Polygon([(0, 0), (300, 0), (300, 300), (0, 300)])
    z = _zwnh_mprosta(Polygon(_orth(x0, y0, x0 + 60, y0 + 60)), q, {"zwnh": 50}, 1.0, 1.0)
    assert z is not None and z[0].bounds == pytest.approx(anamenetai)


def test_typos_prwta_apo_katigoria_dwmatiou() -> None:
    """#461: ίδιο όνομα τύπου σε δύο κατηγορίες ⇒ μετρά η κατηγορία του δωματίου· χωρίς κατηγορία, όλες (η πρώτη)."""
    kanones = copy.deepcopy(kn.diavase())
    (ypn,) = [e for e in kanones["typoi"]["ΥΠΝΟΔΩΜΑΤΙΟ"]["epipla"] if e["n"] == "ΝΤΟΥΛΑΠΑ_ΑΝΟΙΓΟΜΕΝΗ"]
    kanones["typoi"]["ΚΟΥΖΙΝΑ"]["epipla"].append(dict(ypn, zwnh=40))
    p = [[245, 50], [300, 50], [300, 190], [245, 190]]
    for katigoria, x0 in (("ΚΟΥΖΙΝΑ", 205.0), ("ΥΠΝΟΔΩΜΑΤΙΟ", 245.0 - ypn["zwnh"])):
        rooms = [{"id": "X1", "name": "Χ", "katigoria": katigoria, "p": _orth(0, 0, 300, 400)}]
        (z,) = zwnes_epiplon_ifc({"rooms": rooms, "epipla": [{"n": NTOULAPA, "xwros": "Χ", "p": p}]}, kanones, 100.0)
        assert Polygon(z["p"]).bounds == pytest.approx((x0, 50.0, 245.0, 190.0)), katigoria


def test_xwris_xwro_mprosta_prosoxh() -> None:
    """#461: ντουλάπα σε όλο το πλάτος στενού χώρου (ακουμπά σε δύο απέναντι τοίχους) ⇒ καμία ζώνη, αλλά γραμμή
    ΠΡΟΣΟΧΗ στο ``res`` και +1 στο ``summary`` (όχι σιωπηλή απώλεια)."""
    rooms = [{"id": "S1", "name": "Σ", "p": _orth(0, 0, 300, 55)}]
    epipla = [{"n": NTOULAPA, "xwros": "Σ", "p": _orth(100, 0, 240, 55)}]
    d: dict[str, Any] = {"rooms": rooms, "epipla": epipla, "res": [], "summary": {"SYGKROUSEIS": 0, "PROSOXH": 0}}
    assert zwnes_epiplon_ifc(d, kn.diavase(), 100.0) == []
    assert [r[0] for r in d["res"]] == ["ΠΡΟΣΟΧΗ"] and NTOULAPA in d["res"][0][1]
    assert d["summary"]["PROSOXH"] == 1
    # τύπος χωρίς ``zwnh`` (π.χ. άγνωστος): ούτε ζώνη ούτε ΠΡΟΣΟΧΗ
    d2: dict[str, Any] = {"rooms": rooms, "epipla": [dict(epipla[0], n="ΑΓΝΩΣΤΟ")], "res": []}
    assert zwnes_epiplon_ifc(d2, kn.diavase(), 100.0) == [] and d2["res"] == []


def test_anoxi_epafis_stous_kanones() -> None:
    """#448 / ΠΑΡ-01: η ανοχή επαφής με τον τοίχο είναι παράμετρος των κανόνων, με πηγή."""
    a = kn.diavase()["genika"]["anoxi_epafis_toixou_cm"]
    assert a["timi"] == 1.0 and a["pigi"]
