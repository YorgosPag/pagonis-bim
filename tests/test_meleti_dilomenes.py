"""ADR-0021: δηλωμένες θέσεις, μπροστινή πλευρά ειδών, έλεγχοι 3b και 10. Μόνο συνθετικά δεδομένα."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pagonis_bim.meleti import dilomenes as dl
from pagonis_bim.meleti import elegxoi
from pagonis_bim.meleti import kanones as kn
from pagonis_bim.meleti.paragogi import Plaisio, ektelese, parametroi, zwnes_epiplon_ifc
from test_meleti_akiniton import AK, ALLAGES, _montelo

KAN = kn.diavase()
PL = Plaisio({"x0": 0.0, "y0": 0.0, "ana_metro": 100.0})


def _p(x0: float, y0: float, x1: float, y1: float) -> list[list[float]]:
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def _e(n: str, k: tuple[float, float, float, float], y: tuple[float, float] = (0, 40), **allo: Any) -> dict[str, Any]:
    return {"n": n, "kwd": "", "xwros": "ΧΩΡΟΣ", "p": _p(*k), "y0": y[0], "y1": y[1], "protasi": "", **allo}


def _d(epipla: list[dict[str, Any]], platos: float = 300, vathos: float = 200, kat: str = "ΛΟΥΤΡΟ") -> dict[str, Any]:
    room = {"id": "X-01", "name": "ΧΩΡΟΣ", "katigoria": kat, "p": _p(0, 0, platos, vathos)}
    return {
        "arithmos": "X-ΣΧΕΔΙΟ-01",
        "rooms": [room],
        "epipla": epipla,
        "zwnes": [],
        "anoigmata": [],
        "res": [],
        "summary": {},
    }


def _theseis(*eidi: dict[str, Any]) -> dict[str, Any]:
    return {"pigi": "δοκιμή", "akinita": {"X": list(eidi)}}


def test_mpainei_oti_leipei_apo_to_montelo() -> None:
    d = _d([], kat="ΚΟΥΖΙΝΑ")
    e = {"n": "ΚΑΝΑΠΕΣ_3", "kouti_m": [0, 0, 1.85, 0.85], "y": [0, 80], "vlepei": "Β"}
    assert dl.prosthese(d, _theseis(e, {**e, "orofos": "99"}), PL, KAN, "X", "01") == []
    (x,) = d["epipla"]
    assert x["p"] and x["xwros"] == "ΧΩΡΟΣ" and x["y1"] == 80 and x["vlepei"] == "Β" and x["kwd"] == "ΔΘ01"
    assert "δοκιμή" in x["protasi"]


@pytest.mark.parametrize(("dx", "vlepei", "prosoxi"), [(0.0, "Α", 0), (0.3, None, 1)])
def test_to_montelo_kerdizei(dx: float, vlepei: str | None, prosoxi: int) -> None:
    d = _d([_e("ΛΕΚΑΝΗ", (0, 0, 36, 55), typos_ifc="TOILETPAN")])
    e = {"n": "ΛΕΚΑΝΗ", "typos_ifc": "TOILETPAN", "kouti_m": [dx, 0, dx + 0.36, 0.55], "vlepei": "Α"}
    ap = dl.prosthese(d, _theseis(e), PL, KAN, "X", "01")
    assert len(d["epipla"]) == 1 and d["epipla"][0].get("vlepei") == vlepei
    assert len(ap) == prosoxi == d["summary"]["PROSOXH"]
    assert all("30 εκ." in x for x in ap)


def test_pagkos_tou_montelou_den_diplonetai_kai_i_lekani_mpainei_sto_ntoulapi() -> None:
    lekani = _e("ΝΕΡΟΧΥΤΗΣ_44x40", (10, 10, 54, 50), (0, 100), typos_ifc="SINK")
    ntoulapi = {"n": "ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_60", "kouti_m": [0, 0, 0.6, 0.6], "y": [0, 90]}
    d = _d([dict(lekani)], kat="ΚΟΥΖΙΝΑ")
    assert dl.prosthese(d, _theseis(ntoulapi), PL, KAN, "X", "01") == []
    assert [e["n"] for e in d["epipla"]] == ["ΝΕΡΟΧΥΤΗΣ_44x40", "ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_60"]
    d = _d([_e("ΚΟΥΖ_ΠΑΓΚΟΣ_60", (100, 0, 160, 60), (0, 90))], kat="ΚΟΥΖΙΝΑ")
    ap = dl.prosthese(d, _theseis(ntoulapi), PL, KAN, "X", "01")
    assert len(d["epipla"]) == 1 and len(ap) == 1 and "έχει ήδη πάγκο" in ap[0]


def test_exo_apo_tous_xorous_grafetai() -> None:
    d = _d([])
    ap = dl.prosthese(d, _theseis({"n": "ΚΑΝΑΠΕΣ_3", "kouti_m": [9, 9, 10, 10]}), PL, KAN, "X", "01")
    assert d["epipla"] == [] and "έξω από τους χώρους" in ap[0] and ["ΠΡΟΣΟΧΗ", ap[0]] in d["res"]


def test_gnosti_ekkremotita_grafetai_sto_epipedo_tis() -> None:
    d = _d([])
    th = {**_theseis(), "ekkremotites": {"X": [{"t": "α", "orofos": "01"}, {"t": "β", "orofos": "02"}, {"t": "γ"}]}}
    assert dl.prosthese(d, th, PL, KAN, "X", "01") == ["γνωστή εκκρεμότητα: α", "γνωστή εκκρεμότητα: γ"]
    assert d["summary"] == {"PROSOXH": 2} and len(d["res"]) == 2


def test_lathos_arxeio(tmp_path: Path) -> None:
    f = tmp_path / "t.json"
    f.write_text(json.dumps(_theseis({"n": "", "kouti_m": [1, 0, 0, 1], "vlepei": "Q"})), "utf-8")
    with pytest.raises(ValueError, match=r"χωρίς όνομα.*kouti_m.*vlepei"):
        dl.diavase(f)
    f.write_text(json.dumps({"akinita": {}}), "utf-8")
    with pytest.raises(ValueError, match="pigi"):
        dl.diavase(f)


@pytest.mark.parametrize(("vlepei", "perioxi"), [("Α", (36, None)), ("Β", (None, 55))])
def test_i_zoni_xekina_apo_ti_dilomeni_pleyra(vlepei: str, perioxi: tuple[float | None, float | None]) -> None:
    """Λεκάνη σε γωνία: δύο πλευρές στον τοίχο, η ζώνη πάει εκεί που δηλώθηκε."""
    d = _d([_e("ΛΕΚΑΝΗ_ΚΡΕΜΑΣΤΗ", (0, 0, 36, 55), typos_ifc="TOILETPAN", vlepei=vlepei)])
    (z,) = zwnes_epiplon_ifc(d, KAN, 100.0)
    xs, ys = [p[0] for p in z["p"]], [p[1] for p in z["p"]]
    assert (min(xs) if perioxi[0] is not None else min(ys)) == next(v for v in perioxi if v is not None)


def test_i_zoni_kovetai_sto_kouti_stilis() -> None:
    d = _d(
        [
            _e("ΛΕΚΑΝΗ_ΚΡΕΜΑΣΤΗ", (100, 0, 136, 55), typos_ifc="TOILETPAN", vlepei="Β"),
            _e("ΚΟΥΤΙ_ΣΤΗΛΗΣ", (0, 120, 300, 200), (0, 285)),
        ]
    )
    (z,) = zwnes_epiplon_ifc(d, KAN, 100.0)
    assert max(p[1] for p in z["p"]) <= 120


@pytest.mark.parametrize(("elefthero", "k"), [(53, "ΣΥΓΚΡΟΥΣΗ"), (54, "ΠΡΟΣΟΧΗ"), (59, "ΠΡΟΣΟΧΗ"), (60, None)])
def test_3b_elefthero_mprosta_sti_lekani(elefthero: int, k: str | None) -> None:
    d = _d([_e("ΛΕΚΑΝΗ_ΚΡΕΜΑΣΤΗ", (100, 0, 136, 55), typos_ifc="TOILETPAN", vlepei="Β")], vathos=55 + elefthero)
    d["zwnes"] = zwnes_epiplon_ifc(d, KAN, 100.0)
    ev = [e for e in elegxoi.elegxe(d, KAN).evrimata if e.elegxos == "3b"]
    assert [e.k for e in ev] == ([k] if k else [])
    assert all(f"{elefthero} εκ." in e.t for e in ev)


def test_3b_eidos_pou_grafei_o_3_den_grafetai_dyo_fores() -> None:
    lekani = _e("ΛΕΚΑΝΗ_ΚΡΕΜΑΣΤΗ", (100, 0, 136, 55), typos_ifc="TOILETPAN", vlepei="Β")
    d = _d([lekani, _e("ΝΤΟΥΛΑΠΙ", (100, 95, 136, 140), (0, 80))])
    d["zwnes"] = zwnes_epiplon_ifc(d, KAN, 100.0)
    kodikoi = [e.elegxos for e in elegxoi.elegxe(d, KAN).evrimata if "ΛΕΚΑΝΗ" in e.t]
    assert "3" in kodikoi and "3b" not in kodikoi


@pytest.mark.parametrize(
    ("n", "y", "k"),
    [
        ("ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ_60", (0, 90), "ΣΥΓΚΡΟΥΣΗ"),
        ("ΑΠΟΡΡΟΦΗΤΗΡΑΣ_60", (150, 215), "ΣΥΓΚΡΟΥΣΗ"),
        ("ΨΥΓΕΙΟ", (0, 200), "ΠΡΟΣΟΧΗ"),
        ("ΚΟΥΖ_ΠΑΓΚΟΣ_60", (0, 90), None),
    ],
)
def test_10_mprosta_se_parathyro(n: str, y: tuple[float, float], k: str | None) -> None:
    d = _d([_e(n, (100, 0, 160, 60), y)], kat="ΚΟΥΖΙΝΑ")
    d["anoigmata"] = [{"n": "Π1", "typos": "ΠΑΡΑΘΥΡΟ", "line": [90, 0, 190, 0]}]
    assert [e.k for e in elegxoi.elegxe(d, KAN).evrimata if e.elegxos == "10"] == ([k] if k else [])
    d["anoigmata"][0]["line"] = [200, 0, 290, 0]
    assert not [e for e in elegxoi.elegxe(d, KAN).evrimata if e.elegxos == "10"]


def test_apo_akri_se_akri(tmp_path: Path) -> None:
    """Από το IFC ως το JSON: η δηλωμένη θέση φτάνει στη σελίδα· αρχείο για άλλο έργο σταματά."""
    ifc = tmp_path / "m.ifc"
    _montelo().f.write(str(ifc))
    e = {"n": "ΚΡΕΒΑΤΙ_160", "kouti_m": [5.6, 1.95, 7.2, 3.95], "y": [0, 50], "vlepei": "Ν"}
    par = parametroi(ALLAGES)
    theseis = {"pigi": "δοκιμή", "akinita": {AK: [e]}}
    ektelese(ifc, tmp_path / "ex", par=par, kanones=KAN, theseis=theseis, akinita=[AK])
    d = json.loads((tmp_path / "ex" / f"{AK}.json").read_text("utf-8"))
    krevatia = [x for x in d["epipla"] if x["n"].startswith("ΚΡΕΒΑΤΙ")]
    assert any("δηλωμένη θέση (δοκιμή)" in x["protasi"] for x in krevatia)
    with pytest.raises(ValueError, match="κανένα ακίνητο"):
        ektelese(ifc, tmp_path / "ex2", par=par, kanones=KAN, theseis={"pigi": "x", "akinita": {"ΑΛΛΟ": [e]}})
