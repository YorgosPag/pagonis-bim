"""ADR-0022 / ADR-0023: ύψη από το τελικό δάπεδο, θερμαντήρας και συλλέκτες, κοπή πάγκου, εξώστης από τον χώρο του.

Μόνο συνθετικό IFC στο tmp_path· κανένα δεδομένο έργου.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ifcopenshell
import pytest
from shapely.geometry import Polygon, box

from pagonis_bim.meleti import kanones as kn
from pagonis_bim.meleti.diktya import diavase_diktya
from pagonis_bim.meleti.elegxoi import PROSOXI, SYGKROUSI
from pagonis_bim.meleti.paragogi import diavase, meleti_akinitou, parametroi
from test_meleti_akiniton import AK, ALLAGES, Z, _montelo, _pset
from test_meleti_akiniton import _xoros as _xoros_ifc
from test_meleti_diktya import _diktya, _eidos, _selida
from test_symfiliosi import Mont

PAXOS = 0.1


def _dapedo(m: Mont, *koutia: tuple[float, float, float, float], paxos: float = PAXOS) -> None:
    for x0, y0, x1, y1 in koutia:
        m.stoixeio("IfcCovering", "ΔΑΠΕΔΟ", "02", [(x0, y0, Z, x1, y1, Z + paxos)]).PredefinedType = "FLOORING"


def _xoros(m: Mont, typos: str, k: tuple[float, float, float, float], kod: str = AK) -> None:
    e = _xoros_ifc(m, f"{typos} {k}", "02", (k[0], k[1], Z, k[2], k[3], Z + 2.8), typos)
    _pset(m, e, "PGH_Χώρος_ακινήτου", {"Κωδικός_ακινήτου": kod})


def _apla(tmp_path: Path, m: Mont) -> dict[str, Any]:
    p = parametroi(ALLAGES)
    f = ifcopenshell.open(str(m.grapse(tmp_path / "s.ifc")))
    return meleti_akinitou(diavase(f, p, nimata=1), AK, p).dedomena


def _y(d: dict[str, Any], n: str) -> tuple[float, float]:
    e = next(e for e in d["epipla"] if str(e["n"]).startswith(n))
    return e["y0"], e["y1"]


def test_ta_ypsi_ton_paroxon_metroun_apo_to_teliko_dapedo(tmp_path: Path) -> None:
    prin, _ = _selida(tmp_path / "a", _montelo(), _diktya())
    m = _montelo()
    _dapedo(m, (0, 0, 8, 6))
    meta, _ = _selida(tmp_path / "b", m, _diktya())
    for n in ("ΝΕΡΟΧΥΤΗΣ", "ΝΙΠΤΗΡΑΣ"):
        assert _y(meta, n) == pytest.approx([v - PAXOS * 100 for v in _y(prin, n)], abs=0.11)
    assert _y(meta, "ΚΟΥΤΙ_ΣΤΗΛΗΣ")[0] == 0.0  # ό,τι ξεκινά μέσα στο δάπεδο ξεκινά από το 0
    assert (prin["paragogi"]["dapedo_cm"], meta["paragogi"]["dapedo_cm"]) == (0.0, 10.0)
    assert any("μετρούν από την πλάκα" in x for x in prin["paragogi"]["elleipsi"])
    assert not any("μετρούν από την πλάκα" in x for x in meta["paragogi"]["elleipsi"])


def test_ena_dapedo_me_pio_psilo_erker_exei_dyo_stathmes(tmp_path: Path) -> None:
    m = _montelo()
    kato = (0, 0, Z, 8, 5.5, Z + PAXOS)
    erker = (0, 5.5, Z + 0.3, 8, 6, Z + 0.3 + PAXOS)
    m.stoixeio("IfcCovering", "ΔΑΠΕΔΟ", "02", [kato, erker]).PredefinedType = "FLOORING"
    d = _apla(tmp_path, m)
    assert d["paragogi"]["dapedo_cm"] == 10.0
    assert not any("χωρίς τελικό δάπεδο" in x for x in d["paragogi"]["elleipsi"])


def test_dapedo_mono_sto_ena_domatio_grafetai(tmp_path: Path) -> None:
    m = _montelo()
    _dapedo(m, (0, 0, 5, 6))
    d = _apla(tmp_path, m)
    assert any("χωρίς τελικό δάπεδο" in x for x in d["paragogi"]["elleipsi"])


def test_thermantiras_kai_syllektes_sti_thesi_tous(tmp_path: Path) -> None:
    m = _montelo()
    _dapedo(m, (0, 0, 8, 6))
    hm = _diktya()
    _eidos(hm, "IfcTank", "STORAGE", "BOILER 1", (5.2, 5.3, 5.7, 5.8), 0.1, 1.85)
    _eidos(hm, "IfcPipeFitting", "JUNCTION", "ΣΥΛΛΕΚΤΗΣ Κ", (2.0, 5.85, 2.4, 5.95), 0.5, 0.6)
    _eidos(hm, "IfcPipeFitting", "JUNCTION", "ΣΥΛΛΕΚΤΗΣ Ζ", (2.0, 5.85, 2.4, 5.95), 0.65, 0.75)
    _eidos(hm, "IfcElectricDistributionBoard", "CONSUMERUNIT", "Υποπίνακας · 1", (3.0, 5.9, 3.35, 6.0), 1.5, 2.0)
    d, _ = _selida(tmp_path, m, hm)
    (yp,) = [s for s in d["symvola"] if s.get("lab") == "ΥΗΠ"]
    assert yp["apo_montelo"] and yp["y"] == pytest.approx([140, 190], abs=0.11)
    assert _y(d, "BOILER") == pytest.approx((0, 175), abs=0.11)
    (sy,) = [s for s in d["symvola"] if s.get("lab") == "ΣΥ"]  # κρύο και ζεστό ένα κουτί, χωρίς πρόταση κανόνα
    assert sy["apo_montelo"] and sy["y"] == pytest.approx([40, 65], abs=0.11)
    assert not any("συλλέκτες δεν έχουν θέση" in r[1] for r in d["res"])
    assert any("ο πίνακας (ΗΠ) δεν έχει θέση" in r[1] for r in d["res"])
    _eidos(hm, "IfcElectricDistributionBoard", "CONSUMERUNIT", "Πίνακας · 1", (3.6, 5.9, 3.95, 6.0), 1.5, 2.0)
    me_pinaka, _ = _selida(tmp_path, m, hm)
    assert [s["lab"] for s in me_pinaka["symvola"] if s.get("apo_montelo")] == ["ΗΠ", "ΣΥ", "ΥΗΠ"]
    assert not any("δεν έχει θέση" in r[1] for r in me_pinaka["res"])
    xoris, _ = _selida(tmp_path, _montelo(), None)
    assert any("συλλέκτες δεν έχουν θέση" in r[1] for r in xoris["res"])
    assert [sy["x0"], sy["z0"], sy["x1"], sy["z1"]] == pytest.approx([200, 585, 240, 595], abs=0.11)


def test_eidos_me_thesi_ypo_meleti_den_sxediazetai_kai_grafetai(tmp_path: Path) -> None:
    keimeno = "Θέση boiler: υπό μελέτη"
    m = _montelo()
    hm = _diktya()
    _eidos(hm, "IfcTank", "STORAGE", "BOILER 1", (5.2, 5.3, 5.7, 5.8), 0.1, 1.85)
    par = parametroi(ALLAGES)
    par["diktya"] = {**par["diktya"], "thesi_ypo_meleti": {"BOILER": keimeno}}
    arxeio = hm.grapse(tmp_path / "hm.ifc")
    f = ifcopenshell.open(str(m.grapse(tmp_path / "s.ifc")))
    mo = diavase(f, par, nimata=1)
    mo.diktya = diavase_diktya([arxeio], par["diktya"], nimata=1)
    d = meleti_akinitou(mo, AK, par).dedomena
    assert not [e for e in d["epipla"] if "BOILER" in str(e["n"])]
    assert any(keimeno in r[1] for r in d["res"])


@pytest.mark.parametrize(
    ("kouti", "vathmos"),
    [(box(100, 0, 120, 20), PROSOXI), (box(100, -5, 120, 65), SYGKROUSI), (box(100, 20, 120, 40), SYGKROUSI)],
)
def test_kopi_pagkou(kouti: Polygon, vathmos: str) -> None:
    from pagonis_bim.meleti.elegxoi import elegxe

    epipla = [
        {"n": n, "xwros": "ΚΟΥΖΙΝΑ", "p": [list(c) for c in g.exterior.coords[:-1]], "y0": 0, "y1": 90}
        for n, g in (("ΚΟΥΖ_ΠΑΓΚΟΣ", box(0, 0, 300, 60)), ("ΚΟΥΤΙ_ΣΤΗΛΗΣ", kouti))
    ]
    room = {"id": "K", "name": "ΚΟΥΖΙΝΑ", "p": [[0, -10], [400, -10], [400, 300], [0, 300]]}
    evr = [e for e in elegxe({"epipla": epipla, "rooms": [room]}, kn.diavase()).evrimata if len(e.refs) == 2]
    assert [e.k for e in evr] == [vathmos]
    assert ("κοπή πάγκου 20×20 εκ." in evr[0].t) is (vathmos == PROSOXI)


@pytest.mark.parametrize(("keno", "kopi"), [(0.6, "21×20"), (4.0, "24×20"), (8.0, "")])
def test_kopi_pagkou_kouti_ligo_makria_apo_ton_toixo(keno: float, kopi: str) -> None:
    """Λεπτή λωρίδα πίσω από το κουτί δεν είναι πάγκος· φαρδιά λωρίδα αφήνει τρύπα, άρα σύγκρουση."""
    from pagonis_bim.meleti.elegxoi import elegxe

    epipla = [
        {"n": n, "xwros": "ΚΟΥΖΙΝΑ", "p": [list(c) for c in g.exterior.coords[:-1]], "y0": 0, "y1": 90}
        for n, g in (("ΚΟΥΖ_ΠΑΓΚΟΣ", box(0, 0, 80, 60)), ("ΚΟΥΤΙ_ΣΤΗΛΗΣ", box(30, keno, 50, keno + 20)))
    ]
    room = {"id": "K", "name": "ΚΟΥΖΙΝΑ", "p": [[0, 0], [400, 0], [400, 300], [0, 300]]}
    (e,) = [e for e in elegxe({"epipla": epipla, "rooms": [room]}, kn.diavase()).evrimata if len(e.refs) == 2]
    assert (e.k, f"κοπή πάγκου {kopi} εκ." in e.t) == ((PROSOXI, True) if kopi else (SYGKROUSI, False))


# ------------------------------------------------------------------ εξώστης


def _emvadon(d: dict[str, Any]) -> str:
    return str(dict(d["hier"])["ΕΜΒΑΔΟΝ"])


def test_xoros_exosti_den_svinei_ton_exosti(tmp_path: Path) -> None:
    """Το σφάλμα: ο IfcSpace του εξώστη μετρούσε ως κλειστός χώρος και έκοβε όλη την πλάκα."""
    m = _montelo()
    _xoros(m, "ΕΞΩΣΤΗΣ", (0, -1.5, 4, -0.25))
    d = _apla(tmp_path, m)
    assert Polygon(d["balc_p"]).equals(box(0, -150, 400, -25))
    assert _emvadon(d).endswith("εξώστης 5,00 τ.μ.") and "exostes" not in d


def test_epikalypsi_xoron_exosti_grafetai(tmp_path: Path) -> None:
    """Το εμβαδόν της μελέτης συγκρίνεται με το άθροισμα των IfcSpace· διαφορά δεν περνά σιωπηλά."""
    m = _montelo()
    _xoros(m, "ΕΞΩΣΤΗΣ", (0, -1.5, 4, -0.25))
    _xoros(m, "ΗΜΙΥΠΑΙΘΡΙΟΣ", (3, -1.5, 5, -0.25))
    d = _apla(tmp_path, m)
    assert _emvadon(d).endswith("εξώστες και ημιυπαίθριοι 6,25 τ.μ.")
    assert any("χώροι του μοντέλου έχουν 7,50" in x for x in d["paragogi"]["elleipsi"])


def test_xoros_geitona_den_metra_kai_i_plaka_menei(tmp_path: Path) -> None:
    m = _montelo()
    _xoros(m, "ΕΞΩΣΤΗΣ", (0, -1.5, 4, -0.25), kod="ΑΛΛΟ")
    assert _emvadon(_apla(tmp_path, m)).endswith("εξώστης 5,00 τ.μ.")


def test_dyo_exostes_kai_imiypaithrios(tmp_path: Path) -> None:
    m = _montelo()
    _xoros(m, "ΕΞΩΣΤΗΣ", (0, -1.5, 4, -0.25))
    _xoros(m, "ΗΜΙΥΠΑΙΘΡΙΟΣ", (4, -1.5, 5, -0.25))  # ακουμπά: ένα σχήμα
    _xoros(m, "ΕΞΩΣΤΗΣ", (6, -1.25, 8, -0.25))
    d = _apla(tmp_path, m)
    assert Polygon(d["balc_p"]).equals(box(0, -150, 500, -25))
    assert [e["area"] for e in d["exostes"]] == [6.25, 2.0]
    assert _emvadon(d).endswith("εξώστες και ημιυπαίθριοι 8,25 τ.μ.")


def test_mpalkonoporta_exei_exosti_i_grafei_giati_oxi(tmp_path: Path) -> None:
    exei = _apla(tmp_path, _montelo())
    assert exei["balc"] and not any("χωρίς εξώστη" in x for x in exei["paragogi"]["elleipsi"])
    m = _montelo()
    for e in list(m.f.by_type("IfcSlab")):
        if str(e.Name).startswith("ΠΛΑΚΑ_ΕΞΩΣΤΗ"):
            e.Name = "ΑΛΛΗ"
    d = _apla(tmp_path, m)
    assert d["balc"] is None and "balc_p" not in d
    assert any("χωρίς εξώστη στο μοντέλο: 1" in x for x in d["paragogi"]["elleipsi"])


def test_makrini_porta_xoris_geitona_den_metra(tmp_path: Path) -> None:
    m = _montelo()
    for e in list(m.f.by_type("IfcSlab")):
        if str(e.Name).startswith("ΠΛΑΚΑ_ΕΞΩΣΤΗ"):
            e.Name = "ΑΛΛΗ"
    m.stoixeio("IfcDoor", "ΠΟΡΤΑ_ΑΠΟΘΗΚΗΣ", "02", [(-10, 1, Z, -9, 1.1, Z + 2.1)])  # πιο κοντά στο AK παρά στον γείτονα
    d = _apla(tmp_path, m)
    assert any("χωρίς εξώστη στο μοντέλο: 1" in x for x in d["paragogi"]["elleipsi"])


@pytest.mark.parametrize(("kato", "grafetai"), [(0.0, None), (PAXOS, None), (2.3, 220)])
def test_kato_portas_apo_to_teliko_dapedo(tmp_path: Path, kato: float, grafetai: int | None) -> None:
    m = _montelo()
    _dapedo(m, (0, 0, 8, 6))
    m.stoixeio("IfcDoor", "ΠΟΡΤΑΚΙ", "02", [(4.5, -0.2, Z + kato, 5.3, -0.05, Z + 2.7)])
    a = next(a for a in _apla(tmp_path, m)["anoigmata"] if a["code"] == "ΠΟΡΤΑΚΙ")
    assert a.get("kato_cm") == grafetai
