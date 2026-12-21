"""ΘΡΑΥ-01 (#189): θραύσματα και μικρά κομμάτια σε συνθετικό IFC."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.dokimes_ergaleion.mikro_ifc import ftiaxe
from pagonis_bim.thrausmata import ARXEIO, anichnefse, grapse

OPSEIS = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def _kouti(f: ifcopenshell.file, onoma: str, dx: float, dy: float, dz: float, x: float) -> None:
    orofos = f.by_type("IfcBuildingStorey")[0]
    kontext = f.by_type("IfcGeometricRepresentationSubContext")[0]
    el = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingElementProxy", name=onoma)
    ifcopenshell.api.spatial.assign_container(f, products=[el], relating_structure=orofos)
    m = np.eye(4)
    m[0, 3] = x
    ifcopenshell.api.geometry.edit_object_placement(f, product=el, matrix=m, is_si=True)
    k = [(a, b, c) for c in (0.0, dz) for a, b in ((0.0, 0.0), (dx, 0.0), (dx, dy), (0.0, dy))]
    g = ifcopenshell.api.geometry.add_mesh_representation(f, context=kontext, vertices=[k], faces=[OPSEIS])
    ifcopenshell.api.geometry.assign_representation(f, product=el, representation=g)


def _ifc(tmp_path: Path) -> Path:
    f = ifcopenshell.open(str(ftiaxe(tmp_path / "b.ifc")))
    _kouti(f, "Κανονικό", 1.0, 1.0, 1.0, 10.0)  # 1 m³
    _kouti(f, "Θραύσμα όγκου", 0.4, 0.4, 0.02, 12.0)  # 0,0032 m³ αλλά διάσταση 0,4 m
    _kouti(f, "Θραύσμα διάστασης", 0.1, 0.1, 0.1, 14.0)  # 0,001 m³, μέγιστη διάσταση 0,1 m
    _kouti(f, "Μικρό κομμάτι", 1.0, 0.001, 0.001, 16.0)  # όγκος 1e-6, επιφάνεια ≈ 0,004 m²
    f.write(str(tmp_path / "t.ifc"))
    return tmp_path / "t.ifc"


def test_anichnefsi(tmp_path: Path) -> None:
    ifc = _ifc(tmp_path)
    bytes_prin = ifc.read_bytes()
    d = anichnefse(ifc).anafora
    onomata = {e["onoma"]: e["eidos"] for e in d["stoixeia"]}
    assert "Κανονικό" not in onomata
    assert onomata["Θραύσμα όγκου"] == "thrausma"
    assert onomata["Θραύσμα διάστασης"] == "thrausma"
    assert onomata["Μικρό κομμάτι"] == "mikro_kommati"
    assert d["synopsi"]["thrausmata"] == 2 and d["synopsi"]["mikra_kommatia"] == 1
    assert d["pigi"]["sha256"] == hashlib.sha256(bytes_prin).hexdigest()
    assert ifc.read_bytes() == bytes_prin  # μόνο ανάγνωση


def test_grapse_kai_public(tmp_path: Path) -> None:
    ap = anichnefse(_ifc(tmp_path))
    p = grapse(ap, tmp_path / "exodos")
    assert json.loads(p.read_text(encoding="utf-8"))["synopsi"]["thrausmata"] == 2
    assert (tmp_path / "exodos" / f"{ARXEIO}.sha256").is_file()
    with pytest.raises(ValueError, match="public"):
        grapse(ap, tmp_path / "public" / "x")
    with pytest.raises(FileNotFoundError):
        anichnefse(tmp_path / "den.ifc")


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = _ifc(tmp_path)
    assert main(["thrausmata", str(ifc), str(tmp_path / "o1")]) == 0
    assert "θραύσματα 2 · μικρά κομμάτια 1" in capsys.readouterr().out
    assert main(["thrausmata", str(ifc), str(tmp_path / "o2")]) == 0
    assert (tmp_path / "o1" / ARXEIO).read_bytes() == (tmp_path / "o2" / ARXEIO).read_bytes()
    assert main(["thrausmata", str(tmp_path / "den.ifc"), str(tmp_path / "o3")]) == 2
