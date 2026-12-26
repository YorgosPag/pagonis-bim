"""ΠΡΟΣΒ-01 (ADR-0008): έλεγχος πρόσβασης δωματίων, μόνο συνθετικά δεδομένα."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from ezdxf.filemanagement import new as neo_dxf
from shapely.geometry import LineString, box

from pagonis_bim.cli import main
from pagonis_bim.domatia import ARXEIO_MD, ektelese
from pagonis_bim.domatia import perioxes as pe
from pagonis_bim.domatia import prosvasi as pr
from pagonis_bim.domatia.onomata import PIGI_PROTASI, protasi, syndese
from pagonis_bim.domatia.perasmata import ParametroiPerasmaton
from test_domatia import _xoros
from test_symfiliosi import Mont, _perimetros


def _d(x0: float, x1: float, onoma: str, akinito: str | None = "Α1", y0: float = 0.0, y1: float = 4.0) -> pe.Domatio:
    return pe.Domatio("01", box(x0, y0, x1, y1), [onoma], akinito, f"{akinito}-{onoma}")


def _porta(x: float, y: float = 2.0) -> Any:
    return box(x - 0.1, y - 0.45, x + 0.1, y + 0.45)


@dataclass
class _Grammi:
    orofos: str
    domatia: list[pe.Domatio] = field(default_factory=list)
    geom: Any = field(default_factory=lambda: LineString([(9.1, 1.0), (9.1, 3.0)]))


def _ev(ds: list[pe.Domatio], portes: dict[str, list[Any]], *a: Any, **kw: Any) -> list[pr.EyrimaProsvasis]:
    return pr.elegxe(ds, portes, *a, **kw).eyrimata


def _katastaseis(ds: list[pe.Domatio], portes: dict[str, list[Any]], **kw: Any) -> list[str]:
    return [k.katastasi for k in pr.elegxe(ds, portes, **kw).katastaseis]


def _titlos(ds: list[pe.Domatio], portes: dict[str, list[Any]], anelegkta: tuple[str, ...] = (), **kw: Any) -> str:
    return "\n".join(pr.keimeno_synopsis(pr.synopsi(pr.elegxe(ds, portes, **kw), list(anelegkta))))


def _protasi(x0: float, x1: float, onoma: str, akinito: str | None = "Α1", orofos: str = "01") -> pe.Domatio:
    """Χώρος χωρίς ετικέτα σχεδίου, με προτεινόμενο όνομα."""
    d = pe.Domatio(orofos, box(x0, 0, x1, 4), [], akinito, f"{akinito}-{onoma}")
    d.protasi, d.pigi = onoma, PIGI_PROTASI
    return d


def _diamerisma() -> list[pe.Domatio]:
    # κοινόχρηστο | διάδρομος | υπνοδωμάτιο | λουτρό   (τοίχοι 0,2 μ.)
    return [
        _d(0.0, 3.0, "ΚΛΙΜΑΚΟΣΤΑΣΙΟ", None),
        _d(3.2, 5.0, "ΔΙΑΔΡΟΜΟΣ"),
        _d(5.2, 9.0, "ΥΠΝΟΔΩΜΑΤΙΟ"),
        _d(9.2, 11.0, "ΛΟΥΤΡΟ"),
    ]


def test_domatio_xoris_porta_einai_sygkrousi() -> None:
    ds = _diamerisma()
    ev = _ev(ds, {"01": [_porta(3.1), _porta(5.1)]})
    assert [(e.onoma, e.vathmos) for e in ev] == [("ΛΟΥΤΡΟ", pr.SYGKROUSI)]
    assert "καμία πόρτα" in ev[0].aitia


def test_me_porta_katharo() -> None:
    assert _ev(_diamerisma(), {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}) == []


def test_anoixto_perasma_metraei_san_prosvasi() -> None:
    ds = _diamerisma()
    assert _ev(ds, {"01": [_porta(3.1), _porta(5.1)]}, [_Grammi("01", [ds[2], ds[3]])]) == []


def test_den_ftanetai_apo_tin_eisodo() -> None:
    # υπνοδωμάτιο και λουτρό συνδέονται μεταξύ τους, αλλά όχι με τον διάδρομο της εισόδου
    ds = _diamerisma()
    ev = _ev(ds, {"01": [_porta(3.1), _porta(9.1)]})
    assert {(e.onoma, e.vathmos) for e in ev} == {("ΥΠΝΟΔΩΜΑΤΙΟ", pr.SYGKROUSI), ("ΛΟΥΤΡΟ", pr.SYGKROUSI)}
    assert all("είσοδο" in e.aitia for e in ev)


def test_ypnodomatio_sto_saloni_me_diadromo_einai_prosoxi() -> None:
    ds = [
        _d(0.0, 3.0, "ΚΛΙΜΑΚΟΣΤΑΣΙΟ", None),
        _d(3.2, 5.0, "ΔΙΑΔΡΟΜΟΣ"),
        _d(5.2, 9.0, "ΣΑΛΟΝΙ"),
        _d(9.2, 12.0, "ΥΠΝΟΔΩΜΑΤΙΟ"),
    ]
    ev = _ev(ds, {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]})
    assert [(e.onoma, e.vathmos) for e in ev] == [("ΥΠΝΟΔΩΜΑΤΙΟ", pr.PROSOXI)]


def test_freatio_kai_koinoxrista_den_elegxontai() -> None:
    ds = [*_diamerisma(), _d(11.2, 12.0, "ΦΡΕΑΤΙΟ"), _d(20.0, 22.0, "ΔΙΑΔΡΟΜΟΣ", None)]
    assert _ev(ds, {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}) == []


# ------------------------------------------------------------------ 1. είσοδος = μόνο προς κοινόχρηστο


def test_mpalkonoporta_den_einai_eisodos() -> None:
    """Υπνοδωμάτιο μόνο με μπαλκονόπορτα (και με εξώστη ως χώρο): σύγκρουση, όχι «είσοδος»."""
    ds = _diamerisma()
    portes = [_porta(3.1), _porta(11.1)]  # η δεύτερη από το λουτρό προς τα έξω
    ev = _ev(ds, {"01": portes})
    assert {(e.onoma, e.vathmos) for e in ev} == {("ΥΠΝΟΔΩΜΑΤΙΟ", pr.SYGKROUSI), ("ΛΟΥΤΡΟ", pr.SYGKROUSI)}
    for akinito in (None, "Α1"):
        ev = _ev([*ds, _d(11.2, 13.0, "Εξώστης", akinito)], {"01": portes})
        assert ("ΛΟΥΤΡΟ", pr.SYGKROUSI) in {(e.onoma, e.vathmos) for e in ev}


def test_diadromi_mono_meso_exosti_den_metra() -> None:
    # διάδρομος | εξώστης | υπνοδωμάτιο: στο υπνοδωμάτιο πας μόνο από τον εξώστη
    ds = [
        _d(0.0, 3.0, "ΚΛΙΜΑΚΟΣΤΑΣΙΟ", None),
        _d(3.2, 5.0, "ΔΙΑΔΡΟΜΟΣ"),
        _d(5.2, 6.5, "ΗΜΙΥΠΑΙΘΡΙΟΣ"),
        _d(6.7, 9.0, "ΥΠΝΟΔΩΜΑΤΙΟ"),
        _d(9.2, 11.0, "ΛΟΥΤΡΟ"),
    ]
    ev = _ev(ds, {"01": [_porta(3.1), _porta(5.1), _porta(6.6), _porta(9.1)]})
    assert {(e.onoma, e.vathmos) for e in ev} == {("ΥΠΝΟΔΩΜΑΤΙΟ", pr.SYGKROUSI), ("ΛΟΥΤΡΟ", pr.SYGKROUSI)}


def test_porta_se_allo_diamerisma_den_einai_eisodos() -> None:
    ds = _diamerisma()
    ds[0] = _d(0.0, 3.0, "ΣΑΛΟΝΙ", "Α2")
    ev = _ev(ds, {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]})
    assert {(e.akinito, e.vathmos) for e in ev if "είσοδος άγνωστη" in e.aitia} == {
        ("Α1", pr.XORIS_ELEGXO),
        ("Α2", pr.XORIS_ELEGXO),
    }


def test_mpalkonoporta_den_kanei_xol() -> None:
    """Μικρός χώρος με μία εσωτερική πόρτα και μία μπαλκονόπορτα οδηγεί σε έναν χώρο, όχι σε δύο."""
    for exostis in ([], [pe.Domatio("01", box(-2, 0, -0.2, 2), ["ΕΞΩΣΤΗΣ"], None)]):
        x = pe.Domatio("01", box(0, 0, 1, 1.8), [], "Α1")
        s = pe.Domatio("01", box(1.2, 0, 5, 4), ["ΣΑΛΟΝΙ"], "Α1")
        ola = [x, s, *exostis]
        syndese(ola, [_porta(1.1, 0.9), _porta(-0.1, 0.9)])
        assert (x.portes, x.syndeseis) == (2, 1)
        assert protasi(x, ola)[0] not in ("Χωλ", "Φρεάτιο")


# ------------------------------------------------------------------ 2. η πόρτα συνδέει τις δύο πλευρές της


def test_loutro_dipla_se_kseni_porta_den_exei_prosvasi() -> None:
    """Η γωνία του λουτρού απέχει κάτω από 0,35 μ. από την πόρτα του υπνοδωματίου: δεν είναι δική του πόρτα."""
    ds = [
        _d(0.0, 3.0, "ΚΛΙΜΑΚΟΣΤΑΣΙΟ", None),
        _d(3.2, 5.0, "ΔΙΑΔΡΟΜΟΣ"),
        _d(5.2, 9.0, "ΥΠΝΟΔΩΜΑΤΙΟ", y1=2.0),
        _d(5.2, 9.0, "ΛΟΥΤΡΟ", y0=2.1),
    ]
    porta = _porta(5.1, 1.5)  # y 1,05 … 1,95
    assert ds[3].poly.distance(porta) < 0.35
    ev = _ev(ds, {"01": [_porta(3.1), porta]})
    assert [(e.onoma, e.vathmos) for e in ev] == [("ΛΟΥΤΡΟ", pr.SYGKROUSI)]


def _gonia() -> tuple[pe.Domatio, list[pe.Domatio], list[Any]]:
    """Φρεάτιο 1 τ.μ. χωρίς πόρτα, δίπλα στις πόρτες τριών άλλων χώρων."""
    f = pe.Domatio("01", box(0, 0, 1, 1), [], "Α1")
    a = pe.Domatio("01", box(-3, 1.2, 1, 4), ["ΥΠΝΟΔΩΜΑΤΙΟ"], "Α1")
    b = pe.Domatio("01", box(1.2, 1.2, 4, 4), ["ΣΑΛΟΝΙ"], "Α1")
    c = pe.Domatio("01", box(1.2, -3, 4, 1), ["ΛΟΥΤΡΟ"], "Α1")
    portes = [box(1.0, 1.25, 1.2, 2.05), box(1.25, 1.0, 2.05, 1.2)]
    return f, [f, a, b, c], portes


def test_freatio_se_gonia_trion_xoron_menei_freatio() -> None:
    f, ola, portes = _gonia()
    assert all(f.poly.distance(p) < 0.35 for p in portes)
    syndese(ola, portes)
    assert (f.portes, f.syndeseis) == (0, 0)
    assert protasi(f, ola)[0] == "Φρεάτιο"
    assert [d.syndeseis for d in ola[1:]] == [1, 2, 1]


def test_elaxisti_epikalypsi_einai_parametros() -> None:
    # η πόρτα «βλέπει» το υπνοδωμάτιο κατά 60 % του πλάτους της
    ds = [_d(0, 3, "ΚΛΙΜΑΚΟΣΤΑΣΙΟ", None), _d(3.2, 5, "ΔΙΑΔΡΟΜΟΣ"), _d(5.2, 9, "ΥΠΝΟΔΩΜΑΤΙΟ", y0=1.91)]
    portes = {"01": [_porta(3.1), _porta(5.1)]}
    assert _ev(ds, portes) == []
    ev = _ev(ds, portes, par=ParametroiPerasmaton(elax_epikalypsi=0.8))
    assert [(e.onoma, e.vathmos) for e in ev] == [("ΥΠΝΟΔΩΜΑΤΙΟ", pr.SYGKROUSI)]
    with pytest.raises(ValueError, match="επικάλυψη"):
        ParametroiPerasmaton(elax_epikalypsi=0.0)


def test_asafis_porta_den_ginetai_oute_katharo_oute_sygkrousi() -> None:
    """Τετράγωνο περίβλημα (ανοιχτό φύλλο): δεν ξέρουμε ποιες πλευρές συνδέει."""
    ds = _diamerisma()
    ev = _ev(ds, {"01": [_porta(3.1), _porta(5.1), box(9.0, 1.5, 9.9, 2.4)]})
    assert [(e.onoma, e.vathmos) for e in ev] == [("ΛΟΥΤΡΟ", pr.XORIS_ELEGXO)]
    assert "ασαφ" in ev[0].aitia


def test_syntheto_koufoma_me_polles_portes() -> None:
    """Ένα IfcDoor με όλες τις πόρτες του ορόφου: κάθε κομμάτι είναι χωριστή πόρτα."""
    assert _ev(_diamerisma(), {"01": [_porta(3.1).union(_porta(5.1)).union(_porta(9.1))]}) == []


# ------------------------------------------------------------------ 3. ό,τι δεν ελέγχθηκε γράφεται


def test_agnosti_eisodos_einai_rito_eyrima() -> None:
    ds = _diamerisma()[1:]
    portes = {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}
    ev = _ev(ds, portes)
    assert [(e.akinito, e.vathmos) for e in ev] == [("Α1", pr.XORIS_ELEGXO)]
    assert "είσοδος άγνωστη" in ev[0].aitia and "δεν ελέγχθηκε η διαδρομή" in ev[0].aitia
    assert "Όλα φτάνονται" not in _titlos(ds, portes)


def test_eisodos_pros_xoro_xoris_etiketa_thelei_epivevaiosi() -> None:
    ds = _diamerisma()
    ds[0].etiketes, ds[0].protasi, ds[0].pigi = [], "Κοινόχρηστος χώρος", PIGI_PROTASI
    ev = _ev(ds, {"01": [_porta(3.1), _porta(5.1)]})
    assert [(e.onoma, e.vathmos) for e in ev] == [
        ("", pr.XORIS_ELEGXO),
        ("Κοινόχρηστος χώρος", pr.XORIS_ELEGXO),
        ("ΛΟΥΤΡΟ", pr.SYGKROUSI),
    ]
    assert "χωρίς ετικέτα" in ev[0].aitia


def test_mezoneta_einai_rito_eyrima() -> None:
    ds = [*_diamerisma(), pe.Domatio("02", box(3.2, 0, 9, 4), ["ΣΑΛΟΝΙ"], "Α1", "Α1-09")]
    portes = {"01": [_porta(3.1), _porta(5.1), _porta(9.1)], "02": []}
    ev = _ev(ds, portes)
    assert ("Α1", pr.XORIS_ELEGXO) in {(e.akinito, e.vathmos) for e in ev if "όροφοι" in e.aitia}
    assert "Όλα φτάνονται" not in _titlos(ds, portes)


def test_ola_ftanontai_mono_otan_elegxthikan_ola() -> None:
    ds = _diamerisma()
    portes = {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}
    assert _ev(ds, portes) == [] and "Όλα φτάνονται" in _titlos(ds, portes)
    k = _titlos(ds, portes, ("όροφος 02: χωρίς κάτοψη",))
    assert "Όλα φτάνονται" not in k and "όροφος 02" in k
    assert "Όλα φτάνονται" not in _titlos(ds[:1], {})  # κανένα ακίνητο


def test_amfivoli_eisodos_den_kryvetai_piso_apo_sosti() -> None:
    """Διάδρομος με σωστή είσοδο· υπνοδωμάτιο που ανοίγει μόνο σε χώρο χωρίς ετικέτα εκτός ακινήτου."""
    ds = [*_diamerisma()[:2], _d(5.2, 9.0, "ΥΠΝΟΔΩΜΑΤΙΟ"), _protasi(9.2, 12.0, "Κοινόχρηστος χώρος", None)]
    portes = {"01": [_porta(3.1), _porta(9.1)]}
    ev = _ev(ds, portes)
    assert any(e.vathmos == pr.XORIS_ELEGXO and "ΥΠΝΟΔΩΜΑΤΙΟ" in e.aitia and "χωρίς ετικέτα" in e.aitia for e in ev)
    assert "Όλα φτάνονται" not in _titlos(ds, portes)
    assert _katastaseis(ds, portes) == [pr.EXAIREITAI, pr.FTANETAI, pr.ANELEGKTOS, pr.ANELEGKTOS]


def test_protinomeno_freatio_den_exaireitai() -> None:
    portes = {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}
    ds = [*_diamerisma(), _protasi(11.2, 11.6, "Φρεάτιο")]
    assert [(e.onoma, e.vathmos) for e in _ev(ds, portes)] == [("Φρεάτιο", pr.XORIS_ELEGXO)]
    assert "Όλα φτάνονται" not in _titlos(ds, portes)
    # με ετικέτα σχεδίου εξαιρείται· με δεύτερη ετικέτα («ΛΟΥΤΡΟ») όχι
    assert "Όλα φτάνονται" in _titlos([*_diamerisma(), _d(11.2, 11.6, "ΦΡΕΑΤΙΟ")], portes)
    diplo = _d(11.2, 14.0, "ΦΡΕΑΤΙΟ")
    diplo.etiketes.append("ΛΟΥΤΡΟ")
    assert "Όλα φτάνονται" not in _titlos([*_diamerisma(), diplo], portes)


def test_xoros_ektos_akinitou_den_xanetai() -> None:
    portes = {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}
    for onoma in ("ΣΑΛΟΝΙ", "ΚΟΥΖΙΝΑ", "ΑΠΟΘΗΚΗ", "ΥΠΝΟΔΩΜΑΤΙΟ", "ΚΟΙΝΟΧΡΗΣΤΟ WC"):
        ds = [*_diamerisma(), _d(20.0, 23.0, onoma, None)]
        assert [(e.onoma, e.vathmos) for e in _ev(ds, portes)] == [(onoma, pr.XORIS_ELEGXO)]
        assert "Όλα φτάνονται" not in _titlos(ds, portes)


def test_akinito_mono_me_protinomeno_freatio_den_xanetai() -> None:
    portes = {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}
    ds = [*_diamerisma(), _protasi(20.0, 20.4, "Φρεάτιο", "Α2")]
    assert [(e.akinito, e.vathmos) for e in _ev(ds, portes)] == [("Α2", pr.XORIS_ELEGXO)]
    assert "Όλα φτάνονται" not in _titlos(ds, portes)


def test_mezoneta_me_mono_skala_ston_allo_orofo() -> None:
    portes = {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}
    skala = pe.Domatio("02", box(3.2, 0, 5, 4), ["ΚΛΙΜΑΚΟΣΤΑΣΙΟ"], "Α1", "Α1-08")
    ds = [*_diamerisma(), skala, _protasi(5.2, 5.6, "Φρεάτιο", orofos="02")]
    assert any("όροφοι" in e.aitia for e in _ev(ds, portes))
    assert "Όλα φτάνονται" not in _titlos(ds, portes)


def test_klimakostasio_allou_akinitou_den_einai_eisodos() -> None:
    ds = _diamerisma()
    ds[0].akinito = "Α2"
    portes = {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}
    assert any(e.akinito == "Α1" and "είσοδος άγνωστη" in e.aitia for e in _ev(ds, portes))
    assert "Όλα φτάνονται" not in _titlos(ds, portes)


def test_kathe_xoros_exei_akrivos_mia_katastasi() -> None:
    """Κανένας χώρος δεν μένει χωρίς κατάσταση, όποιο όνομα, ακίνητο, όροφος ή πόρτα κι αν έχει."""
    onomata = ("ΣΑΛΟΝΙ", "ΛΟΥΤΡΟ", "ΦΡΕΑΤΙΟ", "ΕΞΩΣΤΗΣ", "ΚΛΙΜΑΚΟΣΤΑΣΙΟ", "ΔΙΑΔΡΟΜΟΣ", "ΑΠΟΘΗΚΗ", "ΑΣΧΕΤΟ")
    protaseis = ("Φρεάτιο", "Κοινόχρηστος χώρος", "Χωλ")
    portes = [_porta(3.0 * i + 2.9) for i in range(0, 21, 2)] + [box(6.0, 1.0, 7.0, 2.0)]
    for akinita in ((None, "Α1"), ("Α1", "Α1", "Α2"), ("Α1", None, "Α2", "Α3")):
        ds: list[pe.Domatio] = []
        for orofos in ("01", "02"):
            for n in range(2 * (len(onomata) + len(protaseis))):
                k = n % (len(onomata) + len(protaseis))
                x0, akinito = 3.0 * n, akinita[n % len(akinita)]
                if k < len(onomata):
                    d = _d(x0, x0 + 2.8, onomata[k], akinito)
                    d.orofos = orofos
                else:
                    d = _protasi(x0, x0 + 2.8, protaseis[k - len(onomata)], akinito, orofos)
                ds.append(d)
        ap = pr.elegxe(ds, {"01": portes, "02": portes[::2]})
        assert [k.domatio for k in ap.katastaseis] == ds
        assert {k.katastasi for k in ap.katastaseis} <= set(pr.KATASTASEIS)
        assert all(k.aitia for k in ap.katastaseis if k.katastasi != pr.FTANETAI)
        # ό,τι δεν φτάνεται ή δεν ελέγχθηκε φαίνεται στα ευρήματα του ακινήτου του
        me_eyrima = {e.akinito for e in ap.eyrimata}
        assert all(
            (k.domatio.akinito or "") in me_eyrima
            for k in ap.katastaseis
            if k.katastasi in (pr.DEN_FTANETAI, pr.ANELEGKTOS)
        )
        s = pr.synopsi(ap, [])
        assert sum(s["katastaseis"].values()) == len(ds) and s["ola_ftanontai"] is False


# ------------------------------------------------------------------ 4. ονόματα χωρίς τόνους


def test_onomata_xoris_tonous() -> None:
    ds = [
        _d(0.0, 3.0, "Κλιμακοστάσιο", None),
        _d(3.2, 5.0, "Διάδρομος"),
        _d(5.2, 9.0, "Σαλόνι"),
        _d(9.2, 12.0, "Υπνοδωμάτιο"),
        _d(12.2, 14.0, "Μπάνιο"),
        _d(14.2, 15.0, "Φρεάτιο"),
    ]
    ev = _ev(ds, {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]})
    assert {(e.onoma, e.vathmos) for e in ev} == {("Υπνοδωμάτιο", pr.PROSOXI), ("Μπάνιο", pr.SYGKROUSI)}


# ------------------------------------------------------------------ 5. άνοιγμα χωρίς κούφωμα


def test_anoigma_xoris_koufoma_einai_perasma_me_simeiosi() -> None:
    ds = _diamerisma()
    portes = {"01": [_porta(3.1), _porta(5.1)]}
    # δύο γέφυρες για το ίδιο άνοιγμα (μία από κάθε άκρο τοίχου) → μία σημείωση
    ev = _ev(ds, portes, anoigmata={"01": [_porta(9.1), _porta(9.1)]})
    assert [(e.vathmos, e.onoma) for e in ev] == [(pr.SIMEIOSI, "ΥΠΝΟΔΩΜΑΤΙΟ")]
    assert "άνοιγμα χωρίς πόρτα στο μοντέλο" in ev[0].aitia and "ΛΟΥΤΡΟ" in ev[0].aitia
    assert "Όλα φτάνονται" in _titlos(ds, portes, anoigmata={"01": [_porta(9.1)]})
    # χαραμάδα 0,20 μ. ανάμεσα σε τοίχους δεν είναι πέρασμα
    ev = _ev(ds, portes, anoigmata={"01": [box(9.0, 2.0, 9.2, 2.2)]})
    assert [(e.onoma, e.vathmos) for e in ev] == [("ΛΟΥΤΡΟ", pr.SYGKROUSI)]


def test_anoigma_me_podia_den_einai_perasma() -> None:
    """Ποδιά κάτω από το άνοιγμα (στερεό χαμηλά): δεν περνάς. Ίδιο και για γραμμή διαχωρισμού."""
    ds = _diamerisma()
    portes = {"01": [_porta(3.1), _porta(5.1)]}
    podia = {"01": box(9.05, 0, 9.15, 4)}  # λεπτότερη από τον τοίχο
    for kw in ({"anoigmata": {"01": [_porta(9.1)]}}, {"grammes": [_Grammi("01", [ds[2], ds[3]])]}):
        assert not any(e.vathmos == pr.SYGKROUSI for e in _ev(ds, portes, **kw))
        ev = _ev(ds, portes, xamila=podia, **kw)
        assert [(e.onoma, e.vathmos) for e in ev] == [("ΛΟΥΤΡΟ", pr.SYGKROUSI)]


def test_porta_misi_misi_einai_asafis() -> None:
    """Πόρτα ακριβώς μπροστά στο όριο δύο χώρων: δεν διαλέγεται κανένας σιωπηλά."""
    ds = [
        _d(0.0, 3.0, "ΚΛΙΜΑΚΟΣΤΑΣΙΟ", None),
        _d(3.2, 5.0, "ΔΙΑΔΡΟΜΟΣ"),
        _d(5.2, 9.0, "ΥΠΝΟΔΩΜΑΤΙΟ", y1=2.0),
        _d(5.2, 9.0, "ΛΟΥΤΡΟ", y0=2.0),
    ]
    ev = _ev(ds, {"01": [_porta(3.1), _porta(5.1, 2.0)]})
    assert {(e.onoma, e.vathmos) for e in ev} == {("ΥΠΝΟΔΩΜΑΤΙΟ", pr.XORIS_ELEGXO), ("ΛΟΥΤΡΟ", pr.XORIS_ELEGXO)}


def test_anoigmata_metroun_kai_sto_onoma() -> None:
    x = pe.Domatio("01", box(0, 0, 1, 1.8), [], "Α1")
    a, b = _d(1.2, 5, "ΣΑΛΟΝΙ"), _d(-4, -0.2, "ΛΟΥΤΡΟ")
    syndese([x, a, b], [_porta(1.1, 0.9)], anoigmata=[_porta(-0.1, 0.9)])
    assert (x.portes, x.anoigmata, x.syndeseis) == (1, 1, 2)
    assert protasi(x, [x, a, b])[0] == "Χωλ"


# ------------------------------------------------------------------ 7. από το IFC ως την αναφορά


def _ifc_dxf(
    tmp_path: Path, portes: list[tuple[float, ...]], kena: list[tuple[float, ...]], akinito_02: bool, podia: bool
) -> tuple[Path, Path]:
    """Κλιμακοστάσιο | διάδρομος | υπνοδωμάτιο | λουτρό, σε έναν όροφο· τοίχοι παντού εκτός από τις πόρτες και
    τα `kena` (ανοίγματα χωρίς κούφωμα). `akinito_02`: και ένα ακίνητο σε όροφο χωρίς κάτοψη."""
    m = Mont([("01", 3.0), ("02", 6.0)])
    toixoi = [*_perimetros(0, 0, 12, 4)]
    for x in (3.0, 5.0, 9.0):
        anoigma = [p for p in [*portes, *kena] if p[0] < x + 0.1 < p[2]]
        if anoigma:
            toixoi += [(x, 0.2, x + 0.2, anoigma[0][1]), (x, anoigma[0][3], x + 0.2, 3.8)]
        else:
            toixoi.append((x, 0.2, x + 0.2, 3.8))
    for i, (x0, y0, x1, y1) in enumerate(toixoi):
        m.stoixeio("IfcWall", f"T-{i}", "01", [(x0, y0, 3.0, x1, y1, 5.8)])
    for i, (x0, y0, x1, y1) in enumerate(portes):
        m.stoixeio("IfcDoor", f"P-{i}", "01", [(x0, y0, 3.0, x1, y1, 5.1)])
    _xoros(m, "Α1", "01", (3.1, 0, 3.0, 12, 4, 5.8))
    if podia:
        for i, (x0, y0, x1, y1) in enumerate(kena):
            m.stoixeio("IfcWall", f"PODIA-{i}", "01", [(x0, y0, 3.0, x1, y1, 3.9)])
    if akinito_02:
        _xoros(m, "Α2", "02", (3.1, 0, 6.0, 12, 4, 8.8))
    (tmp_path / "ifc").mkdir()
    ifc = m.grapse(tmp_path / "ifc" / "m.ifc")
    d = neo_dxf("R2018")
    for k, x in (("ΚΛΙΜΑΚΟΣΤΑΣΙΟ", 1.5), ("ΔΙΑΔΡΟΜΟΣ", 4.0), ("ΥΠΝΟΔΩΜΑΤΙΟ", 7.0), ("ΛΟΥΤΡΟ", 10.0)):
        d.modelspace().add_text(k, dxfattribs={"layer": "A-AREA-IDEN", "insert": (x, 2)})
    (tmp_path / "dxf").mkdir()
    d.saveas(tmp_path / "dxf" / "A-FP01_m.dxf")
    return ifc, tmp_path / "dxf"


def test_ektelese_apo_ifcdoor_os_tin_anafora(tmp_path: Path) -> None:
    p1, p2 = (3.05, 1.5, 3.15, 2.4), (5.05, 1.5, 5.15, 2.4)
    p3, exo = (9.05, 1.5, 9.15, 2.4), (11.85, 1.5, 11.95, 2.4)
    enotites = {}
    for onoma, portes, kena, akinito_02, podia in (
        ("xoris", [p1, p2, exo], [], False, False),
        ("me", [p1, p2, p3, exo], [], False, False),
        ("keno", [p1, p2, exo], [p3], False, False),
        ("podia", [p1, p2, exo], [p3], False, True),
        ("allos_orofos", [p1, p2, p3, exo], [], True, False),
    ):
        fakelos = tmp_path / onoma
        fakelos.mkdir()
        # η εξωτερική πόρτα είναι μέσα στον τοίχο του περιγράμματος: μόνο το IfcDoor μετρά εδώ
        ifc, dxf = _ifc_dxf(fakelos, portes, kena, akinito_02, podia)
        ap = ektelese(ifc, dxf, fakelos / "out", nimata=1)
        md = (fakelos / "out" / ARXEIO_MD).read_text(encoding="utf-8")
        enotites[onoma] = md.split("## Πρόσβαση", 1)[1].split("\n## ", 1)[0]
        assert ap.anafora["prosvasi_synopsi"]["parametroi"]["elax_epikalypsi"] == 0.5
    grammes = [g for g in enotites["xoris"].splitlines() if pr.SYGKROUSI in g and g.startswith("| 01")]
    assert len(grammes) == 1 and "ΛΟΥΤΡΟ" in grammes[0]
    assert "Όλα φτάνονται" not in enotites["xoris"]
    assert "Όλα φτάνονται" in enotites["me"] and "| 01" not in enotites["me"]
    assert "Όλα φτάνονται" in enotites["keno"] and enotites["keno"].count("άνοιγμα χωρίς πόρτα στο μοντέλο") == 1
    assert "Όλα φτάνονται" not in enotites["podia"] and "| ΛΟΥΤΡΟ | ΣΥΓΚΡΟΥΣΗ |" in enotites["podia"]
    assert "Όλα φτάνονται" not in enotites["allos_orofos"] and "ακίνητο Α2, όροφος 02" in enotites["allos_orofos"]


def test_entoli_grafei_kai_ta_anelegkta(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    portes = [(x + 0.05, 1.5, x + 0.15, 2.4) for x in (3.0, 5.0, 9.0)]
    ifc, dxf = _ifc_dxf(tmp_path, portes, [], True, False)
    assert main(["domatia", str(ifc), str(dxf), str(tmp_path / "out"), "--nimata", "1"]) == 0
    s = capsys.readouterr().out
    assert "φτάνεται 3" in s and "εξαιρείται 1" in s and "Εκτός ελέγχου: 1" in s
    assert "εκτός ελέγχου: ακίνητο Α2, όροφος 02" in s
