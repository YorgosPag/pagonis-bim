"""ADR-0019: το 1 μ. από το όριο ισχύει μόνο όπου το κτίριο αφήνει απόσταση. Συνθετική γεωμετρία."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from shapely.affinity import rotate
from shapely.geometry import LineString, Polygon, box

from pagonis_bim.symfiliosi import apostasi_oriou as ao

REPO = Path(__file__).resolve().parents[1]
OIKOPEDO = box(0, 0, 20, 30)
EIDI = sorted(ao.PARAGRAFOS)


def _ktirio(keno: float) -> Polygon:
    """Κτίριο με ανατολικό τοίχο σε απόσταση `keno` από το όριο x = 20."""
    return box(5, 10, 20 - keno, 25)


def _mprosta(keno: float) -> Polygon:
    """Προεξοχή 0,80 στη νότια όψη, στην ανατολική γωνία."""
    return box(17, 9.2, 20 - keno, 10)


@pytest.mark.parametrize("eidos", EIDI)
@pytest.mark.parametrize("keno", [0.0, 0.10])
def test_efaptetai_den_vgainei_kokkino(eidos: str, keno: float) -> None:
    a = ao.elegxos(_mprosta(keno), eidos, _ktirio(keno), OIKOPEDO)
    assert (a.katastasi, a.kanonas) == ("ok", "211 παρ. 11")
    assert a.simeiosi == (ao.ANAGNOSI if keno else "")
    assert "εφάπτεται στο όριο" in ao.keimeno(a)


@pytest.mark.parametrize("eidos", EIDI)
def test_den_efaptetai_kokkino_kato_apo_1m(eidos: str) -> None:
    a = ao.elegxos(_mprosta(0.6), eidos, _ktirio(0.6), OIKOPEDO)
    assert a.katastasi == "fail"
    assert a.kanonas == f"211 παρ. {ao.PARAGRAFOS[eidos]}"
    assert a.toixos == pytest.approx(0.6)


def test_akrivos_1m_pernaei() -> None:
    assert ao.elegxos(_mprosta(1.0), "erker", _ktirio(1.0), OIKOPEDO).katastasi == "ok"


def test_i_proexoxi_den_kanei_to_ktirio_na_efaptetai() -> None:
    # το έρκερ ανήκει στο κλειστό περίγραμμα, αλλά ο τοίχος πίσω του απέχει 0,85
    erker = box(19.15, 12, 19.95, 16)
    ktirio = _ktirio(0.85).union(erker)
    assert ao.elegxos(erker, "erker", ktirio, OIKOPEDO).katastasi == "fail"
    # ούτε ένας εξώστης σώζεται από το έρκερ του διπλανού
    exostis = box(19.15, 17, 19.95, 20)
    assert ao.elegxos(exostis, "exostis", ktirio, OIKOPEDO, proexoxes=[erker]).katastasi == "fail"


def test_kathe_plevra_xorista() -> None:
    # εφάπτεται ανατολικά· βόρεια αφήνει 0,90 και το στοιχείο βγαίνει στο κενό
    ktirio = box(5, 10, 20, 29.1)
    a = ao.elegxos(box(17, 29.1, 20, 29.6), "erker", ktirio, OIKOPEDO)
    assert (a.katastasi, a.apostasi) == ("fail", pytest.approx(0.4))


def test_gonia_toixou_den_einai_epafi() -> None:
    # κάθετος τοίχος που μόλις φτάνει στο όριο με πάχος 0,20: όχι κτίριο που εφάπτεται
    ktirio = _ktirio(2.0).union(box(18, 10, 20, 10.2))
    assert ao.elegxos(box(18, 9.2, 19.9, 10), "erker", ktirio, OIKOPEDO).katastasi == "fail"


# εφάπτεται ανατολικά στο κομμάτι y 10 ως 12· πιο πάνω ο τοίχος μπαίνει 0,90 μέσα
ME_ESOXI = box(5, 10, 20, 12).union(box(5, 12, 19.1, 25))


@pytest.mark.parametrize("y", [(15, 20), (12, 14), (24, 25)])
def test_esoxi_stin_idia_plevra_vgainei_kokkini(y: tuple[float, float]) -> None:
    a = ao.elegxos(box(19.1, y[0], 19.6, y[1]), "erker", ME_ESOXI, OIKOPEDO)
    assert (a.katastasi, a.kanonas) == ("fail", "211 παρ. 5δ")
    assert a.toixos == pytest.approx(0.9, abs=0.002)
    assert "αφήνει 0,90 μ." in ao.keimeno(a)


def test_dipla_sto_kommati_pou_efaptetai_einai_ok() -> None:
    a = ao.elegxos(_mprosta(0), "erker", ME_ESOXI, OIKOPEDO)
    assert (a.katastasi, a.kanonas, a.simeiosi) == ("ok", "211 παρ. 11", "")
    assert a.toixos == pytest.approx(0, abs=0.001)


def test_apenanti_sto_kommati_pou_efaptetai_einai_ok() -> None:
    # κάτω ο τοίχος στα 0,10 (μόνωση), πάνω σε εσοχή
    ktirio = box(5, 10, 19.9, 16).union(box(5, 16, 19.1, 25))
    a = ao.elegxos(box(19.9, 11, 19.95, 15), "diakosmitiko", ktirio, OIKOPEDO)
    assert (a.katastasi, a.kanonas, a.simeiosi) == ("ok", "211 παρ. 11", ao.ANAGNOSI)
    assert a.toixos == pytest.approx(0.1, abs=0.002)
    # μισό απέναντι στην επαφή, μισό στην εσοχή
    miso = Polygon([(19.9, 14), (19.95, 14), (19.95, 18), (19.1, 18), (19.1, 16), (19.9, 16)])
    assert ao.elegxos(miso, "erker", ktirio, OIKOPEDO).katastasi == "fail"


@pytest.mark.parametrize("gonia", [0, 17, 45])
def test_esoteriki_gonia_oikopedou_thelei_toixo_os_tin_korifi(gonia: float) -> None:
    def g(s: Polygon) -> Polygon:
        return rotate(s, gonia, origin=(0, 0))

    oikopedo = OIKOPEDO.difference(box(15, 20, 20, 30))
    erker = box(14.25, 19.25, 14.75, 19.75)
    # και οι δύο τοίχοι απέχουν 0,75
    ktirio = box(5, 5, 14.25, 22.75).union(box(5, 5, 16.75, 19.25))
    a = ao.elegxos(g(erker), "erker", g(ktirio), g(oikopedo))
    assert (a.katastasi, a.kanonas, a.toixos) == ("fail", "211 παρ. 5δ", pytest.approx(0.75, abs=0.002))
    # εφάπτεται μόνο στη μία πλευρά: κόκκινο από την άλλη
    miso = ktirio.union(box(14.75, 5, 16.75, 20))
    assert ao.elegxos(g(erker), "erker", g(miso), g(oikopedo)).katastasi == "fail"
    # εφάπτεται και στις δύο ως την κορυφή, το στοιχείο γεμίζει την κόγχη
    gemato = box(5, 5, 15, 22.75).union(box(5, 5, 16.75, 20)).difference(erker)
    a = ao.elegxos(g(erker), "erker", g(gemato), g(oikopedo))
    assert (a.katastasi, a.kanonas, a.simeiosi) == ("ok", "211 παρ. 11", ao.ANAGNOSI)


@pytest.mark.parametrize("gonia", [0, 17, 45])
def test_steno_stoixeio_se_esoxi_grafei_tin_anagnosi(gonia: float) -> None:
    s, k, o = (rotate(x, gonia, origin=(0, 0)) for x in (box(19.1, 12, 19.9, 12.5), ME_ESOXI, OIKOPEDO))
    a = ao.elegxos(s, "erker", k, o)
    assert (a.katastasi, a.kanonas, a.simeiosi) == ("ok", "211 παρ. 11", ao.ANAGNOSI)
    assert ao.ANAGNOSI in ao.keimeno(a)


def test_exostis_prosopsis_dipla_se_ptyxi_tou_ktiriou() -> None:
    # η πρόσοψη εφάπτεται ανατολικά· δυτικά το κτίριο βγαίνει μπροστά και ο εξώστης ακουμπά και εκεί
    ktirio = box(5, 10, 20, 25).union(box(5, 8, 12, 10))
    assert ao.elegxos(box(12, 8.8, 20, 10), "exostis", ktirio, OIKOPEDO).katastasi == "ok"


def test_kena_kai_enosi_diastimaton() -> None:
    assert ao._enose([(5, 6), (0, 2), (2, 3)]) == [(0, 3), (5, 6)]
    assert ao._kena(1, 8, [(0, 3), (5, 6)]) == [(3, 5), (6, 8)]
    assert ao._kena(1, 2, [(0, 3)]) == []
    assert ao._kena(1, 2, []) == [(1, 2)]


DROMOS_ANATOLIKA = LineString([(20, 0), (20, 30)])


def test_plevra_dromou_oute_kokkini_oute_siopila_prasini() -> None:
    a = ao.elegxos(_mprosta(0.6), "erker", _ktirio(0.6), OIKOPEDO, prosopa=[DROMOS_ANATOLIKA])
    assert (a.katastasi, a.dromos) == ("den_elegxthike", pytest.approx(0.6))
    assert "Δεν ελέγχθηκε" in ao.keimeno(a)


def test_plevra_dromou_den_kryvei_tin_alli() -> None:
    ktirio = box(5, 10, 19.4, 29.1)
    a = ao.elegxos(box(17, 29.1, 19.4, 29.6), "erker", ktirio, OIKOPEDO, prosopa=[DROMOS_ANATOLIKA])
    assert (a.katastasi, a.apostasi, a.dromos) == ("fail", pytest.approx(0.4), pytest.approx(0.6))


def test_makria_apo_ton_dromo_einai_ok() -> None:
    a = ao.elegxos(_mprosta(2.0), "erker", _ktirio(2.0), OIKOPEDO, prosopa=[DROMOS_ANATOLIKA])
    assert (a.katastasi, a.dromos) == ("ok", None)


def test_lathos_grammi_prosopou_stamata() -> None:
    with pytest.raises(ValueError, match="γραμμή προσώπου"):
        ao.elegxos(_mprosta(0.6), "erker", _ktirio(0.6), OIKOPEDO, prosopa=[LineString([(20, 0), (20, 12)])])


def test_i_apostasi_epafis_einai_parametros() -> None:
    s, k = _mprosta(0.2), _ktirio(0.2)
    assert ao.elegxos(s, "erker", k, OIKOPEDO).katastasi == "fail"
    assert ao.elegxos(s, "erker", k, OIKOPEDO, parametroi={"ORIO_EFAPTETAI_MAX_M": 0.2}).katastasi == "ok"


def test_xoris_toixo_pote_prasino() -> None:
    a = ao.elegxos(_mprosta(0.1), "diakosmitiko", Polygon(), OIKOPEDO)
    assert a.katastasi == "fail"
    assert "δεν βρέθηκε τοίχος" in ao.keimeno(a)


def test_synefthiakes_korifes_mia_plevra() -> None:
    assert len(ao.plevres(Polygon([(0, 0), (20, 0), (20, 12), (20, 30), (0, 30)]))) == 4


def test_i_pigi_einai_sto_mitroo() -> None:
    j = json.loads((REPO / "mitroo" / "piges" / f"{ao.PIGI}.json").read_text(encoding="utf-8"))
    assert j["praxi_isxyos"]["fek"]["arithmos"] == "88"
    assert "ν. 5306/2026" in j["syntomografies"]
