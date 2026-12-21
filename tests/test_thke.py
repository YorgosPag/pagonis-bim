"""ΘΚΕ-02 (#188): μόνωση γύρω από δοκάρια και κολόνες σε συνθετικό IFC."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.dokimes_ergaleion.mikro_ifc import ftiaxe
from pagonis_bim.thke import ARXEIO, anichnefse, grapse

OPSEIS = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def _kouti(f: Any, klasi: str, onoma: str, dim: tuple[float, float, float], thesi: tuple[float, float, float]) -> Any:
    orofos = f.by_type("IfcBuildingStorey")[0]
    kontext = f.by_type("IfcGeometricRepresentationSubContext")[0]
    el = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
    ifcopenshell.api.spatial.assign_container(f, products=[el], relating_structure=orofos)
    m = np.eye(4)
    m[:3, 3] = thesi
    ifcopenshell.api.geometry.edit_object_placement(f, product=el, matrix=m, is_si=True)
    dx, dy, dz = dim
    k = [(a, b, c) for c in (0.0, dz) for a, b in ((0.0, 0.0), (dx, 0.0), (dx, dy), (0.0, dy))]
    g = ifcopenshell.api.geometry.add_mesh_representation(f, context=kontext, vertices=[k], faces=[OPSEIS])
    ifcopenshell.api.geometry.assign_representation(f, product=el, representation=g)
    return el


def _ifc(tmp_path: Path) -> Path:
    f = ifcopenshell.open(str(ftiaxe(tmp_path / "b.ifc")))
    # δοκάρι Β1 μήκους 6 m κατά X, μόνωση ΜΟΝΟ στα πρώτα 4 m, δύο φορές (διπλή στρώση)
    _kouti(f, "IfcBeam", "Β1", (6.0, 0.3, 0.5), (0.0, 0.0, 3.0))
    _kouti(f, "IfcCovering", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_1", (4.0, 0.05, 0.5), (0.0, 0.3, 3.0))
    _kouti(f, "IfcCovering", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_2", (4.0, 0.05, 0.5), (0.0, 0.3, 3.0))
    # κολόνες: μία μονωμένη, μία γυμνή
    _kouti(f, "IfcColumn", "Κ1", (0.4, 0.4, 3.0), (20.0, 0.0, 0.0))
    _kouti(f, "IfcCovering", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_Κ1", (0.4, 0.05, 0.6), (20.0, 0.4, 0.0))
    _kouti(f, "IfcColumn", "Κ2", (0.4, 0.4, 3.0), (30.0, 0.0, 0.0))
    f.write(str(tmp_path / "t.ifc"))
    return tmp_path / "t.ifc"


def test_thke(tmp_path: Path) -> None:
    ifc = _ifc(tmp_path)
    prin = ifc.read_bytes()
    d = anichnefse(ifc).anafora
    b = d["doukaria"][0]
    assert len(b["kommatia"]) == 2 and b["kommatia"][0]["paxos_m"] == 0.05
    assert b["epikalupseis"] and b["epikalupseis"][0]["tautisi"] is True
    assert "idio_kommati_dyo_fores" in b["pithanes_aities"]
    assert b["asyneches"] == [{"apo_m": 4.0, "mikos_m": 2.0}]
    assert [g["onoma"] for g in d["gymna_fereonta"]] == ["Κ2"]
    assert ifc.read_bytes() == prin  # μόνο ανάγνωση


def test_grapse_kai_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = _ifc(tmp_path)
    p = grapse(anichnefse(ifc), tmp_path / "exodos")
    assert json.loads(p.read_text(encoding="utf-8"))["synopsi"]["gymna_fereonta"] == 1
    with pytest.raises(ValueError, match="public"):
        grapse(anichnefse(ifc), tmp_path / "public" / "x")
    with pytest.raises(FileNotFoundError):
        anichnefse(tmp_path / "den.ifc")
    assert main(["thke", str(ifc), str(tmp_path / "o1")]) == 0
    assert "gymna_fereonta" in capsys.readouterr().out
    assert (tmp_path / "o1" / ARXEIO).is_file()
    assert main(["thke", str(ifc), str(tmp_path / "o2"), "--lexi", "ΔΕΝΥΠΑΡΧΕΙ"]) == 0
    assert main(["thke", str(tmp_path / "den.ifc"), str(tmp_path / "o3")]) == 2
