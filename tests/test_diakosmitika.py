"""Τεστ ΘΚΕ-03 (#345): συνθετικό IFC — ETICS συνεχής, προφίλ βυθισμένο 5 εκ. ⇒ μετακίνηση 5 εκ."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.geom
import numpy as np
import pytest

from pagonis_bim.diakosmitika import efarmose
from pagonis_bim.entoles import diakosmitika as entoli

BYTHOS = 0.05  # βύθιση προφίλ στην ETICS (μέτρα)


def _kouti(el: ifcopenshell.entity_instance) -> tuple[np.ndarray, np.ndarray]:
    s = ifcopenshell.geom.settings()
    s.set("use-world-coords", True)
    sh: Any = ifcopenshell.geom.create_shape(s, el)
    v = np.array(sh.geometry.verts).reshape(-1, 3)
    return v.min(axis=0), v.max(axis=0)


def _stoixeio(
    f: ifcopenshell.file,
    ctx: ifcopenshell.entity_instance,
    klasi: str,
    onoma: str,
    xyz: tuple[float, float, float],
    mikos: float,
    ypsos: float,
    pachos: float,
    typos: str | None = None,
) -> ifcopenshell.entity_instance:
    api = ifcopenshell.api
    e = api.run("root.create_entity", f, ifc_class=klasi, name=onoma, predefined_type=typos)
    rep = api.run("geometry.add_wall_representation", f, context=ctx, length=mikos, height=ypsos, thickness=pachos)
    api.run("geometry.assign_representation", f, product=e, representation=rep)
    m = np.eye(4)
    m[:3, 3] = xyz
    api.run("geometry.edit_object_placement", f, product=e, matrix=m, is_si=True)
    return e


def _ifc(tmp: Path) -> tuple[Path, str, str]:
    api = ifcopenshell.api
    f = api.run("project.create_file", version="IFC4")
    api.run("root.create_entity", f, ifc_class="IfcProject", name="P")
    api.run("unit.assign_unit", f)
    model = api.run("context.add_context", f, context_type="Model")
    ctx = api.run(
        "context.add_context",
        f,
        context_type="Model",
        context_identifier="Body",
        target_view="MODEL_VIEW",
        parent=model,
    )
    _stoixeio(f, ctx, "IfcWall", "toixos", (0, -4, 0), 4.0, 3.0, 0.3)  # εσωτερικός τοίχος: ορίζει το «μέσα»
    etics = _stoixeio(f, ctx, "IfcCovering", "etics", (0, 0, 0), 4.0, 3.0, 0.1, "CLADDING")
    _, ehi = _kouti(etics)
    elo, _ = _kouti(etics)
    # προφίλ βυθισμένο BYTHOS μέσα στην ETICS από την εξωτερική πλευρά
    prof = _stoixeio(f, ctx, "IfcMember", "ΔΙΑΚΟΣΜΗΤΙΚΗ_1", (1, 0, 0), 1.0, 0.2, 0.1)
    plo, phi = _kouti(prof)
    ylos = (ehi[1] - BYTHOS) - plo[1]
    m = np.eye(4)
    m[:3, 3] = (1, ylos, 0)
    api.run("geometry.edit_object_placement", f, product=prof, matrix=m, is_si=True)
    del elo, phi
    p = tmp / "eisodos.ifc"
    f.write(str(p))
    return p, str(etics.GlobalId), str(prof.GlobalId)


def test_metakinisi_5_ek(tmp_path: Path) -> None:
    p, ge, gp = _ifc(tmp_path)
    prin = ifcopenshell.open(str(p))
    e0 = _kouti(prin.by_guid(ge))
    p0 = _kouti(prin.by_guid(gp))
    ap = efarmose(p, tmp_path / "exodos.ifc", "v18", tmp_path / "anafora.json")
    assert [m["globalid"] for m in ap.metakinithikan] == [gp]
    assert ap.eurimata == []
    assert ap.metakinithikan[0]["metatopisi_m"] == pytest.approx(BYTHOS, abs=1e-4)
    meta = ifcopenshell.open(str(tmp_path / "exodos.ifc"))
    p1 = _kouti(meta.by_guid(gp))
    e1 = _kouti(meta.by_guid(ge))
    # η ETICS ίδια
    assert np.allclose(e0[0], e1[0]) and np.allclose(e0[1], e1[1])
    # το προφίλ μετακινήθηκε μόνο στον κάθετο άξονα κατά 5 εκ., η πίσω πλευρά ακουμπά στην εξωτερική επιφάνεια
    assert np.allclose(p1[0][[0, 2]], p0[0][[0, 2]])
    assert p1[0][1] - p0[0][1] == pytest.approx(BYTHOS, abs=1e-4)
    assert p1[0][1] == pytest.approx(e1[1][1], abs=1e-4)
    # Pset με την τιμή που χρησιμοποιήθηκε (ΠΑΡ-01)
    import ifcopenshell.util.element as uel

    ps = uel.get_psets(meta.by_guid(gp))["Pagonis_THKE03"]
    assert ps["Apostasi_m"] == 0.0 and "EAD 040083" in ps["Pigi"]
    assert json.loads((tmp_path / "anafora.json").read_text(encoding="utf-8"))["ana_opsi_kai_orofo"]


def test_den_grafei_pano_se_yparxon(tmp_path: Path) -> None:
    p, _, _ = _ifc(tmp_path)
    (tmp_path / "exodos.ifc").write_text("x")
    with pytest.raises(ValueError):
        efarmose(p, tmp_path / "exodos.ifc", "v18")


def test_entoli(tmp_path: Path) -> None:
    p, _, _ = _ifc(tmp_path)
    a = argparse.Namespace(ifc=str(p), ifc_exodos=str(tmp_path / "e.ifc"), ekdosi="v18", json_arxeio=None)
    assert entoli.trexe(a) == 0
    assert entoli.trexe(a) == 2  # η έξοδος υπάρχει πια
