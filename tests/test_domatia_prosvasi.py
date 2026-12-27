"""ΠΡΟΣΒ-01 (ADR-0008): έλεγχος πρόσβασης δωματίων, μόνο συνθετικά δεδομένα."""

from __future__ import annotations

import json
import math
import random
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from ezdxf.filemanagement import new as neo_dxf
from shapely.geometry import LineString, Point, box

from pagonis_bim.cli import main
from pagonis_bim.domatia import ARXEIO_ANAFORAS, ARXEIO_MD, ektelese, exetase_prosvasi, vres_domatia
from pagonis_bim.domatia import perioxes as pe
from pagonis_bim.domatia import prosvasi as pr
from pagonis_bim.domatia import toixoi_katopsis as tk
from pagonis_bim.domatia.anagnosi import Akinito, DedomenaIfc, Orofos, diavase_ifc
from pagonis_bim.domatia.grammes_dxf import ANOXI_KAMPYLIS, GrammesDxf, Tmima, diavase_grammes
from pagonis_bim.domatia.lekseis import EXOTERIKOS, FREATIO, KOINOXRISTOS, exei_rolo
from pagonis_bim.domatia.onomata import PIGI_PROTASI, protasi, syndese
from pagonis_bim.domatia.perasmata import ParametroiPerasmaton
from pagonis_bim.symfiliosi.geometria import enosi
from test_domatia import _xoros
from test_symfiliosi import Mont, _perimetros

# για τεστ που ελέγχουν κάτι άλλο: στο `_diamerisma` το μόνο λουτρό φτάνεται μέσα από το υπνοδωμάτιο (ΠΡΟΣΟΧΗ)
XORIS_KANONA = ParametroiPerasmaton(oxi_diadromi=())


def _d(x0: float, x1: float, onoma: str, akinito: str | None = "Α1", y0: float = 0.0, y1: float = 4.0) -> pe.Domatio:
    return pe.Domatio("01", box(x0, y0, x1, y1), [onoma], akinito, f"{akinito}-{onoma}")


def _porta(x: float, y: float = 2.0) -> Any:
    return box(x - 0.1, y - 0.45, x + 0.1, y + 0.45)


@dataclass
class _Grammi:
    orofos: str
    domatia: list[pe.Domatio] = field(default_factory=list)
    geom: Any = field(default_factory=lambda: LineString([(9.1, 1.0), (9.1, 3.0)]))
    strosi: str = "A-DOOR"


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
    assert _ev(_diamerisma(), {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}, par=XORIS_KANONA) == []


def test_anoixto_perasma_metraei_san_prosvasi() -> None:
    """Γραμμή διαχωρισμού από στρώση πόρτας συνδέει, με σημείωση· από στρώση τοίχου, υαλοστασίου, ορίου εμβαδού ή
    άγνωστη δεν συνδέει ποτέ και γράφεται."""
    ds = _diamerisma()
    portes = {"01": [_porta(3.1), _porta(5.1)]}
    ev = _ev(ds, portes, [_Grammi("01", [ds[2], ds[3]])], par=XORIS_KANONA)
    assert [(e.onoma, e.vathmos) for e in ev] == [("ΥΠΝΟΔΩΜΑΤΙΟ", pr.SIMEIOSI)]
    # πάγκος ή σκαλοπάτι δίπλα σε λουτρό ή υπνοδωμάτιο: μάλλον λείπει τοίχος
    for strosi in ("A-WALL", "a-wall-intr", "A-GLAZ-SILL", "A-AREA-UNIT", "A-EQPM", "A-FLOR-STRS", ""):
        grammes = [_Grammi("01", [ds[2], ds[3]], strosi=strosi)]
        ev = _ev(ds, portes, grammes, par=XORIS_KANONA)
        assert [(e.onoma, e.vathmos) for e in ev] == [("ΛΟΥΤΡΟ", pr.SYGKROUSI), ("ΥΠΝΟΔΩΜΑΤΙΟ", pr.XORIS_ELEGXO)], (
            strosi
        )
        # και με πόρτα αλλού ο τοίχος που λείπει κόβει τον τίτλο
        ola = {"01": [*portes["01"], _porta(9.1)]}
        assert "Όλα φτάνονται" not in _titlos(ds, ola, grammes=grammes)
    # τοίχος και πόρτα πάνω στην ίδια γραμμή: κερδίζει ο τοίχος
    dyo = [_Grammi("01", [ds[2], ds[3]]), _Grammi("01", [ds[2], ds[3]], strosi="A-WALL")]
    assert ("ΛΟΥΤΡΟ", pr.SYGKROUSI) in {(e.onoma, e.vathmos) for e in _ev(ds, portes, dyo)}


def test_pagkos_anamesa_se_kouzina_kai_saloni_einai_perasma() -> None:
    ds = _diamerisma()
    ds[2].etiketes, ds[3].etiketes = ["ΣΑΛΟΝΙ"], ["ΚΟΥΖΙΝΑ"]
    grammes = [_Grammi("01", [ds[2], ds[3]], strosi="A-EQPM")]
    ev = _ev(ds, {"01": [_porta(3.1), _porta(5.1)]}, grammes)
    assert [(e.onoma, e.vathmos) for e in ev] == [("ΣΑΛΟΝΙ", pr.SIMEIOSI)]
    # τοίχος της κάτοψης ανάμεσά τους: δεν συνδέει
    grammes[0].strosi = "A-WALL"
    ev = _ev(ds, {"01": [_porta(3.1), _porta(5.1)]}, grammes)
    assert [(e.onoma, e.vathmos) for e in ev] == [("ΚΟΥΖΙΝΑ", pr.PROSOXI), ("ΣΑΛΟΝΙ", pr.XORIS_ELEGXO)]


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
    assert _ev(ds, {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}, par=XORIS_KANONA) == []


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
    assert _ev(_diamerisma(), {"01": [_porta(3.1).union(_porta(5.1)).union(_porta(9.1))]}, par=XORIS_KANONA) == []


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
    assert _ev(ds, portes, par=XORIS_KANONA) == [] and "Όλα φτάνονται" in _titlos(ds, portes)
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
    assert [(e.onoma, e.vathmos) for e in _ev(ds, portes, par=XORIS_KANONA)] == [("Φρεάτιο", pr.XORIS_ELEGXO)]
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
        assert [(e.onoma, e.vathmos) for e in _ev(ds, portes, par=XORIS_KANONA)] == [(onoma, pr.XORIS_ELEGXO)]
        assert "Όλα φτάνονται" not in _titlos(ds, portes)


def test_akinito_mono_me_protinomeno_freatio_den_xanetai() -> None:
    portes = {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}
    ds = [*_diamerisma(), _protasi(20.0, 20.4, "Φρεάτιο", "Α2")]
    assert [(e.akinito, e.vathmos) for e in _ev(ds, portes, par=XORIS_KANONA)] == [("Α2", pr.XORIS_ELEGXO)]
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
    ev = _ev(ds, portes, anoigmata={"01": [_porta(9.1), _porta(9.1)]}, par=XORIS_KANONA)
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
    m = Mont([("01", 3.0), ("02", 6.0)] if akinito_02 else [("01", 3.0)])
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
    # το μόνο λουτρό φτάνεται μέσα από το υπνοδωμάτιο
    assert "Όλα φτάνονται, με 1 προσοχή:" in enotites["me"]
    assert [g.split(" | ")[4] for g in enotites["me"].splitlines() if g.startswith("| 01")] == [pr.PROSOXI]
    assert "Όλα φτάνονται" in enotites["keno"] and enotites["keno"].count("άνοιγμα χωρίς πόρτα στο μοντέλο") == 1
    assert "Όλα φτάνονται" not in enotites["podia"] and "| ΛΟΥΤΡΟ | ΣΥΓΚΡΟΥΣΗ |" in enotites["podia"]
    assert "Όλα φτάνονται" not in enotites["allos_orofos"] and "ακίνητο Α2, όροφος 02" in enotites["allos_orofos"]


def test_entoli_grafei_kai_ta_anelegkta(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    portes = [(x + 0.05, 1.5, x + 0.15, 2.4) for x in (3.0, 5.0, 9.0)]
    ifc, dxf = _ifc_dxf(tmp_path, portes, [], True, False)
    assert main(["domatia", str(ifc), str(dxf), str(tmp_path / "out"), "--nimata", "1"]) == 0
    s = capsys.readouterr().out
    assert "φτάνεται 3" in s and "εξαιρείται 1" in s and "Εκτός ελέγχου: 2" in s
    assert "εκτός ελέγχου: όροφος 02: παραλείφθηκε, χωρίς κάτοψη DXF" in s
    assert "εκτός ελέγχου: ακίνητο Α2, όροφος 02" in s


# ------------------------------------------------------------------ 8. όλη η ετικέτα, στερεό πίσω, διαδρομή


def test_rolos_mono_apo_oli_tin_etiketa() -> None:
    nai = {
        FREATIO: ("ΦΡΕΑΤΙΟ", "Φρεάτιο αερισμού", "ΦΡΕΑΤΙΟ ΑΝΕΛΚΥΣΤΗΡΑ 2"),
        KOINOXRISTOS: ("ΚΛΙΜΑΚΟΣΤΑΣΙΟ", "Κοινόχρηστος διάδρομος Α", "ΕΙΣΟΔΟΣ ΚΤΙΡΙΟΥ", "ΚΛΙΜΑΚΟΣΤΑΣΙΟ ΤΑΡΑΤΣΑΣ"),
        EXOTERIKOS: ("ΕΞΩΣΤΗΣ", "Στεγασμένη βεράντα", "ΤΑΡΑΤΣΑ", "ΔΩΜΑ"),
    }
    for rolos, keimena in nai.items():
        assert all(exei_rolo(k, rolos) for k in keimena)
    oxi = {
        FREATIO: ("ΛΟΥΤΡΟ ΦΡΕΑΤΙΟ", "ΛΟΥΤΡΟ (ΦΡΕΑΤΙΟ)", "ΑΠΟΘΗΚΗ ΦΡΕΑΤΙΟΥ", "W.C. ΦΡΕΑΤΙΟ", "W/C ΦΡΕΑΤΙΟ", ""),
        KOINOXRISTOS: (
            "ΣΑΛΟΝΙ ΕΙΣΟΔΟΣ",
            "ΤΟΥΑΛΕΤΑ ΕΙΣΟΔΟΥ",
            "ΚΟΙΝΟΧΡΗΣΤΟ WC",
            "ΚΟΙΝΟΧΡΗΣΤΗ ΤΑΡΑΤΣΑ",
            "ΛΕΒΗΤΟΣΤΑΣΙΟ ΕΙΣΟΔΟΥ",
        ),
        EXOTERIKOS: ("ΥΠΝΟΔΩΜΑΤΙΟ ΜΕ ΕΞΩΣΤΗ", "ΛΟΥΤΡΟ ΜΠΑΛΚΟΝΙΟΥ", "ΣΑΛΟΝΙ - ΒΕΡΑΝΤΑ", "ΔΩΜΑΤΙΟ"),
    }
    for rolos, keimena in oxi.items():
        assert not any(exei_rolo(k, rolos) for k in keimena)


def test_mikti_etiketa_elegxetai_kanonika() -> None:
    portes = {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}
    for onoma in ("ΛΟΥΤΡΟ ΦΡΕΑΤΙΟ", "ΛΟΥΤΡΟ (ΦΡΕΑΤΙΟ)", "ΑΠΟΘΗΚΗ ΦΡΕΑΤΙΟΥ"):
        ds = [*_diamerisma(), _d(11.2, 14.0, onoma)]
        assert _katastaseis(ds, portes)[-1] == pr.DEN_FTANETAI and "Όλα φτάνονται" not in _titlos(ds, portes)
    for onoma in ("ΣΑΛΟΝΙ ΕΙΣΟΔΟΣ", "ΥΠΝΟΔΩΜΑΤΙΟ ΜΕ ΕΞΩΣΤΗ", "ΤΟΥΑΛΕΤΑ ΕΙΣΟΔΟΥ"):
        ds = _diamerisma()
        ds[0].etiketes = [onoma]  # στη θέση του κλιμακοστασίου: δεν είναι είσοδος
        assert set(_katastaseis(ds, portes)) == {pr.ANELEGKTOS}


def test_diadromi_mesa_apo_mikto_exosti_einai_amfivoli() -> None:
    ds = _diamerisma()
    ds[2].etiketes = ["ΣΑΛΟΝΙ - ΒΕΡΑΝΤΑ"]
    portes = {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}
    assert _katastaseis(ds, portes) == [pr.EXAIREITAI, pr.FTANETAI, pr.FTANETAI, pr.ANELEGKTOS]


def test_akinito_mono_me_freatio_den_elegxthike() -> None:
    portes = {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}
    ds = [*_diamerisma(), _d(20.0, 21.0, "ΦΡΕΑΤΙΟ", "Α2")]
    assert _katastaseis(ds, portes)[-1] == pr.ANELEGKTOS and "Όλα φτάνονται" not in _titlos(ds, portes)


def test_porta_me_stereo_piso_tis_den_einai_perasma() -> None:
    ds = _diamerisma()
    portes = {"01": [_porta(3.1), _porta(5.1), box(9.0, 1.5, 9.1, 2.4)]}
    assert _ev(ds, portes, par=XORIS_KANONA) == []
    toixos = box(9.12, 0, 9.2, 4)
    assert [(e.onoma, e.vathmos) for e in _ev(ds, portes, sterea={"01": toixos}, par=XORIS_KANONA)] == [
        ("ΛΟΥΤΡΟ", pr.SYGKROUSI)
    ]
    # στερεό μόνο στην άκρη του πλάτους (παραστάδα) δεν εμποδίζει
    parastada = box(9.1, 0, 9.2, 1.6)
    assert _ev(ds, portes, sterea={"01": parastada}, par=XORIS_KANONA) == []


def test_diadromi_mesa_apo_domatio_einai_prosoxi() -> None:
    """Κανόνας έργου: δωμάτιο μόνο μέσα από άλλο δωμάτιο = ΠΡΟΣΟΧΗ, όχι σύγκρουση· ο τίτλος λέει πόσες."""
    ds = _diamerisma()
    ds[3].etiketes = ["ΓΡΑΦΕΙΟ"]
    portes = {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}
    ev = _ev(ds, portes)
    assert [(e.onoma, e.vathmos) for e in ev] == [("ΓΡΑΦΕΙΟ", pr.PROSOXI)]
    assert "ΔΙΑΔΡΟΜΟΣ → ΥΠΝΟΔΩΜΑΤΙΟ → ΓΡΑΦΕΙΟ" in ev[0].aitia
    assert "Όλα φτάνονται, με 1 προσοχή:" in _titlos(ds, portes)
    # οι κατηγορίες «δεν περνάς από μέσα» είναι παράμετρος
    assert _ev(ds, portes, par=ParametroiPerasmaton(oxi_diadromi=("ΛΟΥΤΡΟ",))) == []
    # μία ετικέτα «ΣΑΛΟΝΙ / ΔΩΜΑΤΙΟ» είναι χώρος διημέρευσης
    ds[2].etiketes = ["ΣΑΛΟΝΙ / ΔΩΜΑΤΙΟ"]
    assert _ev(ds, portes) == []


def test_exostis_kai_freatio_apo_ypnodomatio_den_einai_prosoxi() -> None:
    portes = {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}
    for onoma in ("ΕΞΩΣΤΗΣ", "ΦΡΕΑΤΙΟ"):
        ds = _diamerisma()
        ds[3].etiketes = [onoma]
        assert _ev(ds, portes) == [], onoma


def test_en_suite_mono_me_allo_kanoniko_loutro() -> None:
    portes = {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}
    ds = _diamerisma()  # το μόνο λουτρό του ακινήτου, μέσα από το υπνοδωμάτιο
    assert [(e.onoma, e.vathmos) for e in _ev(ds, portes)] == [("ΛΟΥΤΡΟ", pr.PROSOXI)]
    ds.append(_d(3.2, 5.0, "ΜΠΑΝΙΟ", y0=4.2, y1=7.0))
    portes["01"].append(box(3.6, 4.0, 4.5, 4.2))
    assert _ev(ds, portes) == [] and "Όλα φτάνονται:" in _titlos(ds, portes)


# ------------------------------------------------------------------ 9. καμία γνωστή έλλειψη δεν χάνεται

ELLEIPSEIS = (
    "porta",  # τοίχος στη θέση της πόρτας
    "stereo",  # πόρτα με συμπαγή τοίχο πίσω της
    "mikti",  # δωμάτιο χωρίς πόρτα με ετικέτα «… ΦΡΕΑΤΙΟ»
    "etiketa",  # δωμάτιο με πόρτα, χωρίς ετικέτα
    "etiketa_xoris_porta",
    "etiketa_klimakostasiou",
    "orofos_ifc",  # όροφος του IFC χωρίς κάτοψη
    "orofos_dxf",  # κάτοψη χωρίς όροφο στο IFC
    "orofos_xoris_toixous",
    "akalypto",  # το ακίνητο συνεχίζει εκεί που το μοντέλο δεν έχει τοίχους
    "akinito_idios_kodikos",
    "etiketa_ektos",
    "anoigma",  # κενό στον τοίχο αντί για πόρτα
)


def _katopsi(r: random.Random, elleipseis: set[str]) -> tuple[DedomenaIfc, dict[int, Any], list[tuple[str, Any]]]:
    """Κλιμακοστάσιο αριστερά, διάδρομος κάτω, δωμάτια στη σειρά πάνω του. Επιστρέφει και, για κάθε έλλειψη, ό,τι
    πρέπει να φανεί: κείμενο ή σημείο μέσα στο δωμάτιο που αφορά."""
    onomata = ["ΣΑΛΟΝΙ", "ΛΟΥΤΡΟ", "ΥΠΝΟΔΩΜΑΤΙΟ", "ΚΟΥΖΙΝΑ", "ΓΡΑΦΕΙΟ", "ΑΠΟΘΗΚΗ", "ΜΠΑΝΙΟ", "ΥΠΝΟΔΩΜΑΤΙΟ 2"]
    r.shuffle(onomata)
    onomata = onomata[: r.randint(6, 8)]
    sta_domatia = [e for e in ELLEIPSEIS if e in elleipseis and e in _STA_DOMATIA]
    theseis = dict(zip(r.sample(range(len(onomata)), len(sta_domatia)), sta_domatia, strict=True))
    et: list[tuple[str, float, float]] = []
    prepei: list[tuple[str, Any]] = []
    x, toixoi, portes = 3.0, [], []
    for i, onoma in enumerate(onomata):
        platos, e = round(r.uniform(2.2, 4.0), 2), theseis.get(i)
        x0, x1 = x + 0.2, x + 0.2 + platos
        p0 = round(r.uniform(x0 + 0.3, x1 - 1.2), 2)
        kentro = ((x0 + x1) / 2, 3.2)
        toixoi.append(box(x, 1.6, x0, 4.8))
        if e in ("porta", "mikti", "etiketa_xoris_porta"):
            toixoi.append(box(x, 1.4, x1, 1.6))
        else:
            toixoi += [box(x, 1.4, p0, 1.6), box(p0 + 0.9, 1.4, x1, 1.6)]
            if e != "anoigma":
                portes.append(box(p0, 1.45, p0 + 0.9, 1.55))
            if e == "stereo":
                toixoi.append(box(x0, 1.6, x1, 1.75))
        if e == "mikti":
            onoma = f"{onoma} ΦΡΕΑΤΙΟ"
        if e in ("etiketa", "etiketa_xoris_porta"):
            prepei.append((e, kentro))
        else:
            et.append((onoma, *kentro))
            if e is not None:
                prepei.append((e, kentro))
        x = x1
    telos = x + 0.2
    toixoi += [box(0, 0, telos, 0.2), box(0, 4.8, telos, 5.0), box(0, 0, 0.2, 5.0), box(x, 0, telos, 5.0)]
    toixoi += [box(3.0, 0.2, 3.2, 0.4), box(3.0, 1.3, 3.2, 4.8)]
    portes.append(box(3.05, 0.4, 3.15, 1.3))
    et.append(("ΔΙΑΔΡΟΜΟΣ", telos / 2, 0.8))
    if "etiketa_klimakostasiou" in elleipseis:
        prepei.append(("etiketa_klimakostasiou", (1.5, 2.5)))
    else:
        et.append(("ΚΛΙΜΑΚΟΣΤΑΣΙΟ", 1.5, 2.5))
    akinita = [Akinito("Α1", None, "01", box(3.1, 0, telos, 5.0))]
    if "akalypto" in elleipseis:
        akinita = [Akinito("Α1", None, "01", box(3.1, 0, telos + r.uniform(1.0, 5.0), 5.0))]
        prepei.append(("akalypto", "χωρίς χώρο"))
    if "akinito_idios_kodikos" in elleipseis:
        akinita.append(Akinito("Α1", None, "01", box(telos + 10, 0, telos + 14, 5.0)))
        prepei.append(("akinito_idios_kodikos", "χωρίς χώρο"))
    if "etiketa_ektos" in elleipseis:
        et.append(("ΝΤΟΥΣ", telos + 30, 2.0))
        prepei.append(("etiketa_ektos", "«ΝΤΟΥΣ»"))
    sterea = {"01": enosi([*toixoi, *portes])}
    orofoi, kat = [Orofos("01", 3.0)], {1: et}
    if "orofos_ifc" in elleipseis:
        orofoi.append(Orofos("02", 6.0))
        sterea["02"] = box(0, 0, 5, 0.2)
        prepei.append(("orofos_ifc", "όροφος 02: παραλείφθηκε"))
    if "orofos_dxf" in elleipseis:
        kat[3] = [("ΛΟΥΤΡΟ", 1.0, 1.0)]
        prepei.append(("orofos_dxf", "κάτοψη DXF ορόφου 03"))
    if "orofos_xoris_toixous" in elleipseis:
        orofoi.append(Orofos("04", 9.0))
        kat[4] = [("ΛΟΥΤΡΟ", 1.0, 1.0)]
        prepei.append(("orofos_xoris_toixous", "όροφος 04: παραλείφθηκε"))
    return DedomenaIfc(1.0, orofoi, sterea, akinita, [], [], {"01": toixoi}, {"01": portes}), kat, prepei


_STA_DOMATIA = ("porta", "stereo", "mikti", "etiketa", "etiketa_xoris_porta", "anoigma")
_MONO_SIMEIOSI = {"etiketa", "anoigma"}  # φαίνονται, αλλά ο χώρος φτάνεται: δεν κόβουν τον τίτλο


def test_kamia_gnosti_elleipsi_den_xanetai() -> None:
    """Πολλές συνθετικές κατόψεις με γνωστές ελλείψεις: καθεμία φαίνεται στα ευρήματα ή στα ανέλεγκτα, και ο τίτλος
    «Όλα φτάνονται» βγαίνει μόνο όταν καμία δεν εμποδίζει τον έλεγχο."""
    r = random.Random(541)
    senaria: list[set[str]] = [set(), set(), set()]
    senaria += [{e} for e in ELLEIPSEIS for _ in range(3)]
    senaria += [set(r.sample(ELLEIPSEIS, r.randint(2, 5))) for _ in range(40)]
    for n, elleipseis in enumerate(senaria):
        dedomena, kat, prepei = _katopsi(r, elleipseis)
        assert {e for e, _ in prepei} == elleipseis
        ev = vres_domatia(dedomena, kat)
        ap, synopsi = exetase_prosvasi(ev, dedomena, kat)
        grammes = [" | ".join(e.grammi().values()) for e in ap.eyrimata] + synopsi["anelegkta"]
        for e, ti in prepei:
            if isinstance(ti, str):
                assert any(ti in g for g in grammes), (n, elleipseis, e, grammes)
                continue
            d = next(d for d in ev.domatia if d.poly.covers(Point(ti)))
            lekseis = (d.arithmos, f"«{d.onoma}»") if e == "anoigma" else (d.arithmos,)
            assert any(x in g for g in grammes for x in lekseis), (n, elleipseis, e, d.onoma, grammes)
        titlos = "Όλα φτάνονται" in "\n".join(pr.keimeno_synopsis(synopsi))
        assert titlos == (elleipseis <= _MONO_SIMEIOSI), (n, elleipseis, grammes)


# ------------------------------------------------------------------ 10. ό,τι δεν αποδεικνύεται δεν βγαίνει πράσινο


def _dedomena(xoris_toixo: tuple[float, ...] = (), keno: float = 4.0) -> tuple[DedomenaIfc, dict[int, Any]]:
    """Κλιμακοστάσιο | διάδρομος | υπνοδωμάτιο | λουτρό με πόρτες· στα `xoris_toixo` λείπουν από το IFC τα πρώτα `keno`
    μέτρα του τοίχου μαζί με την πόρτα."""
    toixoi = [box(0, 0, 12, 0.2), box(0, 3.8, 12, 4), box(0, 0, 0.2, 4), box(11.8, 0, 12, 4)]
    portes = []
    for x in (3.0, 5.0, 9.0):
        if x not in xoris_toixo:
            toixoi += [box(x, 0.2, x + 0.2, 1.5), box(x, 2.4, x + 0.2, 3.8)]
            portes.append(box(x + 0.05, 1.5, x + 0.15, 2.4))
        elif keno < 3.6:
            toixoi.append(box(x, 0.2 + keno, x + 0.2, 3.8))
    onomata = (("ΚΛΙΜΑΚΟΣΤΑΣΙΟ", 1.5), ("ΔΙΑΔΡΟΜΟΣ", 4.0), ("ΥΠΝΟΔΩΜΑΤΙΟ", 7.0), ("ΛΟΥΤΡΟ", 10.0))
    akinita = [Akinito("Α1", None, "01", box(3.1, 0, 12, 4))]
    sterea = {"01": enosi([*toixoi, *portes])}
    ded = DedomenaIfc(1.0, [Orofos("01", 3.0)], sterea, akinita, [], [], {"01": toixoi}, {"01": portes})
    return ded, {1: [(k, x, 2.0) for k, x in onomata]}


def _anafora(
    ded: DedomenaIfc, kat: dict[int, Any], tmimata: list[tuple[str, Tmima]] | None = None, **par: Any
) -> tuple[pr.Exetasi, dict[str, Any], str]:
    p = ParametroiPerasmaton(**par)
    ev = vres_domatia(ded, kat, {1: tmimata or []}, par=p)
    ap, s = exetase_prosvasi(ev, ded, kat, par=p)
    return ap, s, "\n".join(pr.keimeno_synopsis(s))


def test_toixos_tou_dxf_pou_leipei_apo_to_ifc_den_einai_perasma() -> None:
    assert "Όλα φτάνονται" in _anafora(*_dedomena())[2]
    for x, onoma in ((9.0, "ΛΟΥΤΡΟ"), (3.0, "ΔΙΑΔΡΟΜΟΣ")):
        for pachos in (0.0, 0.1, 0.2, 0.25, 0.3):
            for strosi in ("A-WALL", "A-GLAZ-SILL"):
                tm = [(strosi, ((x + dx, 0.2), (x + dx, 3.8))) for dx in {0.0, pachos}]
                ap, _, titlos = _anafora(*_dedomena((x,)), tm)
                k = next(k for k in ap.katastaseis if k.domatio.onoma == onoma)
                assert k.katastasi in (pr.DEN_FTANETAI, pr.ANELEGKTOS), (x, pachos, strosi)
                assert "Όλα φτάνονται" not in titlos
    # το ίδιο κενό με γραμμή πόρτας: πέρασμα, με σημείωση
    ap, _, titlos = _anafora(*_dedomena((9.0,)), [("A-DOOR", ((9.0, 0.2), (9.0, 3.8)))])
    assert "Όλα φτάνονται" in titlos
    assert any(e.vathmos == pr.SIMEIOSI and "«ΛΟΥΤΡΟ»" in e.aitia for e in ap.eyrimata)


def test_mikro_keno_me_toixo_sto_dxf_den_einai_perasma() -> None:
    """Κενό 1 μ. στον τοίχο του IFC (γέφυρα): πέρασμα με σημείωση, εκτός αν η κάτοψη δείχνει τοίχο στη θέση του."""
    ded, kat = _dedomena((9.0,))
    ded.toixoi["01"] += [box(9.0, 0.2, 9.2, 1.5), box(9.0, 2.5, 9.2, 3.8)]
    ded.sterea["01"] = enosi([ded.sterea["01"], *ded.toixoi["01"]])
    lampades = [("A-WALL", ((9.0, y), (9.2, y))) for y in (1.5, 2.5)]
    ap, _, titlos = _anafora(ded, kat, lampades)
    assert "Όλα φτάνονται" in titlos and any("άνοιγμα χωρίς πόρτα" in e.aitia for e in ap.eyrimata)
    paries: list[tuple[str, Tmima]] = [("A-WALL", ((x, 0.2), (x, 3.8))) for x in (9.0, 9.2)]
    ap, _, titlos = _anafora(ded, kat, paries)
    assert {(e.onoma, e.vathmos) for e in ap.eyrimata} == {
        ("ΛΟΥΤΡΟ", pr.SYGKROUSI),
        ("ΥΠΝΟΔΩΜΑΤΙΟ", pr.XORIS_ELEGXO),
    }
    assert "Όλα φτάνονται" not in titlos


def test_grammi_pou_xorizei_diplo_krata_ti_strosi() -> None:
    # το λουτρό χωρίζεται από το υπνοδωμάτιο μόνο με γραμμή ορίου εμβαδού ή πάγκου
    for strosi in ("A-AREA-UNIT", "A-EQPM"):
        ap, _, titlos = _anafora(*_dedomena((9.0,)), [(strosi, ((9.0, 0.0), (9.0, 4.0)))])
        assert [k.katastasi for k in ap.katastaseis if k.domatio.onoma == "ΛΟΥΤΡΟ"] == [pr.DEN_FTANETAI], strosi
        assert "Όλα φτάνονται" not in titlos


def test_enomenoi_xoroi_apo_toixo_pou_leipei_einai_anelegktoi() -> None:
    for keno in (4.0, 2.4):
        ap, _, titlos = _anafora(*_dedomena((9.0,), keno))
        k = next(k for k in ap.katastaseis if "ΛΟΥΤΡΟ" in k.domatio.onoma)
        assert len(k.domatio.etiketes) == 2 and k.katastasi == pr.ANELEGKTOS and "τοίχος" in k.aitia
        assert "Όλα φτάνονται" not in titlos
    # κλιμακοστάσιο ενωμένο με τον διάδρομο του διαμερίσματος: ούτε εξαίρεση ούτε είσοδος
    ap, _, titlos = _anafora(*_dedomena((3.0,)))
    assert {k.katastasi for k in ap.katastaseis} == {pr.ANELEGKTOS} and "Όλα φτάνονται" not in titlos


def test_diples_etiketes_pou_theloun_toixo() -> None:
    portes = {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}
    for allo in ("ΛΟΥΤΡΟ", "W.C.", "ΥΠΝΟΔΩΜΑΤΙΟ", "ΚΛΙΜΑΚΟΣΤΑΣΙΟ"):
        ds = _diamerisma()
        ds[2].etiketes, ds[3].etiketes = ["ΣΑΛΟΝΙ", allo], ["ΑΠΟΘΗΚΗ"]
        # ούτε ο ίδιος ούτε ό,τι φτάνεται μόνο από μέσα του
        assert _katastaseis(ds, portes) == [pr.EXAIREITAI, pr.FTANETAI, pr.ANELEGKTOS, pr.ANELEGKTOS], allo
    ds = _diamerisma()
    ds[2].etiketes, ds[3].etiketes = ["ΚΟΥΖΙΝΑ", "ΣΑΛΟΝΙ"], ["ΑΠΟΘΗΚΗ"]
    assert _ev(ds, portes) == [] and "Όλα φτάνονται:" in _titlos(ds, portes)


def test_apofasi_tou_meletiti_yperisxyei_sta_dipla() -> None:
    portes = {"01": [_porta(3.1), _porta(5.1)]}
    ds = _diamerisma()[:3]
    ds[2].etiketes = ["ΣΑΛΟΝΙ", "ΔΩΜΑΤΙΟ"]
    assert _katastaseis(ds, portes)[-1] == pr.ANELEGKTOS
    ds[2].onoma_apofasis = "ΣΑΛΟΝΙ – ΔΩΜΑΤΙΟ"
    assert _katastaseis(ds, portes)[-1] == pr.FTANETAI


def test_toixos_tou_dxf_den_metra_sto_onoma() -> None:
    x = pe.Domatio("01", box(0, 0, 1, 1.8), [], "Α1")
    a, b = _d(1.2, 5, "ΣΑΛΟΝΙ"), _d(-4, -0.2, "ΚΟΥΖΙΝΑ")
    grammi = _Grammi("01", [x, b], LineString([(-0.1, 0.2), (-0.1, 1.6)]), "A-WALL")
    syndese([x, a, b], [_porta(1.1, 0.9)], grammes=[grammi])
    assert (x.portes, x.anoigmata, x.syndeseis) == (1, 0, 1)
    assert protasi(x, [x, a, b])[0] != "Χωλ"


def test_orofos_xoris_kanenan_xoro_einai_anelegktos() -> None:
    ded, kat = _dedomena()
    ded.orofoi.append(Orofos("02", 6.0))
    ded.sterea["02"] = enosi([box(0, 0, 12, 0.2), box(0, 3.8, 12, 4)])
    _, s, titlos = _anafora(ded, {**kat, 2: []})
    assert s["anelegkta"] == ["όροφος 02: κανένας κλειστός χώρος"] and "Όλα φτάνονται" not in titlos


def test_ifcspace_xoris_geometria_einai_anelegkto() -> None:
    m = Mont([("01", 3.0)])
    _xoros(m, "Α2", "01", (20, 0, 3.0, 30, 8, 5.8))
    m.f.by_type("IfcSpace")[-1].Representation = None
    ded, kat = _dedomena()
    ded.xoris_geometria = diavase_ifc(m.f, nimata=1).xoris_geometria
    _, s, titlos = _anafora(ded, kat)
    assert len(s["anelegkta"]) == 1 and "Α2" in s["anelegkta"][0] and "χωρίς γεωμετρία" in s["anelegkta"][0]
    assert "Όλα φτάνονται" not in titlos


def _me_mikro_xoro() -> tuple[DedomenaIfc, dict[int, Any]]:
    """Κλειστή περιοχή 0,8 × 0,9 στη γωνία του λουτρού."""
    ded, kat = _dedomena()
    ded.toixoi["01"] += [box(10.9, 0.2, 11.0, 1.2), box(11.0, 1.1, 11.8, 1.2)]
    ded.sterea["01"] = enosi([ded.sterea["01"], *ded.toixoi["01"]])
    return ded, kat


def test_mikres_perioxes_grafontai() -> None:
    ap, s, _ = _anafora(*_me_mikro_xoro())
    assert [e.aitia[:2] for e in ap.eyrimata if "κλειστή περιοχή" in e.aitia] == ["1 "]
    assert s["ana_vathmo"][pr.SIMEIOSI] == 1


def test_etiketa_xoris_xoro_einai_anelegkti() -> None:
    ded, kat = _me_mikro_xoro()
    kat[1].append(("ΝΤΟΥΣ", 11.4, 0.6))  # σε περιοχή κάτω από 1 τ.μ.
    kat[1].append(("ΑΠΟΘΗΚΗ", 9.1, 0.5))  # πάνω σε τοίχο
    _, s, titlos = _anafora(ded, kat)
    assert {x.split("»")[0].split("«")[1] for x in s["anelegkta"]} == {"ΝΤΟΥΣ", "ΑΠΟΘΗΚΗ"}
    assert "Όλα φτάνονται" not in titlos


def test_freatio_me_porta_ektos_akinitou_den_ginetai_wc() -> None:
    for akinito, onoma in ((None, "Αποθήκη"), ("Α1", "WC")):
        f = pe.Domatio("01", box(0, 0, 1.3, 1.4), [], akinito)
        ola = [f, _d(1.5, 5, "ΚΛΙΜΑΚΟΣΤΑΣΙΟ", None), _d(-4, -0.2, "ΥΠΝΟΔΩΜΑΤΙΟ")]
        syndese(ola, [box(1.35, 0.3, 1.45, 1.1)])
        assert protasi(f, ola)[0] == onoma


def test_diadromi_mesa_apo_allo_akinito_den_metra() -> None:
    # κλιμακοστάσιο | Α2 | Α1: στο Α1 φτάνεις μόνο μέσα από το Α2
    ds = _diamerisma()
    ds[1].akinito = "Α2"
    portes = {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}
    assert _katastaseis(ds, portes) == [pr.EXAIREITAI, pr.FTANETAI, pr.ANELEGKTOS, pr.ANELEGKTOS]


def test_asafis_porta_sti_diadromi_den_einai_sygkrousi() -> None:
    """Η ασαφής πόρτα είναι ανάμεσα στον διάδρομο και το υπνοδωμάτιο· το λουτρό πίσω του έχει κανονική πόρτα."""
    ds = _diamerisma()
    ev = _ev(ds, {"01": [_porta(3.1), box(4.65, 1.5, 5.55, 2.4), _porta(9.1)]})
    assert {(e.onoma, e.vathmos) for e in ev} == {("ΥΠΝΟΔΩΜΑΤΙΟ", pr.XORIS_ELEGXO), ("ΛΟΥΤΡΟ", pr.XORIS_ELEGXO)}


def test_en_suite_oria_tis_exairesis() -> None:
    portes = {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}
    # σκέτο WC δεν αντικαθιστά το λουτρό
    ds = [*_diamerisma(), _d(3.2, 5.0, "WC", y0=4.2, y1=7.0)]
    me_wc = {"01": [*portes["01"], box(3.6, 4.0, 4.5, 4.2)]}
    assert [(e.onoma, e.vathmos) for e in _ev(ds, me_wc)] == [("ΛΟΥΤΡΟ", pr.PROSOXI)]
    # δεύτερο λουτρό, αλλά και αυτό μόνο μέσα από το υπνοδωμάτιο
    ds = [*_diamerisma(), _d(5.2, 9.0, "ΜΠΑΝΙΟ", y0=4.2, y1=7.0)]
    kai_dyo = {"01": [*portes["01"], box(6.6, 4.0, 7.5, 4.2)]}
    assert [(e.onoma, e.vathmos) for e in _ev(ds, kai_dyo)] == [("ΛΟΥΤΡΟ", pr.PROSOXI), ("ΜΠΑΝΙΟ", pr.PROSOXI)]
    # λουτρό μέσα από άλλο λουτρό δεν είναι en suite
    ds = _diamerisma()
    ds[2].etiketes = ["ΜΠΑΝΙΟ"]
    assert [(e.onoma, e.vathmos) for e in _ev(ds, portes)] == [("ΛΟΥΤΡΟ", pr.PROSOXI)]


def test_parametroi_tis_entolis_ftanoun_ston_elegxo(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    portes = [(x + 0.05, 1.5, x + 0.15, 2.4) for x in (3.0, 5.0, 9.0)]
    ifc, dxf = _ifc_dxf(tmp_path, portes, [], False, False)
    for i, (epipleon, prosoxes) in enumerate(
        (([], 1), (["--oxi-diadromi", "ΚΟΥΖΙΝΑ"], 0), (["--akalypto", "7.5", "--oxi-diadromi", ""], 0))
    ):
        out = tmp_path / f"out{i}"
        assert main(["domatia", str(ifc), str(dxf), str(out), "--nimata", "1", *epipleon]) == 0
        assert f"ΠΡΟΣΟΧΗ {prosoxes}" in capsys.readouterr().out
    s = json.loads((out / ARXEIO_ANAFORAS).read_text(encoding="utf-8"))["prosvasi_synopsi"]
    assert s["parametroi"]["elax_akalypto"] == 7.5 and s["parametroi"]["oxi_diadromi"] == []


# ------------------------------------------------------------------ 11. κάθε γραμμή τοίχου αφήνει ίχνος


def _me_keno() -> tuple[DedomenaIfc, dict[int, Any]]:
    """Κενό 1 μ. χωρίς πόρτα στον τοίχο ανάμεσα σε υπνοδωμάτιο και λουτρό (x 9,0 … 9,2)."""
    ded, kat = _dedomena((9.0,))
    ded.toixoi["01"] += [box(9.0, 0.2, 9.2, 1.5), box(9.0, 2.5, 9.2, 3.8)]
    ded.sterea["01"] = enosi([ded.sterea["01"], *ded.toixoi["01"]])
    return ded, kat


def _toixos(x0: float, x1: float, y0: float, y1: float, kleisto: bool = False) -> list[tuple[str, Tmima]]:
    """Οι δύο παρειές ενός τοίχου της κάτοψης, ή όλο το περίγραμμά του."""
    tm: list[Tmima] = [((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))]
    if kleisto:
        tm += [((x0, y0), (x1, y0)), ((x0, y1), (x1, y1))]
    return [("A-WALL", t) for t in tm]


def _xoris_elegxo(ap: pr.Exetasi) -> list[str]:
    return [e.aitia for e in ap.eyrimata if e.vathmos == pr.XORIS_ELEGXO]


@pytest.mark.parametrize("exo", [0.0, 0.02, 0.025, 0.05, 0.10])
@pytest.mark.parametrize("kleisto", [False, True])
def test_keno_me_paxytero_toixo_stin_katopsi_den_einai_perasma(exo: float, kleisto: bool) -> None:
    """Ο τοίχος της κάτοψης είναι παχύτερος κατά `exo` ανά παρειά: το κενό του IFC δεν γίνεται πέρασμα."""
    ap, _, titlos = _anafora(*_me_keno(), _toixos(9.0 - exo, 9.2 + exo, 0.2, 3.8, kleisto))
    assert not any("άνοιγμα χωρίς πόρτα" in e.aitia for e in ap.eyrimata)
    assert [k.katastasi for k in ap.katastaseis if k.domatio.onoma == "ΛΟΥΤΡΟ"] == [pr.DEN_FTANETAI]
    assert len(_xoris_elegxo(ap)) == 1 and "Όλα φτάνονται" not in titlos


def test_anoxi_toixou_einai_parametros() -> None:
    tm = _toixos(8.95, 9.25, 0.2, 3.8)
    ap, _, titlos = _anafora(*_me_keno(), tm, anoxi_toixou=0.0)
    # έξω από την ανοχή δεν αναιρεί το άνοιγμα, αλλά ο τοίχος που λείπει γράφεται ούτως ή άλλως
    assert any("άνοιγμα χωρίς πόρτα" in e.aitia for e in ap.eyrimata)
    assert _xoris_elegxo(ap) and "Όλα φτάνονται" not in titlos
    with pytest.raises(ValueError, match="ανοχή"):
        ParametroiPerasmaton(anoxi_toixou=-0.1)


@pytest.mark.parametrize("kleisto", [False, True])
@pytest.mark.parametrize(
    ("kato", "pano"), [(0.05, 0.05), (0.0, 0.05), (0.05, 0.0), (0.035, 0.035), (0.1, 0.1), (0.6, 0.6)]
)
def test_toixos_me_konta_akra_grafetai(kato: float, pano: float, kleisto: bool) -> None:
    """Τοίχος που λείπει από το IFC και οι γραμμές του σταματούν πριν από τον κάθετο τοίχο: δεν κλείνουν χώρο."""
    ded, kat = _dedomena((9.0,))
    kat[1] = [("ΣΑΛΟΝΙ" if k == "ΥΠΝΟΔΩΜΑΤΙΟ" else "ΓΡΑΦΕΙΟ" if k == "ΛΟΥΤΡΟ" else k, x, y) for k, x, y in kat[1]]
    assert "Όλα φτάνονται" in _anafora(ded, kat)[2]  # χωρίς γραμμή, δύο ετικέτες που δεν θέλουν τοίχο
    ap, _, titlos = _anafora(ded, kat, _toixos(9.0, 9.2, 0.2 + kato, 3.8 - pano, kleisto))
    assert "Όλα φτάνονται" not in titlos
    assert any("χωρίς τοίχο στο IFC" in x and "ύψος της τομής" in x for x in _xoris_elegxo(ap))


def _ena_domatio(platos: float = 8.0) -> tuple[DedomenaIfc, dict[int, Any]]:
    """Κλιμακοστάσιο και ένας χώρος `platos` × 8 με πόρτα· ό,τι γραμμές τοίχου κι αν έχει μέσα, λείπουν από το IFC."""
    x1 = 3.2 + platos
    toixoi = [box(0, 0, x1 + 0.2, 0.2), box(0, 8.0, x1 + 0.2, 8.2), box(0, 0, 0.2, 8.2), box(x1, 0, x1 + 0.2, 8.2)]
    toixoi += [box(3.0, 0.2, 3.2, 1.5), box(3.0, 2.4, 3.2, 8.0)]
    portes = [box(3.05, 1.5, 3.15, 2.4)]
    akinita = [Akinito("Α1", None, "01", box(3.1, 0, x1 + 0.2, 8.2))]
    sterea = {"01": enosi([*toixoi, *portes])}
    ded = DedomenaIfc(1.0, [Orofos("01", 3.0)], sterea, akinita, [], [], {"01": toixoi}, {"01": portes})
    return ded, {1: [("ΚΛΙΜΑΚΟΣΤΑΣΙΟ", 1.5, 2.0), ("ΣΑΛΟΝΙ", 5.0, 2.0)]}


def test_kamia_grammi_toixou_mesa_se_xoro_den_xanetai() -> None:
    """Η ίδια αιτία με άλλες μορφές: όποιος κι αν είναι ο λόγος που η γραμμή δεν έκλεισε χώρο, γράφεται."""
    ded, kat = _ena_domatio()
    assert "Όλα φτάνονται" in _anafora(ded, kat)[2]
    kampyli = [(7 + 2 * np.cos(a), 4 + 2 * np.sin(a)) for a in np.linspace(0, 3, 40)]
    morfes: dict[str, list[Tmima]] = {
        "ελεύθερη": [((6.0, 3.0), (8.0, 3.0))],
        "λοξή": [((5.0, 3.0), (7.0, 5.0))],
        "πιο μακριά από 6 μ.": [((7.0, 0.2), (7.0, 8.0))],
        "αγκυρωμένη στη μία άκρη": [((7.0, 0.2), (7.0, 3.0))],
        "μόλις πάνω από το ελάχιστο πέρασμα": [((6.0, 3.0), (6.6, 3.0))],
        "σπασμένη σε μικρά κομμάτια": [((6 + 0.2 * i, 3.0), (6.15 + 0.2 * i, 3.0)) for i in range(10)],
        "καμπύλη": list(pairwise([(float(x), float(y)) for x, y in kampyli])),
        "ανάποδη": [((8.0, 3.0), (6.0, 3.0))],
    }
    for morfi, tm in morfes.items():
        for strosi in ("A-WALL", "a-wall-intr", "A-GLAZ-SILL"):
            ap, _, titlos = _anafora(ded, kat, [(strosi, t) for t in tm])
            assert len(_xoris_elegxo(ap)) == 1, (morfi, strosi)
            assert "Όλα φτάνονται" not in titlos, (morfi, strosi)
        # στρώση πόρτας ή πάγκου: όχι τοίχος
        assert "Όλα φτάνονται" in _anafora(ded, kat, [("A-DOOR", t) for t in tm])[2], morfi


def test_grammi_toixou_pou_exei_stereo_den_grafetai() -> None:
    """Οι τοίχοι που υπάρχουν στο IFC, έως 10 εκ. παχύτεροι στην κάτοψη, δεν δίνουν κανένα εύρημα."""
    ded, kat = _dedomena()
    for exo in (0.0, 0.05, 0.10):
        tm: list[tuple[str, Tmima]] = []
        for x in (3.0, 5.0, 9.0):
            tm += _toixos(x - exo, x + 0.2 + exo, 0.2, 1.5, True) + _toixos(x - exo, x + 0.2 + exo, 2.4, 3.8, True)
        ap, _, titlos = _anafora(ded, kat, tm, oxi_diadromi=())
        # οι στενές λωρίδες ανάμεσα στις παρειές μετριούνται μόνο ως κλειστές περιοχές κάτω από 1 τ.μ.
        assert not [e for e in ap.eyrimata if "κλειστές περιοχές" not in e.aitia], exo
        assert "Όλα φτάνονται:" in titlos, exo


def test_porta_tou_ifc_pano_se_toixo_tis_katopsis_grafetai() -> None:
    """Η κάτοψη δείχνει συνεχή τοίχο εκεί που το μοντέλο έχει πόρτα. Υαλοστάσιο πάνω σε πόρτα είναι κανονικό."""
    paries = _toixos(9.05, 9.15, 0.2, 3.8)
    ap, _, titlos = _anafora(*_dedomena(), paries)
    assert _xoris_elegxo(ap) and "Όλα φτάνονται" not in titlos
    assert "Όλα φτάνονται" in _anafora(*_dedomena(), [("A-GLAZ-SILL", t) for _, t in paries])[2]


def test_mikres_kai_eksoterikes_grammes_metriountai() -> None:
    """Κοντή γραμμή, γραμμή στον εξωτερικό τοίχο και γραμμή έξω από το κτίριο: ΣΗΜΕΙΩΣΗ με πλήθη, όχι σιωπή."""
    tm: list[tuple[str, Tmima]] = [("A-WALL", ((6.0, 3.0), (6.3, 3.0))), ("A-WALL", ((20.0, 0.0), (25.0, 0.0)))]
    ap, _, titlos = _anafora(*_ena_domatio(), tm)
    assert [e.vathmos for e in ap.eyrimata] == [pr.SIMEIOSI] and "Όλα φτάνονται" in titlos
    assert "1 στον εξωτερικό τοίχο ή έξω από το κτίριο, 1 κάτω από 0.60 m" in ap.eyrimata[0].aitia


def test_tipota_den_leipei_apo_to_ixnos() -> None:
    """Τυχαίες γραμμές: το μήκος που δεν καλύπτεται από στερεό φτάνει ολόκληρο στα ευρήματα ή στα πλήθη."""
    r = random.Random(5410)
    ded, _ = _ena_domatio()
    st = ded.sterea["01"]
    for _ in range(200):
        a, b = ((r.uniform(3.5, 11), r.uniform(0.5, 7.7)) for _ in range(2))
        ap = tk.ixnos_toixon([("A-WALL", (a, b))], st, ktirio=box(0, 0, 11.4, 8.2))
        akalypto = LineString([a, b]).difference(st.buffer(0.2)).length
        if akalypto >= 0.6:
            assert len(ap.esoterikoi) == 1 and ap.esoterikoi[0].geom.length >= akalypto - 1e-6
        else:
            assert ap.esoterikoi or ap.ypoloipa.mikres == 1 or LineString([a, b]).distance(st) < 0.13


# ------------------------------------------------------------------ 12. μηνύματα, «ΧΟΛ», άρνηση, αδιάβαστες οντότητες


def test_diples_etiketes_onomazontai_me_ti_na_kaneis() -> None:
    ds = _diamerisma()
    ds[0].arithmos, ds[0].etiketes = "01-Κ-01", ["ΚΛΙΜΑΚΟΣΤΑΣΙΟ", "ΔΙΑΔΡΟΜΟΣ"]
    ev = _ev(ds, {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]})
    assert [(e.akinito, e.vathmos) for e in ev] == [("Α1", pr.XORIS_ELEGXO), ("", pr.XORIS_ELEGXO)]
    for e in ev:  # και στο εύρημα του διαμερίσματος και στου ίδιου του χώρου
        assert "01-Κ-01 με ετικέτες «ΚΛΙΜΑΚΟΣΤΑΣΙΟ», «ΔΙΑΔΡΟΜΟΣ»" in e.aitia and "κράτα μία" in e.aitia


def test_xol_me_omikron() -> None:
    ds = [_d(0, 3, "ΚΛΙΜΑΚΟΣΤΑΣΙΟ", None), _d(3.2, 5, "Χολ"), _d(5.2, 9, "ΣΑΛΟΝΙ"), _d(9.2, 12, "ΥΠΝΟΔΩΜΑΤΙΟ")]
    portes = {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}
    assert [(e.onoma, e.vathmos) for e in _ev(ds, portes)] == [("ΥΠΝΟΔΩΜΑΤΙΟ", pr.PROSOXI)]
    ds[1].etiketes = ["ΣΧΟΛΙΚΑ"]  # όχι μέρος λέξης
    assert _ev(ds, portes) == []
    assert exei_rolo("ΧΟΛ ΟΡΟΦΟΥ", KOINOXRISTOS) and not exei_rolo("ΧΟΛΗ", KOINOXRISTOS)


def test_ifc_me_domatia_den_ksekina(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ifc, dxf = _ifc_dxf(tmp_path, [(3.05, 1.5, 3.15, 2.4)], [], False, False)
    ap = ektelese(ifc, dxf, tmp_path / "out", nimata=1)

    def oxi(*_: Any, **__: Any) -> None:
        raise AssertionError("διαβάστηκε το μοντέλο πριν από την άρνηση")

    monkeypatch.setattr("pagonis_bim.domatia.diavase_ifc", oxi)
    monkeypatch.setattr("pagonis_bim.domatia.apotyposma_nok", oxi)
    with pytest.raises(ValueError, match="έχει ήδη δωμάτια"):
        ektelese(ap.arxeia[0], dxf, tmp_path / "out2", nimata=1)


# ------------------------------------------------------------------ 13. ανάγνωση γραμμών από αρχείο DXF

TOIXOS = {"layer": "A-WALL"}
Sxedio = Callable[[Any, Any], Any]


def _dxf(p: Path, sxedio: Sxedio, etiketes: list[tuple[str, float, float]]) -> Path:
    d = neo_dxf("R2018")
    ms = d.modelspace()
    for k, x, y in etiketes:
        ms.add_text(k, dxfattribs={"layer": "A-AREA-IDEN", "insert": (x, y)})
    sxedio(d, ms)
    p.parent.mkdir(parents=True, exist_ok=True)
    d.saveas(p)
    return p


def _grammes(p: Path, sxedio: Sxedio, anoxi: float = ANOXI_KAMPYLIS) -> GrammesDxf:
    return diavase_grammes(_dxf(p, sxedio, []), ("A-WALL", "A-DOOR", "A-EQPM"), toixon=("A-WALL",), anoxi=anoxi)


B = math.tan(math.pi / 4)  # bulge ημικυκλίου


def _mplok(onoma: str, strosi: str, mesa: Sxedio, **insert: Any) -> Sxedio:
    def f(d: Any, ms: Any) -> None:
        mesa(d, d.blocks.new(onoma))
        ms.add_blockref(onoma, (7, 0.2), dxfattribs={"layer": strosi, **insert})

    return f


def _mplok_se_mplok(d: Any, ms: Any) -> None:
    d.blocks.new("MESA").add_arc((0, 0), 2, 0, 180, dxfattribs={"layer": "0"})
    d.blocks.new("EXO").add_blockref("MESA", (0, 0), dxfattribs={"layer": "0"})
    ms.add_blockref("EXO", (7, 0.2), dxfattribs=TOIXOS)


# ο ίδιος τοίχος (καμπύλος ή τεθλασμένος, από τον κάτω τοίχο ως τον κάτω τοίχο, γύρω από το (7, 0,2)) με κάθε οντότητα
MORFES: dict[str, Sxedio] = {
    "LWPOLYLINE με bulge": lambda d, ms: ms.add_lwpolyline(
        [(5, 0.2, -B), (9, 0.2, 0)], format="xyb", dxfattribs=TOIXOS
    ),
    "LWPOLYLINE με bulge, κλειστή": lambda d, ms: ms.add_lwpolyline(
        [(4.8, 0.2, -B), (9.2, 0.2, 0), (9.0, 0.2, B), (5.0, 0.2, 0)], format="xyb", close=True, dxfattribs=TOIXOS
    ),
    "POLYLINE": lambda d, ms: ms.add_polyline2d([(5, 0.2), (5, 3), (9, 3), (9, 0.2)], dxfattribs=TOIXOS),
    "POLYLINE με bulge": lambda d, ms: ms.add_polyline2d([(5, 0.2, -B), (9, 0.2, 0)], format="xyb", dxfattribs=TOIXOS),
    "ARC": lambda d, ms: ms.add_arc((7, 0.2), 2, 0, 180, dxfattribs=TOIXOS),
    "CIRCLE": lambda d, ms: ms.add_circle((7, 3), 1.5, dxfattribs=TOIXOS),
    "ELLIPSE": lambda d, ms: ms.add_ellipse((7, 0.2), (2, 0), 0.8, 0, math.pi, dxfattribs=TOIXOS),
    "SPLINE": lambda d, ms: ms.add_spline([(5, 0.2), (5.5, 2), (7, 3), (8.5, 2), (9, 0.2)], dxfattribs=TOIXOS),
    "MLINE": lambda d, ms: ms.add_mline([(5, 0.2), (5, 3), (9, 3), (9, 0.2)], dxfattribs=TOIXOS),
    "HATCH": lambda d, ms: ms.add_hatch(dxfattribs=TOIXOS).paths.add_polyline_path(
        [(5, 0.2), (5, 3), (9, 3), (9, 0.2), (8.8, 0.2), (8.8, 2.8), (5.2, 2.8), (5.2, 0.2)]
    ),
    "INSERT": _mplok("T", "0", lambda d, b: b.add_arc((0, 0), 2, 0, 180, dxfattribs=TOIXOS)),
    "INSERT, στρώση 0 μέσα": _mplok("T", "A-WALL", lambda d, b: b.add_arc((0, 0), 2, 0, 180)),
    "INSERT με άνιση κλίμακα": _mplok("T", "A-WALL", lambda d, b: b.add_arc((0, 0), 1, 0, 180), xscale=2, yscale=3),
    "INSERT μέσα σε INSERT": _mplok_se_mplok,
}


@pytest.fixture(scope="module")
def ifc_ena_domatio(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Κλιμακοστάσιο και ένας χώρος 8 × 7,8 με πόρτα, ίδια με το `_ena_domatio`."""
    m = Mont([("01", 3.0)])
    toixoi = [(0, 0, 11.4, 0.2), (0, 8, 11.4, 8.2), (0, 0.2, 0.2, 8), (11.2, 0.2, 11.4, 8)]
    toixoi += [(3, 0.2, 3.2, 1.5), (3, 2.4, 3.2, 8)]
    for i, (x0, y0, x1, y1) in enumerate(toixoi):
        m.stoixeio("IfcWall", f"T-{i}", "01", [(x0, y0, 3.0, x1, y1, 5.8)])
    m.stoixeio("IfcDoor", "P", "01", [(3.05, 1.5, 3.0, 3.15, 2.4, 5.1)])
    _xoros(m, "Α1", "01", (3.1, 0, 3.0, 11.4, 8.2, 5.8))
    p = tmp_path_factory.mktemp("ifc") / "m.ifc"
    m.grapse(p)
    return p


def _apo_dxf(ifc: Path, tmp_path: Path, sxedio: Sxedio, *, grafeio: bool = True, **par: Any) -> tuple[Any, str]:
    etiketes = [("ΚΛΙΜΑΚΟΣΤΑΣΙΟ", 1.5, 2.0), ("ΣΑΛΟΝΙ", 6.0, 6.0), *([("ΓΡΑΦΕΙΟ", 7.0, 1.0)] if grafeio else [])]
    dxf = _dxf(tmp_path / "dxf" / "A-FP01_m.dxf", sxedio, etiketes).parent
    ap = ektelese(ifc, dxf, tmp_path / "out", nimata=1, par=ParametroiPerasmaton(**par)).anafora
    md = (tmp_path / "out" / ARXEIO_MD).read_text(encoding="utf-8")
    return ap, md.split("## Πρόσβαση", 1)[1].split("\n## ", 1)[0]


@pytest.mark.parametrize("morfi", MORFES)
def test_toixos_tis_katopsis_se_kathe_ontotita_dxf(morfi: str, ifc_ena_domatio: Path, tmp_path: Path) -> None:
    """Τοίχος που λείπει από το IFC και πατά και στα δύο άκρα σε ευθύ τοίχο: φαίνεται όπως κι αν είναι σχεδιασμένος."""
    ap, enotita = _apo_dxf(ifc_ena_domatio, tmp_path, MORFES[morfi])
    s = ap["prosvasi_synopsi"]
    assert s["adiavastes_ontotites_toixou"] == 0 and s["ola_ftanontai"] is False
    assert any(e["vathmos"] == pr.XORIS_ELEGXO and "A-WALL" in e["aitia"] for e in ap["prosvasi"])
    assert "Όλα φτάνονται" not in enotita


def test_kampyles_me_parametriki_anoxi(tmp_path: Path) -> None:
    """Τα τμήματα απέχουν από την καμπύλη έως την ανοχή, και τα άκρα της μένουν ακριβώς στη θέση τους."""
    plithi = []
    for i, anoxi in enumerate((0.1, 0.01, 0.001)):
        tm = [t for _, t in _grammes(tmp_path / f"{i}.dxf", MORFES["ARC"], anoxi).tmimata]
        meses = [math.dist(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), (7, 0.2)) for a, b in tm]
        assert 2 - anoxi - 1e-6 <= min(meses) and max(meses) <= 2 + 1e-6
        assert math.dist(tm[0][0], (9, 0.2)) < 1e-6 and math.dist(tm[-1][1], (5, 0.2)) < 1e-6
        plithi.append(len(tm))
    assert plithi[1] < plithi[2]


def test_kampyles_mono_stis_stroseis_toixon(tmp_path: Path) -> None:
    """Το τόξο ενός φύλλου πόρτας δεν γίνεται όριο χώρου, και δεν μετρά ως αδιάβαστος τοίχος."""

    def sxedio(d: Any, ms: Any) -> None:
        ms.add_arc((5, 2), 0.9, 0, 90, dxfattribs={"layer": "A-DOOR"})
        ms.add_line((5, 2), (5, 2.9), dxfattribs={"layer": "A-DOOR"})
        d.blocks.new("P").add_arc((0, 0), 0.9, 0, 90)
        ms.add_blockref("P", (6, 2), dxfattribs={"layer": "A-DOOR"})

    g = _grammes(tmp_path / "p.dxf", sxedio)
    assert g.tmimata == [("A-DOOR", ((5.0, 2.0), (5.0, 2.9)))] and g.adiavastes == {}


def test_idia_grammi_toixou_mia_fora(tmp_path: Path) -> None:
    def sxedio(d: Any, ms: Any) -> None:
        simeia = [(5, 1), (7, 1), (7, 1.2), (5, 1.2)]
        ms.add_lwpolyline(simeia, close=True, dxfattribs=TOIXOS)
        ms.add_hatch(dxfattribs=TOIXOS).paths.add_polyline_path(simeia)

    assert len(_grammes(tmp_path / "i.dxf", sxedio).tmimata) == 4


def test_ontotites_toixou_pou_den_diavazontai_kovoun_ton_titlo(ifc_ena_domatio: Path, tmp_path: Path) -> None:
    def sxedio(d: Any, ms: Any) -> None:
        ms.add_text("σχόλιο", dxfattribs={"layer": "A-WALL"})
        ms.add_xline((6, 1), (1, 0), dxfattribs=TOIXOS)
        ms.add_line((5, 4), (8, 4), dxfattribs={"layer": "A-WALL-FULL"})
        for strosi in ("A-WALL-INSU", "a-wall-patt", "A-WALL-PATT-2", "A-FLOR"):
            ms.add_line((5, 4), (8, 4), dxfattribs={"layer": strosi})
        d.blocks.new("F").add_line((0, 0), (3, 0), dxfattribs={"layer": "A-WALL-FULL"})
        ms.add_blockref("F", (5, 5), dxfattribs={"layer": "0"})

    ap, enotita = _apo_dxf(ifc_ena_domatio, tmp_path, sxedio, grafeio=False)
    s = ap["prosvasi_synopsi"]
    assert s["adiavastes_ontotites_toixou"] == 3
    assert s["ola_ftanontai"] is False and s["osa_elegxthikan_ftanontai"] is True
    assert "Όλα φτάνονται" not in enotita and "3 οντότητες τοίχου της κάτοψης δεν διαβάστηκαν" in enotita
    aities = [e["aitia"] for e in ap["prosvasi"] if e["vathmos"] == pr.SIMEIOSI]
    assert len(aities) == 1 and "XLINE 1" in aities[0] and "στρώση A-WALL-FULL 2" in aities[0]


def test_mplok_xoris_periexomeno_metraei_se_kathe_strosi(tmp_path: Path) -> None:
    g = _grammes(tmp_path / "x.dxf", lambda d, ms: ms.add_blockref("LEIPEI", (0, 0), dxfattribs={"layer": "X"}))
    assert sum(g.adiavastes.values()) == 1 and "xref" in next(iter(g.adiavastes))


@pytest.mark.parametrize("vima", [0.004, 0.009, 0.05, 0.11])
def test_alysida_apo_mikra_tmimata_metraei_olokliri(vima: float) -> None:
    """Τοίχος σπασμένος σε τμήματα κάτω από 1 εκ. (ή κάτω από την ανοχή): μετρά το μήκος όλης της αλυσίδας."""
    ded, kat = _ena_domatio()
    for mikos, eyrimata in ((2.0, 1), (0.3, 0)):
        n = round(mikos / vima)
        tm = [("A-WALL", ((6 + i * vima, 3.0), (6 + (i + 1) * vima, 3.0))) for i in range(n)]
        ap, _, titlos = _anafora(ded, kat, tm)
        assert len(_xoris_elegxo(ap)) == eyrimata
        if eyrimata:
            assert "Όλα φτάνονται" not in titlos
        else:
            assert "1 κάτω από 0.60 m" in ap.eyrimata[0].aitia


@pytest.mark.parametrize("platos", [0.04, 0.1, 0.15, 0.16, 0.2, 0.3])
def test_porta_se_akopo_toixo_me_synexi_toixo_stin_katopsi(platos: float) -> None:
    """Ο τοίχος του IFC δεν έχει κοπεί στην πόρτα: εύρημα όσο παχιά κι αν είναι η πόρτα, και με τοίχο Γ."""
    for epipleon in (box(9.0, 0.2, 9.2, 0.2), box(9.0, 0.2, 11.0, 0.4)):
        ded, kat = _dedomena((9.0,))
        porta = box(9.1 - platos / 2, 1.5, 9.1 + platos / 2, 2.4)
        ded.toixoi["01"].append(enosi([box(9.0, 0.2, 9.2, 3.8), epipleon]))
        ded.portes["01"].append(porta)
        ded.sterea["01"] = enosi([ded.sterea["01"], *ded.toixoi["01"], porta])
        ap, _, titlos = _anafora(ded, kat, _toixos(9.0, 9.2, 0.2, 3.8, True))
        assert _xoris_elegxo(ap) and "Όλα φτάνονται" not in titlos
        # η κάτοψη δείχνει το άνοιγμα της πόρτας: κανένα εύρημα γραμμής
        anoixti = _toixos(9.0, 9.2, 0.2, 1.5, True) + _toixos(9.0, 9.2, 2.4, 3.8, True)
        assert not _xoris_elegxo(_anafora(ded, kat, anoixti)[0])


@pytest.mark.parametrize("timi", ["nan", "inf", "-0.1"])
@pytest.mark.parametrize("parametros", ["--anoxi-toixou", "--anoxi-kampylis"])
def test_lathos_anoxi_dinei_katharo_minima(
    parametros: str, timi: str, ifc_ena_domatio: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "dxf").mkdir()
    ekt = ["domatia", str(ifc_ena_domatio), str(tmp_path / "dxf"), str(tmp_path / "out"), f"{parametros}={timi}"]
    assert main(ekt) == 2
    lathos = capsys.readouterr().err
    assert lathos.startswith("✗ ") and timi in lathos and "ανοχή" in lathos.replace("anoxi", "ανοχή")
    assert not (tmp_path / "out").exists()
