"""ΧΩΡ-01 φ.2 (#241): IfcRelSpaceBoundary1stLevel σε συνθετικό μοντέλο."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.validate
import numpy as np
import pytest

from pagonis_bim.entoles import xoroi_oria
from pagonis_bim.xoroi_oria import grapse

TRIGONA = [
    (0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4),
    (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5),
]  # fmt: skip


def _kouti(api: Any, f: Any, body: Any, klasi: str, onoma: str, x0: float, x1: float, y0: float, y1: float,
           z0: float, z1: float, ektos: bool | None = None) -> Any:  # fmt: skip
    e = api.run("root.create_entity", f, ifc_class=klasi, name=onoma)
    api.run("geometry.edit_object_placement", f, product=e)
    v = np.array([[x, y, z] for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)], dtype=float)
    rep = api.run("geometry.add_mesh_representation", f, context=body, vertices=[v.tolist()], faces=[TRIGONA])
    api.run("geometry.assign_representation", f, product=e, representation=rep)
    if ektos is not None:
        ps = api.run("pset.add_pset", f, product=e, name="Pset_WallCommon")
        api.run("pset.edit_pset", f, pset=ps, properties={"IsExternal": ektos})
    return e


def _ifc(tmp: Path) -> Path:
    f = ifcopenshell.api.run("project.create_file", version="IFC4")
    api = ifcopenshell.api
    api.run("root.create_entity", f, ifc_class="IfcProject", name="p")
    api.run("unit.assign_unit", f, length={"is_metric": True, "raw": "METERS"})
    ctx = api.run("context.add_context", f, context_type="Model")
    body = api.run("context.add_context", f, context_type="Model", context_identifier="Body",
                   target_view="MODEL_VIEW", parent=ctx)  # fmt: skip
    orofos = api.run("root.create_entity", f, ifc_class="IfcBuildingStorey", name="Ο1")
    k = lambda *a, **kw: _kouti(api, f, body, *a, **kw)  # noqa: E731
    k("IfcSpace", "Α", 0, 4, 0, 3, 0, 2.8)
    k("IfcSpace", "Β", 4.3, 7, 0, 3, 0, 2.8)
    k("IfcSpace", "Γ", 7, 9, 0, 3, 0, 2.8)  # συνορεύει με το Β χωρίς τοίχο
    k("IfcWall", "Τ-εσωτ", 4, 4.3, 0, 3, 0, 2.8, ektos=False)
    k("IfcWall", "Τ-εξωτ", 0, 4, -0.3, 0, 0, 2.8, ektos=True)
    k("IfcWall", "Τ-χωρίς", 0, 4, 3, 3.3, 0, 2.8)  # χωρίς IsExternal
    k("IfcWindow", "Π", 1, 2, -0.3, 0, 0.9, 2.1)
    k("IfcDoor", "Θ", 4, 4.3, 1, 1.9, 0, 2.1)
    k("IfcSlab", "Δάπεδο", -0.3, 4.3, -0.3, 3.3, -0.2, 0)
    k("IfcSlab", "Οροφή", -0.3, 4.3, -0.3, 3.3, 2.8, 3.0)
    k("IfcWall", "Μακρινός", 20, 21, 20, 21, 0, 2.8, ektos=True)
    api.run("aggregate.assign_object", f, products=f.by_type("IfcSpace"), relating_object=orofos)
    p = tmp / "m.ifc"
    f.write(str(p))
    return p


def _oria(f: Any, xoros: str) -> list[tuple[str, str, str]]:
    sp = next(s for s in f.by_type("IfcSpace") if s.Name == xoros)
    return sorted(
        (
            r.RelatedBuildingElement.Name if r.RelatedBuildingElement else "-",
            r.PhysicalOrVirtualBoundary,
            r.InternalOrExternalBoundary,
        )
        for r in f.by_type("IfcRelSpaceBoundary1stLevel")
        if r.RelatingSpace == sp
    )


def test_oria_xoron(tmp_path: Path) -> None:
    p = _ifc(tmp_path)
    ap = grapse(p, tmp_path / "o.ifc", tmp_path / "a.json")
    f = ifcopenshell.open(str(tmp_path / "o.ifc"))
    assert _oria(f, "Α") == sorted(
        [
            ("Δάπεδο", "PHYSICAL", "NOTDEFINED"),
            ("Οροφή", "PHYSICAL", "NOTDEFINED"),
            ("Θ", "PHYSICAL", "NOTDEFINED"),
            ("Π", "PHYSICAL", "NOTDEFINED"),
            ("Τ-εσωτ", "PHYSICAL", "INTERNAL"),
            ("Τ-εξωτ", "PHYSICAL", "EXTERNAL"),
            ("Τ-χωρίς", "PHYSICAL", "NOTDEFINED"),
        ]
    )
    assert ("Τ-εσωτ", "PHYSICAL", "INTERNAL") in _oria(f, "Β")
    assert ("Εικονικό όριο χώρων", "VIRTUAL", "INTERNAL") in _oria(f, "Β")
    assert ("Εικονικό όριο χώρων", "VIRTUAL", "INTERNAL") in _oria(f, "Γ")
    assert not any(o[1] == "VIRTUAL" for o in _oria(f, "Α"))  # Α–Β χωρίζονται με τοίχο
    assert all(o[0] != "Μακρινός" for x in "ΑΒΓ" for o in _oria(f, x))
    assert any("XOR-ORIO-ADIORISTO" in e for e in ap.eurimata)
    assert (tmp_path / "a.json").is_file()
    # IFC4: RelatedBuildingElement υποχρεωτικό· VIRTUAL ⇒ IfcVirtualElement, ένα ανά ζεύγος, μέσα στον όροφο
    ve = f.by_type("IfcVirtualElement")
    assert len(ve) == 1
    assert ve[0].ContainedInStructure[0].RelatingStructure.Name == "Ο1"
    assert all(r.RelatedBuildingElement is not None for r in f.by_type("IfcRelSpaceBoundary1stLevel"))
    log = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f, log)
    assert not [x["message"] for x in log.statements if x.get("level") == "ERROR"]


def test_ntetermin_kai_eisodos_ametavliti(tmp_path: Path) -> None:
    p = _ifc(tmp_path)
    prin = hashlib.sha256(p.read_bytes()).hexdigest()
    grapse(p, tmp_path / "o1.ifc")
    grapse(p, tmp_path / "o2.ifc")
    assert hashlib.sha256(p.read_bytes()).hexdigest() == prin

    def gid(q: Path) -> list[str]:
        return sorted(x.GlobalId for x in ifcopenshell.open(str(q)).by_type("IfcRelSpaceBoundary1stLevel"))

    assert gid(tmp_path / "o1.ifc") == gid(tmp_path / "o2.ifc")
    assert len(gid(tmp_path / "o1.ifc")) > 8


def test_arnisi(tmp_path: Path) -> None:
    p = _ifc(tmp_path)
    (tmp_path / "o.ifc").write_text("x")
    with pytest.raises(ValueError, match="υπάρχον"):
        grapse(p, tmp_path / "o.ifc")
    with pytest.raises(ValueError, match="υπάρχον"):
        grapse(p, p)
    with pytest.raises(ValueError, match="ανοχή"):
        grapse(p, tmp_path / "n.ifc", anoxi=0)


def test_entoli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    p = _ifc(tmp_path)
    a = argparse.Namespace(ifc=str(p), exodos=str(tmp_path / "o.ifc"), json_arxeio=None, anoxi=0.1)
    assert xoroi_oria.trexe(a) == 1  # υπάρχουν ευρήματα (IsExternal που λείπει)
    assert "VIRTUAL" in capsys.readouterr().out
    assert xoroi_oria.trexe(a) == 2  # η έξοδος υπάρχει ήδη


def test_xanatreximo_den_dinei_diplo_guid(tmp_path: Path) -> None:
    """#366 εύρημα 5: δεύτερο τρέξιμο πάνω σε IFC που έχει ήδη όρια ⇒ ρητή άρνηση, ποτέ διπλά GlobalId."""
    p = _ifc(tmp_path)
    grapse(p, tmp_path / "o1.ifc")
    with pytest.raises(ValueError, match="όρια χώρων"):
        grapse(tmp_path / "o1.ifc", tmp_path / "o2.ifc")
    assert not (tmp_path / "o2.ifc").exists()
