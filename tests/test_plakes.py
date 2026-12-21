"""ΠΛΑΚ-01: δάπεδα-φινιρίσματα με και χωρίς φέρουσα πλάκα (συνθετικό IFC)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import pytest

from pagonis_bim.cli import main
from pagonis_bim.plakes import ARXEIO, elegxos, grapse, md_bytes

_OPSEIS = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]


def _kouti(f: Any, ctx: Any, x0: float, y0: float, z0: float, x1: float, y1: float, z1: float) -> Any:
    v = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    return ifcopenshell.api.geometry.add_mesh_representation(f, context=ctx, vertices=[v], faces=[list(_OPSEIS)])


def _ylikon(f: Any, onoma: str) -> Any:
    return ifcopenshell.api.material.add_material(f, name=onoma)


def montelo(tmp_path: Path, *, plaka: bool = True, plaka_mikri: bool = False, dyo: bool = False) -> Path:
    f = ifcopenshell.api.project.create_file(version="IFC4")
    p = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="Δοκιμή")
    ifcopenshell.api.unit.assign_unit(f)
    ctx = ifcopenshell.api.context.add_context(f, context_type="Model")
    body = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=ctx
    )
    site = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSite", name="Οικόπεδο")
    kt = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="Κτίριο")
    of = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="Ισόγειο")
    ifcopenshell.api.aggregate.assign_object(f, products=[site], relating_object=p)
    ifcopenshell.api.aggregate.assign_object(f, products=[kt], relating_object=site)
    ifcopenshell.api.aggregate.assign_object(f, products=[of], relating_object=kt)
    if plaka:
        pl = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSlab", name="Πλάκα", predefined_type="FLOOR")
        ifcopenshell.api.material.assign_material(f, products=[pl], material=_ylikon(f, "Σκυρόδεμα C25/30"))
        x1 = 1.0 if plaka_mikri else (2.0 if dyo else 4.0)
        ifcopenshell.api.geometry.assign_representation(
            f, product=pl, representation=_kouti(f, body, 0, 0, -0.2, x1, 3, 0)
        )
        ifcopenshell.api.spatial.assign_container(f, products=[pl], relating_structure=of)
        if dyo:
            pl2 = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSlab", name="Πλάκα 2", predefined_type="FLOOR")
            ifcopenshell.api.material.assign_material(f, products=[pl2], material=_ylikon(f, "Σκυρόδεμα C25/30"))
            ifcopenshell.api.geometry.assign_representation(
                f, product=pl2, representation=_kouti(f, body, 2, 0, -0.2, 4, 3, 0)
            )
            ifcopenshell.api.spatial.assign_container(f, products=[pl2], relating_structure=of)
    dap = ifcopenshell.api.root.create_entity(f, ifc_class="IfcCovering", name="Δάπεδο", predefined_type="FLOORING")
    ifcopenshell.api.material.assign_material(f, products=[dap], material=_ylikon(f, "ΔΑΠ_Μάρμαρο"))
    ifcopenshell.api.geometry.assign_representation(f, product=dap, representation=_kouti(f, body, 0, 0, 0, 4, 3, 0.03))
    ifcopenshell.api.spatial.assign_container(f, products=[dap], relating_structure=of)
    ifc = tmp_path / "m.ifc"
    f.write(str(ifc))
    return ifc


def test_dyo_misa_plakes_ok(tmp_path: Path) -> None:
    d = elegxos(montelo(tmp_path, dyo=True)).dedomena
    e = d["finirismata"][0]
    assert e["katastasi"] == "ok"
    assert e["epikalypsi"] == pytest.approx(1.0)
    assert len(e["plakes"]) == 2


def test_me_plaka_ok(tmp_path: Path) -> None:
    d = elegxos(montelo(tmp_path)).dedomena
    assert d["synopsi"]["finirismata"] == 1
    assert d["synopsi"]["xoris_plaka"] == 0
    assert d["finirismata"][0]["katastasi"] == "ok"
    assert d["finirismata"][0]["epikalypsi"] == pytest.approx(1.0)


def test_xoris_plaka(tmp_path: Path) -> None:
    d = elegxos(montelo(tmp_path, plaka=False)).dedomena
    assert d["synopsi"]["xoris_plaka"] == 1
    assert d["synopsi"]["emvadon_xoris_plaka_m2"] == pytest.approx(12.0)
    assert d["finirismata"][0]["orofos"] == "Ισόγειο"
    assert any(x.startswith("PLAK-XORIS-PLAKA") for x in d["anafores"])


def test_plaka_kalyptei_merikos(tmp_path: Path) -> None:
    d = elegxos(montelo(tmp_path, plaka_mikri=True)).dedomena
    e = d["finirismata"][0]
    assert e["katastasi"] == "xoris_plaka"
    assert e["epikalypsi"] == pytest.approx(0.25)


def test_idia_bytes_kai_grapsimo_kai_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = montelo(tmp_path, plaka=False)
    a, b = elegxos(ifc), elegxos(ifc)
    assert a.periexomeno == b.periexomeno
    assert "χωρίς πλάκα 1" in md_bytes(a).decode()
    out = tmp_path / "exodos"
    assert {p.name for p in grapse(a, out)} == {ARXEIO, "plakes.md", f"{ARXEIO}.sha256"}
    with pytest.raises(ValueError):
        grapse(a, tmp_path / "public" / "x")
    assert main(["plakes", str(ifc), str(tmp_path / "e2")]) == 0
    assert "χωρίς πλάκα 1" in capsys.readouterr().out
    assert main(["plakes", str(tmp_path / "nope.ifc"), str(tmp_path / "e3")]) == 2
