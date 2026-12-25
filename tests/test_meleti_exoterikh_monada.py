"""Θέση εξωτερικής μονάδας σε τοίχο εξώστη. Όλα τα σχήματα είναι συνθετικά."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest
from shapely.geometry import box

from pagonis_bim.meleti import exoterikh_monada as ex

DI = ex.Diastaseis(
    mhkos=90,
    vathos=30,
    zwnh=60,
    diadromi=70,
    paxos_toixou=60,
    paxos_monwshs=30,
    paxos_sthithaiou=20,
    vima=5,
    ek=1,
    tol=1,
)
BALC = [0.0, -150.0, 600.0, -20.0]
AC = (500.0, 380.0, 590.0, 400.0)


def _o(x0: float, z0: float, x1: float, z1: float) -> list[list[float]]:
    return [[x0, z0], [x1, z0], [x1, z1], [x0, z1]]


def _toixos(*kommatia: tuple[float, float, float, float]) -> list[dict[str, Any]]:
    return [{"p": _o(*k)} for k in kommatia]


def _spiti(**allages: Any) -> dict[str, Any]:
    """Ένα δωμάτιο 600 × 400, εξώστης πάνω από τον τοίχο του, κιγκλίδωμα στις τρεις ελεύθερες πλευρές."""
    d: dict[str, Any] = {
        "rooms": [{"p": _o(0, 0, 600, 400)}],
        "walls": _toixos((0, -20, 600, 0)),
        "etics": [],
        "parapets": [[0, -150, 600, -145], [0, -150, 5, -20], [595, -150, 600, -20]],
        "anoigmata": [],
    }
    return d | allages


def _thesi(d: dict[str, Any], balc: list[float] | None = None, ac: Any = (AC,), di: ex.Diastaseis = DI) -> ex.Thesi:
    thesi, logos = ex.vres_thesi(d, balc or BALC, list(ac), di)
    assert thesi is not None, logos
    return thesi


def _logos(d: dict[str, Any], balc: list[float] | None = None, di: ex.Diastaseis = DI) -> str:
    thesi, logos = ex.vres_thesi(d, balc or BALC, [AC], di)
    assert thesi is None
    return logos


def test_plati_ston_toixo_makria_apo_to_sthithaio() -> None:
    d = _spiti()
    t = _thesi(d)
    assert t.monada[3] == -20 and t.monada[1] == -50  # η πλάτη στην όψη του τοίχου
    assert t.zwnh == (t.monada[0], -110, t.monada[2], -50)
    for p in d["parapets"]:
        assert box(*t.monada).union(box(*t.zwnh)).intersection(box(*p)).area == pytest.approx(0)


@pytest.mark.parametrize(
    ("ac", "x0"), [((0, 380, 90, 400), 5), ((250, 380, 340, 400), 250), ((510, 380, 600, 400), 505)]
)
def test_mikroteri_grammi(ac: tuple[float, ...], x0: float) -> None:
    """Η μονάδα πάει απέναντι από την εσωτερική, όσο το επιτρέπει το κιγκλίδωμα στα άκρα."""
    assert _thesi(_spiti(), ac=[ac]).monada[0] == pytest.approx(x0, abs=DI.vima)


def test_grammi_metra_oles_tis_eswterikes() -> None:
    ena, dyo = (0.0, 380.0, 90.0, 400.0), (510.0, 380.0, 600.0, 400.0)
    t = _thesi(_spiti(), ac=[ena, dyo])
    m = ((t.monada[0] + t.monada[2]) / 2, -20.0)
    assert t.grammi == pytest.approx(sum(abs(m[0] - (k[0] + k[2]) / 2) + abs(m[1] - 390) for k in (ena, dyo)))


def test_xwris_eswterikh_i_thesi_einai_stathero_apotelesma() -> None:
    assert _thesi(_spiti(), ac=[]) == _thesi(_spiti(), ac=[])


def test_oxi_se_kommati_toixou_pio_steno_apo_ti_monada() -> None:
    d = _spiti(walls=_toixos((0, -20, 89, 0), (300, -20, 389, 0)))
    assert _logos(d) == ex.LOGOS_TOIXOS
    d["walls"] = _toixos((0, -20, 89, 0), (300, -20, 390, 0))
    assert _thesi(d).monada[0] == 300


def test_oxi_mprosta_se_anoigma() -> None:
    """Ο πλαϊνός τοίχος του εξώστη χωρά τη μονάδα, αλλά η μπαλκονόπορτα είναι ακριβώς δίπλα."""
    d = _spiti(
        rooms=[{"p": _o(0, 0, 300, 400)}, {"p": _o(320, -170, 600, 400)}],
        walls=_toixos((0, -20, 100, 0), (300, -170, 320, 0)),
        parapets=[[0, -170, 300, -165]],
        anoigmata=[{"line": [100, -10, 300, -10]}],
    )
    balc = [0.0, -170.0, 300.0, -20.0]
    t = _thesi(d, balc, ac=[(500, -100, 590, -80)])
    assert t.monada[2] == 100  # στον τοίχο δίπλα στην πόρτα, όχι στον πλαϊνό που είναι πιο κοντά
    d["walls"] = _toixos((300, -170, 320, 0))
    assert _logos(d, balc) == ex.LOGOS_ANOIGMA
    d["anoigmata"] = []
    assert _thesi(d, balc).monada[2] == 300  # χωρίς πόρτα ο ίδιος τοίχος είναι δεκτός


def test_oxi_se_ktisto_sthithaio() -> None:
    """Χτιστό στηθαίο γραμμένο ως τοίχος: δεν έχει δωμάτιο από πίσω, δεν είναι θέση."""
    d = _spiti(walls=_toixos((0, -170, 600, -150)), parapets=[])
    assert _logos(d) == ex.LOGOS_TOIXOS


def test_oxi_se_toixo_geitona() -> None:
    d = _spiti(walls=_toixos((0, -20, 600, 0)), rooms=[{"p": _o(300, 0, 600, 400)}])
    assert _thesi(d, ac=[(0, 380, 90, 400)]).monada[0] >= 300 - DI.paxos_toixou / 2 - DI.ek


def test_stenos_ekswstis_den_xwra() -> None:
    # 30 μονάδα + 60 αέρας + 5 κιγκλίδωμα = 95
    for vathos, xwra in ((95, True), (94, False)):
        balc = [0.0, -20.0 - vathos, 600.0, -20.0]
        d = _spiti(parapets=[[0, balc[1], 600, balc[1] + 5]])
        if xwra:
            _thesi(d, balc)
        else:
            assert _logos(d, balc) == ex.LOGOS_XOROS


def test_kigklidwma_se_sxhma_p() -> None:
    """Ένα κιγκλίδωμα που στρίβει έρχεται ως περίγραμμα όλου του εξώστη: δεν τον γεμίζει."""
    t = _thesi(_spiti(parapets=[[0, -150, 600, -20]]))
    assert t.monada[3] == -20
    assert t.zwnh[1] >= -150 + DI.paxos_sthithaiou and t.monada[2] <= 600 - DI.paxos_sthithaiou


def test_monwsi_metakinei_tin_opsi() -> None:
    d = _spiti(etics=[[0, -30, 600, -20]])
    assert _thesi(d).monada[3] == pytest.approx(-30)
    # μόνωση που στρίβει στη γωνία: το περίγραμμα σκεπάζει και τον τοίχο και το δωμάτιο
    d["etics"] = [[-10, -30, 600, 80]]
    d["walls"] = _toixos((0, -20, 600, 0), (0, 0, 0.5, 80))
    assert _thesi(d).monada[3] == pytest.approx(-30)


def test_ekswstis_pou_mpainei_mesa_sto_ktirio() -> None:
    """Το περίγραμμα της πλάκας σκεπάζει και δωμάτιο: η μονάδα δεν μπαίνει ποτέ μέσα."""
    t = _thesi(_spiti(), [0.0, -150.0, 600.0, 200.0])
    assert t.monada[3] == -20


def test_klimaka() -> None:
    """Σε μέτρα η ίδια θέση."""
    k = 0.01
    d = _spiti()
    mikro = {
        "rooms": [{"p": [[x * k, z * k] for x, z in r["p"]]} for r in d["rooms"]],
        "walls": [{"p": [[x * k, z * k] for x, z in w["p"]]} for w in d["walls"]],
        "parapets": [[v * k for v in p] for p in d["parapets"]],
    }
    di = replace(DI, **{n: getattr(DI, n) * k for n in DI.__dataclass_fields__ if n != "tol"}, tol=k * k)
    t = _thesi(mikro, [v * k for v in BALC], ac=[tuple(v * k for v in AC)], di=di)
    assert t.monada == pytest.approx(tuple(v * k for v in _thesi(d).monada), abs=1e-6)
