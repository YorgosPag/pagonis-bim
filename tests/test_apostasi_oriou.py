"""ADR-0019: το 1 μ. από το όριο ισχύει μόνο όπου το κτίριο αφήνει απόσταση. Συνθετική γεωμετρία."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from shapely.geometry import Polygon, box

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
