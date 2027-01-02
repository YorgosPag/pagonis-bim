"""Οικογένειες επίπλων του IFC, διάβαση συρόμενης, ανοίγματα χωρίς φύλλο: οι οριακές περιπτώσεις (ADR-0012)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ifcopenshell
import pytest
from shapely.geometry import Polygon

from pagonis_bim.meleti import anoikta as an
from pagonis_bim.meleti import elegxoi
from pagonis_bim.meleti import kanones as kn
from pagonis_bim.meleti import symvola as sy
from pagonis_bim.meleti.paragogi import (
    TYPOS_SYROMENHS,
    diavase,
    ektelese,
    meleti_akinitou,
    parametroi,
    zwnes_epiplon_ifc,
)
from pagonis_bim.meleti.prothema import oikogeneia, typos_eidous
from pagonis_bim.meleti.topothetisi import topothetise
from test_meleti_akiniton import AK, ALLAGES, Z, _montelo
from test_meleti_syromenes_symplirosi import _ep, _me_anoigma, _me_yparxonta, _orth, _r

RIZA = Path(__file__).resolve().parents[1]


def _kena() -> dict[str, Any]:
    return {"epipla": [], "zwnes": [], "anoigmata": [], "portes_syskeywn": [], "res": [], "summary": {}}


def _sygk(d: dict[str, Any], elegxos: str) -> list[str]:
    return [e.t for e in elegxoi.elegxe(d).evrimata if e.k == "ΣΥΓΚΡΟΥΣΗ" and e.elegxos == elegxos]


def _selida(m: Any, tmp_path: Path) -> dict[str, Any]:
    par = parametroi(ALLAGES)
    f = ifcopenshell.open(str(m.grapse(tmp_path / "s.ifc")))
    return meleti_akinitou(diavase(f, par, nimata=1), AK, par).dedomena


# ---------------------------------------------------------------- οικογένεια επίπλου
@pytest.mark.parametrize(
    ("n", "typos", "oik"),
    [
        ("ΚΡΕΒΑΤΙ_160", "", "ΚΡΕΒΑΤΙ"),
        ("Κρεβάτι_160", "", "ΚΡΕΒΑΤΙ"),
        ("Κρεβάτι διπλό", "", "ΚΡΕΒΑΤΙ"),
        ("BED_160x200", "", "ΚΡΕΒΑΤΙ"),
        ("M-0012", "BED", "ΚΡΕΒΑΤΙ"),
        ("WC_01", "", "ΛΕΚΑΝΗ"),
        ("ΜΠΑΝΙΕΡΑ_170x70", "", "ΝΤΟΥΖΙΕΡΑ"),
        ("ΤΡΑΠΕΖΑΚΙ_90", "TABLE", "ΤΡΑΠΕΖΑΚΙ"),
        ("ΠΛΥΝΤΗΡΙΟ_ΠΙΑΤΩΝ_60", "", "ΠΛΥΝΤΗΡΙΟ_ΠΙΑΤΩΝ"),
        ("ΠΛΥΝΤΗΡΙΟ_60", "", "ΠΛΥΝΤΗΡΙΟ"),
        ("ΕΠΙΠΛΟ", "", "ΕΠΙΠΛΟ"),
        ("ΕΠΙΠΛΟ_TV_150", "", "ΕΠΙΠΛΟ_TV"),
    ],
)
def test_oikogeneia(n: str, typos: str, oik: str) -> None:
    assert oikogeneia(n, kn.diavase(), typos) == oik


def test_epipla_ifc_me_alla_onomata_den_diplasiazontai(tmp_path: Path) -> None:
    m = _montelo()
    k = m.stoixeio("IfcFurniture", "BED_160x200", "02", [(5.6, 1.95, Z, 7.2, 3.95, Z + 0.5)])
    k.PredefinedType = "BED"
    w = m.stoixeio("IfcSanitaryTerminal", "WC_01", "02", [(5.1, 5.0, Z, 5.8, 5.4, Z + 0.4)])
    w.PredefinedType = "TOILETPAN"
    ifc = m.grapse(tmp_path / "a.ifc")
    ap = ektelese(ifc, tmp_path / "ex", par=parametroi(ALLAGES), akinita=[AK], nimata=1, kanones=kn.diavase())
    onomata = [str(e["n"]) for e in ap.meletes[0].dedomena["epipla"]]
    assert {"BED_160x200", "WC_01"} <= set(onomata)
    assert not [n for n in onomata if n.startswith(("ΚΡΕΒΑΤΙ", "ΛΕΚΑΝΗ"))]


def test_agnosto_epiplo_dipla_se_protasi_grafetai() -> None:
    rooms = [_r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 400, 380)]
    ap, _ = _me_yparxonta(rooms, [_ep("ΧΨΩ_1", "Υ", (0, 0, 40, 40), (0, 90))])
    assert [r for r in ap.res if r[0] == "ΠΡΟΣΟΧΗ" and "ΧΨΩ_1" in r[1] and "οικογένεια" in r[1]]
    ap, _ = _me_yparxonta(rooms, [_ep("ΝΤΟΥΛΑΠΑ_200", "Υ", (0, 0, 200, 60), (0, 240))])
    assert not [r for r in ap.res if "οικογένεια" in r[1]]


def test_plyntirio_piaton_kai_anonymo_epiplo_den_klevoun_alli_oikogeneia() -> None:
    rooms = [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 600, 450), _r("Λ", "ΛΟΥΤΡΟ/WC", 700, 0, 1100, 300)]
    ep = [
        _ep("ΠΛΥΝΤΗΡΙΟ_ΠΙΑΤΩΝ_60", "Κ", (0, 0, 60, 60), (0, 85)),
        _ep("ΕΠΙΠΛΟ", "Κ", (560, 0, 600, 40), (0, 60)),
    ]
    ap, _ = _me_yparxonta(rooms, ep)
    onomata = [e["n"] for e in ap.epipla]
    assert [n for n in onomata if n.startswith("ΠΛΥΝΤΗΡΙΟ_SLIM")]
    assert "ΕΠΙΠΛΟ_TV" in onomata


def test_trapezaki_mprosta_se_kanape_tou_ifc() -> None:
    rooms = [_r("Σ", "ΚΟΥΖΙΝΑ", 0, 0, 700, 500)]
    for n in ("ΚΑΝΑΠΕΣ_3", "Καναπές_τριθέσιος"):
        ap, _ = _me_yparxonta(rooms, [_ep(n, "Σ", (200, 0, 385, 85), (0, 85))])
        assert [e for e in ap.epipla if e["n"] == "ΤΡΑΠΕΖΑΚΙ"], n
        assert not [r for r in ap.res if "ΤΡΑΠΕΖΑΚΙ" in r[1]]


# ---------------------------------------------------------------- συρόμενη πόρτα
def _me_syromeni(q: tuple[float, float, float, float], kat: str, line: list[float], sec: Any) -> dict[str, Any]:
    """Χώρος ``q`` πάνω από τον διάδρομο (y < −10)· συρόμενη στον τοίχο 10 εκ. ανάμεσά τους."""
    x0, _, x1, _ = q
    exo = {"n": "ΕΞΩΠΟΡΤΑ", "typos": "ΑΝΟΙΓΟΜΕΝΗ", "line": [x0 - 10, -110, x0 - 10, -20], "eisodos": True}
    syr = {"n": "Π", "typos": TYPOS_SYROMENHS, "line": line, "sec": sec}
    rooms = [_r("Χ", "ΚΥΚΛΟΦΟΡΙΑ", x0, -150, x1, -10), _r("Δ", kat, *q)]
    return _kena() | {"rooms": rooms, "anoigmata": [exo, syr]}


@pytest.mark.parametrize("paxos", [10.0, 25.0])
def test_diavasi_syromenis_metrietai_apo_tin_pareia(paxos: float) -> None:
    m = -paxos / 2
    d = _me_syromeni((0, 0, 400, 290), "ΥΠΝΟΔΩΜΑΤΙΟ", [100, m, 190, m], _orth(190, -paxos, 280, 0))
    d["rooms"][0]["p"] = _orth(0, -150, 400, -paxos)
    ap = topothetise(d)
    diavasi = Polygon(_orth(100, 0, 190, 70))
    assert [e for e in ap.epipla if str(e["n"]).startswith("ΚΡΕΒΑΤΙ")]
    assert not [e["n"] for e in ap.epipla if Polygon(e["p"]).intersection(diavasi).area > 5]
    assert _sygk(d | {"epipla": ap.epipla, "zwnes": ap.zwnes}, "6b") == []


def test_epiplo_tou_modelou_mprosta_se_syromeni_einai_sygkroysi() -> None:
    d = _me_syromeni((0, 0, 400, 400), "ΚΟΥΖΙΝΑ", [200, -5, 280, -5], _orth(280, -10, 360, 0))
    d["anoigmata"].append({"n": "Π2", "typos": "ΑΝΟΙΓΟΜΕΝΗ", "line": [20, -5, 100, -5]})
    d["epipla"] = [_ep("ΒΙΒΛΙΟΘΗΚΗ", "Δ", (190, 21, 290, 51), (0, 200))]
    t = _sygk(d, "4")
    assert len(t) == 1 and "ΒΙΒΛΙΟΘΗΚΗ" in t[0] and "Π" in t[0]
    d["epipla"][0]["p"] = _orth(190, 71, 290, 101)
    assert _sygk(d, "4") == []


@pytest.mark.parametrize(("w", "h"), [(180.0, 240.0), (150.0, 200.0)])
def test_protasi_den_mpainei_ekei_pou_stamata_to_fyllo(w: float, h: float) -> None:
    sec = _orth(80, -11, 150, 1)
    d = _me_syromeni((0, 0, w, h), "ΛΟΥΤΡΟ/WC", [10, -5, 80, -5], sec)
    ap = topothetise(d)
    assert ap.epipla
    assert _sygk(d | {"epipla": ap.epipla, "zwnes": ap.zwnes}, "4") == []


def test_syromeni_me_lathos_aksona_grafetai(tmp_path: Path) -> None:
    m = _montelo()
    s = m.stoixeio("IfcDoor", "ΠΟΡΤΑ_ΥΠΝ", "02", [(5.0, 1.0, Z, 5.1, 1.9, Z + 2.1)])  # τοίχος κατά τον y
    s.OperationType = "SLIDING_TO_RIGHT"
    d = _selida(m, tmp_path)
    assert [r for r in d["res"] if r[0] == "ΠΡΟΣΟΧΗ" and "ΠΟΡΤΑ_ΥΠΝ" in r[1] and "σύρεται" in r[1]]


def test_diakoptis_oxi_piso_apo_to_fyllo_tis_syromenis() -> None:
    d = _kena() | {"rooms": [_r("Υ", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 400, 300)]}
    d["anoigmata"] = [{"n": "Π", "typos": TYPOS_SYROMENHS, "line": [100, -5, 180, -5], "sec": _orth(180, -10, 260, 0)}]
    sy.efarmose(d, kn.diavase())
    (s,) = [s for s in d["symvola"] if s["t"] == "switch"]
    assert not 180 < s["x"] < 260


# ---------------------------------------------------------------- χαμηλός τοίχος, χώροι που ακουμπούν
def test_xamilos_toixos_den_einai_perasma(tmp_path: Path) -> None:
    m = _montelo()
    (t,) = [w for w in m.f.by_type("IfcWall") if w.Name == "ΕΣΩΤ_10"]
    m.f.remove(t)
    m.stoixeio("IfcWall", "ΕΣΩΤ_10_Α", "02", [(5, 0, Z, 5.1, 1, Z + 3)])
    m.stoixeio("IfcWall", "ΕΣΩΤ_10_Β", "02", [(5, 2, Z, 5.1, 6, Z + 3)])
    d = _selida(m, tmp_path)
    assert [t for _, t in elegxoi.elegxe(d).res if t.startswith("πέρασμα χωρίς φύλλο")]
    m.stoixeio("IfcWall", "ΣΤΗΘΑΙΟ", "02", [(5, 1, Z, 5.1, 2, Z + 1.05)])
    d = _selida(m, tmp_path)
    assert not [w for w in d["walls"] if Polygon(w["p"]).intersects(Polygon(_orth(500, 110, 510, 190)))]
    assert not [t for _, t in elegxoi.elegxe(d).res if t.startswith("πέρασμα χωρίς φύλλο")]


def _pou_akoumpoun(ena: float) -> dict[str, Any]:
    """Το άνοιγμα 130 εκ. του ``_me_anoigma``, με τους δύο χώρους να συναντιούνται στη γραμμή ``ena`` μέσα του."""
    d = _me_anoigma("ΚΥΚΛΟΦΟΡΙΑ", ((150, 280),))
    a = [[0, 0], [400, 0], [400, 150], [ena, 150], [ena, 280], [400, 280], [400, 400], [0, 400]]
    b = [[410, 0], [800, 0], [800, 400], [410, 400], [410, 280], [ena, 280], [ena, 150], [410, 150]]
    d["rooms"][0]["p"], d["rooms"][1]["p"] = a, b
    return _kena() | d


@pytest.mark.parametrize("ena", [405.0, 400.0])
def test_anoigma_opou_oi_xwroi_akoumpoun(ena: float) -> None:
    d = _pou_akoumpoun(ena)
    d["epipla"] = [_ep("ΨΥΓΕΙΟ", "ΣΑΛΟΝΙ", (335, 215, 395, 280), (0, 180))]
    assert len(_sygk(d, "4")) == 1
    (o,) = an.anoikta_selidas(d, kn.diavase())
    assert o.perasma and o.platos == pytest.approx(130.0, abs=1.0)
    assert o.diavasi(70.0).bounds == pytest.approx((330.0, 150.0, 480.0, 280.0), abs=1.0)
    ap = topothetise(_pou_akoumpoun(ena))
    assert not [e for e in ap.epipla if e["y0"] < 100 and Polygon(e["p"]).intersection(o.diavasi(69.0)).area > 25]


def test_deftero_anoigma_anamesa_se_xwrous_pou_akoumpoun() -> None:
    d = _pou_akoumpoun(405.0)
    d["walls"] = [{"p": _orth(400, a, 410, b), "m": "Τ"} for a, b in ((0, 20), (110, 150), (280, 400))]
    assert sorted(round(o.platos) for o in an.anoikta_selidas(d, kn.diavase())) == [90, 130]


def test_eniaios_xwros_se_dyo_kommatia_den_exei_anoigma() -> None:
    """Σαλόνι και τραπεζαρία με κοινή γραμμή σε όλο το πλάτος: δεν είναι άνοιγμα τοίχου, δεν κρατά διάβαση."""
    rooms = [_r("Σ", "ΚΟΥΖΙΝΑ", 0, 0, 400, 400), _r("Τ", "ΚΟΥΖΙΝΑ", 400, 0, 700, 400)]
    walls = [{"p": _orth(-10, -10, 710, 0), "m": "Τ"}, {"p": _orth(-10, 400, 710, 410), "m": "Τ"}]
    assert an.anoikta_selidas({"rooms": rooms, "walls": walls, "anoigmata": []}, kn.diavase()) == []


def test_epafi_me_loutro_xwris_porta_den_einai_perasma() -> None:
    d = _pou_akoumpoun(405.0)
    d["rooms"][1]["katigoria"] = "ΛΟΥΤΡΟ/WC"
    assert [t for t in _sygk(d, "6b") if "ΠΙΣΩ" in t]


# ---------------------------------------------------------------- είδη υγιεινής και ζώνες
def test_niptiras_mesa_sto_epiplo_tou_den_einai_sygkroysi() -> None:
    d = _kena() | {"rooms": [_r("Λ", "ΛΟΥΤΡΟ/WC", 0, 0, 300, 300)]}
    nip = _ep("ΝΙΠΤΗΡΑΣ_50", "Λ", (10, 0, 60, 40), (70, 85)) | {"typos_ifc": "WASHHANDBASIN"}
    d["epipla"] = [nip, _ep("ΕΠΙΠΛΟ_ΝΙΠΤΗΡΑ", "Λ", (0, 0, 80, 45), (0, 82))]
    assert _sygk(d, "2") == []
    nip["p"] = _orth(50, 0, 100, 40)  # βγαίνει έξω από το έπιπλο: πραγματική σύγκρουση
    assert len(_sygk(d, "2")) == 1
    d["epipla"] = [nip, _ep("ΛΕΚΑΝΗ", "Λ", (40, 0, 110, 60), (0, 82)) | {"typos_ifc": "TOILETPAN"}]
    assert len(_sygk(d, "2")) == 1  # μέσα σε άλλο είδος υγιεινής, όχι σε έπιπλο


def _nip(n: str, x: float, typos: str = "WASHHANDBASIN", y: tuple[float, float] = (70, 85)) -> dict[str, Any]:
    """Είδος 50 × 40 χωνεμένο από την πλάτη ενός επίπλου που ακουμπά στον τοίχο y = 0."""
    return _ep(n, "Λ", (x, 0, x + 50, 40), y) | {"typos_ifc": typos}


def _zwnes(kat: str, epipla: list[dict[str, Any]]) -> tuple[dict[str, tuple[float, ...]], list[str]]:
    """Οι ζώνες (όνομα → όρια) των επίπλων σε χώρο 500 × 400 και οι συγκρούσεις 3 μαζί τους."""
    d = _kena() | {"rooms": [_r("Λ", kat, 0, 0, 500, 400)], "epipla": epipla}
    d["zwnes"] = zwnes_epiplon_ifc(d, kn.diavase(), 100.0)
    return {z["n"].split()[0]: Polygon(z["p"]).bounds for z in d["zwnes"]}, _sygk(d, "3")


@pytest.mark.parametrize("nipthres", [(15.0,), (5.0, 85.0)])
def test_zwnh_epiplou_me_xwnemeno_niptira_einai_mprosta_tou(nipthres: tuple[float, ...]) -> None:
    """Ο χωνεμένος δεν είναι διπλανός του επίπλου του και δεν έχει δική του ζώνη: μία ζώνη, όχι πάνω στη λεκάνη."""
    platos = 80.0 if len(nipthres) == 1 else 140.0
    ep = [_nip(f"ΝΙΠΤΗΡΑΣ_{i}", x) for i, x in enumerate(nipthres)]
    ep.append(_ep("ΕΠΙΠΛΟ_ΝΙΠΤΗΡΑ", "Λ", (0, 0, platos, 45), (0, 82)))
    ep.append(_ep("ΛΕΚΑΝΗ", "Λ", (platos + 20, 0, platos + 60, 70), (0, 40)) | {"typos_ifc": "TOILETPAN"})
    zwnes, sygk = _zwnes("ΛΟΥΤΡΟ/WC", ep)
    assert set(zwnes) == {"ΖΩΝΗ_ΕΠΙΠΛΟ_ΝΙΠΤΗΡΑ", "ΖΩΝΗ_ΛΕΚΑΝΗ"}
    assert zwnes["ΖΩΝΗ_ΕΠΙΠΛΟ_ΝΙΠΤΗΡΑ"] == pytest.approx((platos / 2 - 37.5, 45.0, platos / 2 + 37.5, 120.0))
    assert sygk == []


def test_zwnh_pagkou_me_xwnemeno_neroxyti_dipla_se_psygeio() -> None:
    ep = [
        # πλατύτερος από τον μισό πάγκο: αν μετρήσει ως διπλανός, ο πάγκος βγαίνει γωνιακός χωρίς ζώνη
        _ep("ΝΕΡΟΧΥΤΗΣ_1", "Λ", (120, 0, 200, 40), (75, 90)) | {"typos_ifc": "SINK"},
        _ep("ΚΟΥΖ_ΠΑΓΚΟΣ_120", "Λ", (100, 0, 220, 60), (0, 90)),
        _ep("ΨΥΓΕΙΟ", "Λ", (220, 0, 280, 65), (0, 200)),
    ]
    zwnes, sygk = _zwnes("ΚΟΥΖΙΝΑ", ep)
    assert zwnes == {
        "ΖΩΝΗ_ΚΟΥΖ_ΠΑΓΚΟΣ_120": pytest.approx((100.0, 60.0, 220.0, 150.0)),
        "ΖΩΝΗ_ΨΥΓΕΙΟ": pytest.approx((220.0, 65.0, 280.0, 155.0)),
    }
    assert sygk == []


def test_epiplo_xwris_diki_tou_zwnh_ti_dinei_kathe_xwnemeno() -> None:
    """Πάγκος που δεν τον ξέρουν οι κανόνες: ζώνη μπροστά του στη θέση κάθε νιπτήρα, όχι στη μέση του ούτε μέσα του."""
    pagkos = _ep("ΠΑΓΚΟΣ_ΛΟΥΤΡΟΥ", "Λ", (0, 0, 240, 45), (0, 82))
    zwnes, sygk = _zwnes("ΛΟΥΤΡΟ/WC", [pagkos, _nip("ΝΙΠΤΗΡΑΣ_1", 20), _nip("ΝΙΠΤΗΡΑΣ_2", 170)])
    assert zwnes == {
        "ΖΩΝΗ_ΝΙΠΤΗΡΑΣ_1": pytest.approx((7.5, 45.0, 82.5, 120.0)),
        "ΖΩΝΗ_ΝΙΠΤΗΡΑΣ_2": pytest.approx((157.5, 45.0, 232.5, 120.0)),
    }
    assert sygk == []
    pagkos["n"] = "ΒΑΣΗ_ΧΤΙΣΤΗ"  # βάθος χωρίς πλάτος στον κανόνα: το πλάτος είναι του νεροχύτη, όχι του πάγκου
    zwnes, _ = _zwnes("ΚΟΥΖΙΝΑ", [pagkos, _nip("ΝΕΡΟΧΥΤΗΣ_1", 20, "SINK")])
    assert zwnes == {"ΖΩΝΗ_ΝΕΡΟΧΥΤΗΣ_1": pytest.approx((20.0, 45.0, 70.0, 135.0))}


@pytest.mark.parametrize(
    ("nip", "typos", "y"),
    [
        ((10, 0, 60, 40), "", (70, 85)),  # χωρίς PredefinedType: το λέει το όνομα
        ((10, 0, 60, 40), "NOTDEFINED", (70, 85)),
        ((10, 0, 60, 40), "WASHHANDBASIN", (65, 81)),  # υποκαθήμενος, κάτω από την πλάκα του πάγκου
        ((10, 0, 60, 40), "WASHHANDBASIN", (84, 98)),  # πάνω στον πάγκο, με μικρό κενό
        ((10, 0, 60, 48), "WASHHANDBASIN", (70, 85)),  # προεξέχει 3 εκ. από το έπιπλο
    ],
)
def test_xwnemenos_niptiras_anagnorizetai(nip: Any, typos: str, y: tuple[float, float]) -> None:
    ep = [
        _ep("ΝΙΠΤΗΡΑΣ_50", "Λ", nip, y) | {"typos_ifc": typos},
        _ep("ΕΠΙΠΛΟ_ΝΙΠΤΗΡΑ", "Λ", (0, 0, 80, 45), (0, 82)),
    ]
    zwnes, sygk = _zwnes("ΛΟΥΤΡΟ/WC", ep)
    assert set(zwnes) == {"ΖΩΝΗ_ΕΠΙΠΛΟ_ΝΙΠΤΗΡΑ"} and sygk == []
    assert _sygk(_kena() | {"rooms": [_r("Λ", "ΛΟΥΤΡΟ/WC", 0, 0, 500, 400)], "epipla": ep}, "2") == []


@pytest.mark.parametrize(
    ("nip", "y"),
    [
        ((10, 0, 60, 55), (70, 85)),  # προεξέχει 10 εκ.
        ((10, 0, 60, 40), (20, 60)),  # μέσα στο ντουλάπι, μακριά από τον πάγκο
    ],
)
def test_niptiras_ektos_perithorion_einai_sygkroysi(nip: Any, y: tuple[float, float]) -> None:
    ep = [
        _ep("ΝΙΠΤΗΡΑΣ_50", "Λ", nip, y) | {"typos_ifc": "WASHHANDBASIN"},
        _ep("ΕΠΙΠΛΟ_ΝΙΠΤΗΡΑ", "Λ", (0, 0, 80, 45), (0, 82)),
    ]
    assert len(_sygk(_kena() | {"rooms": [_r("Λ", "ΛΟΥΤΡΟ/WC", 0, 0, 500, 400)], "epipla": ep}, "2")) == 1


def test_xali_kato_apo_kremasto_niptira_den_ton_ferei() -> None:
    """Ο νιπτήρας κρατά τη δική του ζώνη, από τη δική του πρόσοψη και όχι από το χαλί."""
    zwnes, _ = _zwnes("ΛΟΥΤΡΟ/WC", [_nip("ΝΙΠΤΗΡΑΣ_1", 120), _ep("ΧΑΛΙ", "Λ", (100, 0, 200, 100), (0, 2))])
    assert zwnes == {"ΖΩΝΗ_ΝΙΠΤΗΡΑΣ_1": pytest.approx((107.5, 40.0, 182.5, 115.0))}


def test_zwnh_neroxyti_se_pagko_g_ksekina_apo_to_skelos_tou() -> None:
    """Πάγκος Γ ως ένα πολύγωνο: όχι από το περιγεγραμμένο ορθογώνιο (y = 200)."""
    pagkos = _ep("ΒΑΣΗ_ΧΤΙΣΤΗ", "Λ", (0, 0, 300, 200), (0, 90))
    pagkos["p"] = [[0, 0], [300, 0], [300, 60], [60, 60], [60, 200], [0, 200]]
    zwnes, _ = _zwnes("ΚΟΥΖΙΝΑ", [pagkos, _nip("ΝΕΡΟΧΥΤΗΣ_1", 150, "SINK", (75, 90))])
    assert zwnes == {"ΖΩΝΗ_ΝΕΡΟΧΥΤΗΣ_1": pytest.approx((150.0, 60.0, 200.0, 150.0))}


def test_kazanaki_einai_gnosti_oikogeneia() -> None:
    ep = [
        _ep("Καζανάκι", "Λ", (0, 158, 20, 197), (0, 80)),
        _ep("M-01", "Λ", (0, 20, 20, 60), (0, 80)) | {"typos_ifc": "CISTERN"},
    ]
    ap, _ = _me_yparxonta([_r("Λ", "ΛΟΥΤΡΟ/WC", 0, 0, 300, 300)], ep)
    assert not [r for r in ap.res if "οικογένεια" in r[1]]


@pytest.mark.parametrize("typos", ["SINK", ""])
def test_ntoulapia_me_xwnemeno_neroxyti_einai_pagkos(typos: str) -> None:
    """Ντουλάπι του IFC που δεν λέγεται ``ΚΟΥΖ`` αλλά φέρει νεροχύτη: δεν μπαίνει δεύτερος πάγκος."""
    ep = [
        _ep("Ντουλάπια βάσης", "Κ", (0, 640, 240, 700), (0, 90)),
        _ep("ΝΕΡΟΧΥΤΗΣ_50", "Κ", (60, 650, 110, 695), (75, 90)) | {"typos_ifc": typos},
    ]
    ap, _ = _me_yparxonta([_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 900, 700)], ep)
    assert not [e["n"] for e in ap.epipla if str(e["n"]).startswith("ΚΟΥΖ")]


@pytest.mark.parametrize("onoma", ["ΝΕΡΟΧΥΤΟΥ ΝΤΟΥΛΑΠΙ", "ΝΤΟΥΛΑΠΙ ΝΕΡΟΧΥΤΗ"])
def test_ntoulapi_xoris_typo_ferei_ton_neroxyti(onoma: str) -> None:
    """Ντουλάπι χωρίς ``PredefinedType``, με το όνομα του νεροχύτη πρώτο: μένει έπιπλο, όχι δεύτερος νεροχύτης."""
    ep = [
        _ep(onoma, "Κ", (0, 640, 100, 700), (0, 90)),
        _ep("ΝΕΡΟΧΥΤΗΣ_50", "Κ", (20, 650, 70, 695), (75, 90)) | {"typos_ifc": "SINK"},
    ]
    assert _sygk(_kena() | {"rooms": [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 900, 700)], "epipla": ep}, "2") == []


@pytest.mark.parametrize(
    ("onoma", "typos_ifc", "typos"),
    [
        ("ΝΙΠΤΗΡΑΣ_50", "", "WASHHANDBASIN"),
        ("ΝΕΡΟΧΥΤΗΣ 60", "", "SINK"),
        ("ΝΙΠΤΗΡΑΣ ΠΑΓΚΟΥ", "NOTDEFINED", "WASHHANDBASIN"),  # επιτραπέζιος νιπτήρας, όχι πάγκος
        ("ΝΕΡΟΧΥΤΟΥ ΝΤΟΥΛΑΠΙ", "", ""),
        ("Νιπτήρα βάση", "NOTDEFINED", "NOTDEFINED"),
        ("SINK CABINET", "", ""),
        ("ΝΕΡΟΧΥΤΟΥ ΝΤΟΥΛΑΠΙ", "SINK", "SINK"),  # ο τύπος του IFC υπερισχύει
    ],
)
def test_typos_eidous_apo_to_onoma(onoma: str, typos_ifc: str, typos: str) -> None:
    assert typos_eidous(onoma, typos_ifc, kn.diavase()["genika"]) == typos


def test_sketos_neroxytis_exei_mia_paroxi_nerou() -> None:
    """Σκέτος νεροχύτης του IFC: την παροχή (κρύο, ζεστό, αποχέτευση) τη δίνει το ντουλάπι του στην πρόταση."""
    rooms = [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 900, 700)]
    neroxytis = _ep("ΝΕΡΟΧΥΤΗΣ_1", "Κ", (0, 640, 60, 700), (75, 90)) | {"typos_ifc": "SINK"}
    ap, _ = _me_yparxonta(rooms, [neroxytis])
    d = _kena() | {"rooms": rooms, "epipla": [neroxytis, *ap.epipla]}
    sy.efarmose(d, kn.diavase())
    assert len([s for s in d["symvola"] if s["t"] == "water" and s["k"] == "ΚΖΑ"]) == 1


def test_kouzina_mono_me_neroxyti_sto_ifc_pairnei_ton_ypoloipo_pagko() -> None:
    rooms = [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 900, 700)]
    neroxytis = _ep("ΝΕΡΟΧΥΤΗΣ_1", "Κ", (0, 640, 60, 700), (75, 90)) | {"typos_ifc": "SINK"}
    ap, zw = _me_yparxonta(rooms, [neroxytis])
    onomata = [str(e["n"]) for e in ap.epipla]
    for n in ("ΚΟΥΖ_ΕΣΤΙΕΣ", "ΚΟΥΖ_ΠΑΓΚΟΣ", "ΚΟΥΖ_ΠΛΥΝΤΗΡΙΟ", "ΨΥΓΕΙΟ", "ΠΑΝΩ_ΝΤΟΥΛΑΠΙΑ"):
        assert [o for o in onomata if o.startswith(n)], n
    # το ντουλάπι του νεροχύτη μπαίνει εκεί που είναι ο νεροχύτης, και η ζώνη είναι του πάγκου (ADR-0016)
    (ntoulapi,) = [e for e in ap.epipla if "ΝΕΡΟΧΥΤΗΣ" in str(e["n"])]
    assert Polygon(ntoulapi["p"]).buffer(0.1).contains(Polygon(neroxytis["p"]))
    assert not [r for r in ap.res if "νεροχύτ" in r[1].lower() or "κουζίνα του μοντέλου" in r[1]]
    assert zw == [] and [z for z in ap.zwnes if z["n"].startswith("ΖΩΝΗ_ΠΑΓΚΟΥ")]
    d = _kena() | {"rooms": rooms, "epipla": [neroxytis, *ap.epipla], "zwnes": [*zw, *ap.zwnes]}
    assert _sygk(d, "2") == _sygk(d, "3") == []


def test_loutro_se_dyo_xwrous_xwris_toixo_den_leipei_toixos() -> None:
    """Η γραμμή ανάμεσα στα δύο κομμάτια του λουτρού δεν είναι κενό τοίχου. Προς άλλον χώρο εξακολουθεί να είναι."""
    rooms = [_r("Λ1", "ΛΟΥΤΡΟ/WC", 0, 0, 150, 300), _r("Λ2", "ΛΟΥΤΡΟ/WC", 150, 0, 300, 300)]
    walls = [{"p": _orth(-10, -10, 310, 0), "m": "Τ"}, {"p": _orth(-10, 300, 310, 310), "m": "Τ"}]
    d = _kena() | {"rooms": rooms, "walls": walls}
    d["anoigmata"] = [{"n": "ΕΞΩΠΟΡΤΑ", "typos": "ΑΝΟΙΓΟΜΕΝΗ", "line": [-5, 100, -5, 180], "eisodos": True}]
    assert an.anoikta_selidas(d, kn.diavase()) == []
    assert _sygk(d, "6b") == []
    rooms[0]["katigoria"] = "ΥΠΝΟΔΩΜΑΤΙΟ"
    (o,) = an.anoikta_selidas(d, kn.diavase())
    assert not o.perasma


def test_keno_toixou_anamesa_se_dyo_loutra_den_einai_perasma() -> None:
    """Δύο λουτρά πλάι πλάι με κενό 80 εκ. στον τοίχο τους: λείπει τοίχος ή πόρτα, όπως προς κάθε άλλον χώρο."""
    rooms = [_r("Λ1", "ΛΟΥΤΡΟ/WC", 0, 0, 150, 300), _r("Λ2", "ΛΟΥΤΡΟ/WC", 160, 0, 310, 300)]
    walls = [{"p": _orth(-10, -10, 320, 0), "m": "Τ"}, {"p": _orth(-10, 300, 320, 310), "m": "Τ"}]
    walls += [{"p": _orth(150, 0, 160, 110), "m": "Τ"}, {"p": _orth(150, 190, 160, 300), "m": "Τ"}]
    d = _kena() | {"rooms": rooms, "walls": walls}
    d["anoigmata"] = [{"n": "ΕΞΩΠΟΡΤΑ", "typos": "ΑΝΟΙΓΟΜΕΝΗ", "line": [-5, 100, -5, 180], "eisodos": True}]
    (o,) = an.anoikta_selidas(d, kn.diavase())
    assert not o.perasma and o.platos == pytest.approx(80.0, abs=1.0)
    assert len([t for t in _sygk(d, "6b") if "Λ2" in t]) == 1
    assert [t for _, t in elegxoi.elegxe(d).res if "λείπει τοίχος ή πόρτα" in t]
    walls[2]["p"] = _orth(150, 0, 160, 190)  # ο τοίχος κλείνει
    assert an.anoikta_selidas(d, kn.diavase()) == []


def test_eidos_ygieinis_xwris_pset_den_grafei_elleipseis(tmp_path: Path) -> None:
    m = _montelo()
    w = m.stoixeio("IfcSanitaryTerminal", "WC_01", "02", [(5.1, 5.0, Z, 5.8, 5.4, Z + 0.4)])
    w.PredefinedType = "TOILETPAN"
    d = _selida(m, tmp_path)
    (e,) = d["epipla"]
    assert (e["n"], e["typos_ifc"], e["y0"], e["y1"]) == ("WC_01", "TOILETPAN", 0.0, 40.0)
    assert not [r for r in d["res"] if "WC_01" in r[1]]


@pytest.mark.parametrize(
    ("xwros", "lekani", "keimeno"),
    [
        # τοίχος 20 εκ. μπροστά της στο μισό πλάτος της ζώνης 75 × 75
        ([[0, 0], [100, 0], [100, 200], [50, 200], [50, 90], [0, 90]], (30, 0, 70, 70), "20"),
        # WC πλάτους 60 εκ.
        ([[0, 0], [60, 0], [60, 200], [0, 200]], (10, 0, 50, 70), "60"),
    ],
)
def test_zwnh_pou_kovetai_en_merei_grafetai(xwros: Any, lekani: Any, keimeno: str) -> None:
    d: dict[str, Any] = {"rooms": [_r("Λ", "ΛΟΥΤΡΟ/WC", 0, 0, 1, 1) | {"p": xwros}], "res": []}
    d["epipla"] = [_ep("ΛΕΚΑΝΗ", "Λ", lekani, (0, 40))]
    zwnes_epiplon_ifc(d, kn.diavase(), 100.0)
    (r,) = [r[1] for r in d["res"] if r[0] == "ΠΡΟΣΟΧΗ"]
    assert keimeno in r and "75" in r
    assert "του χώρου" in r and "τοίχ" not in r  # το όριο μπορεί να μην έχει τοίχο


def test_zwnh_pou_kovetai_mprosta_kai_apo_to_plai() -> None:
    """Τοίχος γύρω από τη γωνία της ζώνης (Γ): μετριέται χωριστά το βάθος μπροστά και το πλάτος."""
    q = [[0, 0], [100, 0], [100, 110], [20, 110], [20, 70], [0, 70]]
    d: dict[str, Any] = {"rooms": [_r("Λ", "ΛΟΥΤΡΟ/WC", 0, 0, 1, 1) | {"p": q}], "res": []}
    d["epipla"] = [_ep("ΛΕΚΑΝΗ", "Λ", (22.5, 0, 62.5, 70), (0, 40))]
    zwnes_epiplon_ifc(d, kn.diavase(), 100.0)
    t = [r[1] for r in d["res"] if r[0] == "ΠΡΟΣΟΧΗ"]
    assert len(t) == 2 and "μένουν 40 εκ." in t[0] and "πλάτος 60 εκ." in t[1]


def test_porta_dipla_se_leipon_toixo_kratei_to_platos_tis() -> None:
    """Λουτρό με πόρτα 70 εκ. και, κολλητά της, κομμάτι χωρίς τοίχο: η πόρτα χωρά ακόμη το ελάχιστο πέρασμα."""
    exo = {"n": "ΕΞΩΠΟΡΤΑ", "typos": "ΑΝΟΙΓΟΜΕΝΗ", "line": [0, -110, 0, -20], "eisodos": True}
    porta = {"n": "Π", "typos": "ΑΝΟΙΓΟΜΕΝΗ", "line": [100, -5, 170, -5]}
    walls = [{"p": _orth(-10, -10, 100, 0), "m": "Τ"}, {"p": _orth(270, -10, 310, 0), "m": "Τ"}]
    rooms = [_r("Χ", "ΚΥΚΛΟΦΟΡΙΑ", 0, -150, 300, -10), _r("Λ", "ΛΟΥΤΡΟ/WC", 0, 0, 300, 300)]
    d = _kena() | {"rooms": rooms, "walls": walls, "anoigmata": [exo, porta]}
    ev = elegxoi.elegxe(d).evrimata
    assert [e.t for e in ev if "λείπει τοίχος ή πόρτα (100 εκ.)" in e.t]
    assert _sygk(d, "6b") == []


def test_oloklhrh_zwnh_den_grafetai() -> None:
    d: dict[str, Any] = {"rooms": [_r("Λ", "ΛΟΥΤΡΟ/WC", 0, 0, 200, 200)], "res": []}
    d["epipla"] = [_ep("ΛΕΚΑΝΗ", "Λ", (80, 0, 120, 70), (0, 40))]
    assert len(zwnes_epiplon_ifc(d, kn.diavase(), 100.0)) == 1 and d["res"] == []


def test_mpaniera_pairnei_zwnh() -> None:
    d: dict[str, Any] = {"rooms": [_r("Λ", "ΛΟΥΤΡΟ/WC", 0, 0, 300, 200)], "res": []}
    d["epipla"] = [_ep("ΜΠΑΝΙΕΡΑ_170x70", "Λ", (0, 0, 170, 70), (0, 55))]
    (z,) = zwnes_epiplon_ifc(d, kn.diavase(), 100.0)
    assert z["n"].startswith("ΖΩΝΗ_ΜΠΑΝΙΕΡΑ_170x70")
    assert Polygon(z["p"]).bounds == pytest.approx((0, 70, 170, 145))


def test_lekani_me_kazanaki_exei_ti_zwni_mprosta() -> None:
    d: dict[str, Any] = {"rooms": [_r("Λ", "ΛΟΥΤΡΟ/WC", 0, 0, 300, 300)], "res": []}
    d["epipla"] = [
        _ep("ΚΑΖΑΝΑΚΙ", "Λ", (0, 158, 20, 197), (0, 80)),
        _ep("ΛΕΚΑΝΗ", "Λ", (20, 157, 70, 197), (0, 40)),
    ]
    zw = zwnes_epiplon_ifc(d, kn.diavase(), 100.0)
    (z,) = [z for z in zw if "ΛΕΚΑΝΗ" in z["n"]]
    assert Polygon(z["p"]).bounds == pytest.approx((70, 139.5, 145, 214.5), abs=0.6)


# ---------------------------------------------------------------- τεκμηρίωση
def test_tekmiriosi_leei_oti_to_dwmatio_symplirwnetai() -> None:
    odigies = (RIZA / "docs/entoles/meleti-akiniton.md").read_text(encoding="utf-8")
    ids = (RIZA / "ids/EPIPLA.ids").read_text(encoding="utf-8")
    assert "**δεν** τρέχει για το δωμάτιο" not in odigies and "δεν κάνει αυτόματη πρόταση" not in ids
    for lexi in ("IfcSanitaryTerminal", "οικογένει", "ΣΥΡΟΜΕΝΗ"):
        assert lexi in odigies
