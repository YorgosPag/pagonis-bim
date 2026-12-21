"""ΕΜΒ-02α: εμπορικό Κ-083 ανά όροφο από συνθετικό κέλυφος 10 × 8 μ. (κανένα αρχείο μοντέλου στο git)."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.unit
import numpy as np
import pytest

from pagonis_bim.emvada import epikyrosi, exagogi
from pagonis_bim.emvada.emporiko import anoixtos, tomi_plegmatos


def _kouti(f: Any, ctx: Any, cls: str, onoma: str, x0: float, y0: float, x1: float, y1: float, **kw: Any) -> Any:
    e = ifcopenshell.api.root.create_entity(f, ifc_class=cls, name=onoma, **kw)
    rep = ifcopenshell.api.geometry.add_wall_representation(
        f, context=ctx, length=x1 - x0, height=3.0, thickness=y1 - y0
    )
    ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
    m = np.eye(4)
    m[0, 3], m[1, 3] = x0, y0
    ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=m)
    return e


def ftiaxe(diadromi: Path, etics_anatolika: float | None) -> Path:
    """Τοίχοι 0,25 γύρω από 10 × 8· ETICS 10 εκ. νότια / βόρεια / δυτικά και ``etics_anatolika`` μ. ανατολικά (None =
    καθόλου)· ανοιχτός χώρος (EXTERNAL) έξω από τον ανατολικό τοίχο, που δεν μετρά."""
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="EM")
    ifcopenshell.api.unit.assign_unit(f)
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    ctx = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
    orofos.Elevation = 0.0
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)
    for onoma, oria in (
        ("Τ-Ν", (0.0, 0.0, 10.0, 0.25)),
        ("Τ-Β", (0.0, 7.75, 10.0, 8.0)),
        ("Τ-Δ", (0.0, 0.25, 0.25, 7.75)),
        ("Τ-Α", (9.75, 0.25, 10.0, 7.75)),
    ):
        _kouti(f, ctx, "IfcWall", onoma, *oria)
    akri = 10.0 + (etics_anatolika or 0.0)
    for onoma, oria in (
        ("ETICS-Ν", (-0.10, -0.10, akri, 0.0)),
        ("ETICS-Β", (-0.10, 8.0, akri, 8.10)),
        ("ETICS-Δ", (-0.10, 0.0, 0.0, 8.0)),
    ):
        _kouti(f, ctx, "IfcCovering", onoma, *oria, predefined_type="INSULATION")
    if etics_anatolika:
        _kouti(f, ctx, "IfcCovering", "ETICS-Α", 10.0, 0.0, akri, 8.0, predefined_type="INSULATION")
    _kouti(f, ctx, "IfcSpace", "Η1", 10.5, 0.0, 12.0, 3.0, predefined_type="EXTERNAL")
    f.write(str(diadromi))
    return diadromi


def _orofos(res: Any) -> dict[str, Any]:
    [o] = res.dedomena["ana_orofo"]
    return dict(o)


def test_me_thermoprosopsi_pantou(tmp_path: Path) -> None:
    res = exagogi(ftiaxe(tmp_path / "a.ifc", 0.03))
    o = _orofos(res)
    assert o["orofos"] == "01" and o["stathmi_m"] == 0.0 and o["ypsos_tomis_m"] == 1.1
    assert o["emporiko_k083"]["timi_m2"] == pytest.approx(10.13 * 8.20, abs=0.01)
    assert o["stathera_10cm_m2"] == pytest.approx(10.20 * 8.20, abs=0.01)
    assert o["diafora_m2"] == pytest.approx(-0.57, abs=0.01)
    assert o["efedreies"] == []
    assert not any(a.startswith("EMVADA-EFEDREIA-ETICS") for a in res.dedomena["anafores"])
    assert any(a.startswith("EMVADA-EMPORIKO-DIAFORA 01: -0.57") for a in res.dedomena["anafores"])


def test_efedreia_xoris_thermoprosopsi(tmp_path: Path) -> None:
    diadromi = ftiaxe(tmp_path / "a.ifc", None)
    res = exagogi(diadromi)
    o = _orofos(res)
    assert o["emporiko_k083"]["timi_m2"] == pytest.approx(10.20 * 8.20, abs=0.01)
    anatolikos = next(w.GlobalId for w in ifcopenshell.open(str(diadromi)).by_type("IfcWall") if w.Name == "Τ-Α")
    assert o["efedreies"] == [{"global_id": anatolikos, "mikos_m": 8.0}]
    assert (
        f"EMVADA-EFEDREIA-ETICS 01 {anatolikos}: 8.00 μ. χωρίς θερμοπρόσοψη, λωρίδα 10 εκ." in res.dedomena["anafores"]
    )


def test_ntetermino_kai_sxhma(tmp_path: Path) -> None:
    diadromi = ftiaxe(tmp_path / "a.ifc", None)
    assert exagogi(diadromi).dedomena == exagogi(diadromi).dedomena
    dedomena = exagogi(ftiaxe(tmp_path / "c.ifc", 0.03)).dedomena
    assert epikyrosi(dedomena) == []
    for allagi in (
        lambda d: d["ana_orofo"][0].pop("efedreies"),
        lambda d: d["ana_orofo"][0].update(xeno=1),
        lambda d: d["ana_orofo"][0]["emporiko_k083"].update(timi_m2=-1.0),
        lambda d: d["ana_orofo"][0].update(global_id="λάθος"),
        lambda d: d.update(ekdosi_sxhmatos=1),
    ):
        d = copy.deepcopy(dedomena)
        allagi(d)
        assert epikyrosi(d), allagi


def test_xoris_stathmi_kanenas_orofos(tmp_path: Path) -> None:
    diadromi = ftiaxe(tmp_path / "a.ifc", 0.03)
    f = ifcopenshell.open(str(diadromi))
    f.by_type("IfcBuildingStorey")[0].Elevation = None
    f.write(str(diadromi))
    assert exagogi(diadromi).dedomena["ana_orofo"] == []


def test_keno_sto_ypsos_tomis(tmp_path: Path) -> None:
    diadromi = ftiaxe(tmp_path / "a.ifc", 0.03)
    f = ifcopenshell.open(str(diadromi))
    f.by_type("IfcBuildingStorey")[0].Elevation = 5000.0  # χιλιοστά (μονάδα του αρχείου)
    f.write(str(diadromi))
    res = exagogi(diadromi)
    [o] = res.dedomena["ana_orofo"]
    assert o["emporiko_k083"]["timi_m2"] is None and o["emporiko_k083"]["pigi"] == "leipei"
    assert o["stathera_10cm_m2"] is None and o["diafora_m2"] is None and o["efedreies"] == []
    assert any(a.startswith("EMVADA-EMPORIKO-KENO 01") for a in res.dedomena["anafores"])


def test_tomi_me_trypa() -> None:
    """Σωλήνας τετράγωνος 4 × 4 με τρύπα 2 × 2 (δύο κλειστά κελύφη τριγώνων) ⇒ 16 − 4 = 12."""

    def kivos(x0: float, x1: float) -> tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]:
        k = np.array([[x, y, z] for z in (0.0, 1.0) for y in (x0, x1) for x in (x0, x1)], dtype=float)
        t = np.array(
            [[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1],
             [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]]
        )  # fmt: skip
        return k, t

    ke, te = kivos(0.0, 4.0)
    ki, ti = kivos(1.0, 3.0)
    k = np.vstack([ke, ki])
    t = np.vstack([te, ti + len(ke)])
    assert tomi_plegmatos(k, t, 0.5).area == pytest.approx(12.0)
    assert tomi_plegmatos(k, t, 2.0).is_empty


def test_anoixtos() -> None:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ixoros = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSpace", name="Ημιυπαίθριος 1")
    kleistos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSpace", name="Σαλόνι")
    assert anoixtos(ixoros) and not anoixtos(kleistos)


def test_anoixtos_xoros_perikleismenos_den_mpainei_sto_emporiko(tmp_path: Path) -> None:
    """Κ-083 σημ. 4: εξώστης μέσα στο περίγραμμα (γέμισμα οπών) αφαιρείται από το εμπορικό."""
    diadromi = ftiaxe(tmp_path / "a.ifc", None)
    prin = _orofos(exagogi(diadromi))["emporiko_k083"]["timi_m2"]
    f = ifcopenshell.open(str(diadromi))
    ctx = f.by_type("IfcGeometricRepresentationSubContext")[0]
    _kouti(f, ctx, "IfcSpace", "ΕΞΩΣΤΗΣ_ΜΕΣΑ", 1.0, 1.0, 3.0, 3.0, predefined_type="EXTERNAL")
    f.write(str(diadromi))
    meta = _orofos(exagogi(diadromi))
    assert meta["emporiko_k083"]["timi_m2"] == pytest.approx(prin - 4.0, abs=0.02)
