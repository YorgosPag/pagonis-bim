"""Μεταφορά των υπόλοιπων ιδιωτικών τριγωνιστών στο `pagonis_bim.plegma`: καμία αλλαγή συμπεριφοράς.

Τα `_palio_*` είναι αυτούσια αντίγραφα των τριγωνιστών πριν από τη μεταφορά (εξώστες, κέλυφος, πλάκες, εμπορικό
εμβαδό, κατάλογος κοπής, τομή, τοίχοι, θραύσματα). Για καθένα ελέγχονται (α) τα πλέγματα ανά στοιχείο, νέο ↔ παλιό,
και (β) όλα τα αρχεία της αναφοράς, byte προς byte, με τον παλιό τριγωνιστή στη θέση του νέου.
"""

from __future__ import annotations

import importlib
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import numpy as np
import pytest

import test_emvada_emporiko as t_emp
import test_exostes as t_exo
import test_katalogos_kopis as t_kop
import test_keluphos as t_kel
import test_plakes as t_pla
import test_thrausmata as t_thr
import test_toixoi as t_toi
import test_tomi as t_tom

exo = importlib.import_module("pagonis_bim.exostes.elegxos")
kel = importlib.import_module("pagonis_bim.keluphos.elegxos")
pla = importlib.import_module("pagonis_bim.plakes.elegxos")
emp = importlib.import_module("pagonis_bim.emvada.emporiko")
emv = importlib.import_module("pagonis_bim.emvada.exagogi")
kop = importlib.import_module("pagonis_bim.katalogos.kopi")
tom = importlib.import_module("pagonis_bim.tomi.tomi")
toi = importlib.import_module("pagonis_bim.toixoi.xorismos")
thr = importlib.import_module("pagonis_bim.thrausmata.anichnefsi")


# ---- αυτούσια τα παλιά (πριν από τη μεταφορά) ----


def _palio_trigona_exo_kel(f: Any, stoixeia: list[Any]) -> dict[int, Any]:  # exostes / keluphos `_trigona`
    ap: dict[int, Any] = {}
    if not stoixeia:
        return ap
    rythmiseis = ifcopenshell.geom.settings()
    rythmiseis.set("use-world-coords", True)
    it = ifcopenshell.geom.iterator(rythmiseis, f, 1, include=stoixeia)
    if it.initialize():
        while True:
            forma = it.get()
            g = forma.geometry
            v = np.asarray(g.verts, dtype=np.float64).reshape(-1, 3)
            faces = np.asarray(g.faces, dtype=np.int64).reshape(-1, 3)
            if len(faces):
                ap[forma.id] = v[faces]
            if not it.next():
                break
    return ap


def _palio_sxhmata(f: Any, stoixeia: list[Any]) -> dict[int, Any]:  # plakes `_sxhmata`
    lista = [e for e in stoixeia if getattr(e, "Representation", None) is not None]
    ap: dict[int, Any] = {}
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
            kalyma = pla._kalyma(v, t)
            if len(t) and kalyma is not None:
                ap[forma.id] = pla._Sxhma(kalyma, float(v[:, 2].min()), float(v[:, 2].max()))
            if not it.next():
                break
    return ap


def _palio_plegmata_emp(f: Any, stoixeia: list[Any]) -> dict[str, tuple[Any, Any]]:  # emvada.emporiko `_plegmata`
    ap: dict[str, tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]] = {}
    lista = [e for e in stoixeia if getattr(e, "Representation", None) is not None]
    if not lista:
        return ap
    geom: Any = ifcopenshell.geom
    s = geom.settings()
    s.set("use-world-coords", True)
    s.set("disable-opening-subtractions", True)
    it = geom.iterator(s, f, 1, include=lista)
    if it.initialize():
        while True:
            sx = it.get()
            g = sx.geometry
            ap[sx.guid] = (
                np.array(g.verts, dtype=float).reshape(-1, 3),
                np.array(g.faces, dtype=int).reshape(-1, 3),
            )
            if not it.next():
                break
    return ap


def _palio_korifes(f: Any, stoixeia: list[Any]) -> dict[int, Any]:  # katalogos.kopi `_korifes`
    if not stoixeia:
        return {}
    ry = ifcopenshell.geom.settings()
    ry.set("use-world-coords", True)
    it = ifcopenshell.geom.iterator(ry, f, max(1, os.cpu_count() or 1), include=stoixeia)
    apotelesma: dict[int, Any] = {}
    if it.initialize():
        while True:
            sh = it.get()
            v = np.asarray(sh.geometry.verts, dtype=float).reshape(-1, 3)
            if len(v):
                apotelesma[int(sh.id)] = v
            if not it.next():
                break
    return apotelesma


def _palio_tomi(f: Any, stoixeia_proc: list[Any], **_: Any) -> dict[int, tuple[Any, Any]]:
    """Ο βρόχος του `tomi.tome` (iterator, όλοι οι πυρήνες), με τα (κορυφές, τρίγωνα) κάθε σχήματος που επέστρεψε."""
    ap: dict[int, tuple[Any, Any]] = {}
    if stoixeia_proc:
        ry = ifcopenshell.geom.settings()
        ry.set("use-world-coords", True)
        it = ifcopenshell.geom.iterator(ry, f, max(1, os.cpu_count() or 1), include=stoixeia_proc)
        if it.initialize():
            while True:
                s = it.get()
                koryfes = np.asarray(s.geometry.verts, dtype=np.float64).reshape(-1, 3)
                trigona = np.asarray(s.geometry.faces, dtype=np.int64).reshape(-1, 3)
                ap[s.id] = (koryfes, trigona)
                if not it.next():
                    break
    return ap


def _palio_koutia_anoigmaton(toixos: Any, kl_m: float) -> Any:  # toixoi.xorismos (create_shape ανά άνοιγμα)
    upl = toi.upl
    rythmiseis = ifcopenshell.geom.settings()
    rythmiseis.set("use-world-coords", True)
    antistrofos = np.linalg.inv(upl.get_local_placement(toixos.ObjectPlacement))
    koutia: list[tuple[Any, Any]] = []
    for rel in sorted(toixos.HasOpenings, key=lambda r: str(r.RelatedOpeningElement.GlobalId)):
        anoigma = rel.RelatedOpeningElement
        if anoigma.Representation is None:
            return f"άνοιγμα χωρίς γεωμετρία ({anoigma.GlobalId})"
        sxima: Any = ifcopenshell.geom.create_shape(rythmiseis, anoigma)
        v = np.asarray(sxima.geometry.verts, dtype=np.float64).reshape(-1, 3) / kl_m
        v = v @ antistrofos[:3, :3].T + antistrofos[:3, 3]
        koutia.append((rel, (v.min(axis=0), v.max(axis=0))))
    return koutia


def _palio_thrausmata(f: Any, stoixeia: list[Any]) -> dict[int, tuple[Any, Any]]:
    """Το `create_shape` ανά στοιχείο του `thrausmata.anichnefse`· αποτυχία = λείπει."""
    import ifcopenshell.geom as geom  # untyped

    g: Any = geom
    ry = g.settings()
    ry.set("use-world-coords", True)
    ap: dict[int, tuple[Any, Any]] = {}
    for p in stoixeia:
        try:
            sh = g.create_shape(ry, p)
        except Exception:
            continue
        ap[p.id()] = (
            np.asarray(sh.geometry.verts, dtype=float).reshape(-1, 3),
            np.asarray(sh.geometry.faces, dtype=np.int64).reshape(-1, 3),
        )
    return ap


# ---- εργαλεία σύγκρισης ----


def _arxeia(grapse: Callable[[Any, Path], Any], a: Any, fakelos: Path) -> dict[str, bytes]:
    grapse(a, fakelos)
    return {p.name: p.read_bytes() for p in sorted(fakelos.iterdir())}


def _idia(a: Any, b: Any) -> None:
    if isinstance(a, dict):
        assert isinstance(b, dict) and set(a) == set(b)
        for k in a:
            _idia(a[k], b[k])
    elif isinstance(a, tuple | list):
        assert len(a) == len(b)
        for x, y in zip(a, b, strict=True):
            _idia(x, y)
    elif isinstance(a, np.ndarray):
        assert a.dtype == b.dtype and np.array_equal(a, b)
    elif hasattr(a, "kalyma"):
        assert a.kalyma.equals_exact(b.kalyma, 0.0) and (a.zmin, a.zmax) == (b.zmin, b.zmax)
    else:
        assert a == b


def _ola(f: Any, *klaseis: str) -> list[Any]:
    return [e for k in klaseis or ("IfcProduct",) for e in f.by_type(k)]


# ---- εξώστες, κέλυφος ----


def _ifc_exostes(tmp_path: Path) -> Path:
    return t_exo.ftiaxe(
        tmp_path,
        [*t_exo.OLA, t_exo.PLAKA_TRYPA, t_exo.SYG_PLAKA, t_exo.SYG_MARMARO, t_exo.SYG_KREMASI, t_exo.SYG_ANOIXTO,
         t_exo.SPASMENOS_A, t_exo.SPASMENOS_B],
    )  # fmt: skip


def _ifc_keluphos(tmp_path: Path) -> Path:
    return t_kel.ftiaxe(tmp_path, [t_kel.PLAKA, t_kel.STYLOS, t_kel.FYLLO_KOMMENO, t_kel.TYLIGMA])


@pytest.mark.parametrize("mod,ftiaxe", [(exo, _ifc_exostes), (kel, _ifc_keluphos)], ids=["exostes", "keluphos"])
def test_trigona_exostes_keluphos(tmp_path: Path, mod: Any, ftiaxe: Callable[[Path], Path]) -> None:
    f = ifcopenshell.open(str(ftiaxe(tmp_path)))
    neo = mod._trigona(f, _ola(f))
    assert neo
    _idia(neo, _palio_trigona_exo_kel(f, _ola(f)))
    assert all(v.dtype == np.float64 and v.shape[1:] == (3, 3) for v in neo.values())


def test_exostes_idia_anafora(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    p = _ifc_exostes(tmp_path)
    neo = _arxeia(exo.grapse, exo.exagogi(p, "P04"), tmp_path / "neo")
    monkeypatch.setattr(exo, "_trigona", _palio_trigona_exo_kel)
    assert _arxeia(exo.grapse, exo.exagogi(p, "P04"), tmp_path / "palio") == neo
    assert b"EXO-SYGKROUSI" in neo["exostes.json"] and b"EXO-DIPLI-PLAKA" in neo["exostes.json"]


def test_keluphos_idia_anafora(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    p = _ifc_keluphos(tmp_path)
    neo = _arxeia(kel.grapse, kel.exagogi(p, "P99"), tmp_path / "neo")
    monkeypatch.setattr(kel, "_trigona", _palio_trigona_exo_kel)
    assert _arxeia(kel.grapse, kel.exagogi(p, "P99"), tmp_path / "palio") == neo


# ---- πλάκες ----


def test_plakes_sxhmata_kai_anafora(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    p = t_pla.montelo(tmp_path, dyo=True)
    f = ifcopenshell.open(str(p))
    neo = pla._sxhmata(f, _ola(f))
    assert neo
    _idia(neo, _palio_sxhmata(f, _ola(f)))
    arxeia = _arxeia(pla.grapse, pla.elegxos(p, "A"), tmp_path / "neo")
    monkeypatch.setattr(pla, "_sxhmata", _palio_sxhmata)
    assert _arxeia(pla.grapse, pla.elegxos(p, "A"), tmp_path / "palio") == arxeia


# ---- εμπορικό εμβαδό (χωρίς αφαίρεση ανοιγμάτων) ----


def test_emporiko_plegmata_kai_anafora(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    p = t_emp.ftiaxe(tmp_path / "a.ifc", 0.03)
    f = ifcopenshell.open(str(p))
    neo = emp._plegmata(f, _ola(f))
    assert neo
    _idia(neo, _palio_plegmata_emp(f, _ola(f)))
    arxeia = _arxeia(emv.grapse, emv.exagogi(p, "A"), tmp_path / "neo")
    monkeypatch.setattr(emp, "_plegmata", _palio_plegmata_emp)
    assert _arxeia(emv.grapse, emv.exagogi(p, "A"), tmp_path / "palio") == arxeia


# ---- κατάλογος κοπής ----


def test_kopi_korifes_kai_anafora(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    p = t_kop.ftiaxe(tmp_path)
    f = ifcopenshell.open(str(p))
    neo = kop._korifes(f, _ola(f))
    assert neo
    _idia(neo, _palio_korifes(f, _ola(f)))
    arxeia = _arxeia(kop.grapse, kop.exagogi(p, "A"), tmp_path / "neo")
    monkeypatch.setattr(kop, "_korifes", _palio_korifes)
    assert _arxeia(kop.grapse, kop.exagogi(p, "A"), tmp_path / "palio") == arxeia


# ---- τομή ----


def test_tomi_plegmata_kai_anafora(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    p = t_tom.ftiaxe_ifc(tmp_path / "t.ifc")
    f = ifcopenshell.open(str(p))
    stoixeia = [e for e in _ola(f) if e.Representation is not None]
    _idia(tom.plegmata_ifc(f, stoixeia, kai_kena=True), _palio_tomi(f, stoixeia))
    arxeia = _arxeia(tom.grapse, tom.tome(p, t_tom.ORISMOS), tmp_path / "neo")
    monkeypatch.setattr(tom, "plegmata_ifc", _palio_tomi)
    assert _arxeia(tom.grapse, tom.tome(p, t_tom.ORISMOS), tmp_path / "palio") == arxeia
    assert any(k.endswith(".dxf") for k in arxeia)


# ---- τοίχοι (ανοίγματα: create_shape → iterator) ----


@pytest.mark.parametrize("anoigma", [(1000.0, 1990.0, 0.0, 1900.0, 2110.0, 2100.0), None])
def test_toixoi_koutia_kai_anafora(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, anoigma: tuple[float, ...] | None
) -> None:
    p = t_toi.ftiaxe(tmp_path, me_anoigma=True, anoigma=anoigma)  # type: ignore[arg-type]
    f = ifcopenshell.open(str(p))
    kl_m = float(toi.uun.calculate_unit_scale(f, "LENGTHUNIT"))
    toixoi = [w for w in f.by_type("IfcWall") if w.HasOpenings]
    assert toixoi
    for w in toixoi:
        _idia(toi._koutia_anoigmaton(f, w, kl_m), _palio_koutia_anoigmaton(w, kl_m))
    (tmp_path / "neo").mkdir()
    (tmp_path / "palio").mkdir()
    a = toi.xorismos(p, tmp_path / "neo" / "e.ifc")
    monkeypatch.setattr(toi, "_koutia_anoigmaton", lambda _f, w, k: _palio_koutia_anoigmaton(w, k))
    b = toi.xorismos(p, tmp_path / "palio" / "e.ifc")
    assert a.periexomeno == b.periexomeno
    assert (tmp_path / "neo" / "e.ifc").read_bytes() == (tmp_path / "palio" / "e.ifc").read_bytes()


# ---- θραύσματα (create_shape ανά στοιχείο → iterator) ----


def test_thrausmata_plegmata_kai_anafora(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    p = t_thr._ifc(tmp_path)
    f = ifcopenshell.open(str(p))
    stoixeia = [e for e in _ola(f, "IfcElement") if e.Representation is not None]
    neo = thr._plegmata(f, stoixeia)
    assert neo
    _idia(neo, _palio_thrausmata(f, stoixeia))
    arxeio = thr.anichnefse(p).periexomeno
    monkeypatch.setattr(thr, "_plegmata", _palio_thrausmata)
    assert thr.anichnefse(p).periexomeno == arxeio
