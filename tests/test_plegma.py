"""Κοινός τριγωνισμός (`pagonis_bim.plegma`): ίδια έξοδος με τους παλιούς ιδιωτικούς τριγωνιστές.

Οι `_palio_plegmata` / `_palio_trigona` είναι αυτούσια αντίγραφα του `kagkela.elegxos._plegmata` και του
`limnasmata.exagogi.trigona` πριν από τη μεταφορά. Συγκρίνονται (α) τα πλέγματα ανά στοιχείο και (β) ολόκληρες οι
αναφορές κάγκελων και λιμνασμάτων, με τον παλιό τριγωνιστή στη θέση του νέου.
"""

from __future__ import annotations

import importlib
import os
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.geom
import numpy as np
import pytest
from numpy.typing import NDArray

from pagonis_bim import plegma
from test_dxf3d import _ktirio_a
from test_kagkela import ftiaxe, kagkelo
from test_limnasmata_ouranos import _ifc as ouranos_ifc

kag = importlib.import_module("pagonis_bim.kagkela.elegxos")
lim = importlib.import_module("pagonis_bim.limnasmata.exagogi")


def _palio_plegmata(f: Any, stoixeia: list[Any]) -> dict[int, tuple[NDArray[np.float64], NDArray[np.int64]]]:
    lista = [e for e in stoixeia if getattr(e, "Representation", None) is not None]
    ap: dict[int, tuple[NDArray[np.float64], NDArray[np.int64]]] = {}
    if not lista:
        return ap
    ry = ifcopenshell.geom.settings()
    ry.set("use-world-coords", True)
    it = ifcopenshell.geom.iterator(ry, f, max(1, os.cpu_count() or 1), include=lista)
    if it.initialize():
        while True:
            forma = it.get()
            g = forma.geometry
            v = np.asarray(g.verts, dtype=np.float64).reshape(-1, 3)
            t = np.asarray(g.faces, dtype=np.int64).reshape(-1, 3)
            if len(t):
                ap[forma.id] = (v, t)
            if not it.next():
                break
    return ap


def _palio_trigona(f: Any, stoixeia: list[Any]) -> dict[int, list[Any]]:
    ap: dict[int, list[Any]] = {}
    lista = [e for e in stoixeia if getattr(e, "Representation", None) is not None]
    if not lista:
        return ap
    rythmiseis = ifcopenshell.geom.settings()
    rythmiseis.set("use-world-coords", True)
    it = ifcopenshell.geom.iterator(rythmiseis, f, 1, include=lista)
    if it.initialize():
        while True:
            forma = it.get()
            g = forma.geometry
            v = [float(x) for x in g.verts]
            korifes = [(v[3 * i], v[3 * i + 1], v[3 * i + 2]) for i in range(len(v) // 3)]
            ap[forma.id] = [
                (korifes[g.faces[k]], korifes[g.faces[k + 1]], korifes[g.faces[k + 2]])
                for k in range(0, len(g.faces), 3)
            ]
            if not it.next():
                break
    return ap


def _ifc_kagkela(tmp_path: Path) -> Path:
    return ftiaxe(tmp_path, {"K1": kagkelo(), "K2": kagkelo(y=0.5, vima=0.15)}, toixoi={"T": [(0, 3, 0, 4, 3.2, 3)]})


@pytest.fixture(params=["kagkela", "ouranos"])
def ifc(request: pytest.FixtureRequest, tmp_path: Path) -> Path:
    return _ifc_kagkela(tmp_path) if request.param == "kagkela" else ouranos_ifc(tmp_path)


def _ola(f: Any) -> list[Any]:
    return list(f.by_type("IfcProduct"))


def test_plegmata_idia_me_to_palio(ifc: Path) -> None:
    f = ifcopenshell.open(str(ifc))
    neo, palio = plegma.plegmata(f, _ola(f)), _palio_plegmata(f, _ola(f))
    assert neo and set(neo) == set(palio)
    for k, (v, t) in neo.items():
        assert v.dtype == np.float64 and t.dtype == np.int64
        assert np.array_equal(v, palio[k][0]) and np.array_equal(t, palio[k][1])


def test_trigona_idia_me_to_palio(ifc: Path) -> None:
    f = ifcopenshell.open(str(ifc))
    neo, palio = plegma.trigona(f, _ola(f)), _palio_trigona(f, _ola(f))
    assert neo == palio and list(neo) == list(palio)
    assert all(type(x) is float for tri in neo.values() for t in tri for p in t for x in p)
    assert lim.trigona(f, _ola(f)) == palio


def test_kena_kai_nimata(tmp_path: Path) -> None:
    f = ifcopenshell.open(str(_ifc_kagkela(tmp_path)))
    ena, polla = plegma.plegmata(f, _ola(f), nimata=1), plegma.plegmata(f, _ola(f))
    assert set(ena) == set(polla) and all(np.array_equal(ena[k][0], polla[k][0]) for k in ena)
    assert plegma.plegmata(f, []) == {} and plegma.trigona(f, list(f.by_type("IfcBuildingStorey"))) == {}


def test_kagkela_idia_anafora_me_to_palio(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    p = _ifc_kagkela(tmp_path)
    neo = kag.elegxos(p, "A").periexomeno
    monkeypatch.setattr(kag, "plegmata_ifc", _palio_plegmata)
    assert kag.elegxos(p, "A").periexomeno == neo


def test_limnasmata_idia_anafora_me_to_palio(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    p = ouranos_ifc(tmp_path)
    neo = {t: lim.exagogi(p, "A", ektethimena=t).periexomeno for t in ("ouranos", "isexternal")}
    monkeypatch.setattr(lim, "plegmata_ifc", _palio_plegmata)
    monkeypatch.setattr(lim, "trigona_ifc", _palio_trigona)
    for t, b in neo.items():
        assert lim.exagogi(p, "A", ektethimena=t).periexomeno == b
    assert b"LIM-OURANOS" in neo["ouranos"] or b'"skiasi"' in neo["ouranos"]


def _oria_kai_emvado(p: tuple[NDArray[np.float64], NDArray[np.int64]]) -> tuple[NDArray[np.float64], float]:
    t = p[0][p[1]]
    e = float(np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum()) / 2
    return np.array([*t.reshape(-1, 3).min(0), *t.reshape(-1, 3).max(0)]), e


def test_etoima_trigona_idia_me_ton_trigonisti(tmp_path: Path) -> None:
    """Με στραμμένη θέση, και όχι για στοιχείο με άνοιγμα εκτός αν ζητηθεί χωρίς ανοίγματα."""
    f: Any = ifcopenshell.open(str(_ktirio_a(tmp_path / "a.ifc")))
    c, s = np.cos(0.3), np.sin(0.3)
    m = np.array([[c, -s, 0, 1.5], [s, c, 0, -2], [0, 0, 1, 0.7], [0, 0, 0, 1]])
    ifcopenshell.api.geometry.edit_object_placement(f, product=f.by_type("IfcSlab")[0], matrix=m, is_si=True)
    es = [e for e in f.by_type("IfcElement") if e.Representation]
    nea = plegma.etoima_trigona(f, es, xoris_anoigmata=True)
    palia = plegma.plegmata(f, es, nimata=1, xoris_anoigmata=True)
    assert nea.keys() == palia.keys() and len(nea) >= 5
    for i, p in palia.items():
        (o1, e1), (o2, e2) = _oria_kai_emvado(nea[i]), _oria_kai_emvado(p)
        assert np.allclose(o1, o2, atol=1e-6) and e1 == pytest.approx(e2, rel=1e-6)
    me_opes = {e.id() for e in es if getattr(e, "HasOpenings", None)}
    assert me_opes and plegma.etoima_trigona(f, es).keys() == nea.keys() - me_opes
