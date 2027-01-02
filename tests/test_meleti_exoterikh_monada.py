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
    piso=15,
    plai=5,
    zwnh=30,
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
    thesi, logos, _ = ex.vres_thesi(d, balc or BALC, list(ac), di)
    assert thesi is not None, logos
    return thesi


def _logos(d: dict[str, Any], balc: list[float] | None = None, di: ex.Diastaseis = DI) -> str:
    thesi, logos, _ = ex.vres_thesi(d, balc or BALC, [AC], di)
    assert thesi is None
    return logos


def test_plati_ston_toixo_makria_apo_to_sthithaio() -> None:
    d = _spiti()
    t = _thesi(d)
    assert t.monada[3] == -35 and t.monada[1] == -65  # 15 από την όψη του τοίχου για την είσοδο του αέρα
    assert t.zwnh == (t.monada[0], -95, t.monada[2], -65)
    for p in d["parapets"]:
        assert box(*t.monada).union(box(*t.zwnh)).intersection(box(*p)).area == pytest.approx(0)


@pytest.mark.parametrize(
    ("ac", "x0"), [((0, 380, 90, 400), 10), ((250, 380, 340, 400), 250), ((510, 380, 600, 400), 500)]
)
def test_mikroteri_grammi(ac: tuple[float, ...], x0: float) -> None:
    """Η μονάδα πάει απέναντι από την εσωτερική, όσο το επιτρέπει το κιγκλίδωμα στα άκρα."""
    assert _thesi(_spiti(), ac=[ac]).monada[0] == pytest.approx(x0, abs=DI.vima)


def test_grammi_metra_oles_tis_eswterikes() -> None:
    ena, dyo = (0.0, 380.0, 90.0, 400.0), (510.0, 380.0, 600.0, 400.0)
    t = _thesi(_spiti(), ac=[ena, dyo])
    m = ((t.monada[0] + t.monada[2]) / 2, -35.0)
    assert t.grammes == pytest.approx([abs(m[0] - (k[0] + k[2]) / 2) + abs(m[1] - 390) for k in (ena, dyo)])
    assert t.grammi == pytest.approx(sum(t.grammes))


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
        walls=_toixos((0, -20, 105, 0), (300, -170, 320, 0)),
        parapets=[[0, -170, 300, -165]],
        anoigmata=[{"line": [105, -10, 300, -10]}],
    )
    balc = [0.0, -170.0, 300.0, -20.0]
    t = _thesi(d, balc, ac=[(500, -100, 590, -80)])
    assert t.monada[2] <= 105  # στον τοίχο δίπλα στην πόρτα, όχι στον πλαϊνό που είναι πιο κοντά
    d["walls"] = _toixos((300, -170, 320, 0))
    assert _logos(d, balc) == ex.LOGOS_ANOIGMA
    d["anoigmata"] = []
    assert _thesi(d, balc).monada[2] == 285  # χωρίς πόρτα ο ίδιος τοίχος είναι δεκτός


def test_oxi_se_ktisto_sthithaio() -> None:
    """Χτιστό στηθαίο γραμμένο ως τοίχος: δεν έχει δωμάτιο από πίσω, δεν είναι θέση."""
    d = _spiti(walls=_toixos((0, -170, 600, -150)), parapets=[])
    assert _logos(d) == ex.LOGOS_TOIXOS


def test_megistos_toixos_otan_o_toixos_einai_steno() -> None:
    """Δύο κομμάτια τοίχου πιο στενά από τη μονάδα: το μεγαλύτερο μετριέται, όχι ένα από τα δύο."""
    d = _spiti(walls=_toixos((0, -20, 89, 0), (300, -20, 389, 0)))
    _, logos, megistos = ex.vres_thesi(d, BALC, [AC], DI)
    assert logos == ex.LOGOS_TOIXOS
    assert megistos == pytest.approx(89, abs=1)


def test_megistos_toixos_den_athroizei_xorista_domatia() -> None:
    """Δύο χωριστά δωμάτια πίσω από τον ίδιο τοίχο: μετρά το μεγαλύτερο συνεχόμενο κομμάτι, όχι το άθροισμα."""
    d = _spiti(walls=_toixos((0, -20, 600, 0)), rooms=[{"p": _o(100, 0, 110, 400)}, {"p": _o(400, 0, 420, 400)}])
    _, logos, megistos = ex.vres_thesi(d, BALC, [AC], DI)
    assert logos == ex.LOGOS_TOIXOS
    assert megistos == pytest.approx(20 + DI.paxos_toixou)


@pytest.mark.parametrize(("plevra", "perimenoume"), [(DI.mhkos - 1, DI.mhkos - 1), (DI.mhkos, None), (600, None)])
def test_megistos_toixos_mono_mikrotero_apo_ti_monada(plevra: float, perimenoume: float | None) -> None:
    """Μήκος που φτάνει για τη μονάδα δεν γυρνά ποτέ ως «διαθέσιμο»: θα έδινε αρνητικό «λείπουν»."""
    ktirio, domatio, exwsths = (
        box(0, -20, 600, 400),
        box(0, 0, 600, 400),
        box(0, -170, plevra, -20),
    )
    assert ex._megistos_toixos(ktirio, domatio, exwsths, DI) == (perimenoume and pytest.approx(perimenoume))


def test_megistos_toixos_xwris_kanenan_toixo_toy_akinhtou() -> None:
    """Εξώστης χωρίς κανέναν τοίχο του ακινήτου: δεν υπάρχει μήκος να μετρηθεί."""
    d = _spiti(walls=[])
    _, logos, megistos = ex.vres_thesi(d, BALC, [AC], DI)
    assert logos == ex.LOGOS_TOIXOS
    assert megistos is None


def test_megistos_toixos_den_ypologizetai_gia_allo_logo() -> None:
    """Όταν ο λόγος είναι άλλος (εδώ το στηθαίο), δεν υπολογίζεται διαθέσιμο μήκος τοίχου."""
    d = _spiti(parapets=[[0, -60, 600, -55]])
    _, logos, megistos = ex.vres_thesi(d, [0.0, -60.0, 600.0, -20.0], [AC], DI)
    assert logos == ex.LOGOS_STHITHAIO
    assert megistos is None


def test_oxi_se_toixo_geitona() -> None:
    d = _spiti(walls=_toixos((0, -20, 600, 0)), rooms=[{"p": _o(300, 0, 600, 400)}])
    assert _thesi(d, ac=[(0, 380, 90, 400)]).monada[0] >= 300 - DI.paxos_toixou / 2 - DI.ek


def test_stenos_ekswstis_den_xwra() -> None:
    # 15 πίσω + 30 μονάδα + 30 αέρας + 5 κιγκλίδωμα = 80
    for vathos, xwra in ((80, True), (79, False)):
        balc = [0.0, -20.0 - vathos, 600.0, -20.0]
        d = _spiti(parapets=[[0, balc[1], 600, balc[1] + 5]])
        if xwra:
            _thesi(d, balc)
        else:
            assert _logos(d, balc) == ex.LOGOS_APOSTASEIS


def test_monada_panw_sto_sthithaio() -> None:
    """Στηθαίο μέσα στο βάθος της μονάδας: άλλος λόγος από τις αποστάσεις."""
    for z, logos in ((-60, ex.LOGOS_STHITHAIO), (-70, ex.LOGOS_APOSTASEIS)):
        assert _logos(_spiti(parapets=[[0, z, 600, z + 5]]), [0.0, z, 600.0, -20.0]) == logos


@pytest.mark.parametrize(("pedio", "oriaki"), [("piso", 65), ("plai", 250), ("zwnh", 80)])
def test_kathe_apostasi_metra(pedio: str, oriaki: float) -> None:
    """Στο όριο χωρά, ένα εκατοστό πιο πάνω όχι (ελεύθερο βάθος 125, ελεύθερο μήκος 590)."""
    di = replace(DI, diadromi=1)
    assert _thesi(_spiti(), di=replace(di, **{pedio: oriaki}))
    assert _logos(_spiti(), di=replace(di, **{pedio: oriaki + 1})) == ex.LOGOS_APOSTASEIS


def test_den_kovei_ti_diavasi() -> None:
    """Σε στενό εξώστη η μονάδα πάει στην άκρη, ακόμη κι αν η εσωτερική είναι στη μέση."""
    mesi = [(255.0, 380.0, 345.0, 400.0)]
    assert _thesi(_spiti(), ac=mesi).monada[0] == 255  # μένουν 80 μπροστά από τη μονάδα
    stenos = _spiti(parapets=[[0, -130, 600, -125], [0, -130, 5, -20], [595, -130, 600, -20]])
    m = _thesi(stenos, [0.0, -130.0, 600.0, -20.0], ac=mesi).monada
    assert m[0] - 5 < DI.diadromi or 595 - m[2] < DI.diadromi
    # τοίχος μόνο στη μέση: η μόνη θέση κόβει τον εξώστη στα δύο
    stenos["walls"] = _toixos((255, -20, 345, 0))
    assert _logos(stenos, [0.0, -130.0, 600.0, -20.0]) == ex.LOGOS_DIAVASH


def test_oria_grammis() -> None:
    oria = ex.OriaGrammis(elaxisto=1.5, megisto=15, ypsometriki=12)
    assert ex.elegxos_grammwn([1.5, 15.0], 12.0, oria) == []
    assert ex.elegxos_grammwn([], 20.0, oria) == []
    for grammes, yps, keimeno in (
        ([5.0, 15.1], 2.0, "15.1 m, πάνω από το όριο 15 m"),
        ([1.4, 5.0], 1.0, "1.4 m, κάτω από το ελάχιστο 1.5 m"),
        ([14.0], 12.1, "12.1 m, πάνω από το όριο 12 m"),
    ):
        out = ex.elegxos_grammwn(grammes, yps, oria)
        assert len(out) == 1 and keimeno in out[0]


def test_synoliko_mhkos_grammwn() -> None:
    """Multi-split: κάθε γραμμή μέσα στο όριο, το άθροισμα όχι."""
    oria = ex.OriaGrammis(elaxisto=3, megisto=20, ypsometriki=7.5, synoliko=30)
    assert ex.elegxos_grammwn([15.1, 14.9], 2.0, oria) == []
    out = ex.elegxos_grammwn([15.2, 14.9], 2.0, oria)
    assert len(out) == 1 and "συνολικά 30.1 m, πάνω από το όριο 30 m" in out[0]


def test_kigklidwma_se_sxhma_p() -> None:
    """Ένα κιγκλίδωμα που στρίβει έρχεται ως περίγραμμα όλου του εξώστη: δεν τον γεμίζει."""
    t = _thesi(_spiti(parapets=[[0, -150, 600, -20]]))
    assert t.monada[3] == -35
    assert t.zwnh[1] >= -150 + DI.paxos_sthithaiou and t.monada[2] <= 600 - DI.paxos_sthithaiou


def test_monwsi_metakinei_tin_opsi() -> None:
    d = _spiti(etics=[[0, -30, 600, -20]])
    assert _thesi(d).monada[3] == pytest.approx(-45)
    # μόνωση που στρίβει στη γωνία: το περίγραμμα σκεπάζει και τον τοίχο και το δωμάτιο
    d["etics"] = [[-10, -30, 600, 80]]
    d["walls"] = _toixos((0, -20, 600, 0), (0, 0, 0.5, 80))
    assert _thesi(d).monada[3] == pytest.approx(-45)


def test_ekswstis_pou_mpainei_mesa_sto_ktirio() -> None:
    """Το περίγραμμα της πλάκας σκεπάζει και δωμάτιο: η μονάδα δεν μπαίνει ποτέ μέσα."""
    t = _thesi(_spiti(), [0.0, -150.0, 600.0, 200.0])
    assert t.monada[3] == -35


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


@pytest.mark.parametrize("akmi,xwra", [(0.2, True), (3.0, False)])
def test_lepti_akmi_sthithaiou_den_kovei_ton_aera(akmi: float, xwra: bool) -> None:
    """Στηθαίο που μπαίνει 2 χιλ. στον αέρα δίπλα στη μονάδα δεν τη διώχνει· 3 εκ. τη διώχνουν."""
    s = (600 - DI.mhkos - 2 * DI.plai + akmi) / 2
    d = _spiti(parapets=[[0, -150, 600, -145], [0, -40, s, -20], [600 - s, -40, 600, -20]])
    assert (ex.vres_thesi(d, BALC, [AC], replace(DI, vima=1.0))[0] is not None) is xwra
