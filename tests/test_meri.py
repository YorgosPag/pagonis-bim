"""ΜΕΡΗ-01 (#190): όψη στοιχείων και δάπεδο ανά IfcSpace σε συνθετικό IFC."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.geometry
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.dokimes_ergaleion.mikro_ifc import ftiaxe
from pagonis_bim.meri import ARXEIO, anichnefse, grapse

OPSEIS = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def _kouti(f: Any, klasi: str, onoma: str, dim: tuple[float, float, float], thesi: tuple[float, float, float]) -> Any:
    orofos = f.by_type("IfcBuildingStorey")[0]
    kontext = f.by_type("IfcGeometricRepresentationSubContext")[0]
    el = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
    if klasi == "IfcSpace":
        ifcopenshell.api.aggregate.assign_object(f, products=[el], relating_object=orofos)
    else:
        ifcopenshell.api.spatial.assign_container(f, products=[el], relating_structure=orofos)
    m = np.eye(4)
    m[:3, 3] = thesi
    ifcopenshell.api.geometry.edit_object_placement(f, product=el, matrix=m, is_si=True)
    dx, dy, dz = dim
    k = [(a, b, c) for c in (0.0, dz) for a, b in ((0.0, 0.0), (dx, 0.0), (dx, dy), (0.0, dy))]
    g = ifcopenshell.api.geometry.add_mesh_representation(f, context=kontext, vertices=[k], faces=[OPSEIS])
    ifcopenshell.api.geometry.assign_representation(f, product=el, representation=g)
    return el


def _dapedo(f: Any, xoros: Any, onoma: str, dim: tuple[float, float, float], thesi: tuple[float, float, float]) -> None:
    c = _kouti(f, "IfcCovering", onoma, dim, thesi)
    c.PredefinedType = "FLOORING"
    f.createIfcRelCoversSpaces(ifcopenshell.guid.new(), None, None, None, xoros, [c])


def _ifc(tmp_path: Path) -> Path:
    f = ifcopenshell.open(str(ftiaxe(tmp_path / "b.ifc")))
    a = _kouti(f, "IfcSpace", "Α", (4.0, 5.0, 2.5), (0.0, 0.0, 0.0))  # 20 m²
    b = _kouti(f, "IfcSpace", "Β", (4.0, 5.0, 2.5), (10.0, 0.0, 0.0))  # 20 m²
    _kouti(f, "IfcSpace", "Γ", (4.0, 5.0, 2.5), (20.0, 0.0, 0.0))
    _dapedo(f, a, "Δάπεδο Α", (4.0, 5.0, 0.02), (0.0, 0.0, 0.0))
    _dapedo(f, b, "Δάπεδο Β", (4.0, 2.5, 0.02), (10.0, 0.0, 0.0))  # μισό
    # λεπτό κάλυμμα στην εξωτερική (βόρεια, +Y) πλευρά του κτιρίου και ένα στη νότια (-Y)
    _kouti(f, "IfcCovering", "Βόρεια", (24.0, 0.05, 2.5), (0.0, 5.0, 0.0))
    _kouti(f, "IfcCovering", "Νότια", (24.0, 0.05, 2.5), (0.0, -0.05, 0.0))
    f.write(str(tmp_path / "t.ifc"))
    return tmp_path / "t.ifc"


def test_meri(tmp_path: Path) -> None:
    ifc = _ifc(tmp_path)
    prin = ifc.read_bytes()
    d = anichnefse(ifc).anafora
    kat = {x["onoma"]: x["katastasi"] for x in d["xoroi"]}
    assert kat == {"Α": "entaxei", "Β": "diafora_embadou", "Γ": "xoris_dapedo"}
    opseis = {e["onoma"]: e["opsi"] for e in d["stoixeia"]}
    assert opseis["Βόρεια"] == "voreia" and opseis["Νότια"] == "notia"
    assert opseis["Δάπεδο Α"] == "orizontia"
    assert ifc.read_bytes() == prin  # μόνο ανάγνωση


def test_grapse_kai_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = _ifc(tmp_path)
    p = grapse(anichnefse(ifc), tmp_path / "exodos")
    assert json.loads(p.read_text(encoding="utf-8"))["synopsi"]["xoroi"] == 3
    with pytest.raises(ValueError, match="public"):
        grapse(anichnefse(ifc), tmp_path / "public" / "x")
    with pytest.raises(FileNotFoundError):
        anichnefse(tmp_path / "den.ifc")
    assert main(["meri", str(ifc), str(tmp_path / "o1")]) == 0
    assert "χώροι 3" in capsys.readouterr().out
    assert (tmp_path / "o1" / ARXEIO).is_file()
    assert main(["meri", str(tmp_path / "den.ifc"), str(tmp_path / "o2")]) == 2


def test_cli_lathi_force_kai_idio_arxeio(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = _ifc(tmp_path)
    keimeno = tmp_path / "k.ifc"
    keimeno.write_text("όχι IFC", encoding="utf-8")
    assert main(["meri", str(keimeno), str(tmp_path / "k")]) == 2  # ifcopenshell.Error ⇒ 2, όχι traceback
    assert "✗ meri" in capsys.readouterr().err
    o = tmp_path / "o"
    assert main(["meri", str(ifc), str(o)]) == 0
    proto = (o / ARXEIO).read_bytes()
    assert main(["meri", str(ifc), str(o)]) == 2  # υπάρχει ⇒ χρειάζεται --force
    assert "--force" in capsys.readouterr().err
    assert main(["meri", str(ifc), str(o), "--force"]) == 0 and (o / ARXEIO).read_bytes() == proto
    assert main(["meri", str(ifc), str(tmp_path / "public" / "x")]) == 2
    # το IFC εισόδου με το όνομα της εξόδου στον φάκελο ⇒ 2 ακόμα και με --force, το IFC μένει ίδιο
    (tmp_path / "e").mkdir()
    isio = tmp_path / "e" / ARXEIO
    isio.write_bytes(ifc.read_bytes())
    assert main(["meri", str(isio), str(tmp_path / "e"), "--force"]) == 2
    assert "IFC εισόδου" in capsys.readouterr().err and isio.read_bytes() == ifc.read_bytes()
    # hardlink του IFC ως έξοδος ⇒ το ίδιο
    (tmp_path / "h").mkdir()
    try:
        os.link(ifc, tmp_path / "h" / f"{ARXEIO}.sha256")
    except OSError:  # pragma: no cover - σύστημα αρχείων χωρίς hardlinks
        return
    assert main(["meri", str(ifc), str(tmp_path / "h"), "--force"]) == 2
    assert ifc.read_bytes().startswith(b"ISO-10303-21")


def test_voras_apo_true_north(tmp_path: Path) -> None:
    ifc = _ifc(tmp_path)
    assert anichnefse(ifc).anafora["voras"] == {"pigi": "axonas_Y", "dianysma_ifc": [0.0, 1.0]}
    f = ifcopenshell.open(str(ifc))
    model = next(c for c in f.by_type("IfcGeometricRepresentationContext", include_subtypes=False))
    model.TrueNorth = f.createIfcDirection((1.0, 0.0))  # ο βορράς στον +X του IFC (στροφή 90°)
    p = tmp_path / "tn.ifc"
    f.write(str(p))
    d = anichnefse(p).anafora
    assert d["voras"]["pigi"] == "TrueNorth" and d["voras"]["dianysma_ifc"] == [1.0, 0.0]
    opseis = {e["onoma"]: e["opsi"] for e in d["stoixeia"]}
    # +Y είναι τώρα δυτικά, −Y ανατολικά
    assert opseis["Βόρεια"] == "dytiki" and opseis["Νότια"] == "anatoliki"
    assert opseis["Δάπεδο Α"] == "orizontia"


def test_flooring_apo_ton_typo(tmp_path: Path) -> None:
    import ifcopenshell.api.type

    f = ifcopenshell.open(str(_ifc(tmp_path)))
    xoros = next(s for s in f.by_type("IfcSpace") if s.Name == "Γ")
    c = _kouti(f, "IfcCovering", "Δάπεδο Γ", (4.0, 5.0, 0.02), (20.0, 0.0, 0.0))
    c.PredefinedType = "NOTDEFINED"
    typos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcCoveringType", name="ΔΑΠ", predefined_type="FLOORING")
    ifcopenshell.api.type.assign_type(f, related_objects=[c], relating_type=typos)
    f.createIfcRelCoversSpaces(ifcopenshell.guid.new(), None, None, None, xoros, [c])
    p = tmp_path / "typos.ifc"
    f.write(str(p))
    g = next(x for x in anichnefse(p).anafora["xoroi"] if x["onoma"] == "Γ")
    assert g["dapeda"] == 1 and g["katastasi"] == "entaxei"
