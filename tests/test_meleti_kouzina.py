"""ADR-0016: ο πάγκος γύρω από νεροχύτη που έχει θέση από μοντέλο, όταν κάτι δεν ταιριάζει (#603).

Χωρίς IFC: συνθετικές σελίδες, εκατοστά. Κανόνας όλων: ό,τι δεν χωρά γράφεται με την αιτία του, και δεν χάνεται ο
υπόλοιπος πάγκος.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import Any

import pytest
from shapely.geometry import Point, Polygon, box

from pagonis_bim.meleti import elegxoi
from pagonis_bim.meleti import kanones as kn
from pagonis_bim.meleti import kouzina as kz
from pagonis_bim.meleti.paragogi import zwnes_epiplon_ifc
from pagonis_bim.meleti.topothetisi import Apotelesma, topothetise

Kouti = tuple[float, float, float, float]
KOUZ = "ΣΑΛΟΝΙ_ΚΟΥΖΙΝΑ"
KOMMATIA = ("ΚΟΥΖ_ΠΛΥΝΤΗΡΙΟ_ΠΙΑΤΩΝ", "ΚΟΥΖ_ΕΣΤΙΕΣ", "ΚΟΥΖ_ΠΑΓΚΟΣ", "ΨΥΓΕΙΟ")


def _p(k: Kouti | Polygon) -> list[list[float]]:
    g = k if isinstance(k, Polygon) else box(*k)
    return [[x, y] for x, y in list(g.exterior.coords)[:-1]]


def _xoros(idd: str, kat: str, k: Kouti | Polygon) -> dict[str, Any]:
    return {"id": idd, "name": idd, "katigoria": kat, "p": _p(k), "hk": "2,70"}


def _epiplo(n: str, typos: str, k: Kouti, y0: float = 0, y1: float = 90, xwros: str = KOUZ) -> dict[str, Any]:
    return {"n": n, "kwd": "", "xwros": xwros, "p": _p(k), "y0": y0, "y1": y1, "typos_ifc": typos, "protasi": "μοντέλο"}


def _neroxytis(k: Kouti) -> dict[str, Any]:
    return _epiplo("ΝΕΡΟΧΥΤΗΣ_50x40", "SINK", k, 70, 90)


def _selida(
    rooms: list[dict[str, Any]],
    epipla: list[dict[str, Any]],
    paroxes: dict[str, dict[str, list[tuple[float, float]]]] | None = None,
) -> tuple[Apotelesma, dict[str, Any]]:
    d: dict[str, Any] = {"rooms": rooms, "anoigmata": [], "res": [], "epipla": epipla, "zwnes": []}
    d["paragogi"] = {"paroxes": paroxes or {}}
    kan = kn.diavase()
    zw = zwnes_epiplon_ifc(d, kan, 100.0)
    sketes = zwnes_epiplon_ifc({**d, "res": []}, kan, 100.0, sketoi=True)
    ap = topothetise(d, kan, yparxonta=(epipla, zw), zwnes_sketon=sketes)
    d["epipla"], d["zwnes"] = epipla + ap.epipla, zw + ap.zwnes
    return ap, d


def _kouzina(ner: Kouti, k: Kouti | Polygon = (0, 0, 500, 600), alla: Any = (), **paroxes: Any) -> Apotelesma:
    return _selida([_xoros(KOUZ, "ΚΟΥΖΙΝΑ", k)], [_neroxytis(ner), *alla], {KOUZ: paroxes})[0]


def _ena(ap: Apotelesma, arxi: str) -> Polygon:
    dika = [Polygon(e["p"]) for e in ap.epipla if str(e["n"]).startswith(arxi)]
    assert len(dika) == 1, arxi
    return dika[0]


def _prosoxes(ap: Apotelesma) -> str:
    return "\n".join(r[1] for r in ap.res if r[0] == "ΠΡΟΣΟΧΗ")


def _olos_o_pagkos(ap: Apotelesma) -> bool:
    return all(any(str(e["n"]).startswith(n) for e in ap.epipla) for n in KOMMATIA)


# ------------------------------------------------------------------ ο νεροχύτης δεν χωρά όπως τον περιμένουν οι κανόνες


@pytest.mark.parametrize("x0", [-0.2, -1.0, 0.0, 8.0])
def test_neroxytis_ligo_mesa_ston_toixo_kratiea_ton_pagko(x0: float) -> None:
    ap = _kouzina((x0, 200, x0 + 44, 250))
    assert _ena(ap, "ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ").buffer(1.01).contains(box(x0, 200, x0 + 44, 250))
    assert _olos_o_pagkos(ap) and not _prosoxes(ap)


def test_platys_neroxytis_pairnei_faridytero_ntoulapi() -> None:
    ap = _kouzina((8, 200, 58, 280))
    g = _ena(ap, "ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_80")
    assert g.contains(box(8, 200, 58, 280)) and _olos_o_pagkos(ap)


@pytest.mark.parametrize(
    ("ner", "giati"),
    [
        ((200, 300, 244, 350), "δεν έχει τοίχο πίσω του|φτάνει 244 εκ. από τον τοίχο"),
        ((8, 200, 58, 340), "έχει πλάτος 140 εκ. και το φαρδύτερο ντουλάπι είναι 120"),
        ((8, 200, 78, 250), "φτάνει 78 εκ. από τον τοίχο και το ντουλάπι έχει βάθος 60"),
    ],
)
def test_neroxytis_xoris_ntoulapi_afinei_ton_pagko_kai_leei_giati(ner: Kouti, giati: str) -> None:
    ap = _kouzina(ner)
    assert _olos_o_pagkos(ap)  # σε άλλον τοίχο, όπως χωρίς νεροχύτη μοντέλου
    assert not [e for e in ap.epipla if str(e["n"]).startswith("ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ")]
    assert any(g in _prosoxes(ap) for g in giati.split("|")), _prosoxes(ap)
    assert "μένει μόνο το ντουλάπι" not in _prosoxes(ap)
    assert all(Polygon(e["p"]).intersection(box(*ner)).area < 1 for e in ap.epipla)  # μένει εμπόδιο
    assert [z for z in ap.zwnes if z["n"].startswith("ΖΩΝΗ_ΝΕΡΟΧΥΤΗΣ")]  # και κρατά τη ζώνη του


def test_mono_to_ntoulapi_otan_o_ypoloipos_pagkos_den_xoraei_gyro_tou() -> None:
    # κόγχη 80 εκ. για τον νεροχύτη, ο υπόλοιπος πάγκος στον μακρύ τοίχο απέναντι
    q = Polygon([(0, 0), (500, 0), (500, 600), (0, 600), (0, 290), (-90, 290), (-90, 210), (0, 210)])
    ap = _kouzina((-80, 225, -40, 275), q)
    assert _ena(ap, "ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ").bounds[0] == pytest.approx(-90)
    assert "μπήκε μόνο το ντουλάπι του" in _prosoxes(ap) and _olos_o_pagkos(ap)


# ------------------------------------------------------------------ κουτιά, προτοίχια, κολόνες


def test_protoixio_piso_apo_ton_neroxyti_einai_toixos() -> None:
    ap = _kouzina((20, 200, 60, 250), alla=[_epiplo("ΠΡΟΤΟΙΧΙΟ", "", (0, 100, 12, 600), 0, 110)])
    assert _ena(ap, "ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ").bounds[0] == pytest.approx(12) and _olos_o_pagkos(ap)


def test_ryxo_kouti_piso_apo_ton_neroxyti_fernei_ton_pagko_mprosta_tou() -> None:
    kouti = (0, 215, 6, 235)
    ap = _kouzina((8, 200, 48, 250), alla=[_epiplo("ΚΟΥΤΙ_ΣΤΗΛΗΣ", "", kouti, 0, 270)])
    assert _ena(ap, "ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ").bounds[0] == pytest.approx(6) and _olos_o_pagkos(ap)
    assert all(Polygon(e["p"]).intersection(box(*kouti)).area < 1 for e in ap.epipla)


def test_o_pagkos_strivei_kai_se_gonia_me_kolona() -> None:
    # νεροχύτης στον κοντό τοίχο, κολόνα 25 × 25 και στις δύο γωνίες του
    q = Polygon([(0, 25), (25, 25), (25, 0), (420, 0), (420, 260), (25, 260), (25, 235), (0, 235)])
    ap = _kouzina((8, 105, 48, 155), q)
    assert _olos_o_pagkos(ap) and "δεν χωρά στον πάγκο" not in _prosoxes(ap)
    gonia = _ena(ap, "ΚΟΥΖ_ΠΑΓΚΟΣ_ΕΡΓΑΣΙΑΣ_ΓΩΝΙΑΣ")
    assert pytest.approx(gonia.area, abs=1) == 60 * 60 - 25 * 25  # κομμένο στην κολόνα
    assert all(Polygon(e["p"]).difference(q).area < 1 for e in ap.epipla)


# ------------------------------------------------------------------ συσκευές και παροχές των Η/Μ


@pytest.mark.parametrize("typos", ["DISHWASHER", "REFRIGERATOR"])
def test_syskeyi_ton_hm_menei_sti_thesi_tis_kai_o_pagkos_mpainei_gyro_tis(typos: str) -> None:
    n = {"DISHWASHER": "ΠΛΥΝΤΗΡΙΟ_ΠΙΑΤΩΝ_60x60", "REFRIGERATOR": "ΨΥΓΕΙΟ_65x60"}[typos]
    k = (0.0, 260.0, 60.0 if typos == "DISHWASHER" else 65.0, 320.0)
    ap = _kouzina((8, 200, 48, 250), alla=[_epiplo(n, typos, k, 0, 85 if typos == "DISHWASHER" else 200)])
    onomata = [str(e["n"]) for e in ap.epipla]
    for arxi in ("ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ", "ΚΟΥΖ_ΕΣΤΙΕΣ", "ΚΟΥΖ_ΠΑΓΚΟΣ"):
        assert any(o.startswith(arxi) for o in onomata), (arxi, onomata)
    assert any(o.startswith("ΨΥΓΕΙΟ") for o in onomata) == (typos == "DISHWASHER")
    assert any(o.startswith("ΚΟΥΖ_ΠΛΥΝΤΗΡΙΟ") for o in onomata) == (typos == "REFRIGERATOR")
    dapedo = [Polygon(e["p"]) for e in ap.epipla if e["y0"] < 100]
    assert all(g.intersection(box(*k)).area < 1 for g in dapedo)


def test_makrini_paroxi_grafetai_opoios_klados_ki_an_evale_ti_syskeyi() -> None:
    makria = {"ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ": [(500.0, 580.0)]}
    rooms = [_xoros(KOUZ, "ΚΟΥΖΙΝΑ", (0, 0, 500, 600))]
    me_neroxyti = _selida(rooms, [_neroxytis((8, 40, 48, 90))], {KOUZ: makria})[0]
    xoris = _selida(rooms, [], {KOUZ: makria})[0]
    etoimi = _selida(rooms, [_epiplo("ΚΟΥΖ_ΕΣΤΙΕΣ_60", "", (0, 0, 60, 60))], {KOUZ: makria})[0]
    for ap in (me_neroxyti, xoris, etoimi):
        assert "παροχή για το ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ απέχει" in _prosoxes(ap), _prosoxes(ap)
    leipei = _selida(rooms, [_epiplo("ΚΟΥΖ_ΠΑΓΚΟΣ_60", "", (0, 0, 60, 60))], {KOUZ: makria})[0]
    assert "παροχή για ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ χωρίς τη συσκευή της" in _prosoxes(leipei)


def test_apo_dyo_paroxes_metra_i_pio_kontini() -> None:
    ap = _kouzina((8, 200, 48, 250), **{"ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ": [(500.0, 590.0), (0.0, 380.0)]})
    assert _ena(ap, "ΚΟΥΖ_ΕΣΤΙΕΣ").distance(Point(0, 380)) <= 30 and "απέχει" not in _prosoxes(ap)


def test_kommati_makria_apo_tin_paroxi_den_pairnei_ton_rolo() -> None:
    kom = [(f"k{i}", box(0, 60 * i, 60, 60 * i + 60)) for i in range(5)]
    seira = ["ΝΕΡΟΧΥΤΗΣ", "ΠΛΥΝΤΗΡΙΟ", "ΕΣΤΙΕΣ", "ΠΑΓΚΟΣ", "ΨΥΓΕΙΟ"]
    ner = box(8, 5, 48, 55)
    konta = kz.tautise(kom, ner, {"ΕΣΤΙΕΣ": [(0.0, 210.0)]}, seira, 30.0)
    assert konta["k3"] == "ΕΣΤΙΕΣ" and konta["k4"] == "ΨΥΓΕΙΟ"
    makria = kz.tautise(kom, ner, {"ΕΣΤΙΕΣ": [(500.0, 210.0)]}, seira, 30.0)
    assert makria == kz.tautise(kom, ner, {}, seira, 30.0)


ROUXA = {"ΠΛΥΝΤΗΡΙΟ_ΡΟΥΧΩΝ": [(0.0, 560.0)]}


def _plyntiria(ap: Apotelesma) -> list[str]:
    return sorted(e["xwros"] for e in ap.epipla if str(e["n"]).startswith("ΠΛΥΝΤΗΡΙΟ_"))


def test_plyntirio_rouxon_den_xanetai() -> None:
    kouz, l1, l2 = (
        _xoros(KOUZ, "ΚΟΥΖΙΝΑ", (0, 0, 500, 600)),
        _xoros("Λ1", "ΛΟΥΤΡΟ/WC", (600, 0, 860, 260)),
        _xoros("Λ2", "ΛΟΥΤΡΟ/WC", (900, 0, 1160, 260)),
    )
    apoth = _xoros("ΑΠΟΘ", "ΑΠΟΘΗΚΗ", (600, 300, 800, 500))
    # δύο λουτρά με δική τους παροχή: το ένα δεν ακυρώνει το άλλο
    sta_loutra = {"Λ1": {"ΠΛΥΝΤΗΡΙΟ_ΡΟΥΧΩΝ": [(600.0, 130.0)]}, "Λ2": {"ΠΛΥΝΤΗΡΙΟ_ΡΟΥΧΩΝ": [(900.0, 130.0)]}}
    assert _plyntiria(_selida([kouz, l1, l2], [], sta_loutra)[0]) == ["Λ1", "Λ2"]
    # παροχή στην κουζίνα, χωρίς νεροχύτη μοντέλου: μπαίνει στον πάγκο της και όχι στο λουτρό
    assert _plyntiria(_selida([kouz, l1], [], {KOUZ: ROUXA})[0]) == [KOUZ]
    # έτοιμη κουζίνα του μοντέλου ή αποθήκη: κανένας κανόνας δεν το βάζει εκεί, μένει στο λουτρό και γράφεται
    etoimi = [_epiplo("ΚΟΥΖ_ΠΑΓΚΟΣ_60", "", (0, 0, 60, 60))]
    for rooms, epipla, pou in (([kouz, l1], etoimi, KOUZ), ([kouz, l1, apoth], [], "ΑΠΟΘ")):
        ap = _selida(rooms, epipla, {pou: ROUXA})[0]
        assert _plyntiria(ap) == ["Λ1"]
        assert f"{pou}: παροχή για ΠΛΥΝΤΗΡΙΟ_ΡΟΥΧΩΝ χωρίς τη συσκευή της" in _prosoxes(ap)


def test_oti_den_xoraei_ston_pagko_grafetai() -> None:
    ap = _kouzina((8, 95, 48, 145), (0, 0, 180, 200))  # μικρό δωμάτιο: δεν χωρά πλυντήριο πιάτων
    assert "δεν χωρά στον πάγκο γύρω από τον νεροχύτη του μοντέλου" in _prosoxes(ap)


# ------------------------------------------------------------------ ζώνη του νεροχύτη


def test_zoni_neroxyti_menei_otan_i_kouzina_exei_ntoulapia() -> None:
    d: dict[str, Any] = {
        "rooms": [_xoros(KOUZ, "ΚΟΥΖΙΝΑ", (0, 0, 500, 600))],
        "epipla": [
            _neroxytis((8, 300, 48, 350)),
            _epiplo("ΚΟΥΖ_ΕΣΤΙΕΣ_60", "", (0, 0, 60, 60)),
            _epiplo("ΚΟΥΖ_ΠΑΓΚΟΣ_60", "", (0, 60, 60, 120)),
        ],
    }
    zwnes: Callable[..., list[dict[str, Any]]] = zwnes_epiplon_ifc
    assert [z["n"] for z in zwnes(d, kn.diavase(), 100.0) if "ΝΕΡΟΧΥΤΗΣ" in z["n"]]
    assert zwnes(d, kn.diavase(), 100.0, sketoi=True) == []


def test_o_neroxytis_ligo_mesa_ston_toixo_den_einai_sygkrousi() -> None:
    _, d = _selida([_xoros(KOUZ, "ΚΟΥΖΙΝΑ", (0, 0, 500, 600))], [_neroxytis((-1, 200, 43, 250))])
    ev = elegxoi.elegxe(d, kn.diavase()).evrimata
    assert not [e for e in ev if e.k == "ΣΥΓΚΡΟΥΣΗ" and "ΝΕΡΟΧΥΤΗΣ" in e.t], [e.t for e in ev if e.k == "ΣΥΓΚΡΟΥΣΗ"]


# ------------------------------------------------------------------ άνοιγμα πόρτας


@pytest.mark.parametrize(
    ("n", "k", "kokkino"),
    [
        ("ΚΟΥΖ_ΠΑΓΚΟΣ_60", (440, 200, 500, 260), True),  # μπροστά στο άνοιγμα, ενώ το φύλλο ανοίγει στο λουτρό
        ("ΚΟΥΖ_ΠΑΓΚΟΣ_60", (440, 300, 500, 360), False),  # δίπλα του
        ("ΚΑΡΕΚΛΑ_1", (440, 200, 480, 240), False),  # τραβιέται
    ],
)
def test_stathero_epiplo_mprosta_se_anoigma_portas_kokkinizei(n: str, k: Kouti, kokkino: bool) -> None:
    porta = {"n": "ΠΟΡΤΑ_WC", "typos": "ΑΝΟΙΓΟΜΕΝΗ", "line": [505, 190, 505, 270]}
    porta |= {"h": [510, 190], "c": [590, 190], "o": [510, 270], "sec": _p((510, 190, 590, 270))}
    d: dict[str, Any] = {
        "rooms": [_xoros(KOUZ, "ΚΟΥΖΙΝΑ", (0, 0, 500, 600)), _xoros("WC", "ΛΟΥΤΡΟ/WC", (510, 100, 700, 300))],
        "anoigmata": [porta],
        "epipla": [_epiplo(n, "", k)],
        "zwnes": [],
        "res": [],
    }
    ev = [e.t for e in elegxoi.elegxe(d, kn.diavase()).evrimata if e.k == "ΣΥΓΚΡΟΥΣΗ"]
    assert any("μπροστά στο άνοιγμα της πόρτας ΠΟΡΤΑ_WC" in t for t in ev) == kokkino, ev


# ------------------------------------------------------------------ χρόνος
def _vimata(f: Callable[[], Any]) -> tuple[Any, int]:
    """(αποτέλεσμα, κλήσεις συναρτήσεων): ίδιος αριθμός σε κάθε υπολογιστή, με ή χωρίς μέτρηση κάλυψης."""
    n = 0

    def metra(_frame: Any, ti: str, _arg: Any) -> None:
        nonlocal n
        n += ti == "call"

    prin = sys.getprofile()
    sys.setprofile(metra)
    try:
        return f(), n
    finally:
        sys.setprofile(prin)


@pytest.mark.parametrize(
    ("ner", "k", "esties"),
    [
        ((8, 200, 48, 234), (0, 0, 500, 600), (0.0, 330.0)),
        ((8, 200, 48, 234), (0, 0, 180, 420), (180.0, 330.0)),  # στενόμακρη: η άνετη ζώνη δεν χωρά πουθενά
        ((8, 400, 48, 434), (0, 0, 600, 900), (600.0, 850.0)),  # παροχές σε άλλους τοίχους
    ],
)
def test_i_anazitisi_teleionei_grigora(ner: Kouti, k: Kouti, esties: tuple[float, float]) -> None:
    """Πέντε κομμάτια, τέσσερις παροχές, νεροχύτης με πολλές θέσεις ντουλαπιού: ως 2,5 εκατομμύρια κλήσεις.

    Μετρά κλήσεις και όχι χρόνο: στο CI ο ίδιος κώδικας ξεπερνούσε τυχαία τα 3 δευτερόλεπτα (#608)."""
    paroxes = {
        "ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ": [esties],
        "ΨΥΓΕΙΟ": [(0.0, 40.0)],
        "ΚΟΥΖ_ΠΛΥΝΤΗΡΙΟ_ΠΙΑΤΩΝ": [(0.0, 290.0)],
        "ΠΛΥΝΤΗΡΙΟ_ΡΟΥΧΩΝ": [(0.0, 390.0)],
    }
    ap, vimata = _vimata(lambda: _kouzina(ner, k, **paroxes))
    assert vimata < 2_500_000
    assert _ena(ap, "ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ")


@pytest.mark.parametrize(("kato", "kokkino"), [(0, True), (100, True), (220, False)])
def test_xamilo_epiplo_den_kleinei_portaki_patariou(kato: int, kokkino: bool) -> None:
    porta = {"n": "ΠΟΡΤΑΚΙ", "typos": "ΑΝΟΙΓΟΜΕΝΗ", "line": [505, 190, 505, 270], "kato_cm": kato}
    porta |= {"h": [510, 190], "c": [590, 190], "o": [510, 270], "sec": _p((510, 190, 590, 270))}
    d: dict[str, Any] = {
        "rooms": [_xoros(KOUZ, "ΑΠΟΘΗΚΗ", (0, 0, 500, 600)), _xoros("WC", "ΛΟΥΤΡΟ/WC", (510, 100, 700, 300))],
        "anoigmata": [porta],
        "epipla": [{**_epiplo("BOILER_1", "", (440, 200, 500, 260)), "y0": 0, "y1": 175}],
        "zwnes": [],
        "res": [],
    }
    ev = [e.t for e in elegxoi.elegxe(d, kn.diavase()).evrimata]
    assert any("ΠΟΡΤΑΚΙ" in t and "BOILER_1" in t for t in ev) == kokkino, ev
