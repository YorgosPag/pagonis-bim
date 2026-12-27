"""Συρόμενες πόρτες, πόρτες αποθηκών, συμπλήρωση επίπλων του IFC και «Υπόγειο» (μόνο συνθετικά δεδομένα)."""

from __future__ import annotations

import re
from typing import Any

import ifcopenshell
import numpy as np
import pytest
from shapely.geometry import Polygon

from pagonis_bim.meleti import elegxoi
from pagonis_bim.meleti import kanones as kn
from pagonis_bim.meleti import skala as sk
from pagonis_bim.meleti.paragogi import (
    TYPOS_SYROMENHS,
    Fora,
    _lektiko_orofou,
    diavase,
    meleti_akinitou,
    parametroi,
    thesi_syromenhs,
    zwnes_epiplon_ifc,
)
from pagonis_bim.meleti.topothetisi import Topothetis, topothetise
from test_domatia import _xoros
from test_meleti_akiniton import AK, ALLAGES, Z, _montelo


def _orth(x0: float, y0: float, x1: float, y1: float) -> list[list[float]]:
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def _r(idd: str, kat: str, x0: float, y0: float, x1: float, y1: float) -> dict[str, Any]:
    return {"id": idd, "name": idd, "katigoria": kat, "p": _orth(x0, y0, x1, y1), "hk": "2,70"}


def _ep(n: str, xwros: str, k: tuple[float, float, float, float], y: tuple[float, float]) -> dict[str, Any]:
    return {"n": n, "xwros": xwros, "p": _orth(*k), "y0": y[0], "y1": y[1]}


def _me_yparxonta(rooms: list[dict[str, Any]], epipla: list[dict[str, Any]], anoigmata: Any = ()) -> Any:
    zw = zwnes_epiplon_ifc({"rooms": rooms, "epipla": epipla}, kn.diavase(), 100.0)
    return topothetise({"rooms": rooms, "anoigmata": list(anoigmata)}, yparxonta=(epipla, zw)), zw


# ---------------------------------------------------------------- «Υπόγειο»
@pytest.mark.parametrize(
    ("orofos", "onoma"), [("-1", "Υπόγειο"), ("-01", "Υπόγειο"), ("-2", "2ο υπόγειο"), ("00", "Ισόγειο"), ("03", "3ος")]
)
def test_onoma_ypogeiou(orofos: str, onoma: str) -> None:
    assert _lektiko_orofou(orofos) == onoma


# ---------------------------------------------------------------- συρόμενες
@pytest.mark.parametrize(
    ("op", "x", "bounds"),
    [
        ("SLIDING_TO_RIGHT", (1.0, 0.0), (1.0, 0.0, 2.0, 0.1)),
        ("SLIDING_TO_LEFT", (1.0, 0.0), (-1.0, 0.0, 0.0, 0.1)),
        ("SLIDING_TO_RIGHT", (-1.0, 0.0), (-1.0, 0.0, 0.0, 0.1)),
        ("DOUBLE_DOOR_SLIDING", (1.0, 0.0), (0.0, 0.0, 1.0, 0.1)),
        ("SLIDING_TO_RIGHT", None, (0.0, 0.0, 1.0, 0.1)),
    ],
)
def test_thesi_fyllou_syromenhs(op: str, x: Any, bounds: tuple[float, ...]) -> None:
    q = Polygon(_orth(0, 0, 1.0, 0.1))
    assert thesi_syromenhs(q, Fora(op, x, None)).bounds == pytest.approx(bounds)


def _meleti(m: Any, tmp_path: Any) -> dict[str, Any]:
    par = parametroi(ALLAGES)
    f = ifcopenshell.open(str(m.grapse(tmp_path / "s.ifc")))
    return meleti_akinitou(diavase(f, par, nimata=1), AK, par).dedomena


def test_syromenh_apo_ifc_xwris_toxo_kai_porta_apothikis_ektos(tmp_path: Any) -> None:
    m = _montelo()
    s = m.stoixeio("IfcDoor", "ΠΟΡΤΑ_ΛΟΥΤΡΟΥ", "02", [(5.5, 4.0, Z, 6.2, 4.1, Z + 2.1)])
    s.OperationType = "SLIDING_TO_RIGHT"
    # αποθήκη κολλητά στο ακίνητο: η πόρτα της μένει δική της
    _xoros(m, "ΑΠΟΘΗΚΗ_1", "02", (-3.0, 1.0, Z, -0.25, 4.0, Z + 2.85), "ΑΠΟΘΗΚΗ")
    m.stoixeio("IfcDoor", "ΠΟΡΤΑ_ΑΠΟΘΗΚΗΣ", "02", [(-0.6, 0.85, Z, -0.3, 0.95, Z + 2.1)])
    d = _meleti(m, tmp_path)
    an = {a["n"]: a for a in d["anoigmata"]}
    (syr,) = [a for n, a in an.items() if "ΛΟΥΤΡΟΥ" in n]
    assert syr["typos"] == TYPOS_SYROMENHS
    assert not {"h", "c", "o"} & set(syr)
    x = [p[0] for p in syr["sec"]]
    assert min(x) >= max(syr["line"][0], syr["line"][2]) - 1.0  # δίπλα στο άνοιγμα, προς τα δεξιά
    assert not [n for n in an if "ΑΠΟΘΗΚΗΣ" in n]


def test_syromenh_afhnei_mono_th_diavasi() -> None:
    r = _r("Λ", "ΛΟΥΤΡΟ/WC", 0, 0, 300, 300)
    tp = Topothetis(kn.diavase())
    line = [100, 0, 200, 0]
    anoig = tp.xoros(r, [{"n": "Π", "typos": "ΑΝΟΙΓΟΜΕΝΗ", "line": line}])
    assert [p.bounds[3] for p in anoig.portes] == [pytest.approx(100.0)] and not anoig.platyskala
    for n, vathos in (("Π", 70.0), ("ΜΠΑΛΚΟΝΟΠΟΡΤΑ", 90.0)):
        syr = tp.xoros(r, [{"n": n, "typos": TYPOS_SYROMENHS, "line": line}])
        assert not syr.portes and [p.bounds[3] for p in syr.platyskala] == [pytest.approx(vathos)]


def test_syromenh_den_exei_toxo_stous_elegxous() -> None:
    d: dict[str, Any] = {
        "rooms": [_r("Λ", "ΛΟΥΤΡΟ/WC", 0, 0, 300, 300)],
        "epipla": [_ep("ΛΕΚΑΝΗ", "Λ", (100, 230, 140, 300), (0, 40))],
        "zwnes": [{"n": "ΖΩΝΗ_ΛΕΚΑΝΗ 75×75", "xwros": "Λ", "p": _orth(80, 0, 160, 230)}],
        "anoigmata": [{"n": "Π", "typos": TYPOS_SYROMENHS, "line": [20, 0, 90, 0], "sec": _orth(90, -5, 160, 5)}],
        "portes_syskeywn": [], "res": [], "summary": {"SYGKROUSEIS": 0, "PROSOXH": 0},
    }  # fmt: skip
    assert not [e for e in elegxoi.elegxe(d).evrimata if "τόξο" in e.t]


# ---------------------------------------------------------------- συμπλήρωση επίπλων
def test_dwmatio_me_ntoulapa_pairnei_mono_krevati() -> None:
    rooms = [_r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 400, 380)]
    nt = _ep("ΝΤΟΥΛΑΠΑ_200", "Υ", (0, 0, 200, 60), (0, 240))
    ap, zw = _me_yparxonta(rooms, [nt], [{"typos": "ΠΟΡΤΑ", "line": [300, 0, 380, 0]}])
    onomata = [e["n"] for e in ap.epipla]
    assert sum(n.startswith("ΚΡΕΒΑΤΙ") for n in onomata) == 1
    assert not [n for n in onomata if n.startswith("ΝΤΟΥΛΑΠΑ")]
    assert [z["n"].split()[0] for z in zw] == ["ΖΩΝΗ_ΝΤΟΥΛΑΠΑ_200"]
    empodia = [Polygon(nt["p"]), Polygon(zw[0]["p"])]
    assert all(Polygon(e["p"]).intersection(g).area < 1.0 for e in ap.epipla for g in empodia)


def test_koyzina_tou_ifc_pairnei_kanape_oxi_deytero_pagko() -> None:
    rooms = [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 600, 450)]
    ep = [
        _ep("ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_60", "Κ", (0, 0, 60, 60), (0, 90)),
        _ep("ΚΟΥΖ_ΠΑΓΚΟΣ_50", "Κ", (60, 0, 110, 60), (0, 90)),
    ]
    ap, _ = _me_yparxonta(rooms, ep)
    onomata = [e["n"] for e in ap.epipla]
    assert any(n.startswith("ΚΑΝΑΠΕΣ") for n in onomata)
    assert not [n for n in onomata if n.startswith(("ΚΟΥΖ_", "ΨΥΓΕΙΟ", "ΠΑΝΩ_"))]
    assert any("δεν έχει ΨΥΓΕΙΟ" in r[1] for r in ap.res)
    assert all(Polygon(e["p"]).intersection(Polygon(o["p"])).area < 1.0 for e in ap.epipla for o in ep)


def test_plhres_loutro_den_allazei_kai_plynthrio_mia_fora() -> None:
    rooms = [_r("Λ", "ΛΟΥΤΡΟ/WC", 0, 0, 400, 300), _r("Α", "ΑΠΟΘΗΚΗ", 500, 0, 700, 300)]
    ep = [
        _ep("ΛΕΚΑΝΗ", "Λ", (0, 100, 60, 140), (0, 40)),
        _ep("ΝΙΠΤΗΡΑΣ_60", "Λ", (0, 0, 50, 60), (35, 85)),
        _ep("ΝΤΟΥΖΙΕΡΑ_80x120", "Λ", (320, 0, 400, 120), (0, 10)),
        _ep("ΠΛΥΝΤΗΡΙΟ_60", "Α", (500, 0, 560, 60), (0, 85)),
    ]
    ap, _ = _me_yparxonta(rooms, ep)
    assert [e["n"] for e in ap.epipla] == []


def test_seira_pagkwn_zwnh_pros_ton_xwro_kai_gwniako_xwris_zwnh() -> None:
    """Γ από τετράγωνα 60×60: καμία ζώνη δεν πέφτει στο διπλανό ντουλάπι, το γωνιακό δεν έχει δική του."""
    rooms = [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 500, 400)]
    ep = [
        _ep("ΚΟΥΖ_ΠΑΓΚΟΣ_ΓΩΝΙΑΣ", "Κ", (0, 5, 60, 65), (0, 90)),
        _ep("ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_60", "Κ", (0, 65, 60, 125), (0, 90)),
        _ep("ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ_60", "Κ", (60, 5, 120, 65), (0, 90)),
        _ep("ΚΟΥΖ_ΠΑΓΚΟΣ_60", "Κ", (120, 5, 180, 65), (0, 90)),
    ]
    zw = zwnes_epiplon_ifc({"rooms": rooms, "epipla": ep}, kn.diavase(), 100.0)
    assert sorted(z["n"].split()[0] for z in zw) == [
        "ΖΩΝΗ_ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ_60",
        "ΖΩΝΗ_ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_60",
        "ΖΩΝΗ_ΚΟΥΖ_ΠΑΓΚΟΣ_60",
    ]
    assert all(Polygon(z["p"]).intersection(Polygon(e["p"])).area < 1.0 for z in zw for e in ep)


def test_zwnh_pou_kovetai_grafetai() -> None:
    """Λεκάνη με 60 εκ. ως τον απέναντι τοίχο: ΠΡΟΣΟΧΗ με τις διαστάσεις, όχι σιωπηλά κομμένη ζώνη."""
    d: dict[str, Any] = {"rooms": [_r("Λ", "ΛΟΥΤΡΟ/WC", 0, 0, 300, 130)], "res": []}
    d["epipla"] = [_ep("ΛΕΚΑΝΗ", "Λ", (110, 60, 150, 130), (0, 40))]
    zwnes_epiplon_ifc(d, kn.diavase(), 100.0)
    assert [r for r in d["res"] if r[0] == "ΠΡΟΣΟΧΗ" and "60 εκ." in r[1] and "75" in r[1]]


# ---------------------------------------------------------------- έπιπλο κάτω από τη σκάλα
def _plegma(z0: float, z1: float) -> Any:
    """Σκαλί 1,00 × 0,30 μ. από ``z0`` ως ``z1`` (πάνω και κάτω επιφάνεια)."""
    v = np.array([(x, y, z) for z in (z0, z1) for x, y in ((0, 0), (1, 0), (1, 0.3), (0, 0.3))], dtype=float)
    return v, np.array([(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7)])


def test_kato_epifaneia_patimatos() -> None:
    (p,) = sk.patimata([_plegma(2.2, 2.4)], 0.05, 0.01)
    assert (p.z, p.kato) == (pytest.approx(2.4), pytest.approx(2.2))
    v, t = _plegma(2.2, 2.4)
    (xoris,) = sk.patimata([(v, t[1:])], 0.05, 0.01)  # μισή κάτω επιφάνεια: δεν αποδεικνύεται
    assert xoris.kato is None


@pytest.mark.parametrize(
    ("y1", "kato", "sygkrousi"), [(210.0, 220.0, False), (230.0, 220.0, True), (210.0, None, True)]
)
def test_epiplo_kato_apo_ti_skala(y1: float, kato: float | None, sygkrousi: bool) -> None:
    ixnos = _orth(0, 270, 100, 300)
    patima = {"p": ixnos, "y": 240.0} | ({} if kato is None else {"kato": kato})
    skala = {"rolos": "αφετηρία", "onoma": "Σ", "perigramma": [ixnos], "pigi_perigrammatos": "ίχνος σκαλιών"}
    skala |= {"patimata": [patima], "platyskalo": _orth(400, 0, 500, 100), "vathos_platyskalou_cm": 120.0}
    xwros = [[0, 0], [400, 0], [400, 300], [100, 300], [100, 270], [0, 270]]  # το ίχνος της σκάλας λείπει από τον χώρο
    d: dict[str, Any] = {
        "rooms": [{**_r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 400, 300), "p": xwros}],
        "epipla": [_ep("ΝΤΟΥΛΑΠΑ_200", "Υ", (0, 240, 200, 300), (0, y1))],
        "zwnes": [], "anoigmata": [], "portes_syskeywn": [], "skales": [skala], "res": [],
        "summary": {"SYGKROUSEIS": 0, "PROSOXH": 0},
    }  # fmt: skip
    vrethikan = {e.elegxos for e in elegxoi.elegxe(d).evrimata if e.k == elegxoi.SYGKROUSI} & {"1", "9"}
    assert vrethikan == ({"1", "9"} if sygkrousi else set())


# ---------------------------------------------------------------- άνοιγμα τοίχου χωρίς φύλλο
def _me_anoigma(kat: str, kena: tuple[tuple[float, float], ...], toixoi: bool = True) -> dict[str, Any]:
    """Σαλόνι με εξώπορτα και δεύτερος χώρος πίσω από τοίχο 10 εκ. με κενά ``kena`` (από, έως στον y)."""
    y, w = 0.0, []
    for a, b in (*kena, (400.0, 400.0)):
        w.append({"p": _orth(400, y, 410, a), "m": "ΤΟΥΒΛΟ_10"})
        y = b
    porta = {"n": "ΕΞΩΠΟΡΤΑ", "typos": "ΑΝΟΙΓΟΜΕΝΗ", "line": [-10, 100, -10, 200], "eisodos": True}
    return {
        "rooms": [_r("ΣΑΛΟΝΙ", "ΚΟΥΖΙΝΑ", 0, 0, 400, 400), _r("ΠΙΣΩ", kat, 410, 0, 800, 400)],
        "walls": [q for q in w if q["p"][0][1] < q["p"][2][1]] if toixoi else [],
        "anoigmata": [porta],
    }


def _xwroun(t: str) -> int:
    m = re.search(r"χωρούν περίπου (\d+) εκ\.", t)
    return int(m[1]) if m else 0


def _diadr(d: dict[str, Any]) -> tuple[list[str], list[str], list[str]]:
    ap = elegxoi.elegxe(d)
    ev = [(e.k, e.t) for e in ap.evrimata if e.elegxos == "6b"]
    return [t for k, t in ev if k == "ΣΥΓΚΡΟΥΣΗ"], [t for k, t in ev if k == "ΠΡΟΣΟΧΗ"], [t for _, t in ap.res]


def test_anoigma_xwris_fyllo_einai_perasma() -> None:
    sygk, _, res = _diadr(_me_anoigma("ΥΠΝΟΔΩΜΑΤΙΟ", ((150, 250),)))
    assert sygk == []
    assert "πέρασμα χωρίς φύλλο: «ΣΑΛΟΝΙ» – «ΠΙΣΩ», 100 εκ." in res


@pytest.mark.parametrize("kena", [(), ((150, 190),)])
def test_xwris_perasma_leipei_porta(kena: tuple[tuple[float, float], ...]) -> None:
    sygk, _, _ = _diadr(_me_anoigma("ΥΠΝΟΔΩΜΑΤΙΟ", kena))
    assert [t for t in sygk if "ΠΙΣΩ" in t and "λείπει πόρτα" in t]


def test_keno_pros_loutro_den_einai_perasma() -> None:
    sygk, pros, _ = _diadr(_me_anoigma("ΛΟΥΤΡΟ/WC", ((150, 250),)))
    assert [t for t in sygk if "ΠΙΣΩ" in t]
    assert [t for t in pros if "λείπει τοίχος ή πόρτα (100 εκ.)" in t]


def test_selida_xwris_toixous_den_apodeiknyei_perasma() -> None:
    sygk, _, _ = _diadr(_me_anoigma("ΥΠΝΟΔΩΜΑΤΙΟ", (), toixoi=False))
    assert [t for t in sygk if "ΠΙΣΩ" in t]


def test_dwmatio_pano_ston_toixo_den_ftiaxnei_perasma() -> None:
    d = _me_anoigma("ΥΠΝΟΔΩΜΑΤΙΟ", ())
    d["rooms"][0]["p"] = _orth(0, 0, 409, 400)
    d["walls"] = [{"p": _orth(399, 0, 409, 400), "m": "ΤΟΥΒΛΟ_10"}]
    sygk, _, res = _diadr(d)
    assert [t for t in sygk if "ΠΙΣΩ" in t]
    assert not [t for t in res if "χωρίς φύλλο" in t]


def test_sxismi_dipla_ston_toixo_den_einai_perasma() -> None:
    d = _me_anoigma("ΥΠΝΟΔΩΜΑΤΙΟ", ())
    d["walls"] = [{"p": _orth(400.5, 1, 408.5, 399), "m": "ΤΟΥΒΛΟ_10"}]
    _, _, res = _diadr(d)
    assert not [t for t in res if "χωρίς φύλλο" in t]


def test_stenotero_apo_diavasi_den_einai_perasma() -> None:
    sygk, pros, _ = _diadr(_me_anoigma("ΥΠΝΟΔΩΜΑΤΙΟ", ((150, 215),)))
    assert [t for t in pros if "λείπει τοίχος ή πόρτα (65 εκ.)" in t]
    assert [t for t in sygk if "ΠΙΣΩ" in t]


def test_steni_porta_den_grafetai_oti_leipei() -> None:
    d = _me_anoigma("ΥΠΝΟΔΩΜΑΤΙΟ", ((150, 215),))
    d["anoigmata"].append({"n": "ΠΟΡΤΑ", "typos": "ΑΝΟΙΓΟΜΕΝΗ", "line": [405, 150, 405, 215]})
    sygk, pros, _ = _diadr(d)
    assert not [t for t in pros if "λείπει τοίχος" in t]
    t = next(t for t in sygk if "ΠΙΣΩ: δωμάτιο" in t)
    assert "στενεύει ο τοίχος" in t and "λείπει πόρτα" not in t
    assert 63 <= _xwroun(t) <= 65


def test_epiplo_sto_anoigma_xwris_fyllo_einai_sygkroysi() -> None:
    d = _me_anoigma("ΥΠΝΟΔΩΜΑΤΙΟ", ((150, 250),))
    d["epipla"] = [_ep("ΨΥΓΕΙΟ", "ΣΑΛΟΝΙ", (335, 200, 400, 260), (0, 180))]
    ev = [e.t for e in elegxoi.elegxe(d).evrimata if e.k == "ΣΥΓΚΡΟΥΣΗ" and e.elegxos == "4"]
    assert len(ev) == 1 and ev[0].startswith("ΨΥΓΕΙΟ μέσα στη διάβαση του ανοίγματος «ΣΑΛΟΝΙ» – «ΠΙΣΩ»")
    d["epipla"][0]["p"] = _orth(335, 260, 400, 320)
    assert not [e for e in elegxoi.elegxe(d).evrimata if e.elegxos == "4"]


@pytest.mark.parametrize("kena", [((150.0, 250.0),), ((0.0, 100.0),), ((300.0, 400.0),)])
def test_i_epiplosi_afinei_elefthero_to_anoigma(kena: tuple[tuple[float, float], ...]) -> None:
    d = _me_anoigma("ΥΠΝΟΔΩΜΑΤΙΟ", kena)
    ap = topothetise(d)
    diavasi = Polygon(_orth(330, kena[0][0], 480, kena[0][1]))
    assert ap.epipla
    assert not [e["n"] for e in ap.epipla if e["y0"] < 100 and Polygon(e["p"]).intersection(diavasi).area > 25]


def test_xwroun_grafetai_poso_menei_apo_epipla() -> None:
    d = _me_anoigma("ΥΠΝΟΔΩΜΑΤΙΟ", ((150, 250),))
    d["epipla"] = [
        _ep("ΚΑΝΑΠΕΣ_3", "ΣΑΛΟΝΙ", (150, 0, 240, 175), (0, 85)),
        _ep("ΤΡΑΠΕΖΙ_4", "ΣΑΛΟΝΙ", (150, 225, 240, 400), (0, 75)),
    ]
    t = next(t for t in _diadr(d)[0] if "ΠΙΣΩ: δωμάτιο" in t)
    assert "στενεύει από έπιπλα" in t
    assert 48 <= _xwroun(t) <= 50
