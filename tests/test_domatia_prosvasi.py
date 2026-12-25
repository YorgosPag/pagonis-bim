"""ΠΡΟΣΒ-01 (ADR-0004): έλεγχος πρόσβασης δωματίων, μόνο συνθετικά δεδομένα."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from shapely.geometry import box

from pagonis_bim.domatia import perioxes as pe
from pagonis_bim.domatia import prosvasi as pr


def _d(x0: float, x1: float, onoma: str, akinito: str | None = "Α1", y0: float = 0.0, y1: float = 4.0) -> pe.Domatio:
    return pe.Domatio("01", box(x0, y0, x1, y1), [onoma], akinito, f"{akinito}-{onoma}")


def _porta(x: float, y: float = 2.0) -> Any:
    return box(x - 0.1, y - 0.45, x + 0.1, y + 0.45)


@dataclass
class _Grammi:
    orofos: str
    domatia: list[pe.Domatio] = field(default_factory=list)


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
    ev = pr.elegxe(ds, {"01": [_porta(3.1), _porta(5.1)]})
    assert [(e.onoma, e.vathmos) for e in ev] == [("ΛΟΥΤΡΟ", pr.SYGKROUSI)]
    assert "καμία πόρτα" in ev[0].aitia


def test_me_porta_katharo() -> None:
    assert pr.elegxe(_diamerisma(), {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}) == []


def test_anoixto_perasma_metraei_san_prosvasi() -> None:
    ds = _diamerisma()
    assert pr.elegxe(ds, {"01": [_porta(3.1), _porta(5.1)]}, [_Grammi("01", [ds[2], ds[3]])]) == []


def test_den_ftanetai_apo_tin_eisodo() -> None:
    # υπνοδωμάτιο και λουτρό συνδέονται μεταξύ τους, αλλά όχι με τον διάδρομο της εισόδου
    ds = _diamerisma()
    ev = pr.elegxe(ds, {"01": [_porta(3.1), _porta(9.1)]})
    assert {(e.onoma, e.vathmos) for e in ev} == {("ΥΠΝΟΔΩΜΑΤΙΟ", pr.SYGKROUSI), ("ΛΟΥΤΡΟ", pr.SYGKROUSI)}
    assert all("είσοδο" in e.aitia for e in ev)


def test_ypnodomatio_sto_saloni_me_diadromo_einai_prosoxi() -> None:
    ds = [
        _d(0.0, 3.0, "ΚΛΙΜΑΚΟΣΤΑΣΙΟ", None),
        _d(3.2, 5.0, "ΔΙΑΔΡΟΜΟΣ"),
        _d(5.2, 9.0, "ΣΑΛΟΝΙ"),
        _d(9.2, 12.0, "ΥΠΝΟΔΩΜΑΤΙΟ"),
    ]
    ev = pr.elegxe(ds, {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]})
    assert [(e.onoma, e.vathmos) for e in ev] == [("ΥΠΝΟΔΩΜΑΤΙΟ", pr.PROSOXI)]


def test_freatio_kai_koinoxrista_den_elegxontai() -> None:
    ds = [*_diamerisma(), _d(11.2, 12.0, "ΦΡΕΑΤΙΟ"), _d(20.0, 22.0, "ΑΠΟΘΗΚΗ", None)]
    assert pr.elegxe(ds, {"01": [_porta(3.1), _porta(5.1), _porta(9.1)]}) == []
