"""ΧΩΡ-01 φάση 1 (#241): Qto_SpaceBaseQuantities από τη γεωμετρία, σε συνθετικό μοντέλο."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.util.element as uel
import ifcopenshell.validate
import numpy as np
import pytest

from pagonis_bim.entoles import xoroi_qto
from pagonis_bim.xoroi_qto import QTO, grapse
from pagonis_bim.xoroi_qto.ypologismos import metra


def _kouti(x: float, y: float, z: float) -> tuple[np.ndarray, np.ndarray]:
    v = np.array([[i, j, k] for k in (0, z) for j in (0, y) for i in (0, x)], dtype=float)
    f = [
        (0, 2, 1),
        (1, 2, 3),
        (4, 5, 6),
        (5, 7, 6),
        (0, 1, 4),
        (1, 5, 4),
        (2, 6, 3),
        (3, 6, 7),
        (0, 4, 2),
        (2, 4, 6),
        (1, 3, 5),
        (3, 7, 5),
    ]
    return v, np.array(f)


def _ifc(tmp: Path, *, qto: bool = False, bezi: bool = False, mm: bool = False) -> Path:
    f = ifcopenshell.api.run("project.create_file", version="IFC4")
    api = ifcopenshell.api
    api.run("root.create_entity", f, ifc_class="IfcProject", name="p")
    if mm:
        api.run("unit.assign_unit", f)
    else:
        api.run("unit.assign_unit", f, length={"is_metric": True, "raw": "METERS"})
    ctx = api.run("context.add_context", f, context_type="Model")
    body = api.run(
        "context.add_context", f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=ctx
    )
    for onoma, (x, y, z) in {"Α": (4.0, 3.0, 2.8), "Β": (2.5, 2.0, 2.6)}.items():
        s = api.run("root.create_entity", f, ifc_class="IfcSpace", name=onoma)
        api.run("geometry.edit_object_placement", f, product=s)
        v, fc = _kouti(x, y, z)
        api.run(
            "geometry.assign_representation",
            f,
            product=s,
            representation=api.run(
                "geometry.add_mesh_representation", f, context=body, vertices=[v.tolist()], faces=[fc.tolist()]
            ),
        )
        if qto and onoma == "Α":
            q = api.run("pset.add_qto", f, product=s, name=QTO)
            api.run("pset.edit_qto", f, qto=q, properties={"NetFloorArea": 99.0})
    if bezi:
        s = api.run("root.create_entity", f, ifc_class="IfcSpace", name="Γ")
        s.Representation = None
    p = tmp / "m.ifc"
    f.write(str(p))
    return p


def test_metra_kouti() -> None:
    v, fc = _kouti(4, 3, 2.8)
    m = metra(v, fc)
    assert m is not None
    assert m["emvado"] == pytest.approx(12.0, abs=1e-4)
    assert m["perimetros"] == pytest.approx(14.0, abs=1e-4)
    assert m["ypsos"] == pytest.approx(2.8)
    assert m["ogkos"] == pytest.approx(33.6, abs=1e-3)


def test_metra_xoris_kato_opsi() -> None:
    v, fc = _kouti(1, 1, 1)
    assert metra(v, fc[2:]) is None  # χωρίς τα δύο τρίγωνα της κάτω όψης


def test_grapse_timis(tmp_path: Path) -> None:
    p = _ifc(tmp_path)
    ap = grapse(p, tmp_path / "o.ifc", tmp_path / "a.json")
    assert [x["katastasi"] for x in ap.xoroi] == ["ΓΡΑΦΗΚΕ", "ΓΡΑΦΗΚΕ"]
    f = ifcopenshell.open(str(tmp_path / "o.ifc"))
    log = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f, log)
    assert not [x["message"] for x in log.statements if x.get("level") == "ERROR"]
    q = {s.Name: uel.get_psets(s, qtos_only=True)[QTO] for s in f.by_type("IfcSpace")}
    assert q["Α"]["NetFloorArea"] == pytest.approx(12.0, abs=1e-4)
    assert q["Α"]["GrossFloorArea"] == pytest.approx(12.0, abs=1e-4)
    assert q["Α"]["NetPerimeter"] == pytest.approx(14.0, abs=1e-4)
    assert q["Α"]["Height"] == pytest.approx(2.8, abs=1e-4)
    assert q["Α"]["NetVolume"] == pytest.approx(33.6, abs=1e-3)
    assert q["Β"]["NetFloorArea"] == pytest.approx(5.0, abs=1e-4)
    assert (tmp_path / "a.json").is_file()


def test_monades_arxeiou_milimetra(tmp_path: Path) -> None:
    p = _ifc(tmp_path, mm=True)
    grapse(p, tmp_path / "o.ifc")
    f = ifcopenshell.open(str(tmp_path / "o.ifc"))
    a = next(s for s in f.by_type("IfcSpace") if s.Name == "Α")
    q = uel.get_psets(a, qtos_only=True)[QTO]
    assert q["NetPerimeter"] == pytest.approx(14000.0, abs=0.1)  # μονάδες αρχείου (mm)
    assert q["Height"] == pytest.approx(2800.0, abs=0.1)
    assert q["NetFloorArea"] == pytest.approx(12.0, abs=1e-4)


def test_ntetermin_kai_xoris_allagi_eisodou(tmp_path: Path) -> None:
    p = _ifc(tmp_path)
    prin = hashlib.sha256(p.read_bytes()).hexdigest()
    grapse(p, tmp_path / "o1.ifc")
    grapse(p, tmp_path / "o2.ifc")
    assert hashlib.sha256(p.read_bytes()).hexdigest() == prin
    gid = lambda q: sorted(x.GlobalId for x in ifcopenshell.open(str(q)).by_type("IfcElementQuantity"))  # noqa: E731
    assert gid(tmp_path / "o1.ifc") == gid(tmp_path / "o2.ifc") and len(gid(tmp_path / "o1.ifc")) == 2


def test_yparxon_qto_den_allazei(tmp_path: Path) -> None:
    p = _ifc(tmp_path, qto=True)
    ap = grapse(p, tmp_path / "o.ifc")
    assert {x["onoma"]: x["katastasi"] for x in ap.xoroi} == {"Α": "ΗΔΗ", "Β": "ΓΡΑΦΗΚΕ"}
    f = ifcopenshell.open(str(tmp_path / "o.ifc"))
    a = next(s for s in f.by_type("IfcSpace") if s.Name == "Α")
    assert uel.get_psets(a, qtos_only=True)[QTO]["NetFloorArea"] == 99.0


def test_xoris_geometria(tmp_path: Path) -> None:
    p = _ifc(tmp_path, bezi=True)
    ap = grapse(p, tmp_path / "o.ifc")
    assert sum(x["katastasi"].startswith("XOR-QTO") for x in ap.xoroi) == 1


def test_arnisi_ipar_xontos_arxeiou(tmp_path: Path) -> None:
    p = _ifc(tmp_path)
    (tmp_path / "o.ifc").write_text("x")
    with pytest.raises(ValueError, match="υπάρχον"):
        grapse(p, tmp_path / "o.ifc")
    with pytest.raises(ValueError, match="υπάρχον"):
        grapse(p, p)


def test_entoli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    p = _ifc(tmp_path, bezi=True)
    a = argparse.Namespace(ifc=str(p), exodos=str(tmp_path / "o.ifc"), json_arxeio=None)
    assert xoroi_qto.trexe(a) == 1
    assert "3 χώροι, 2 με νέο Qto, 1 χωρίς γεωμετρία" in capsys.readouterr().out
    assert xoroi_qto.trexe(a) == 2  # η έξοδος υπάρχει ήδη
