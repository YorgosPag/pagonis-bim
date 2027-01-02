"""ΜΕΛ-ΟΛΑ φάση 2δ: κοινοί έλεγχοι επίπλωσης με δομημένα ευρήματα BCF (συνθετικά δωμάτια και συνθετικό IFC)."""

from __future__ import annotations

import json
import math
import uuid
import zipfile
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pagonis_bim.cli import main
from pagonis_bim.entoles_koina import bcf
from pagonis_bim.meleti import elegxoi, symvola
from pagonis_bim.meleti import evrima_kleidi as ek
from pagonis_bim.meleti import kanones as kn
from pagonis_bim.meleti.paragogi import ARXEIO_BCF, ektelese, elegxos_symvolaiou, grammi_elegxou, parametroi
from pagonis_bim.meleti.topothetisi import efarmose
from test_meleti_akiniton import AK, ALLAGES, _montelo
from test_meleti_topothetisi import _diamerisma, _r

S, P = elegxoi.SYGKROUSI, elegxoi.PROSOXI


def _kouti(
    n: str, xwros: str, x0: float, y0: float, x1: float, y1: float, h: tuple[float, float] = (0, 90)
) -> dict[str, Any]:
    return {"n": n, "xwros": xwros, "p": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], "y0": h[0], "y1": h[1]}


def _zwnh(n: str, xwros: str, x0: float, y0: float, x1: float, y1: float) -> dict[str, Any]:
    return {"n": n, "xwros": xwros, "p": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]}


def _d(
    rooms: list[dict[str, Any]], epipla: list[dict[str, Any]], zwnes: list[dict[str, Any]] | None = None, **kw: Any
) -> dict[str, Any]:
    return {
        "rooms": rooms,
        "epipla": epipla,
        "zwnes": zwnes or [],
        "anoigmata": kw.get("anoigmata", []),
        "portes_syskeywn": [],
        "res": [],
        "summary": {"SYGKROUSEIS": 0, "PROSOXH": 0},
    }


def _ev(ap: elegxoi.Apotelesma, elegxos: str) -> list[elegxoi.Evrima]:
    return [e for e in ap.evrimata if e.elegxos == elegxos]


def _plires() -> dict[str, Any]:
    """Το διαμέρισμα του τοποθετητή με εξώπορτα στο χολ, επιπλωμένο αυτόματα."""
    d = _diamerisma()
    d["anoigmata"].append(
        {"n": "ΕΙΣΟΔΟΣ", "typos": "ΠΟΡΤΑ", "line": [0, 420, 0, 510], "eisodos": True, "global_id": "G-EIS"}
    )
    kan = kn.diavase()
    efarmose(d, kan)
    symvola.efarmose(d, kan)
    return d


# ------------------------------------------------------------------ αυτόματη πρόταση


def test_aftomati_protasi_xwris_sygkrouseis() -> None:
    d = _plires()
    prin = d["summary"]["PROSOXH"]
    ap = elegxoi.efarmose(d)
    assert [e.t for e in ap.evrimata if e.k == S] == []
    # ο τοποθετητής κρατά την απόσταση από τα πλαίσια των πορτών (έλεγχος 5)
    assert [e.t for e in ap.evrimata if e.elegxos == "5"] == []
    assert any(r[0] == "OK" and r[1].startswith("διαδρομές") for r in d["res"])
    assert any(r[0] == "INFO" and "τρίγωνο κουζίνας" in r[1] for r in d["res"])
    assert d["diadromh"] and all(len(p) >= 3 for p in d["diadromh"])
    assert d["summary"] == {"SYGKROUSEIS": 0, "PROSOXH": prin + len(d["evrimata"])}
    assert d["paragogi"]["elegxoi"]["evrimata"] == len(d["evrimata"])
    for e in d["evrimata"]:
        assert e["k"] in (S, P) and e["refs"] and len(e["bbox"]) == 4
        assert [e["k"], e["t"]] in d["res"]


def test_karekles_den_epikalyptontai() -> None:
    d = _plires()
    karekles = [e for e in d["epipla"] if e["n"].startswith("ΚΑΡΕΚΛΑ")]
    assert len(karekles) == 4
    assert _ev(elegxoi.elegxe(d), "2") == []


# ------------------------------------------------------------------ 1–3


def test_kouti_exw_apo_ton_xwro_kai_agnwstos_xwros() -> None:
    d = _d(
        [_r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 300, 300)],
        [_kouti("ΚΟΜΟΔΙΝΟ_1", "Υ", 280, 10, 330, 50), _kouti("Χ", "ΑΛΛΟΣ", 0, 0, 10, 10)],
    )
    ev = _ev(elegxoi.elegxe(d), "1")
    assert [(e.k, e.refs) for e in ev] == [(S, ["ΚΟΜΟΔΙΝΟ_1"]), (P, ["Χ"])]
    assert ev[0].bbox[0] >= 280 and "1180 εκ.²" in ev[0].t


def test_kouti_kouti_me_koino_ypsos() -> None:
    d = _d(
        [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 400, 400)],
        [
            _kouti("ΚΟΥΖ_ΠΑΓΚΟΣ_ΕΡΓΑΣΙΑΣ_60", "Κ", 0, 0, 60, 60),
            _kouti("ΠΑΝΩ_ΝΤΟΥΛΑΠΙΑ_1", "Κ", 0, 0, 60, 35, (145, 215)),
            _kouti("ΨΥΓΕΙΟ", "Κ", 50, 0, 110, 60, (0, 200)),
        ],
    )
    ev = _ev(elegxoi.elegxe(d), "2")
    assert {tuple(e.refs) for e in ev} == {("ΚΟΥΖ_ΠΑΓΚΟΣ_ΕΡΓΑΣΙΑΣ_60", "ΨΥΓΕΙΟ"), ("ΠΑΝΩ_ΝΤΟΥΛΑΠΙΑ_1", "ΨΥΓΕΙΟ")}


def test_kouti_se_zwnh_allou_epiplou() -> None:
    rooms = [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 400, 400), _r("Λ", "ΛΟΥΤΡΟ/WC", 400, 0, 600, 200)]
    epipla = [
        _kouti("ΚΑΝΑΠΕΣ_3", "Κ", 0, 0, 200, 90),
        _kouti("ΤΡΑΠΕΖΑΚΙ", "Κ", 50, 100, 120, 150, (0, 45)),
        _kouti("ΤΡΑΠΕΖΙ_4", "Κ", 200, 250, 320, 330, (0, 75)),
        _kouti("ΚΑΡΕΚΛΑ_1", "Κ", 220, 205, 265, 250),
        _kouti("ΛΕΚΑΝΗ_ΚΡΕΜΑΣΤΗ", "Λ", 400, 0, 440, 55, (0, 40)),
        _kouti("ΝΤΟΥΖΙΕΡΑ_80x80", "Λ", 450, 50, 530, 130, (0, 2)),
    ]
    zwnes = [
        _zwnh("ΖΩΝΗ_ΚΑΝΑΠΕΣ_3 45", "Κ", 0, 90, 200, 135),
        _zwnh("ΖΩΝΗ_ΚΑΡΕΚΛΩΝ_Ν 75", "Κ", 200, 175, 320, 250),
        _zwnh("ΖΩΝΗ_ΛΕΚΑΝΗ_ΚΡΕΜΑΣΤΗ 75×75", "Λ", 400, 55, 475, 130),
    ]
    ev = _ev(elegxoi.elegxe(_d(rooms, epipla, zwnes)), "3")
    assert [(e.k, e.refs) for e in ev] == [
        (S, ["ΤΡΑΠΕΖΑΚΙ", "ΖΩΝΗ_ΚΑΝΑΠΕΣ_3 45"]),
        (P, ["ΖΩΝΗ_ΛΕΚΑΝΗ_ΚΡΕΜΑΣΤΗ 75×75", "ΝΤΟΥΖΙΕΡΑ_80x80"]),
    ]  # η καρέκλα στη ζώνη του τραπεζιού είναι εξαίρεση


# ------------------------------------------------------------------ 4, 5, 5b, 5c


def test_fyllo_portas_kai_apostasi_apo_plaisio() -> None:
    rooms = [_r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 400, 300)]
    portes = [
        {"n": "Π1", "typos": "ΠΟΡΤΑ", "line": [100, 300, 190, 300]},
        {"typos": "ΠΑΡΑΘΥΡΟ", "line": [0, 50, 0, 250]},
    ]
    epipla = [
        _kouti("ΚΟΜΟΔΙΝΟ_1", "Υ", 120, 240, 160, 280, (0, 50)),
        _kouti("ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ_60x100", "Υ", 200, 240, 300, 300),
    ]
    zwnes = [_zwnh("ΖΩΝΗ_ΠΟΔΙΩΝ 60", "Υ", 150, 150, 300, 230)]
    ap = elegxoi.elegxe(_d(rooms, epipla, zwnes, anoigmata=portes))
    assert [(e.k, e.refs) for e in _ev(ap, "4")] == [(S, ["Π1", "ΚΟΜΟΔΙΝΟ_1"]), (P, ["ΖΩΝΗ_ΠΟΔΙΩΝ 60", "Π1"])]
    pente = {e.refs[0]: e.t for e in _ev(ap, "5")}
    assert set(pente) == {"ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ_60x100"} and "10 εκ." in pente["ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ_60x100"]


def test_fylla_anoigomenhs_ntoulapas() -> None:
    rooms = [_r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 400, 300)]
    epipla = [
        _kouti("ΝΤΟΥΛΑΠΑ_ΑΝΟΙΓΟΜΕΝΗ_60x100", "Υ", 100, 0, 200, 60, (0, 240)),
        _kouti("ΚΟΜΟΔΙΝΟ_1", "Υ", 110, 70, 150, 110, (0, 50)),
    ]
    zwnes = [_zwnh("ΖΩΝΗ_ΝΤΟΥΛΑΠΑ_ΑΝΟΙΓΟΜΕΝΗ_60x100 90", "Υ", 100, 60, 200, 150)]
    ev = _ev(elegxoi.elegxe(_d(rooms, epipla, zwnes)), "5b")
    assert ev and all(e.k == S and e.refs == ["ΝΤΟΥΛΑΠΑ_ΑΝΟΙΓΟΜΕΝΗ_60x100", "ΚΟΜΟΔΙΝΟ_1"] for e in ev)


def test_porta_syskeyhs_kouzinas() -> None:
    rooms = [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 400, 400)]
    epipla = [
        _kouti("ΚΟΥΖ_ΠΛΥΝΤΗΡΙΟ_ΠΙΑΤΩΝ_60", "Κ", 100, 0, 160, 60),
        _kouti("ΤΡΑΠΕΖΑΚΙ", "Κ", 100, 100, 160, 140, (0, 45)),
    ]
    zwnes = [_zwnh("ΖΩΝΗ_ΠΑΓΚΟΥ 120", "Κ", 0, 60, 400, 180)]
    ev = _ev(elegxoi.elegxe(_d(rooms, epipla, zwnes)), "5c")
    assert [(e.k, e.refs) for e in ev] == [(S, ["πόρτα ΚΟΥΖ_ΠΛΥΝΤΗΡΙΟ_ΠΙΑΤΩΝ_60", "ΤΡΑΠΕΖΑΚΙ"])]


def test_trigono_kouzinas_megalo() -> None:
    rooms = [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 900, 400)]
    epipla = [
        _kouti("ΨΥΓΕΙΟ", "Κ", 0, 0, 60, 60, (0, 200)),
        _kouti("ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_60", "Κ", 400, 0, 460, 60),
        _kouti("ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ_60", "Κ", 840, 0, 900, 60),
    ]
    ev = _ev(elegxoi.elegxe(_d(rooms, epipla)), "τρίγωνο")
    assert len(ev) == 1 and ev[0].k == P and "= 1680 εκ." in ev[0].t
    ap = elegxoi.elegxe(_d(rooms, epipla[:1]))
    assert any("χωρίς ΝΕΡΟΧΥΤΗΣ, ΕΣΤΙΕΣ" in r[1] for r in ap.res)


# ------------------------------------------------------------------ 6b, 6c, 7


def _dyo_xwroi(
    epipla: list[dict[str, Any]], zwnes: list[dict[str, Any]] | None = None, eisodos: bool = True
) -> dict[str, Any]:
    """Χολ, υπνοδωμάτιο και λουτρό με τοίχους 20 εκ. ανάμεσα· πόρτες στον άξονα του τοίχου."""
    rooms = [
        _r("ΧΟΛ", "ΚΥΚΛΟΦΟΡΙΑ", 0, 0, 400, 120),
        _r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 140, 400, 440),
        _r("Λ", "ΛΟΥΤΡΟ/WC", 420, 0, 620, 200),
    ]
    anoigmata = [
        {"n": "ΕΞΩΠΟΡΤΑ", "typos": "ΠΟΡΤΑ", "line": [0, 20, 0, 110], "eisodos": eisodos},
        {"n": "Π_Υ", "typos": "ΠΟΡΤΑ", "line": [300, 130, 380, 130]},
        {"n": "Π_Λ", "typos": "ΠΟΡΤΑ", "line": [410, 20, 410, 100]},
    ]
    return _d(rooms, epipla, zwnes, anoigmata=anoigmata)


def test_diadromes_anoixtes_kai_kleistes() -> None:
    ap = elegxoi.elegxe(_dyo_xwroi([]))
    assert _ev(ap, "6b") == [] and any(r[0] == "OK" and "2 σημεία" in r[1] for r in ap.res)
    assert ap.diadromh
    # παπουτσοθήκη που κλείνει το χολ: το υπνοδωμάτιο (υποχρεωτικό) χάνεται, το λουτρό επίσης
    ap = elegxoi.elegxe(_dyo_xwroi([_kouti("ΝΤΟΥΛΑΠΑ_ΕΙΣΟΔΟΥ", "ΧΟΛ", 150, 0, 200, 90, (0, 120))]))
    ev = _ev(ap, "6b")
    assert {e.t.split("«")[1].split("»")[0] for e in ev} == {"Υ: δωμάτιο", "Λ: δωμάτιο"}
    assert all(e.k == S for e in ev)
    # πάνω ντουλάπι δεν κλείνει τη διαδρομή
    assert _ev(elegxoi.elegxe(_dyo_xwroi([_kouti("ΠΑΝΩ", "ΧΟΛ", 150, 0, 200, 120, (180, 240))])), "6b") == []


def test_diadromes_aitia_portas_h_epiplwn() -> None:
    """Λείπει η πόρτα του λουτρού: «λείπει πόρτα», όχι «στενεύει από έπιπλα»· το υπνοδωμάτιο που κλείνει η
    παπουτσοθήκη κρατά την αιτία «έπιπλα»."""
    kan = kn.diavase()
    kelyfos, epipla = kn.timi(kan, "diadromes", "aitia_kelyfos"), kn.timi(kan, "diadromes", "aitia_epipla")
    d = _dyo_xwroi([])
    d["anoigmata"] = [a for a in d["anoigmata"] if a["n"] != "Π_Λ"]
    ev = _ev(elegxoi.elegxe(d), "6b")
    assert [e.t.split("«")[1].split("»")[0] for e in ev] == ["Λ: δωμάτιο"]
    assert kelyfos in ev[0].t and epipla not in ev[0].t
    d = _dyo_xwroi([_kouti("ΝΤΟΥΛΑΠΑ_ΕΙΣΟΔΟΥ", "ΧΟΛ", 150, 0, 200, 90, (0, 120))])
    d["anoigmata"] = [a for a in d["anoigmata"] if a["n"] != "Π_Λ"]
    aities = {e.t.split("«")[1].split("»")[0]: e.t for e in _ev(elegxoi.elegxe(d), "6b")}
    assert epipla in aities["Υ: δωμάτιο"] and kelyfos in aities["Λ: δωμάτιο"]
    # όλες οι πόρτες στη θέση τους: μόνο «έπιπλα»
    ev = _ev(elegxoi.elegxe(_dyo_xwroi([_kouti("ΝΤΟΥΛΑΠΑ_ΕΙΣΟΔΟΥ", "ΧΟΛ", 150, 0, 200, 90, (0, 120))])), "6b")
    assert ev and all(epipla in e.t and kelyfos not in e.t for e in ev)


def test_diadromes_xwris_eisodo() -> None:
    d = _dyo_xwroi([])
    d["anoigmata"] = d["anoigmata"][1:]
    ev = _ev(elegxoi.elegxe(d), "6b")
    assert len(ev) == 1 and ev[0].k == P and "δεν έγινε" in ev[0].t
    # χωρίς σημάδι: είσοδος η εξωτερική πόρτα του χώρου κυκλοφορίας· η άλλη είναι μπαλκονόπορτα
    d = _dyo_xwroi([], eisodos=False)
    d["anoigmata"].append({"n": "ΜΠΑΛΚΟΝΟΠΟΡΤΑ", "typos": "ΠΟΡΤΑ", "line": [100, 440, 200, 440]})
    ap = elegxoi.elegxe(d)
    assert any(r[0] == "OK" and "3 σημεία" in r[1] for r in ap.res)


def test_kathismenos_kleinei_diadromh() -> None:
    zwnes = [_zwnh("ΖΩΝΗ_ΤΟΥΑΛΕΤΑΣ 75", "ΧΟΛ", 150, 0, 230, 120)]
    ev = _ev(elegxoi.elegxe(_dyo_xwroi([], zwnes)), "6c")
    assert len(ev) == 1 and ev[0].k == P and ev[0].refs == ["ΖΩΝΗ_ΤΟΥΑΛΕΤΑΣ 75"]
    assert _ev(elegxoi.elegxe(_dyo_xwroi([])), "6c") == []


def test_elaxista_plath() -> None:
    ap = elegxoi.elegxe(_d([_r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 220, 400), _r("Α", "ΑΠΟΘΗΚΗ", 300, 0, 350, 50)], []))
    ev = _ev(ap, "7")
    assert [(e.k, e.refs) for e in ev] == [(P, ["Υ"])] and "220 εκ. < 250" in ev[0].t


def test_klimaka_selidas() -> None:
    """Σελίδα σε μέτρα (ana_metro = 1): τα ίδια ευρήματα, τα εκ. γράφονται ίδια."""
    d = _d(
        [_r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 3, 3)],
        [{"n": "ΚΟΜΟΔΙΝΟ_1", "xwros": "Υ", "p": [[2.8, 0.1], [3.3, 0.1], [3.3, 0.5], [2.8, 0.5]], "y0": 0, "y1": 50}],
    )
    ev = _ev(elegxoi.elegxe(d, ana_metro=1.0), "1")
    assert len(ev) == 1 and "1180 εκ.²" in ev[0].t


# ------------------------------------------------------------------ BCF

VIMA = 50.0  # βήμα καννάβου σε μονάδες σελίδας


def test_themata_bcf_kai_arxeio(tmp_path: Path) -> None:
    d = _dyo_xwroi([_kouti("ΝΤΟΥΛΑΠΑ_ΕΙΣΟΔΟΥ", "ΧΟΛ", 150, 0, 200, 90, (0, 120))])
    d["anoigmata"][1]["global_id"] = "G-PY"
    d["arithmos"] = "Α1-ΚΜ-01"
    elegxoi.efarmose(d)
    th = elegxoi.themata_bcf(d, VIMA)
    assert len(th) == len(d["evrimata"]) and {t.tipos for t in th} == {"Clash"}
    assert [t.guid for t in th] == [t.guid for t in elegxoi.themata_bcf(d, VIMA)]  # σταθερά GUID
    assert all(t.titlos.startswith("Α1-ΚΜ-01 · ") for t in th)
    exodos = tmp_path / "e.bcf"
    elegxoi.grapse_bcf(th, exodos)
    assert {t.guid for t in bcf.diavase(exodos)} == {t.guid for t in th}
    with zipfile.ZipFile(exodos) as z:
        assert any(n.endswith("viewpoint.bcfv") for n in z.namelist())
    with pytest.raises(ValueError):
        elegxoi.grapse_bcf(th, exodos)


def test_bcf_idio_keimeno_dyo_evrimata_monadiko_guid(tmp_path: Path) -> None:
    e = {"k": "ΣΥΓΚΡΟΥΣΗ", "t": "ίδιο κείμενο", "elegxos": "X", "refs": [], "bbox": [0, 0, 1, 1]}
    d = {"arithmos": "Α1-ΚΜ-01", "evrimata": [dict(e), dict(e), dict(e, t="άλλο")]}
    th = elegxoi.themata_bcf(d, VIMA)
    assert len({t.guid for t in th}) == 3
    assert [t.guid for t in th] == [t.guid for t in elegxoi.themata_bcf(d, VIMA)]  # σταθερά
    exodos = tmp_path / "d.bcf"
    elegxoi.grapse_bcf(th, exodos)
    with zipfile.ZipFile(exodos) as z:
        onomata = z.namelist()
    assert len(onomata) == len(set(onomata))
    with pytest.raises(ValueError, match="διπλό GUID"):
        elegxoi.grapse_bcf([th[0], th[0]], tmp_path / "x.bcf")


def test_ragues_syromenwn() -> None:
    """#446: συρόμενη ντουλάπα → μία ράγα στη μπροστινή ακμή (προς τη ζώνη)· ανοιγόμενη → καμία."""
    room = [_r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 400, 300)]
    # στον τοίχο y = 0, ζώνη από πάνω: ακμή y = 60, οριζόντια
    d = _d(room, [_kouti("ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ", "Υ", 100, 0, 300, 60, (0, 240))])
    d["zwnes"] = [_zwnh("ΖΩΝΗ_ΝΤΟΥΛΑΠΑΣ 70", "Υ", 100, 60, 300, 130)]
    (r,) = elegxoi.elegxe(d).ragues
    assert r["n"] == "ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ" and r["phi"] == 0.0
    assert {p[1] for p in r["fr"]} == {60.0} and sorted(p[0] for p in r["fr"]) == [100.0, 300.0]
    # στον τοίχο x = 0 χωρίς ζώνη: μπροστά προς το κέντρο του χώρου, ακμή x = 60, κατακόρυφη
    (r,) = elegxoi.elegxe(_d(room, [_kouti("ΝΤΟΥΛΑΠΑ_ΕΙΣΟΔΟΥ", "Υ", 0, 50, 60, 250, (0, 220))])).ragues
    assert r["phi"] == 90.0 and {p[0] for p in r["fr"]} == {60.0}
    # #458: γωνία μακρόστενου χώρου χωρίς ζώνη ⇒ η μακριά ακμή y = 60 (όχι η στενή x = 200)
    stenos = [_r("Σ", "ΔΙΑΔΡΟΜΟΣ", 0, 0, 600, 200)]
    (r,) = elegxoi.elegxe(_d(stenos, [_kouti("ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ", "Σ", 0, 0, 200, 60, (0, 240))])).ragues
    assert r["phi"] == 0.0 and {p[1] for p in r["fr"]} == {60.0} and sorted(p[0] for p in r["fr"]) == [0.0, 200.0]
    # #458: βαθιά ντουλάπα στον τοίχο y = 0, κοντά στον απέναντι τοίχο ⇒ η ακμή y = 150
    (r,) = elegxoi.elegxe(_d(stenos, [_kouti("ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ", "Σ", 200, 0, 400, 150, (0, 240))])).ragues
    assert r["phi"] == 0.0 and {p[1] for p in r["fr"]} == {150.0}
    # ανοιγόμενη: καμία ράγα
    assert elegxoi.elegxe(_d(room, [_kouti("ΝΤΟΥΛΑΠΑ_ΑΝΟΙΓΟΜΕΝΗ", "Υ", 100, 0, 300, 60)])).ragues == []


@pytest.mark.parametrize(
    "p",
    [
        [[0, 0], [100, 0], [100, 100], [0, 100]],  # αριστερόστροφα από (0, 0)
        [[100, 0], [100, 100], [0, 100], [0, 0]],  # αριστερόστροφα από (100, 0)
        [[0, 0], [0, 100], [100, 100], [100, 0]],  # δεξιόστροφα από (0, 0)
        [[100, 100], [100, 0], [0, 0], [0, 100]],  # δεξιόστροφα από (100, 100)
    ],
)
def test_ragua_tetragwno_se_gwnia(p: list[list[float]]) -> None:
    """Τετράγωνο σε γωνία ⇒ ίσα μήκη, μπροστά η ακμή πιο κοντά στο κέντρο του χώρου (x = 100), όποια η σειρά."""
    stenos = [_r("Σ", "ΔΙΑΔΡΟΜΟΣ", 0, 0, 600, 200)]
    e = {"n": "ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ", "xwros": "Σ", "p": p, "y0": 0, "y1": 240}
    (r,) = elegxoi.elegxe(_d(stenos, [e])).ragues
    assert r["phi"] == 90.0 and {q[0] for q in r["fr"]} == {100.0}


def test_ragua_xwros_pi_isovathmia_me_to_centroid() -> None:
    """Χώρος σχήματος Π (το κέντρο του έξω από το κενό)· τετράγωνο στη γωνία (0, 0) ⇒ ίσα μήκη, μπροστά η ακμή
    πιο κοντά στο centroid του χώρου (300, 136): x = 100, όχι y = 100."""
    pi = {
        "id": "P",
        "name": "ΔΙΑΔΡΟΜΟΣ",
        "katigoria": "ΔΙΑΔΡΟΜΟΣ",
        "p": [[0, 0], [600, 0], [600, 300], [400, 300], [400, 100], [200, 100], [200, 300], [0, 300]],
    }
    (r,) = elegxoi.elegxe(_d([pi], [_kouti("ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ", "P", 0, 0, 100, 100, (0, 240))])).ragues
    assert r["phi"] == 90.0 and {q[0] for q in r["fr"]} == {100.0}


def test_ragua_strofh_30_moires_idia_mhkh_me_anoxh() -> None:
    """Τετράγωνο 100×100 στη γωνία χώρου 600×200 περιστραμμένου 30°: τα μήκη των δύο ακμών διαφέρουν μόνο ~1e-14
    (στρογγυλοποίηση)· η ανοχή 1e-6 τα θεωρεί ίσα και μπροστά μπαίνει η ακμή προς το κέντρο του χώρου (phi 30 + 90)."""
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))

    def rot(p: list[list[float]]) -> list[list[float]]:
        return [[x * c - y * s, x * s + y * c] for x, y in p]

    xwros = {
        "id": "S",
        "name": "ΔΙΑΔΡΟΜΟΣ",
        "katigoria": "ΔΙΑΔΡΟΜΟΣ",
        "p": rot([[0, 0], [600, 0], [600, 200], [0, 200]]),
    }
    e = {"n": "ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ", "xwros": "S", "p": rot([[0, 0], [100, 0], [100, 100], [0, 100]]), "y0": 0, "y1": 240}
    (r,) = elegxoi.elegxe(_d([xwros], [e])).ragues
    assert r["phi"] == 120.0
    (a, b) = r["fr"]
    assert math.hypot(b[0] - a[0], b[1] - a[1]) == pytest.approx(100.0, abs=0.2)
    # η ακμή που κρατήθηκε είναι αυτή στο x = 100 του περιστραμμένου πλαισίου: το μέσο της πιο κοντά στο κέντρο
    kentro = (300 * c - 100 * s, 300 * s + 100 * c)
    mesi = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    allo = ((50 * c - 100 * s), (50 * s + 100 * c))  # μέσο της ακμής y = 100
    assert math.dist(mesi, kentro) < math.dist(allo, kentro)


@pytest.mark.parametrize(("keno", "phi"), [(1.0, 0.0), (1.5, 90.0)])
def test_ragua_anoxi_epafis(keno: float, phi: float) -> None:
    """#458: ``anoxi_epafis_toixou_cm`` = 1: κενό 1 εκ. ακουμπά (μακριά ακμή y), 1,5 εκ. όχι (προς το κέντρο, x)."""
    stenos = [_r("Σ", "ΔΙΑΔΡΟΜΟΣ", 0, 0, 600, 200)]
    k = _kouti("ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ", "Σ", keno, keno, 200 + keno, 60 + keno, (0, 240))
    (r,) = elegxoi.elegxe(_d(stenos, [k])).ragues
    assert r["phi"] == phi


def _strofi(p: list[list[float]], moires: float) -> list[list[float]]:
    c, s = math.cos(math.radians(moires)), math.sin(math.radians(moires))
    return [[x * c - y * s, x * s + y * c] for x, y in p]


@pytest.mark.parametrize("seira", [0, 1, 2, 3])
@pytest.mark.parametrize("moires", [30.0, 210.0])
def test_ragua_tetragwno_se_gwnia_me_strofi(seira: int, moires: float) -> None:
    """#461 (από #460): τετράγωνο σε γωνία, όλα στραμμένα: τα «ίσα» μήκη διαφέρουν ~1e-14 ⇒ η ανοχή 1e-6 τα κρατά
    ίσα και αποφασίζει το κέντρο του χώρου· η ράγα στραμμένη κατά ``moires`` από την περίπτωση χωρίς στροφή."""
    xwros = _strofi([[0, 0], [600, 0], [600, 200], [0, 200]], moires)
    p = [[0.0, 0.0], [100.0, 0.0], [100.0, 100.0], [0.0, 100.0]]
    e = {"n": "ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ", "xwros": "Σ", "p": _strofi(p[seira:] + p[:seira], moires), "y0": 0, "y1": 240}
    (r,) = elegxoi.elegxe(_d([{"id": "Σ", "name": "Σ", "katigoria": "ΔΙΑΔΡΟΜΟΣ", "p": xwros}], [e])).ragues
    assert r["phi"] == pytest.approx((90.0 + moires) % 180.0)
    anamenetai = [c for q in sorted(map(tuple, _strofi([[100, 0], [100, 100]], moires))) for c in q]
    assert [c for q in sorted(map(tuple, r["fr"])) for c in q] == pytest.approx(anamenetai, abs=0.06)


def test_ragues_xwris_diplasiasmo_kai_parametros(tmp_path: Path) -> None:
    room = [_r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 400, 300)]
    d = _d(room, [_kouti("ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ", "Υ", 100, 0, 300, 60, (0, 240))])
    elegxoi.efarmose(d)
    elegxoi.efarmose(d)
    assert len(d["ragues"]) == 1
    # έτοιμη ράγα της σελίδας μένει
    d2 = _d(room, [_kouti("ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ", "Υ", 100, 0, 300, 60, (0, 240))])
    d2["ragues"] = [{"n": "ΧΕΙΡΟΠΟΙΗΤΗ", "fr": [[0, 0], [10, 0]]}]
    elegxoi.efarmose(d2)
    assert [r["n"] for r in d2["ragues"]] == ["ΧΕΙΡΟΠΟΙΗΤΗ", "ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ"]
    # η λίστα των επίπλων με ράγα είναι παράμετρος
    arxeio = tmp_path / "kan.json"
    arxeio.write_text(json.dumps({"genika": {"epipla_me_ragoua": {"timi": [], "pigi": "έργο"}}}), "utf-8")
    assert elegxoi.elegxe(_d(room, d["epipla"]), kn.diavase(arxeio)).ragues == []


def test_kanones_ergou_allazoun_platos(tmp_path: Path) -> None:
    arxeio = tmp_path / "kan.json"
    arxeio.write_text(json.dumps({"elaxista_plath": {"ΥΠΝΟΔΩΜΑΤΙΟ": {"timi": 200, "pigi": "έργο"}}}), "utf-8")
    d = _d([_r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 220, 400)], [])
    assert _ev(elegxoi.elegxe(d, kn.diavase(arxeio)), "7") == []


def test_grammi_elegxou_sta_fields() -> None:
    """#447: 2 συγκρούσεις + 1 προσοχή → η γραμμή γράφει 2 και 1· δεύτερη φορά → μία γραμμή· οι άλλες ίδιες."""
    kim = parametroi()["keimena"]
    alles = [["Αρ. σχεδίου", "Χ-ΚΜ-01", "Έκδοση", "1"], ["Κλίμακα", "γραφική", "Γλώσσα", "el"]]
    d: dict[str, Any] = {"summary": {"SYGKROUSEIS": 2, "PROSOXH": 1}, "fields": [list(f) for f in alles]}
    grammi = grammi_elegxou(d, kim, "1")
    assert grammi == ["Έλεγχος", "2 συγκρούσεις · 1 προσοχή", "Κανόνες", "1"]
    assert d["fields"] == [*alles, grammi]
    d["summary"]["PROSOXH"] = 3
    grammi_elegxou(d, kim, "2")
    assert d["fields"] == [*alles, ["Έλεγχος", "2 συγκρούσεις · 3 προσοχή", "Κανόνες", "2"]]
    # η μορφή είναι παράμετρος
    allo = {**kim, "elegxos_morfi": "Σ={sygkrouseis} Π={prosoxh}"}
    assert grammi_elegxou({"summary": {}}, allo, "")[1] == "Σ=0 Π=0"


# ------------------------------------------------------------------ συνθετικό IFC


@pytest.fixture(scope="module")
def ifc(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _montelo().grapse(tmp_path_factory.mktemp("ifc_el") / "synthetiko.ifc")


def test_ektelese_me_elegxous(ifc: Path, tmp_path: Path) -> None:
    par = parametroi(ALLAGES)
    ap = ektelese(ifc, tmp_path / "ex", par=par, akinita=[AK], nimata=1, kanones=kn.diavase())
    d = ap.meletes[0].dedomena
    x = ap.anafora["akinita"][0]
    assert "evrimata" in d and x["sygkrouseis"] + x["prosoxi"] == len(d["evrimata"])
    assert elegxos_symvolaiou(d) == []  # και με τις ράγες
    s = d["summary"]
    (elegxos,) = [f for f in d["fields"] if f[0] == "Έλεγχος"]
    assert elegxos == ["Έλεγχος", f"{s['SYGKROUSEIS']} συγκρούσεις · {s['PROSOXH']} προσοχή", "Κανόνες", "1"]
    assert ap.anafora["bcf"] == {"arxeio": ARXEIO_BCF, "themata": len(d["evrimata"])}
    assert (tmp_path / "ex" / ARXEIO_BCF).is_file()
    # ξανά στον ίδιο φάκελο: το BCF ξαναγράφεται, ίδια GUID ⇒ καμία αλλαγή στην αναφορά
    ap = ektelese(ifc, tmp_path / "ex", par=par, akinita=[AK], nimata=1, kanones=kn.diavase())
    assert "allages_guid" not in ap.anafora["bcf"]
    # προηγούμενο αρχείο με τον παλιό τρόπο GUID: τα θέματα τα κρατούν, τίποτα στην αναφορά
    arxeio = tmp_path / "ex" / ARXEIO_BCF
    palia, nea = elegxoi.palia_guids_evrimaton(d), elegxoi.guids_evrimaton(d, VIMA)
    assert palia
    arxeio.unlink()
    elegxoi.grapse_bcf([replace(t, guid=g) for t, g in zip(elegxoi.themata_bcf(d, VIMA), palia, strict=True)], arxeio)
    ap = ektelese(ifc, tmp_path / "ex", par=par, akinita=[AK], nimata=1, kanones=kn.diavase())
    assert "allages_guid" not in ap.anafora["bcf"]
    assert {t.guid for t in bcf.diavase(arxeio)} == set(palia) != set(nea)
    # παλιό θέμα που δεν διαβάζεται (σχόλιο ανθρώπου) παίρνει το νέο GUID και γράφεται
    prin = [replace(t, guid=g) for t, g in zip(elegxoi.themata_bcf(d, VIMA), palia, strict=True)]
    arxeio.unlink()
    elegxoi.grapse_bcf([replace(prin[0], perigrafi="σχόλιο"), *prin[1:]], arxeio)
    ap = ektelese(ifc, tmp_path / "ex", par=par, akinita=[AK], nimata=1, kanones=kn.diavase())
    al = ap.anafora["bcf"]["allages_guid"]
    assert al == {"antistoixia": [{"palio": palia[0], "neo": nea[0]}], "xoris_antistoixia": []}
    assert f"`{palia[0]}` → `{nea[0]}`" in (tmp_path / "ex" / "ANAFORA.md").read_text("utf-8")
    # αρχείο που δεν διαβάζεται δεν σβήνεται
    arxeio.write_bytes(b"x")
    with pytest.raises(ValueError, match="δεν διαβάζεται"):
        ektelese(ifc, tmp_path / "ex", par=par, akinita=[AK], nimata=1, kanones=kn.diavase())
    assert arxeio.read_bytes() == b"x"
    # χωρίς κανόνες: κανένας έλεγχος, κανένα BCF
    ap2 = ektelese(ifc, tmp_path / "ex2", par=par, akinita=[AK], nimata=1)
    assert "evrimata" not in ap2.meletes[0].dedomena and "bcf" not in ap2.anafora
    assert all(f[0] != "Έλεγχος" for f in ap2.meletes[0].dedomena["fields"])
    assert not (tmp_path / "ex2" / ARXEIO_BCF).exists()


def test_anafora_prosoxi_gia_guid(ifc: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Πανομοιότυπα ευρήματα και θέματα που δεν βγαίνουν πια φτάνουν στην αναφορά, με το βήμα σε μονάδες σελίδας."""
    vimata = []

    def idia(d: dict[str, Any], vima: float) -> list[dict[str, Any]]:
        vimata.append(vima)
        return [{"arithmos": "Α1", "elegxos": "2", "refs": ["Κ", "Κ"], "plithos": 2}]

    def allages(*_: Any) -> dict[str, Any]:
        return {"antistoixia": [], "xoris_antistoixia": [{"guid": "G1", "titlos": "τ", "katastasi": "Closed"}]}

    monkeypatch.setattr(elegxoi, "idia_kleidia", idia)
    monkeypatch.setattr(elegxoi, "allages_guid", allages)
    par = parametroi({**ALLAGES, "bcf_kannavos_thesis_cm": 70})
    par["plaisio"] = {**par["plaisio"], "ana_metro": 200.0}
    ap = ektelese(ifc, tmp_path / "ex", par=par, akinita=[AK], nimata=1, kanones=kn.diavase())
    assert vimata == [140.0] and len(ap.anafora["bcf"]["idia_kleidia"]) == 1
    md = (tmp_path / "ex" / "ANAFORA.md").read_text("utf-8")
    assert "- δεν βγαίνει πια: `G1` (Closed) τ" in md
    assert "- ΠΡΟΣΟΧΗ: Α1 · έλεγχος 2 · Κ, Κ: 2 ευρήματα στο ίδιο κελί" in md


def test_entoli_elegxoi(ifc: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    par = tmp_path / "par.json"
    par.write_text(json.dumps(ALLAGES), "utf-8")
    exodos = tmp_path / "out"
    argv = ["meleti-akiniton", str(ifc), str(exodos), "--parametroi", str(par), "--akinito", AK, "--nimata", "1"]
    assert main([*argv, "--epiplosi"]) == 0
    assert "συγκρούσεις" in capsys.readouterr().out


# ------------------------------------------------------------------ ίδιο όνομα σε δύο χώρους (#432)


def _dyo_idia_onomata() -> list[dict[str, Any]]:
    a, b = _r("Δ-1", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 400, 350), _r("Δ-2", "ΥΠΝΟΔΩΜΑΤΙΟ", 420, 0, 820, 350)
    a["name"] = b["name"] = "ΔΩΜΑΤΙΟ"
    return [a, b]


def test_idio_onoma_se_dyo_xwrous() -> None:
    """Κάθε κουτί πάει στον χώρο με το ίδιο όνομα που το περιέχει· όχι στον τελευταίο της λίστας."""
    rooms = _dyo_idia_onomata()
    epipla = [
        _kouti("ΚΡΕΒΑΤΙ_160", "ΔΩΜΑΤΙΟ", 100, 0, 260, 205),
        _kouti("ΚΡΕΒΑΤΙ_90", "ΔΩΜΑΤΙΟ", 520, 0, 610, 200),
    ]
    zwnes = [_zwnh("ΖΩΝΗ_ΚΡΕΒΑΤΙΟΥ", "ΔΩΜΑΤΙΟ", 100, 205, 260, 275)]
    ap = elegxoi.elegxe(_d(rooms, epipla, zwnes))
    assert _ev(ap, "1") == []
    # κουτί που βγαίνει πραγματικά έξω εξακολουθεί να βρίσκεται
    ap = elegxoi.elegxe(_d(rooms, [_kouti("ΝΤΟΥΛΑΠΑ", "ΔΩΜΑΤΙΟ", 380, 0, 440, 240)]))
    assert [e.k for e in _ev(ap, "1")] == [S]


def test_aftomati_epiplosi_dyo_dwmatia_idio_onoma() -> None:
    """Δύο υπνοδωμάτια με το ίδιο όνομα: η αυτόματη πρόταση δεν δίνει ψευδή «βγαίνει έξω από τον χώρο»."""
    d = _d(_dyo_idia_onomata(), [])
    efarmose(d, kn.diavase())
    assert {e["xwros"] for e in d["epipla"]} == {"ΔΩΜΑΤΙΟ"}
    assert _ev(elegxoi.elegxe(d), "1") == []


def _evrima(elegxos: str, t: str, refs: list[str], k: str = "ΣΥΓΚΡΟΥΣΗ") -> dict[str, Any]:
    return {"k": k, "t": t, "elegxos": elegxos, "refs": refs, "bbox": [0, 0, 1, 1]}


def _selida_aitiwn() -> dict[str, Any]:
    ev = [_evrima("1", f"εύρημα {i}", [f"Π{i}", f"Π{i + 1}"]) for i in range(3)]
    ev += [_evrima("7", f"πλάτος {i}", [f"Π{i}"], "ΠΡΟΣΟΧΗ") for i in range(2)]
    return {
        "arithmos": "Α1-ΚΜ-01",
        "evrimata": ev,
        "anoigmata": [{"n": f"Π{i}", "global_id": f"G{i}"} for i in range(4)],
    }


def test_themata_ana_aitia_ena_thema_ana_kanona(tmp_path: Path) -> None:
    d = _selida_aitiwn()
    th = elegxoi.themata_ana_aitia(d)
    assert len(th) == 2  # 2 κανόνες → 2 θέματα
    t1, t7 = th
    assert t1.tipos == "Clash" and t7.tipos == "Issue"
    assert t1.guids_stoixeion == ["G0", "G1", "G2", "G3"]  # χωρίς διπλά, με τη σειρά εμφάνισης
    assert t7.guids_stoixeion == ["G0", "G1"]
    exodos = tmp_path / "a.bcf"
    elegxoi.grapse_bcf(th, exodos)
    assert {t.guid for t in bcf.diavase(exodos)} == {t.guid for t in th}


def test_themata_ana_aitia_stathero_guid() -> None:
    d = _selida_aitiwn()
    a, b = elegxoi.themata_ana_aitia(d), elegxoi.themata_ana_aitia(d)
    assert [t.guid for t in a] == [t.guid for t in b]
    d["evrimata"].append(_evrima("1", "νέο εύρημα", ["Π3"]))  # νέο εύρημα στον ίδιο κανόνα → ίδιο GUID θέματος
    assert elegxoi.themata_ana_aitia(d)[0].guid == a[0].guid
    d["arithmos"] = "Α2-ΚΜ-01"  # άλλο έργο / σελίδα → άλλο GUID
    assert elegxoi.themata_ana_aitia(d)[0].guid != a[0].guid


def test_entoli_themata_bcf_ana_aitia(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    selida = tmp_path / "s.json"
    selida.write_text(json.dumps(_selida_aitiwn()), "utf-8")
    exodos = tmp_path / "a.bcf"
    assert main(["themata-bcf", str(selida), str(exodos), "--ana-aitia"]) == 0  # χωρίς --z-orofou
    assert "2 θέματα" in capsys.readouterr().out
    assert len(bcf.diavase(exodos)) == 2
    assert main(["themata-bcf", str(selida), str(tmp_path / "b.bcf")]) == 2  # χωρίς --ana-aitia χρειάζεται z
    assert "--z-orofou" in capsys.readouterr().err


# ------------------------------------------------------------------ σταθερό GUID θέματος BCF


def _guid_enos(**kw: Any) -> str:
    e = {**_evrima("4", "κείμενο", ["Π1", "ΤΡΑΠΕΖΙ"]), **kw}
    return elegxoi.themata_bcf({"arithmos": "Α1-ΚΜ-01", "evrimata": [e]}, VIMA)[0].guid


def test_guid_xoris_keimeno_kai_seira_refs() -> None:
    g = _guid_enos()
    assert _guid_enos(t="άλλη διατύπωση") == g
    assert _guid_enos(refs=["ΤΡΑΠΕΖΙ", "Π1"]) == g
    assert _guid_enos(bbox=[5, 5, 9, 9]) == g  # μέσα στο ίδιο κελί
    assert _guid_enos(bbox=[60, 0, 61, 1]) != g  # άλλο κελί
    assert _guid_enos(bbox=[0, 60, 1, 61]) != g
    assert _guid_enos(refs=["Π1", "ΚΑΡΕΚΛΑ"]) != g
    assert _guid_enos(refs=["Π1"]) != g
    assert _guid_enos(elegxos="5") != g
    assert _guid_enos(refs=[]) != _guid_enos(refs=[], bbox=[60, 0, 61, 1])  # χωρίς στοιχεία ξεχωρίζει η θέση
    # ο τίτλος του ίδιου θέματος ενημερώνεται
    d = {"arithmos": "Α1-ΚΜ-01", "evrimata": [_evrima("4", "άλλη διατύπωση", ["Π1", "ΤΡΑΠΕΖΙ"])]}
    assert elegxoi.themata_bcf(d, VIMA)[0].titlos == "Α1-ΚΜ-01 · άλλη διατύπωση"


def _zeygos(t: str, *bbox: float) -> dict[str, Any]:
    return {**_evrima("2", t, ["ΚΑΡΕΚΛΑ", "ΚΑΡΕΚΛΑ"]), "bbox": list(bbox)}


def _selida(*ev: dict[str, Any], arithmos: str = "Α1-ΚΜ-01") -> dict[str, Any]:
    return {"arithmos": arithmos, "evrimata": list(ev)}


def _ana_keimeno(*ev: dict[str, Any]) -> dict[str, str]:
    return dict(zip((e["t"] for e in ev), elegxoi.guids_evrimaton(_selida(*ev), VIMA), strict=True))


def test_guid_idio_kleidi_kata_thesi() -> None:
    a, b, keno = _zeygos("α", 100, 0, 101, 1), _zeygos("β", 200, 0, 201, 1), _zeygos("γ")
    vasi = _ana_keimeno(a, b, keno)
    assert len(set(vasi.values())) == 3
    assert _ana_keimeno(keno, b, a) == vasi  # η σειρά της λίστας δεν μετρά
    # νέο εύρημα με ίδιο κλειδί, μπροστά ή πίσω: τα παλιά μένουν
    for neo in (_zeygos("νέο", 0, 0, 1, 1), _zeygos("νέο", 900, 0, 901, 1)):
        ola = _ana_keimeno(neo, a, b, keno)
        assert {k: v for k, v in ola.items() if k != "νέο"} == vasi and ola["νέο"] not in vasi.values()
        assert _ana_keimeno(neo, a)["α"] == _ana_keimeno(a)["α"] == vasi["α"]
    # λύση του πρώτου: το δεύτερο κρατά το δικό του
    assert _ana_keimeno(b, keno) == {k: vasi[k] for k in "βγ"}
    assert _ana_keimeno(b)["β"] == vasi["β"] != vasi["α"]


def test_guid_evrimatos_kleidomeno_kai_ana_akinito() -> None:
    """Κλειδωμένη τιμή: άλλη μορφή κλειδιού θα άλλαζε σιωπηλά όλα τα GUID που έχουν γραφτεί."""
    e = _evrima("4", "κείμενο", ["ΤΡΑΠΕΖΙ", "Π1"])
    e["bbox"] = [-100, 20, -60, 80]  # κέντρο (-80, 50)
    dyo = elegxoi.guids_evrimaton(_selida(e, dict(e)), VIMA)
    arxi = 'pagonis-bim/meleti/Α1-ΚΜ-01/evrima/["4", ["Π1", "ΤΡΑΠΕΖΙ"], [-2, 1]]'
    assert dyo == [str(uuid.uuid5(uuid.NAMESPACE_URL, x)) for x in (arxi, f"{arxi}#2")]
    assert elegxoi.guids_evrimaton(_selida(e, arithmos="Α1-ΚΜ-02"), VIMA)[0] not in dyo


def test_kannavos_vima() -> None:
    a, b = _zeygos("α", 0, 0, 2, 2), _zeygos("β", 40, 0, 42, 2)
    assert len(ek.omades_theseis([a, b], 100.0)) == 1 and len(ek.omades_theseis([a, b], 50.0)) == 2
    assert ek.keli([], 50.0) is None is ek.keli(None, 50.0)
    for vima in (0.0, -1.0):
        with pytest.raises(ValueError, match="καννάβου"):
            ek.keli([0, 0, 1, 1], vima)


def test_idia_kleidia_dilonontai() -> None:
    a, b = _zeygos("α", 10, 0, 12, 2), _zeygos("β", 0, 0, 2, 2)
    assert elegxoi.idia_kleidia(_selida(a, b), VIMA) == [
        {"arithmos": "Α1-ΚΜ-01", "elegxos": "2", "refs": ["ΚΑΡΕΚΛΑ", "ΚΑΡΕΚΛΑ"], "plithos": 2}
    ]
    assert elegxoi.idia_kleidia(_selida(a, _zeygos("γ", 200, 0, 202, 2)), VIMA) == []
    assert _ana_keimeno(a, b) == _ana_keimeno(b, a)  # σειρά κατά bbox, όχι κατά λίστα


def _arxeio(d: dict[str, Any], guids: list[str] | None = None) -> list[bcf.Thema]:
    """Τα θέματα της ``d`` όπως διαβάζονται από προηγούμενο αρχείο."""
    th = elegxoi.themata_bcf(d, VIMA)
    return [
        bcf.Thema(g, t.titlos, t.tipos, t.katastasi, [], perigrafi=t.perigrafi)
        for t, g in zip(th, guids or [t.guid for t in th], strict=True)
    ]


def test_allages_guid_antistoixia_kai_xamena() -> None:
    d = _selida(_evrima("4", "α", ["Π1"]), _evrima("4", "β", ["Π2"]))
    palia, nea = elegxoi.palia_guids_evrimaton(d), elegxoi.guids_evrimaton(d, VIMA)

    def _th(guid: str, titlos: str = "τ") -> bcf.Thema:
        return bcf.Thema(guid=guid, titlos=titlos, tipos="Issue", katastasi="Active", etiketes=[])

    al = elegxoi.allages_guid([_th(palia[0]), _th(nea[1]), _th("xameno", "λύθηκε")], [d], VIMA)
    assert al == {
        "antistoixia": [{"palio": palia[0], "neo": nea[0]}],
        "xoris_antistoixia": [{"guid": "xameno", "titlos": "λύθηκε", "katastasi": "Active"}],
    }
    assert elegxoi.allages_guid([_th(g) for g in nea], [d], VIMA) == {} == elegxoi.allages_guid([], [d], VIMA)


def test_allages_guid_metakinisi() -> None:
    """Εύρημα που άλλαξε κελί: γράφεται με το νέο του GUID, στο κοντινότερο με ίδιο κλειδί, μία φορά το καθένα."""
    prin = _selida(_zeygos("α", 0, 0, 2, 2), _zeygos("β", 300, 0, 302, 2), _evrima("4", "γ", ["Π1"]))
    meta = _selida(_zeygos("β΄", 360, 0, 362, 2), _zeygos("α΄", 60, 0, 62, 2), _evrima("4", "γ", ["Π2"]))
    p, m = elegxoi.guids_evrimaton(prin, VIMA), elegxoi.guids_evrimaton(meta, VIMA)
    al = elegxoi.allages_guid(_arxeio(prin), [meta], VIMA)
    assert al["antistoixia"] == [{"palio": p[0], "neo": m[1]}, {"palio": p[1], "neo": m[0]}]
    assert [x["guid"] for x in al["xoris_antistoixia"]] == [p[2]]
    # το ένα λύθηκε, το άλλο έμεινε: το λυμένο δεν παίρνει GUID που είχε ήδη το άλλο
    al = elegxoi.allages_guid(_arxeio(prin), [_selida(*prin["evrimata"][1:])], VIMA)
    assert al["antistoixia"] == [] and [x["guid"] for x in al["xoris_antistoixia"]] == [p[0]]
    # δύο παλιά, ένα νέο: μόνο το κοντινότερο αντιστοιχεί
    al = elegxoi.allages_guid(_arxeio(prin), [_selida(meta["evrimata"][0], prin["evrimata"][2])], VIMA)
    assert al["antistoixia"] == [{"palio": p[1], "neo": m[0]}]
    # ένα παλιό, δύο νέα: στο κοντινότερο
    al = elegxoi.allages_guid(_arxeio(_selida(prin["evrimata"][0])), [meta], VIMA)
    assert al["antistoixia"] == [{"palio": p[0], "neo": m[1]}]
    # άλλο ακίνητο με ίδιο κλειδί δεν αντιστοιχεί
    assert elegxoi.allages_guid(_arxeio(prin), [{**meta, "arithmos": "Α1-ΚΜ-02"}], VIMA)["antistoixia"] == []


def _krata(prin: list[bcf.Thema], *ev: dict[str, Any]) -> list[str]:
    return elegxoi.guids_evrimaton(_selida(*ev), VIMA, prin)


def test_guid_menei_apo_proigoumeno() -> None:
    """Με προηγούμενο αρχείο το GUID ακολουθεί το πλησιέστερο ίδιο εύρημα έως ένα βήμα, όχι το κελί."""
    a, b = _zeygos("α", 23, 0, 25, 2), _zeygos("β", 300, 0, 302, 2)  # κέντρο 24: στο όριο του κελιού
    y = _arxeio(_selida(a, b))
    p = [t.guid for t in y]
    a5 = _zeygos("α, άλλο κείμενο", 28, 0, 30, 2)
    assert _krata([], a5) != p[:1] and _krata(y, b, a5) == p[::-1]
    assert elegxoi.allages_guid(y, [_selida(b, a5)], VIMA) == {}
    assert [t.guid for t in elegxoi.themata_bcf(_selida(a5), VIMA, prin=y)] == p[:1]
    # έως ένα βήμα ακριβώς, και μόνο με ίδιο έλεγχο, refs, ακίνητο
    assert _krata(y, _zeygos("α", 73, 0, 75, 2)) == p[:1]
    assert _krata(y, _zeygos("α", 74, 0, 76, 2))[0] not in p
    for allo in ({"elegxos": "3"}, {"refs": ["ΚΑΡΕΚΛΑ"]}):
        assert _krata(y, {**a5, **allo})[0] not in p
    assert elegxoi.guids_evrimaton(_selida(a5, arithmos="Α1-ΚΜ-02"), VIMA, y)[0] not in p


def test_guid_menei_seira_refs_kai_xoris_kouti() -> None:
    d = _selida({**_evrima("4", "τ", ["Π1", "ΤΡΑΠΕΖΙ"]), "bbox": [23, 0, 25, 2]})
    neo = {**_evrima("4", "τ", ["ΤΡΑΠΕΖΙ", "Π1"]), "bbox": [28, 0, 30, 2]}
    assert _krata(_arxeio(d), neo) == elegxoi.guids_evrimaton(d, VIMA)
    # δύο χωρίς κουτί: απόσταση 0, κρατά ακόμη και GUID άλλου τρόπου· κουτί μόνο στο ένα: άγνωστη θέση, δεν κρατά
    keno = {**_evrima("4", "τ", ["Π1"]), "bbox": []}
    y = _arxeio(_selida(keno), ["PALIO"])
    assert _krata(y, keno) == ["PALIO"]
    assert elegxoi.allages_guid(y, [_selida(keno)], VIMA) == {}
    assert _krata(y, {**keno, "bbox": [0, 0, 2, 2]}) == elegxoi.guids_evrimaton(
        _selida({**keno, "bbox": [0, 0, 2, 2]}), VIMA
    )


def test_guid_den_allazei_xeria() -> None:
    a, b = _zeygos("α", 0, 0, 2, 2), _zeygos("β", 10, 0, 12, 2)
    y = _arxeio(_selida(a, b))
    p = [t.guid for t in y]
    # λύθηκε το πρώτο από δύο στο ίδιο κελί: χωρίς προηγούμενο το δεύτερο θα έπαιρνε το GUID του
    assert elegxoi.guids_evrimaton(_selida(b), VIMA) == p[:1] and _krata(y, b) == p[1:]
    al = elegxoi.allages_guid(y, [_selida(b)], VIMA)
    assert al["antistoixia"] == [] and [x["guid"] for x in al["xoris_antistoixia"]] == p[:1]
    # κοντινότερο πρώτα, κάθε παλιό μία φορά· το νέο παίρνει δικό του, ίδιο με όποια σειρά
    neo = _zeygos("νέο", -8, 0, -6, 2)
    g = _krata(y, neo, a, b)
    assert g[1:] == p and g[0] not in p and _krata(y, b, neo, a) == [p[1], g[0], p[0]]
    # το GUID του κελιού το κρατά θέμα που έφυγε μακριά: ούτε όσο ζει ούτε όταν λυθεί δεν ξαναδίνεται
    makria = _zeygos("α", 300, 0, 302, 2)
    y = _arxeio(_selida(makria), p[:1])
    ola = _krata(y, a, makria)
    assert ola[1] == p[0] != ola[0] and _krata(y, a) == ola[:1]
    # ούτε το επόμενο ελεύθερο ξαναδίνεται
    y = _arxeio(_selida(makria, {**makria, "bbox": [600, 0, 602, 2]}), [p[0], ola[0]])
    assert _krata(y, a)[0] not in {p[0], ola[0]}
    # διαγώνια στο ίδιο κελί, πέρα από ένα βήμα: το κελί το κρατά
    y = _arxeio(_selida(_zeygos("α", -25, -25, -23, -23)))
    assert _krata(y, _zeygos("α", 22, 22, 24, 24)) == [t.guid for t in y]


def test_guid_den_pernaei_se_allo_evrima_me_allo_keimeno() -> None:
    """Όλα μετακινήθηκαν 60 (βήμα 50): το α ήρθε στη θέση του β, αλλά τα σχόλια του β δεν είναι δικά του."""
    a, b = _zeygos("α", -1, 0, 1, 2), _zeygos("β", 59, 0, 61, 2)
    a60, b60 = _zeygos("α", 59, 0, 61, 2), _zeygos("β", 119, 0, 121, 2)
    y = _arxeio(_selida(a, b))
    p = [t.guid for t in y]
    g = _krata(y, a60, b60)
    assert len({*p, *g}) == 4
    al = elegxoi.allages_guid(y, [_selida(a60, b60)], VIMA)
    assert al["antistoixia"] == [{"palio": x, "neo": n} for x, n in zip(p, g, strict=True)]
    assert _krata(_arxeio(_selida(a60, b60), g), a60, b60) == g  # η επόμενη παραγωγή κρατά τα νέα
    assert _krata(y, a60)[0] not in p  # το β λύθηκε
    assert _krata(y, _zeygos("α", 51, 0, 53, 2))[0] not in p  # κοντά στο β, όχι ακριβώς πάνω του
    assert _krata(y, a, _zeygos("νέο", 59, 0, 61, 2), b60)[1] not in p  # νέο εκεί που ήταν το β
    # διατύπωση που υπάρχει και αλλού, χωρίς να έφυγε κάτι από τη θέση του: μένει αλλαγή κειμένου
    assert _krata(y, a, a60) == p
    y = _arxeio(_selida(a, {**b60, "t": "α"}))
    assert _krata(y, a, {**b60, "t": "α, νέα διατύπωση"}) == [t.guid for t in y]
    # έως ένα βήμα: το κείμενο μετρά πριν από την απόσταση
    y = _arxeio(_selida(a, _zeygos("β", 39, 0, 41, 2)))
    assert _krata(y, _zeygos("α", 39, 0, 41, 2), _zeygos("β", 79, 0, 81, 2)) == [t.guid for t in y]
    # ίδιο κείμενο: δεν ξεχωρίζει (όριο, docs)
    y = _arxeio(_selida(a, {**b, "t": "α"}))
    assert _krata(y, a60) == [y[1].guid]


def test_keimeno_me_allagi_grammis() -> None:
    """Το BCF επιστρέφει ``\\n`` εκεί που η σελίδα έχει ``\\r\\n``: ίδιο κείμενο."""
    assert ek.omalo_keimeno(" α\r\nβ\rγ\n") == "α\nβ\nγ"
    a, b = _zeygos("α\r\nα", -1, 0, 1, 2), _zeygos("β", 39, 0, 41, 2)
    y = [replace(t, perigrafi=t.perigrafi.replace("\r\n", "\n")) for t in _arxeio(_selida(a, b))]
    assert _krata(y, {**a, "bbox": [39, 0, 41, 2]}) == [y[0].guid]  # όχι του β, που ήταν ακριβώς εκεί


def test_diatirise_xoris_taytotita_kai_isopalia() -> None:
    # παλιό χωρίς ταυτότητα δεν ταιριάζει με τίποτα, ούτε με νέο χωρίς ταυτότητα
    assert ek.diatirise([("g", None, "", None)], {"Π": (None, "", None)}, 1.0) == ["g"]
    # 0,3 - 0,1 και 0,5 - 0,3: ίσες αποστάσεις παρά τον θόρυβο float, άρα αποφασίζει το GUID και όχι ο θόρυβος
    assert math.dist([0.3], [0.1]) < math.dist([0.3], [0.5])
    prin = {"Β": ("τ", "", (0.1,)), "Α": ("τ", "", (0.5,))}
    assert ek.diatirise([("g", "τ", "", (0.3,))], prin, 1.0) == ["Α"]
    # ένα βήμα ακριβώς, με θόρυβο προς τα πάνω
    assert math.dist([0.1 + 0.2], [0.1]) > 0.2
    assert ek.diatirise([("g", "τ", "", (0.1 + 0.2,))], {"Β": ("τ", "", (0.1,))}, 0.2) == ["Β"]


def test_diatirise_palio_thema_anthropou_krata_guid() -> None:
    """Παλιό θέμα χωρίς ταυτότητα κρατιέται από το GUID του, ακόμη και όταν το κείμενο του νέου ήρθε από μακριά."""
    prin = {"g": (None, "", (0.0,)), "Π": ("τ", "α", (300.0,))}
    assert ek.diatirise([("g", "τ", "α", (0.0,))], prin, VIMA) == ["g"]
    # με ταυτότητα στη θέση του, το ίδιο εύρημα είναι άλλο: νέο GUID
    assert ek.diatirise([("g", "τ", "α", (0.0,))], {**prin, "g": ("τ", "β", (0.0,))}, VIMA)[0] not in ("g", "Π")


def test_keimeno_me_kena_sta_akra() -> None:
    """Κενό στην αρχή ή στο τέλος του κειμένου δεν το κάνει άλλο: το GUID ακολουθεί το κείμενο, όχι το κοντινότερο."""
    y = _arxeio(_selida(_zeygos(" α ", 0, 0, 2, 2), _zeygos(" β ", 20, 0, 22, 2)))
    assert _krata(y, _zeygos(" α ", 15, 0, 17, 2), _zeygos(" β ", 5, 0, 7, 2)) == [t.guid for t in y]


def test_dyo_palia_themata_gia_to_idio_evrima() -> None:
    """Παλιός και νέος τρόπος στο ίδιο αρχείο: μένει ο νέος, το διπλό γράφεται ως χαμένο, όχι ως αντιστοιχία."""
    d = _selida(_zeygos("α", 0, 0, 2, 2))
    neo, palio = elegxoi.guids_evrimaton(d, VIMA), elegxoi.palia_guids_evrimaton(d)
    y = _arxeio(d, palio) + _arxeio(d)
    assert elegxoi.guids_evrimaton(d, VIMA, y) == neo
    al = elegxoi.allages_guid(y, [d], VIMA)
    assert al["antistoixia"] == [] and [x["guid"] for x in al["xoris_antistoixia"]] == palio


def test_thema_poy_allakse_anthropos() -> None:
    """Κείμενα που δεν είναι του εργαλείου δεν δίνουν ταυτότητα: το θέμα κρατιέται μόνο από το GUID του."""
    a = _zeygos("α", 0, 0, 2, 2)
    y = _arxeio(_selida(a))
    arxi = "Έλεγχος 2: α · στοιχεία: ΚΑΡΕΚΛΑ, ΚΑΡΕΚΛΑ · bbox"
    allagmena = [replace(y[0], perigrafi=x) for x in ("σχόλιο", f"{arxi} [x]", f"{arxi} [1]")]
    for th in (*allagmena, replace(y[0], titlos="Α1-ΚΜ-01")):
        assert _krata([th], a) == [th.guid] and elegxoi.allages_guid([th], [_selida(a)], VIMA) == {}
        assert _krata([replace(th, guid="PALIO")], a) == [th.guid]


def test_palio_guid_opws_ta_yparxonta_arxeia() -> None:
    """Κλειδωμένη τιμή: ο παλιός τρόπος πρέπει να βγάζει τα GUID των αρχείων που υπάρχουν ήδη."""
    e = _evrima("X", "ίδιο", [])
    arxi = "pagonis-bim/meleti/Α1-ΚΜ-01/X/ίδιο"
    assert elegxoi.palia_guids_evrimaton({"arithmos": "Α1-ΚΜ-01", "evrimata": [e, dict(e)]}) == [
        str(uuid.uuid5(uuid.NAMESPACE_URL, arxi)),
        str(uuid.uuid5(uuid.NAMESPACE_URL, f"{arxi}#2")),
    ]


def test_syromenh_porta_xwris_fyllo() -> None:
    """#547: συρόμενη χωρίς ``sec`` ⇒ κανένας τομέας ανοίγματος· η ανοιγόμενη στην ίδια θέση χτυπά."""
    rooms = [_r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 300, 300)]
    epipla = [_kouti("ΚΟΜΟΔΙΝΟ_1", "Υ", 60, 180, 100, 220, (0, 50))]
    for typos, vrethike in (("ΣΥΡΟΜΕΝΗ", False), ("ΠΟΡΤΑ", True)):
        porta = {"n": "ΜΠΑΛΚΟΝΟΠΟΡΤΑ", "typos": typos, "line": [60, 300, 240, 300]}
        ap = elegxoi.elegxe(_d(rooms, epipla, [], anoigmata=[porta]))
        assert bool(_ev(ap, "4")) is vrethike


@pytest.mark.parametrize("anapoda", [False, True])
def test_i_porta_syskeyis_anoigei_pros_ti_diki_tis_zoni(anapoda: bool) -> None:
    """Η ζώνη του διπλανού πάγκου ακουμπά το ψυγείο στη γωνία: η σειρά στα δεδομένα δεν γυρίζει την πόρτα στο πλάι."""

    def p(x0: float, y0: float, x1: float, y1: float) -> list[list[float]]:
        return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]

    room = {"id": "X-01", "name": "ΚΟΥΖΙΝΑ", "katigoria": "ΚΟΥΖΙΝΑ", "p": p(0, 0, 400, 300)}
    e = {"kwd": "", "xwros": "ΚΟΥΖΙΝΑ", "y0": 0, "protasi": ""}
    epipla = [
        {**e, "n": "ΨΥΓΕΙΟ_60", "p": p(0, 0, 60, 65), "y1": 200},
        {**e, "n": "ΚΟΥΖ_ΠΑΓΚΟΣ_90", "p": p(60, 0, 150, 60), "y1": 90},
    ]
    zwnes = [
        {"n": "ΖΩΝΗ_ΨΥΓΕΙΟ 90", "xwros": "ΚΟΥΖΙΝΑ", "p": p(0, 65, 60, 155), "protasi": ""},
        {"n": "ΖΩΝΗ_ΚΟΥΖ_ΠΑΓΚΟΣ_90 90", "xwros": "ΚΟΥΖΙΝΑ", "p": p(60, 60, 150, 150), "protasi": ""},
    ]
    d = _d([room], epipla, zwnes[::-1] if anapoda else zwnes)
    ap = elegxoi.efarmose(d)
    assert [x.t for x in _ev(ap, "5c")] == []
    assert min(y for q in ap.portes_syskeywn for _, y in q["p"]) == 65
