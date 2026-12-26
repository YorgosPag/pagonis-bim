"""ΜΕΛ-ΕΞΩΣΤ-01: ο εξώστης από πολλές πλάκες είναι ένα πολύγωνο, όχι μόνο η μεγαλύτερη πλάκα.

Μόνο συνθετικό IFC στο tmp_path· κανένα δεδομένο έργου.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ifcopenshell
import pytest
from shapely.geometry import Polygon, box

from pagonis_bim.meleti import exoterikh_monada as ex
from pagonis_bim.meleti.paragogi import (
    diavase,
    enosi_plakon,
    kleistos_xoros,
    meleti_akinitou,
    parametroi,
    plakes_akinitou,
    plakes_ektos,
)
from test_meleti_akiniton import AK, ALLAGES, GEITONAS, Z, _montelo
from test_meleti_exoterikh_monada import AC, DI, _o, _spiti, _toixos

Orth = tuple[float, float, float, float]
# η πλάκα του _montelo: (0, -1.5, 4, -0.25), 5 τ.μ.
SKELOS = (4, -0.75, 7, -0.25)  # 1,5 τ.μ., κοινή πλευρά με την πρώτη ⇒ Γ


def _dedomena(
    tmp_path: Path, *plakes: Orth | list[Orth], kod: str = AK, kagkela: tuple[Orth, ...] = ()
) -> dict[str, Any]:
    m = _montelo()
    for i, p in enumerate(plakes):
        meri = [(x0, y0, Z - 0.2, x1, y1, Z) for x0, y0, x1, y1 in (p if isinstance(p, list) else [p])]
        m.stoixeio("IfcSlab", f"ΠΛΑΚΑ_ΕΞΩΣΤΗ_2_1{i}", "02", meri)
    for i, (x0, y0, x1, y1) in enumerate(kagkela):
        m.stoixeio("IfcRailing", f"ΤΖΑΜΙ_2_1{i}", "02", [(x0, y0, Z, x1, y1, Z + 1)])
    arxeio = m.grapse(tmp_path / "synthetiko.ifc")
    par = parametroi(ALLAGES)
    return meleti_akinitou(diavase(ifcopenshell.open(str(arxeio)), par, nimata=1), kod, par).dedomena


def _emvadon(d: dict[str, Any]) -> str:
    return str(dict(d["hier"])["ΕΜΒΑΔΟΝ"])


def _exostis_res(d: dict[str, Any]) -> list[str]:
    return [r[1] for r in d["res"] if "εξώστης:" in r[1]]


def test_mia_plaka_opos_prin(tmp_path: Path) -> None:
    d = _dedomena(tmp_path)
    assert d["balc"] == [0.0, -150.0, 400.0, -25.0]
    assert Polygon(d["balc_p"]).equals(box(*d["balc"])) and len(d["balc_p"]) == 4
    assert _emvadon(d).endswith("εξώστης 5,00 τ.μ.")
    assert d["parapets"] == [[0.0, -150.0, 400.0, -145.0]]
    assert _exostis_res(d) == []


def test_dyo_plakes_se_g(tmp_path: Path) -> None:
    """Ένα πολύγωνο έξι κορυφών, όχι το κουτί του· εμβαδόν και κιγκλιδώματα από όλο το σχήμα."""
    d = _dedomena(tmp_path, SKELOS, kagkela=((6.95, -0.75, 7, -0.25),))
    g = Polygon(d["balc_p"])
    assert len(d["balc_p"]) == 6
    assert g.equals(box(0, -150, 400, -25).union(box(400, -75, 700, -25)))
    assert d["balc"] == [0.0, -150.0, 400.0, -25.0]  # η σελίδα συνεχίζει να διαβάζει ορθογώνιο
    assert _emvadon(d).endswith("εξώστης 6,50 τ.μ.")
    assert [695.0, -75.0, 700.0, -25.0] in d["parapets"]
    assert _exostis_res(d) == []


def test_dyo_plakes_pou_den_akoumpoun(tmp_path: Path) -> None:
    d = _dedomena(tmp_path, (5, -0.75, 7, -0.25))
    assert Polygon(d["balc_p"]).equals(box(0, -150, 400, -25))
    assert _emvadon(d).endswith("εξώστης 5,00 τ.μ.")
    (res,) = _exostis_res(d)
    assert "δεν ακουμπούν" in res and "1,00 τ.μ." in res


@pytest.mark.parametrize("x0", [8.0, 8.125, 8.25])
def test_plaka_geitona_pou_akoumpa(tmp_path: Path, x0: float) -> None:
    """Οι δύο εξώστες συνέχονται, όμως καθένας μένει στο ακίνητό του, και όταν του γείτονα είναι μεγαλύτερος."""
    plakes = ((4, -1.5, x0, -0.25), (x0, -1.75, 14, -0.25))
    d = _dedomena(tmp_path, *plakes)
    assert Polygon(d["balc_p"]).equals(box(0, -150, round(x0 * 100, 1), -25))
    assert _exostis_res(d) == []
    g = _dedomena(tmp_path, *plakes, kod=GEITONAS)
    assert Polygon(g["balc_p"]).equals(box(round(x0 * 100, 1), -175, 1400, -25))


def test_mono_plaka_geitona(tmp_path: Path) -> None:
    """Ο γείτονας δεν έχει δική του πλάκα: δεν παίρνει τη διπλανή, και το πεδίο λείπει."""
    d = _dedomena(tmp_path, (4, -1.5, 8.25, -0.25), kod=GEITONAS)
    assert "balc_p" not in d and d["balc"] == [0.0, 0.0, 0.0, 0.0]
    assert "καμία πλάκα" in _exostis_res(d)[0]


def test_koini_plaka_menei_kai_sta_dyo() -> None:
    """Και όταν το ένα ακίνητο έχει μικρό μέρος της πρόσοψης (εδώ 1,55 από τα 14 μ.)."""
    a, b = box(0, 0, 8, 6), box(8.25, 0, 24, 6)
    for koini in (box(4, -1.5, 12, 0), box(7, -1.5, 21, 0)):
        for diko, alla in ((a, b), (b, a)):
            assert plakes_akinitou([koini], diko, alla, 0.3, 0.25, 1.0) == [koini]


@pytest.mark.parametrize(("plevra", "grafetai"), [(0.2, False), (0.4, True)])
def test_trypa_stin_plaka(tmp_path: Path, plevra: float, grafetai: bool) -> None:
    """Πέρασμα υδρορροής δεν αναφέρεται· μεγάλη τρύπα αναφέρεται, γιατί η σελίδα δεν τη δείχνει."""
    a, b = 5.0, 5.0 + plevra
    gyro: list[Orth] = [(4, -1.5, a, -0.25), (b, -1.5, 7, -0.25), (a, -1.5, b, -1.0), (a, -1.0 + plevra, b, -0.25)]
    res = _exostis_res(_dedomena(tmp_path, gyro))
    assert any("τρύπα" in r for r in res) is grafetai


@pytest.mark.parametrize(("armos", "anoxi", "ena"), [(0.015, 0.02, True), (0.03, 0.02, False), (0.03, 0.05, True)])
def test_anoxi_epafis(armos: float, anoxi: float, ena: bool) -> None:
    kyrio, xorista = enosi_plakon([box(0, 0, 4, 1), box(4 + armos, 0, 6, 1)], anoxi, 0.3)
    assert (xorista == []) is ena
    assert kyrio.area == pytest.approx(6.0 if ena else 4.0)


@pytest.mark.parametrize("e", [0.0, 0.005, 0.01, 0.05])
def test_epafi_mono_se_gonia_den_enonei(e: float) -> None:
    """Ούτε όταν οι πλάκες επικαλύπτονται λίγα χιλιοστά στη γωνία."""
    kyrio, xorista = enosi_plakon([box(0, 0, 4, 1), box(4 - e, 1 - e, 6, 2)], 0.02, 0.3)
    assert kyrio.area == pytest.approx(4.0) and len(xorista) == 1


@pytest.mark.parametrize(("mikos", "ena"), [(0.29, False), (0.31, True)])
@pytest.mark.parametrize("armos", [-0.005, 0.0, 0.015])
def test_elaxisto_mikos_epafis(mikos: float, ena: bool, armos: float) -> None:
    """Το μήκος μετρά το ίδιο με επικάλυψη, κοινή πλευρά ή αρμό."""
    _, xorista = enosi_plakon([box(0, 0, 4, 1), box(4 - mikos, 1 + armos, 6, 2)], 0.02, 0.3)
    assert (xorista == []) is ena


def test_kyrio_kommati_exei_ti_megalyteri_plaka() -> None:
    """Δύο μικρές ενωμένες πλάκες έχουν μεγαλύτερο εμβαδόν, όμως ο εξώστης είναι η μεγαλύτερη πλάκα."""
    plakes = [box(10, 0, 13, 1), box(0, 0, 4, 1), box(13, 0, 16, 1)]
    for seira in (plakes, plakes[::-1]):
        kyrio, xorista = enosi_plakon(seira, 0.02, 0.3)
        assert kyrio.equals(box(0, 0, 4, 1))
        assert [q.area for q in xorista] == [pytest.approx(6.0)]


def test_enosi_mesa_apo_triti_plaka() -> None:
    """Η πλάκα που ενώνει δύο άλλες μπορεί να έρθει τελευταία."""
    kyrio, xorista = enosi_plakon([box(0, 0, 1, 1), box(2, 0, 3, 1), box(1, 0, 2, 1)], 0.02, 0.3)
    assert kyrio.equals(box(0, 0, 3, 1)) and xorista == []


@pytest.mark.parametrize("y1", [-0.1, 0.0, 2.0])
def test_plaka_kato_apo_domatio(tmp_path: Path, y1: float) -> None:
    """Η πλάκα συνεχίζει κάτω από τον τοίχο ή το δωμάτιο: ο εξώστης τελειώνει στην εξωτερική όψη του τοίχου."""
    d = _dedomena(tmp_path, (0, -0.25, 4, y1))
    assert Polygon(d["balc_p"]).equals(box(0, -150, 400, -25))
    assert _emvadon(d).endswith("εξώστης 5,00 τ.μ.")
    assert d["balc"] == [0.0, -150.0, 400.0, -25.0]
    assert _exostis_res(d) == []


def test_mia_plaka_pou_synexizei_mesa(tmp_path: Path) -> None:
    """Η ίδια πλάκα εξώστη περνά μέσα στο ακίνητο: μετρά μόνο το έξω μέρος της."""
    d = _dedomena(tmp_path, (4, -1.5, 7, 3))
    assert Polygon(d["balc_p"]).equals(box(0, -150, 700, -25))
    assert _emvadon(d).endswith("εξώστης 8,75 τ.μ.")


def test_plaka_kato_apo_to_anoigma(tmp_path: Path) -> None:
    """Στην μπαλκονόπορτα ο τοίχος λείπει από την τομή· το πρέκι κλείνει το πάχος του και εκεί."""
    m = _montelo()
    m.f.remove(next(w for w in m.f.by_type("IfcWall") if w.Name == "ΕΞΩΤ_ΝΟΤΙΟΣ"))
    for x0, x1 in ((0, 2), (3, 8)):
        m.stoixeio("IfcWall", "ΕΞΩΤ_ΝΟΤΙΟΣ", "02", [(x0, -0.25, Z, x1, 0, Z + 3)])
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_2_10", "02", [(0, -0.25, Z - 0.2, 4, 1, Z)])
    arxeio = m.grapse(tmp_path / "synthetiko.ifc")
    par = parametroi(ALLAGES)
    d = meleti_akinitou(diavase(ifcopenshell.open(str(arxeio)), par, nimata=1), AK, par).dedomena
    assert Polygon(d["balc_p"]).equals(box(0, -150, 400, -25))


def test_kleistos_xoros_os_tin_eksoteriki_opsi() -> None:
    """Ο τοίχος της όψης μπαίνει, και πάνω από το άνοιγμα με το πρέκι· το στηθαίο του εξώστη όχι."""
    xoroi = box(0, 0, 8, 6)
    toixoi = [box(0, -0.25, 2, 0), box(3, -0.25, 8, 0), box(2, -0.25, 3, 0), box(0, -1.5, 0.1, -0.25)]
    kleisto = kleistos_xoros(xoroi, toixoi, 0.3, 0.005)
    assert kleisto.equals(box(0, -0.25, 8, 6))
    (q,) = plakes_ektos([box(0, -1.5, 4, 1)], kleisto, 0.05)
    assert q.equals(box(0, -1.5, 4, -0.25))


@pytest.mark.parametrize(("vathos", "plithos"), [(0.01, 0), (0.02, 1)])
def test_thrausma_kato_apo_to_orio(vathos: float, plithos: int) -> None:
    assert len(plakes_ektos([box(0, -vathos, 4, 2)], box(0, 0, 8, 6), 0.05)) == plithos


def test_ekswteriki_monada_sto_deytero_skelos() -> None:
    """Στο πρώτο σκέλος ο τοίχος δεν φτάνει για τη μονάδα· χωρά μόνο στο δεύτερο, που το ``balc`` δεν το έχει."""
    balc = [0.0, -170.0, 60.0, -20.0]
    d = _spiti(parapets=[[0, -170, 600, -165]])
    assert ex.vres_thesi(d, balc, [AC], DI)[0] is None
    thesi, logos, _ = ex.vres_thesi(d | {"balc_p": _o(0, -170, 600, -20)}, balc, [AC], DI)
    assert thesi is not None, logos
    assert thesi.monada[2] > 60


def test_ekswteriki_monada_oxi_stin_esoteriki_gonia() -> None:
    """Σε εξώστη Γ η μονάδα μένει μέσα στο πολύγωνο, ποτέ στο κομμάτι που θα σκέπαζε το κουτί του."""
    g = [[0, -320], [600, -320], [600, -170], [150, -170], [150, -20], [0, -20]]
    d = _spiti(parapets=[], walls=_toixos((0, -20, 600, 0))) | {"balc_p": g}
    thesi, logos, _ = ex.vres_thesi(d, [0.0, -320.0, 600.0, -170.0], [AC], DI)
    assert thesi is not None, logos
    assert Polygon(g).buffer(0.1).contains(box(*thesi.monada))
