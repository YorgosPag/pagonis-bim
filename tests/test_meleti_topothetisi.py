"""ΜΕΛ-ΟΛΑ φάση 2β: αυτόματη τοποθέτηση επίπλων ανά τύπο δωματίου (συνθετικά δωμάτια και συνθετικό IFC)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from shapely.geometry import LineString, Polygon

from pagonis_bim.cli import main
from pagonis_bim.meleti import kanones as kn
from pagonis_bim.meleti.paragogi import ektelese, parametroi
from pagonis_bim.meleti.topothetisi import Topothetis, efarmose, topothetise
from test_meleti_akiniton import AK, ALLAGES, _montelo

ENDEIXI = "αυτόματη πρόταση — προς έλεγχο"


def _r(idd: str, kat: str, x0: float, y0: float, x1: float, y1: float, hk: str = "2,70") -> dict[str, Any]:
    return {"id": idd, "name": idd, "katigoria": kat, "p": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], "hk": hk}


def _diamerisma() -> dict[str, Any]:
    return {
        "rooms": [
            _r("ΣΑΛΟΝΙ_ΚΟΥΖΙΝΑ", "ΚΟΥΖΙΝΑ", 0, 0, 600, 400),
            _r("ΥΠΝΟΔΩΜΑΤΙΟ", "ΥΠΝΟΔΩΜΑΤΙΟ", 600, 0, 1100, 350),  # 5 μ.: ντουλάπα + κλιματιστικό με τα 20 εκ.
            _r("ΛΟΥΤΡΟ", "ΛΟΥΤΡΟ/WC", 600, 350, 820, 580),
            _r("ΧΟΛ", "ΚΥΚΛΟΦΟΡΙΑ", 0, 400, 600, 520),
            _r("ΑΠΟΘΗΚΗ", "ΑΠΟΘΗΚΗ", 820, 350, 950, 580),
        ],
        "anoigmata": [
            {"typos": "ΠΟΡΤΑ", "line": [100, 400, 190, 400]},
            {"typos": "ΠΑΡΑΘΥΡΟ", "line": [0, 100, 0, 300]},
            {"typos": "ΠΟΡΤΑ", "line": [600, 100, 600, 180]},
            {"typos": "ΠΟΡΤΑ", "line": [650, 350, 730, 350]},
            {"typos": "ΠΟΡΤΑ", "line": [5000, 0, 5100, 0]},
            {"typos": "ΠΟΡΤΑ", "line": []},
        ],
        "res": [],
        "summary": {"SYGKROUSEIS": 0, "PROSOXH": 0},
    }


def _anoixta(d: dict[str, Any]) -> list[Polygon]:
    """Τα τετράγωνα των θυρών (όπως τα βλέπει ο τοποθετητής) σε όλα τα δωμάτια."""
    tp = Topothetis(kn.diavase())
    return [p for r in d["rooms"] for p in tp.xoros(r, d["anoigmata"]).portes]


def test_diamerisma_xwris_sygkrouseis() -> None:
    d = _diamerisma()
    ap = topothetise(d)
    onomata = {e["n"] for e in ap.epipla}
    for n in ("ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_60", "ΨΥΓΕΙΟ", "ΑΠΟΡΡΟΦΗΤΗΡΑΣ_60", "ΚΑΝΑΠΕΣ_3", "ΤΡΑΠΕΖΙ_4", "ΚΑΡΕΚΛΑ_4"):
        assert n in onomata
    for n in ("ΚΡΕΒΑΤΙ_160", "ΚΟΜΟΔΙΝΟ_1", "ΚΟΜΟΔΙΝΟ_2", "ΝΤΟΥΖΙΕΡΑ_80x80", "ΛΕΚΑΝΗ_ΚΡΕΜΑΣΤΗ", "ΝΙΠΤΗΡΑΣ_50x40"):
        assert n in onomata
    assert any(n.startswith("ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ_60x") for n in onomata)
    assert "ΝΤΟΥΛΑΠΑ_ΕΙΣΟΔΟΥ" in onomata
    # η αποθήκη δεν έχει κανόνες: τίποτα μέσα της
    assert all(e["xwros"] != "ΑΠΟΘΗΚΗ" for e in ap.epipla)
    rooms = {r["name"]: Polygon(r["p"]) for r in d["rooms"]}
    portes = _anoixta(d)
    dapedou = [e for e in ap.epipla if e["y0"] < 145 and not e["n"].startswith("ΚΑΡΕΚΛΑ")]
    for e in ap.epipla:
        g = Polygon(e["p"])
        assert g.difference(rooms[e["xwros"]]).area <= 5, e["n"]
        assert e["protasi"] == ENDEIXI
        assert e["kwd"][0] in "ΚΥΛΧ"
    for i, a in enumerate(dapedou):
        ga = Polygon(a["p"])
        assert all(ga.intersection(p).area <= 5 for p in portes), a["n"]
        for b in dapedou[i + 1 :]:
            assert ga.intersection(Polygon(b["p"])).area <= 5, (a["n"], b["n"])
    # ζώνη × κουτί (εκτός από καρέκλες στη ζώνη του τραπεζιού)
    for z in ap.zwnes:
        gz = Polygon(z["p"])
        for e in dapedou:
            assert gz.intersection(Polygon(e["p"])).area <= 5, (z["n"], e["n"])
    assert ap.res[0][0] == "INFO" and ENDEIXI in ap.res[0][1]


def test_kouzina_pagkos_kai_pano() -> None:
    ap = topothetise({"rooms": [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 600, 400)], "anoigmata": []})
    ana = {e["n"]: e for e in ap.epipla}
    # πάνω ντουλάπια: όχι πάνω από το ψυγείο ή τις εστίες· απορροφητήρας στις εστίες
    estia = Polygon(ana["ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ_60"]["p"])
    assert Polygon(ana["ΑΠΟΡΡΟΦΗΤΗΡΑΣ_60"]["p"]).centroid.distance(estia.centroid) < 10
    pano = [Polygon(e["p"]) for n, e in ana.items() if n.startswith("ΠΑΝΩ_ΝΤΟΥΛΑΠΙΑ")]
    assert pano and all(p.intersection(Polygon(ana["ΨΥΓΕΙΟ"]["p"])).area < 1 for p in pano)
    assert all(p.intersection(estia).area < 1 for p in pano)
    assert ana["ΑΠΟΡΡΟΦΗΤΗΡΑΣ_60"]["y0"] == 155
    assert {z["n"] for z in ap.zwnes} >= {"ΖΩΝΗ_ΠΑΓΚΟΥ 120", "ΖΩΝΗ_ΚΑΡΕΚΛΩΝ_Ν 75", "ΖΩΝΗ_ΚΑΝΑΠΕΣ_3 45"}
    assert "ΤΡΑΠΕΖΑΚΙ" in ana and "ΕΠΙΠΛΟ_TV" in ana


def _kathistiko(anoigmata: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Μόνο το καθιστικό, σε χώρο 500 × 350, χωρίς πάγκο και τραπεζαρία."""
    kan = kn.diavase()
    kt = kan["typoi"]["ΚΟΥΖΙΝΑ"]
    kt["stasi"] = []
    kt["epipla"] = [e for e in kt["epipla"] if not e["n"].startswith("ΤΡΑΠΕΖΙ")]
    d = {"rooms": [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 500, 350)], "anoigmata": anoigmata}
    return {e["n"]: e for e in topothetise(d, kan).epipla}


def _toixos(e: dict[str, Any]) -> str:
    """Σε ποια πλευρά του χώρου 500 × 350 ακουμπά η πλάτη του επίπλου (η μεγάλη πλευρά του)."""
    x0, y0, x1, y1 = Polygon(e["p"]).bounds
    if x1 - x0 > y1 - y0:
        return "κάτω" if y0 == 0 else "πάνω" if y1 == 350 else ""
    return "αριστερά" if x0 == 0 else "δεξιά" if x1 == 500 else ""


APENANTI = {"κάτω": "πάνω", "πάνω": "κάτω", "αριστερά": "δεξιά", "δεξιά": "αριστερά"}


def test_kanapes_allazei_toixo_otan_apenanti_exei_parathyro() -> None:
    """ADR-0017: χωρίς παράθυρα ο καναπές παίρνει τον πρώτο τοίχο· με παράθυρο απέναντί του, άλλον."""
    prin = _kathistiko([])
    prwtos = _toixos(prin["ΚΑΝΑΠΕΣ_3"])
    assert prwtos in ("πάνω", "κάτω") and _toixos(prin["ΕΠΙΠΛΟ_TV"]) == APENANTI[prwtos]
    y = 0 if prwtos == "πάνω" else 350
    meta = _kathistiko([{"typos": "ΠΑΡΑΘΥΡΟ", "line": [20, y, 480, y]}])
    assert {"ΚΑΝΑΠΕΣ_3", "ΤΡΑΠΕΖΑΚΙ", "ΕΠΙΠΛΟ_TV"} <= set(meta)
    assert _toixos(meta["ΚΑΝΑΠΕΣ_3"]) != prwtos
    assert _toixos(meta["ΕΠΙΠΛΟ_TV"]) == APENANTI[_toixos(meta["ΚΑΝΑΠΕΣ_3"])] != APENANTI[prwtos]


def test_xwris_toixo_gia_tv_menei_kanapes_kai_prosoxh() -> None:
    """Παράθυρα σε όλες τις πλευρές: ο καναπές μπαίνει, η TV γράφεται ΠΡΟΣΟΧΗ μία φορά, οι κωδικοί δεν έχουν κενά."""
    par = [[0, 10, 0, 340], [500, 10, 500, 340], [10, 350, 490, 350], [10, 0, 490, 0]]
    d = {
        "rooms": [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 500, 350)],
        "anoigmata": [{"typos": "ΠΑΡΑΘΥΡΟ", "line": li} for li in par],
    }
    ap = topothetise(d)
    onomata = [e["n"] for e in ap.epipla]
    assert any(n.startswith("ΚΑΝΑΠΕΣ") for n in onomata) and "ΕΠΙΠΛΟ_TV" not in onomata
    assert sum("ΕΠΙΠΛΟ_TV δεν χωρά" in r[1] for r in ap.res) == 1
    kwd = [e["kwd"] for e in ap.epipla]
    assert len(kwd) == len(set(kwd))


def test_stenh_kouzina_zwnh_90_kai_enallaktika() -> None:
    """Βάθος 60 + 120 δεν χωρά, 60 + 90 χωρά → ΠΡΟΣΟΧΗ για τη ζώνη· στενό καθιστικό → εναλλακτικά."""
    ap = topothetise({"rooms": [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 300, 160)], "anoigmata": []})
    assert any(z["n"] == "ΖΩΝΗ_ΠΑΓΚΟΥ 90" for z in ap.zwnes)
    prosoxh = [r[1] for r in ap.res if r[0] == "ΠΡΟΣΟΧΗ"]
    assert any("ζώνη πάγκου 90 (όχι 120)" in p for p in prosoxh)
    assert any("ΤΡΑΠΕΖΙ_4 δεν χωρά" in p for p in prosoxh)
    assert all(ENDEIXI in p for p in prosoxh)


def test_den_xwraei_tipota() -> None:
    d = {
        "rooms": [
            _r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 100, 100),
            _r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 200, 0, 300, 100, hk=""),
            _r("Λ", "ΛΟΥΤΡΟ/WC", 400, 0, 450, 50, hk="x"),
            _r("Χ", "ΚΥΚΛΟΦΟΡΙΑ", 500, 0, 550, 50),
        ],
        "anoigmata": [],
        "res": [],
        "summary": {"PROSOXH": 1},
    }
    ap = efarmose(d)
    assert ap.epipla == [] and d["epipla"] == []
    prosoxh = [r[1] for r in d["res"] if r[0] == "ΠΡΟΣΟΧΗ"]
    assert any("πάγκος" in p for p in prosoxh)
    # #528: στο κύριο υπνοδωμάτιο ποτέ σιωπηλά μονό· κανένα διπλό → ΣΥΓΚΡΟΥΣΗ προς τον μελετητή
    sygkrousi = [r[1] for r in d["res"] if r[0] == "ΣΥΓΚΡΟΥΣΗ"]
    assert len(sygkrousi) == 1 and "ΚΡΕΒΑΤΙ_160" in sygkrousi[0] and "μελετητή" in sygkrousi[0]
    assert d["summary"]["SYGKROUSEIS"] == 1
    assert any("κάτω από το όριο του διπλού" in p for p in prosoxh)
    assert any("ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ" in p for p in prosoxh)
    assert any("ΝΤΟΥΖΙΕΡΑ_80x80 δεν χωρά σε γωνία" in p for p in prosoxh)
    # η ντουλάπα εισόδου και το πλυντήριο είναι προαιρετικά: καμία ΠΡΟΣΟΧΗ
    assert not any("ΝΤΟΥΛΑΠΑ_ΕΙΣΟΔΟΥ" in p or "ΠΛΥΝΤΗΡΙΟ" in p for p in prosoxh)
    assert d["summary"]["PROSOXH"] == 1 + len(prosoxh)
    assert "paragogi" not in d


def test_kanones_ergou_allazoun_th_thesi(tmp_path: Path) -> None:
    """ΠΑΡ-01: η ζώνη του πάγκου αλλάζει από το αρχείο του έργου, όχι από τον κώδικα."""
    f = tmp_path / "kan.json"
    allagh = {"typoi": {"ΚΟΥΖΙΝΑ": json.loads(json.dumps(kn.diavase()["typoi"]["ΚΟΥΖΙΝΑ"]))}}
    for e in allagh["typoi"]["ΚΟΥΖΙΝΑ"]["stasi"]:
        if e.get("omada") == "pagkos":
            e["zwnh"] = 100
    f.write_text(json.dumps(allagh, ensure_ascii=False), "utf-8")
    ap = topothetise({"rooms": [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 600, 400)], "anoigmata": []}, kn.diavase(f))
    assert any(z["n"] == "ΖΩΝΗ_ΠΑΓΚΟΥ 100" for z in ap.zwnes)


def test_klimaka_selidas() -> None:
    """Σελίδα σε μέτρα (ana_metro 1): οι διαστάσεις κλιμακώνονται."""
    ap = topothetise({"rooms": [_r("Λ", "ΛΟΥΤΡΟ/WC", 0, 0, 2.2, 2.3)], "anoigmata": []}, ana_metro=1.0)
    ntouz = next(e for e in ap.epipla if e["n"] == "ΝΤΟΥΖΙΕΡΑ_80x80")
    assert Polygon(ntouz["p"]).area == pytest.approx(0.64, abs=0.01)


def test_klimaka_selidas_ypsos_ntoulapas() -> None:
    """Το ύψος του χώρου (hk σε μ.) κλιμακώνεται όπως τα κουτιά: η ντουλάπα ως το ταβάνι μένει 270 εκ."""
    for ana_metro, k in ((100.0, 1.0), (1.0, 0.01)):
        d = {"rooms": [_r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 400 * k, 350 * k)], "anoigmata": []}
        tp = Topothetis(kn.diavase(), ana_metro)
        assert tp.xoros(d["rooms"][0], []).ypsos == pytest.approx(270 * k)
        ntoulapa = next(e for e in topothetise(d, ana_metro=ana_metro).epipla if e["n"].startswith("ΝΤΟΥΛΑΠΑ"))
        assert ntoulapa["y1"] == pytest.approx(270)


def test_apostasi_apo_plaisio_portas() -> None:
    """Κανένα κουτί δαπέδου πιο κοντά από ``apostasi_apo_plaisio_portas_cm`` στις πόρτες· η τιμή είναι παράμετρος."""
    kan = kn.diavase()
    for orio in (20.0, 40.0):
        kan["genika"]["apostasi_apo_plaisio_portas_cm"]["timi"] = orio
        d = _diamerisma()
        ap = topothetise(d, kan)
        grammes = [LineString([a["line"][:2], a["line"][2:]]) for a in d["anoigmata"][2:4]]
        kouti = [Polygon(e["p"]) for e in ap.epipla if e["xwros"] == "ΥΠΝΟΔΩΜΑΤΙΟ"]
        assert kouti
        assert min(g.distance(line) for g in kouti for line in grammes) >= orio - 0.01


# ------------------------------------------------------------------ συνθετικό IFC


@pytest.fixture(scope="module")
def ifc(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _montelo().grapse(tmp_path_factory.mktemp("ifc_top") / "synthetiko.ifc")


def test_ektelese_me_epiplosi(ifc: Path, tmp_path: Path) -> None:
    par = parametroi(ALLAGES)
    ap = ektelese(ifc, tmp_path / "ex", par=par, akinita=[AK], nimata=1, kanones=kn.diavase())
    d = ap.meletes[0].dedomena
    assert d["epipla"] and d["zwnes"]
    xoris = par["keimena"]["xoris_epiplosi"]
    assert all(r[1] != xoris for r in d["res"]) and xoris not in d["apofash"]
    assert d["paragogi"]["epiplosi"]["endeixi"] == ENDEIXI
    assert ap.anafora["simeiosi_epiplosis"] == ENDEIXI
    assert ap.anafora["akinita"][0]["epipla"] == len(d["epipla"])
    xwroi = {e["xwros"] for e in d["epipla"]}
    assert {"ΣΑΛΟΝΙ – ΚΟΥΖΙΝΑ", "ΥΠΝΟΔΩΜΑΤΙΟ", "ΛΟΥΤΡΟ"} <= xwroi
    # η μπαλκονόπορτα (νότιος τοίχος, x 200–300) μένει ελεύθερη
    porta = Polygon([(200, 0), (300, 0), (300, 100), (200, 100)])
    assert all(Polygon(e["p"]).intersection(porta).area <= 5 for e in d["epipla"] if e["y0"] < 145)


def test_entoli_epiplosi(ifc: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    par = tmp_path / "par.json"
    par.write_text(json.dumps(ALLAGES), "utf-8")
    exodos = tmp_path / "out"
    argv = ["meleti-akiniton", str(ifc), str(exodos), "--parametroi", str(par), "--akinito", AK, "--nimata", "1"]
    assert main([*argv, "--epiplosi"]) == 0
    out = capsys.readouterr().out
    d = json.loads((exodos / f"{AK}.json").read_text("utf-8"))
    assert f"{len(d['epipla'])} έπιπλα" in out and d["epipla"]
    kak = tmp_path / "kan.json"
    kak.write_text(json.dumps({"genika": {"endeixi": {"timi": "x", "pigi": ""}}}), "utf-8")
    assert main([*argv, "--epiplosi", "--kanones", str(kak)]) == 2
    assert "χωρίς πεδίο pigi" in capsys.readouterr().err


# ---------------------------------------------------------------- ΕΠΙΠ-ΤΥΠΟΣ-01 (#528, ADR-0003)
def _krevatia(ap: Any, xwros: str) -> list[str]:
    return [e["n"] for e in ap.epipla if e["xwros"] == xwros and e["n"].startswith("ΚΡΕΒΑΤΙ")]


def test_monoxwro_11_5_tm_platos_2_99_pairnei_diplo() -> None:
    """ADR-0003: το μοναδικό υπνοδωμάτιο (11,5 τ.μ., πλάτος 2,99 μ.) είναι το κύριο και παίρνει διπλό."""
    ap = topothetise({"rooms": [_r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 299, 385)], "anoigmata": []})
    (kr,) = _krevatia(ap, "Υ")
    assert kr in ("ΚΡΕΒΑΤΙ_160", "ΚΡΕΒΑΤΙ_150", "ΚΡΕΒΑΤΙ_140")
    assert any(r[0] == "INFO" and "Υ: κύριο υπνοδωμάτιο (11.51 τ.μ., πλάτος 2.99 μ.)" in r[1] for r in ap.res)
    assert not any(r[0] == "ΣΥΓΚΡΟΥΣΗ" for r in ap.res)
    # κάθε υποχώρηση από το 160 / τις πλήρεις ζώνες γράφεται ως ΠΡΟΣΟΧΗ με τον λόγο
    if kr != "ΚΡΕΒΑΤΙ_160":
        assert any(r[0] == "ΠΡΟΣΟΧΗ" and f"{kr} αντί για ΚΡΕΒΑΤΙ_160" in r[1] for r in ap.res)


def test_ena_kyrio_ana_akinito_kai_rolos_twn_allwn() -> None:
    """Κύριο = το μεγαλύτερο που περνά το όριο· μεσαίο → διπλό (μία πλευρά)· μικρό → μονό."""
    d = {
        "rooms": [
            _r("Υ1", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 450, 400),
            _r("Υ2", "ΥΠΝΟΔΩΜΑΤΙΟ", 500, 0, 800, 400),
            _r("Υ3", "ΥΠΝΟΔΩΜΑΤΙΟ", 900, 0, 1130, 350),
        ],
        "anoigmata": [],
    }
    tp = Topothetis(kn.diavase())
    tp.orise_rolous(d["rooms"])
    assert [tp.roloi[i][0] for i in ("Υ1", "Υ2", "Υ3")] == ["kyrio", "diplo", "mono"]
    ap = topothetise(d)
    assert _krevatia(ap, "Υ1") == ["ΚΡΕΒΑΤΙ_160"]
    assert _krevatia(ap, "Υ2") == ["ΚΡΕΒΑΤΙ_150"]
    assert _krevatia(ap, "Υ3") == ["ΚΡΕΒΑΤΙ_90"]
    zwnes = {z["n"].split()[0] for z in ap.zwnes if z["xwros"] == "Υ3"}
    assert "ΖΩΝΗ_ΠΟΔΙΩΝ" not in zwnes  # μονό: μόνο μία πλευρά
    assert sum(1 for z in ap.zwnes if z["xwros"] == "Υ2" and z["n"].startswith("ΖΩΝΗ_ΚΡΕΒΑΤΙΟΥ")) == 1


def test_kyrio_xwris_orio_to_megalytero() -> None:
    """Κανένα δεν περνά το όριο του διπλού → κύριο το μεγαλύτερο, με ΠΡΟΣΟΧΗ (ποτέ σιωπηλά)."""
    d = {"rooms": [_r("Α", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 260, 300), _r("Β", "ΥΠΝΟΔΩΜΑΤΙΟ", 400, 0, 640, 300)]}
    tp = Topothetis(kn.diavase())
    tp.orise_rolous(d["rooms"])
    assert tp.roloi["Α"][0] == "kyrio" and tp.roloi["Β"][0] == "mono"
    ap = topothetise({**d, "anoigmata": []})
    assert any(r[0] == "ΠΡΟΣΟΧΗ" and r[1].startswith("Α: κύριο υπνοδωμάτιο κάτω από το όριο") for r in ap.res)
    assert _krevatia(ap, "Α") and _krevatia(ap, "Α")[0] != "ΚΡΕΒΑΤΙ_90"


def test_kyrio_mia_pleura_me_prosoxh() -> None:
    """Στενό κύριο: διπλό με ελεύθερη μόνο τη μία πλευρά, γραμμένο ως ΠΡΟΣΟΧΗ· ποτέ μονό."""
    ap = topothetise({"rooms": [_r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 200, 300)], "anoigmata": []})
    kr = _krevatia(ap, "Υ")
    assert kr and kr[0] != "ΚΡΕΒΑΤΙ_90"
    assert any(r[0] == "ΠΡΟΣΟΧΗ" and "ελεύθερη μόνο τη μία πλευρά" in r[1] for r in ap.res)


def test_paralipsi_ifc_yperisxyei_kai_metraei_ston_typo() -> None:
    """Δωμάτιο με έπιπλα από το IFC δεν παίρνει πρόταση, αλλά μετρά για το ποιο είναι το κύριο."""
    d = {
        "rooms": [_r("Μ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 400, 350), _r("Ν", "ΥΠΝΟΔΩΜΑΤΙΟ", 500, 0, 800, 400)],
        "anoigmata": [],
    }
    ap = topothetise(d, paralipsi=["Μ"])
    assert _krevatia(ap, "Μ") == []
    assert _krevatia(ap, "Ν") == ["ΚΡΕΒΑΤΙ_150"]  # το Μ είναι το κύριο (από το IFC), το Ν άλλο διπλό
    assert all(e["protasi"] == ENDEIXI for e in ap.epipla)


def _me_skali(skali: int) -> dict[str, Any]:
    """Δωμάτιο 360×300 με σκαλί ``skali`` εκ. στη μέση περίπου του απέναντι από την πόρτα τοίχου (#549)."""
    r = _r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 360, 300)
    if skali:
        r["p"] = [[0, 0], [360, 0], [360, 300 - skali], [170, 300 - skali], [170, 300], [0, 300]]
    return {"rooms": [r], "anoigmata": [{"typos": "ΠΟΡΤΑ", "line": [200, 0, 290, 0]}]}


def _toixoi_tou(skali: int, anoxi: float = 2.0) -> list[tuple[float, float]]:
    """(μήκος, y της αρχής) των οριζόντιων τοίχων στην πλευρά του σκαλιού."""
    kan = kn.diavase()
    kan["topothetisi"]["anoxi_skaliou_toixou_cm"]["timi"] = anoxi
    x = Topothetis(kan).xoros(_me_skali(skali)["rooms"][0], [])
    return sorted((round(t.mhkos), round(t.a[1])) for t in x.toixoi if abs(t.u[1]) < 1e-9 and t.a[1] > 150)


def test_skali_1_ek_enwnetai_sth_grammh_pou_proexexei() -> None:
    assert _toixoi_tou(1) == [(360, 299)]


def test_skali_5_ek_den_enwnetai_kai_h_anoxi_einai_parametros() -> None:
    assert _toixoi_tou(5) == [(170, 300), (190, 295)]
    assert _toixoi_tou(5, anoxi=5.0) == [(360, 295)]


def test_skali_1_ek_den_allazei_to_krevati() -> None:
    apotelesmata = {s: topothetise(_me_skali(s)) for s in (0, 1, 5)}
    assert {s: _krevatia(a, "Υ") for s, a in apotelesmata.items()} == {
        0: ["ΚΡΕΒΑΤΙ_160"],
        1: ["ΚΡΕΒΑΤΙ_160"],
        5: ["ΚΡΕΒΑΤΙ_150"],
    }
    # κανένα έπιπλο μέσα στον τοίχο που προεξέχει
    x = Topothetis(kn.diavase()).xoros(_me_skali(1)["rooms"][0], [])
    assert all(Polygon(e["p"]).difference(x.q).area < 1.0 for e in apotelesmata[1].epipla)


def test_deyterh_thesh_krevatiou_swzei_th_ntoulapa() -> None:
    d = {
        "rooms": [_r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 300, 380)],
        "anoigmata": [{"typos": "ΠΟΡΤΑ", "line": [10, 0, 100, 0]}],
    }
    mia_thesh = kn.diavase()
    mia_thesh["topothetisi"]["megistes_theseis_krevatiou"]["timi"] = 1

    def ntoulapes(ap: Any) -> list[str]:
        return [e["n"] for e in ap.epipla if e["n"].startswith("ΝΤΟΥΛΑΠΑ")]

    assert ntoulapes(topothetise(d, mia_thesh)) == []
    ap = topothetise(d)
    assert ntoulapes(ap) == ["ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ_60x180"]
    assert _krevatia(ap, "Υ") == ["ΚΡΕΒΑΤΙ_160"]
    assert topothetise(d).epipla == ap.epipla  # σταθερή σειρά δοκιμών


def test_oi_theseis_ntoulapas_ypologizontai_mia_fora_ana_domatio(monkeypatch: pytest.MonkeyPatch) -> None:
    """#551: η ``_krevati_rolou`` υπολογίζει τις θέσεις της ντουλάπας μία φορά, όχι σε κάθε δοκιμή κρεβατιού."""
    klhseis = 0
    original = Topothetis._ntoulapa_theseis

    def metrimeno(self: Topothetis, x: Any, e: Any) -> Any:
        nonlocal klhseis
        klhseis += 1
        return original(self, x, e)

    monkeypatch.setattr(Topothetis, "_ntoulapa_theseis", metrimeno)
    d = {
        "rooms": [_r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 300, 380)],
        "anoigmata": [{"typos": "ΠΟΡΤΑ", "line": [10, 0, 100, 0]}],
    }
    ap = topothetise(d)
    assert _krevatia(ap, "Υ") == ["ΚΡΕΒΑΤΙ_160"]
    assert klhseis == 1


KREVATI_160 = {"n": "ΚΡΕΒΑΤΙ", "platos": 160, "vathos": 205, "y": [0, 50], "zwnes": {"plai": 50, "podia": 60}}


def _me_proexoxh(proexoxh: float, skali: float = 2.0) -> dict[str, Any]:
    """Βάθος 265 εκ. σε εσοχή 212 εκ.· στα επόμενα ``proexoxh`` εκ. προεξέχουν ``skali`` εκ. πάνω και κάτω (#551)."""
    m, w, h = 212.0, 212.0 + proexoxh, 265.0
    r = _r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, w, h)
    if skali:
        r["p"] = [[0, 0], [m, 0], [m, skali], [w, skali], [w, h - skali], [m, h - skali], [m, h], [0, h]]
    return r


@pytest.mark.parametrize("proexoxh", [10, 20, 29, 31, 45])
def test_krevati_xwra_mono_sto_esoxiko_tmhma(proexoxh: float) -> None:
    """#551: 205 + 60 = 265 εκ. χωρούν μόνο στην εσοχή, με προεξοχή πάνω και κάτω από το ελάχιστο μήκος τοίχου."""
    tp = Topothetis(kn.diavase())
    r = _me_proexoxh(proexoxh)
    x = tp.xoros(r, [])
    assert tp.krevati(x, KREVATI_160, None, plevres=1, podia=True)
    assert len(x.kouti) == 1
    # κανένα έπιπλο έξω από τον χώρο: ούτε εδώ ούτε στην πλήρη τοποθέτηση του ίδιου δωματίου
    assert x.kouti[0].difference(x.q).area < 1e-6
    epipla = topothetise({"rooms": [r], "anoigmata": []}).epipla
    assert epipla
    assert all(Polygon(e["p"]).difference(x.q).area < 1e-6 for e in epipla)


@pytest.mark.parametrize("skali", [0, 2])
def test_mono_ta_adokimasta_tmimata_xanadokimazontai(monkeypatch: pytest.MonkeyPatch, skali: float) -> None:
    """#551: κανένας τοίχος δεν δοκιμάζεται δύο φορές· χωρίς σκαλί δεν υπάρχει δεύτερη δοκιμή."""
    dokimes: list[list[Any]] = []
    original = Topothetis._theseis

    def katagrafh(self: Topothetis, x: Any, platos: float, gwnia: bool = False, toixoi: Any = None) -> Any:
        dokimes.append(list(toixoi))
        return original(self, x, platos, gwnia, toixoi)

    monkeypatch.setattr(Topothetis, "_theseis", katagrafh)
    tp = Topothetis(kn.diavase())
    x = tp.xoros(_me_proexoxh(20, skali), [])
    # 210 εκ. βάθος + 60 ζώνη = 270: δεν χωρά πουθενά, άρα εξαντλούνται όλες οι δοκιμές
    assert not tp.krevati(x, {**KREVATI_160, "vathos": 210}, None, plevres=1, podia=True)
    assert dokimes[0] == x.toixoi
    deyteres = [t for ts in dokimes[1:] for t in ts]
    assert sorted((t.mhkos, t.a[1]) for t in deyteres) == ([(212.0, 0.0), (212.0, 265.0)] if skali else [])


def test_syromenh_balkonoporta_den_desmeuei_tomea() -> None:
    """#547: δωμάτιο 3 × 3 μ. με δίφυλλη συρόμενη 1,80 μ. ⇒ κανένας τομέας, το κρεβάτι μπαίνει κοντά της."""
    porta = {"n": "ΜΠΑΛΚΟΝΟΠΟΡΤΑ", "typos": "ΣΥΡΟΜΕΝΗ", "line": [60, 300, 240, 300]}
    d = {"rooms": [_r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 300, 300)], "anoigmata": [porta]}
    assert _anoixta(d) == []
    ap = topothetise(d)
    (kr,) = _krevatia(ap, "Υ")
    krevati = next(Polygon(e["p"]) for e in ap.epipla if e["n"] == kr)
    assert krevati.distance(LineString([(60, 300), (240, 300)])) < 180  # μέσα στον παλιό τομέα των 1,80 μ.
    assert _anoixta({**d, "anoigmata": [{**porta, "typos": "ΑΝΟΙΓΟΜΕΝΗ"}]})
