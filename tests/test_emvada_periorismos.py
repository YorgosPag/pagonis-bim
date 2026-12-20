"""ΕΜΒ-02α: εμπορικό εμβαδό Κ-083 ανά όροφο (περίγραμμα κελύφους με πραγματικό πάχος θερμοπρόσοψης)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import numpy as np
import pytest

from pagonis_bim.emvada import epikyrosi, exagogi

# (x0, x1, y0, y1)
TOIXOI = {
    "N": (0.0, 10.0, 7.7, 8.0),
    "S": (0.0, 10.0, 0.0, 0.3),
    "W": (0.0, 0.3, 0.3, 7.7),
    "E": (9.7, 10.0, 0.3, 7.7),
}


def _stoixeio(f: Any, ctx: Any, orofos: Any, klasi: str, onoma: str, kouti: tuple[float, float, float, float]) -> Any:
    x0, x1, y0, y1 = kouti
    e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
    rep = ifcopenshell.api.geometry.add_wall_representation(
        f, context=ctx, length=x1 - x0, height=3.0, thickness=y1 - y0
    )
    ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
    m = np.eye(4)
    m[0, 3], m[1, 3] = x0, y0
    ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=m)
    ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
    return e


def kelyfos(diadromi: Path, therm: dict[str, tuple[float, float, float, float]], *, hmispaithrio: bool = False) -> Path:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="EM")
    ifcopenshell.api.unit.assign_unit(f)
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    ctx = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    oikopedo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSite", name="O")
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
    ifcopenshell.api.aggregate.assign_object(f, products=[oikopedo], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=oikopedo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)
    for onoma, kouti in TOIXOI.items():
        _stoixeio(f, ctx, orofos, "IfcWall", f"T_{onoma}", kouti)
    for onoma, kouti in therm.items():
        _stoixeio(f, ctx, orofos, "IfcCovering", f"ETICS_{onoma}", kouti)
    if hmispaithrio:
        x = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSpace", name="Ημιυπαίθριος")
        rep = ifcopenshell.api.geometry.add_wall_representation(f, context=ctx, length=2.0, height=3.0, thickness=8.0)
        ifcopenshell.api.geometry.assign_representation(f, product=x, representation=rep)
        m = np.eye(4)
        m[0, 3] = 10.0
        ifcopenshell.api.geometry.edit_object_placement(f, product=x, matrix=m)
        ifcopenshell.api.aggregate.assign_object(f, products=[x], relating_object=orofos)
        ps = ifcopenshell.api.pset.add_pset(f, product=x, name="Pset_SpaceCommon")
        ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"IsExternal": True})
    f.write(str(diadromi))
    return diadromi


NOTIA = (-0.03, 10.10, -0.10, 0.0)
VORIA = (-0.03, 10.10, 8.0, 8.10)
ANATOLI = (10.0, 10.10, 0.0, 8.0)
DYTIKI_3 = (-0.03, 0.0, 0.0, 8.0)


def test_tris_pleures_10_kai_mia_3_ekatosta(tmp_path: Path) -> None:
    res = exagogi(kelyfos(tmp_path / "a.ifc", {"S": NOTIA, "N": VORIA, "E": ANATOLI, "W": DYTIKI_3}, hmispaithrio=True))
    (o,) = res.dedomena["orofoi"]
    assert o["onoma"] == "01"
    assert o["emporiko_k083_m2"] == pytest.approx(10.13 * 8.2, abs=0.005)  # 83,07· ο ημιυπαίθριος δεν μετρά
    assert o["efedreies"] == []
    assert not epikyrosi(res.dedomena)


def test_xoris_thermoprosopsi_mias_pleuras_efedreia_10_ek(tmp_path: Path) -> None:
    res = exagogi(
        kelyfos(
            tmp_path / "b.ifc",
            {"S": (-0.10, 10.10, -0.10, 0.0), "N": (-0.10, 10.10, 8.0, 8.10), "E": ANATOLI},
        )
    )
    (o,) = res.dedomena["orofoi"]
    assert o["emporiko_k083_m2"] == pytest.approx(10.2 * 8.2, abs=0.01)
    assert len(o["efedreies"]) == 1
    assert o["efedreies"][0]["mikos_m"] == pytest.approx(8.0, abs=0.02)
    assert any(a.startswith("EMVADA-EFEDREIA-ETICS") for a in res.dedomena["anafores"])


def test_ntetermpinismos(tmp_path: Path) -> None:
    p = kelyfos(tmp_path / "c.ifc", {"S": NOTIA})
    assert exagogi(p).periexomeno == exagogi(p).periexomeno


def test_orofos_xoris_kelyfos(tmp_path: Path) -> None:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="EM")
    ifcopenshell.api.unit.assign_unit(f)
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)
    f.write(str(tmp_path / "d.ifc"))
    res = exagogi(tmp_path / "d.ifc")
    assert res.dedomena["orofoi"][0]["emporiko_k083_m2"] is None
    assert any(a.startswith("EMVADA-OROFOS-XORIS-KELYFOS") for a in res.dedomena["anafores"])
