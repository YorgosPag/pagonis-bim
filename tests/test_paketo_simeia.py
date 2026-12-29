"""Σημείο αλλαγής (ADR-0026): ποιες επιφάνειες ενός αλλαγμένου στοιχείου είναι νέες και ποιες έφυγαν. Φτιαχτά κουτιά."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ifcopenshell.api.geometry
import numpy as np
import pytest

from pagonis_bim import paketo_allagon as pa
from pagonis_bim.cli import main
from pagonis_bim.paketo_allagon import simeia as s
from test_paketo_allagon import KYVOS_T, KYVOS_V, Montelo, _meshopt, _vgale, palio

__all__ = ["_meshopt", "palio"]


def kouti(x: float, y: float, z: float, thesi: tuple[float, float, float] = (0, 0, 0)) -> s.Trigona:
    v = np.array(KYVOS_V) * (x, y, z) + thesi
    return s.selidas(v, np.array(KYVOS_T) - 1)


def emvado(d: Any, k: str) -> float:
    return float(s._emvado(np.array(d[k], dtype=float).reshape(-1, 3, 3) * s.MONADA).sum())


def test_mikri_allagi_se_megali_plaka() -> None:
    # πλάκα 8 × 4 × 0,2 που μάκρυνε 10 εκ.: νέα είναι μόνο η λωρίδα, όχι όλη η πάνω όψη
    d = s.simeio(kouti(8.1, 4, 0.2), kouti(8, 4, 0.2))
    assert isinstance(d, dict)
    assert emvado(d, "neo") == pytest.approx(2 * 0.1 * 4 + 2 * 0.1 * 0.2 + 4 * 0.2, abs=0.01)
    x = np.array(d["neo"]).reshape(-1, 3)[:, 0] * s.MONADA
    assert x.min() >= 8 - 1e-6
    assert emvado(d, "efyge") == pytest.approx(4 * 0.2, abs=0.01)  # το παλιό σόκορο, τώρα μέσα στην πλάκα


def test_stoixeio_pou_mikryne() -> None:
    d = s.simeio(kouti(7, 4, 0.2), kouti(8, 4, 0.2))
    assert isinstance(d, dict)
    assert emvado(d, "neo") == pytest.approx(4 * 0.2, abs=0.01)
    assert emvado(d, "efyge") == pytest.approx(2 * 1 * 4 + 2 * 1 * 0.2 + 4 * 0.2, abs=0.02)


def test_metakinisi_kai_allagi_sxedon_olou() -> None:
    a = kouti(8, 4, 0.2)
    assert s.simeio(kouti(8, 4, 0.2, (0.05, 0, 0)), a) == s.OLO  # γλίστρησε μέσα στο ίδιο επίπεδο
    assert s.simeio(kouti(8, 4, 0.2, (0, 0, 1))[::-1], a) == s.OLO  # άλλη σειρά τριγώνων
    assert s.simeio(kouti(1, 1, 1), kouti(3, 0.5, 2, (9, 9, 9))) == s.OLO
    assert s.simeio(a, None) == s.OLO


def test_kato_apo_tin_anoxi() -> None:
    a, b = kouti(8, 4, 0.2), kouti(8.0004, 4, 0.2)
    assert s.simeio(b, a) == {}
    assert s.simeio(b, a, anoxi=0.0001) != {}
    assert s.simeio(a, a) == {}


def test_allo_trigonismos_idia_epifaneia() -> None:
    a = kouti(2, 2, 2)
    k = a.mean(1, keepdims=True)  # κάθε τρίγωνο σε τρία
    b = np.concatenate([np.concatenate([a[:, [i, (i + 1) % 3]], k], axis=1) for i in range(3)])
    assert s.simeio(b, a) == {}


def test_sto_paketo(palio: Path, tmp_path: Path) -> None:
    m = Montelo.apo(palio)
    gid = {e.Name: e.GlobalId for e in m.f.by_type("IfcElement")}
    m["STATHERO"].Representation = m.f.create_entity(
        "IfcProductDefinitionShape", None, None, [m.sxima((1000, 1000, 800))]
    )
    t = np.eye(4)
    t[:3, 3] = (3000, 500, 0)
    ifcopenshell.api.geometry.edit_object_placement(m.f, product=m["KINEITAI"], matrix=t, is_si=False)
    m.idiotita(m["IDIOTITA"], "Pset_D", {"Τιμή": "μετά"})
    k, _ = _vgale(palio, m.grapse(tmp_path / "neo.ifc"))
    st = {n: k["stoixeia"][gid[n]] for n in ("STATHERO", "KINEITAI", "IDIOTITA")}
    assert st["KINEITAI"]["simeio"] == s.OLO
    assert "simeio" not in st["IDIOTITA"]
    d = st["STATHERO"]["simeio"]
    assert k["monada_simeiou"] == s.MONADA
    # ύψος 1 → 0,8 μ.: νέα είναι η πάνω όψη, στο y της σελίδας
    assert emvado(d, "neo") == pytest.approx(1, abs=0.01)
    assert set(np.array(d["neo"]).reshape(-1, 3)[:, 1]) == {8000}
    assert emvado(d, "efyge") == pytest.approx(4 * 0.2 + 1, abs=0.01)


def test_omada_se_enan_ogko_einai_olo(tmp_path: Path) -> None:
    omades = pa.paketo.fortose_paragogo().SETTINGS["BOX_GROUP"]
    m = Montelo()
    for i in range(2):
        m.kyvos(f"F{i}", (0, 0, 1000.0 * i), diadromi=f"Α/{next(iter(omades))}/F{i}")
    p = m.grapse(tmp_path / "a.ifc")
    n = Montelo.apo(p)
    n["F0"].Representation = n.f.create_entity("IfcProductDefinitionShape", None, None, [n.sxima((1000, 1000, 900))])
    k, _ = _vgale(p, n.grapse(tmp_path / "b.ifc"))
    assert [x["simeio"] for x in k["stoixeia"].values() if x["kat"] == "allaxe"] == [s.OLO]


@pytest.mark.parametrize("orisma", [("--anoxi-simeiou", "0"), ("--meridio-olou", "1.5")])
def test_lathos_parametros(
    palio: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], orisma: tuple[str, str]
) -> None:
    assert main(["paketo-allagon", str(tmp_path / "ex"), "--ktirio", "A", str(palio), str(palio), *orisma]) == 2
    assert "ανοχή" in capsys.readouterr().err
