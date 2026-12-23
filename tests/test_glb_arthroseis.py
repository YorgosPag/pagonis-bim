"""ΚΙΝ-01-Α (#338): operationType / plaisio / arth στα features — συνθετικό IFC (πόρτα, παράθυρο, ρολό, συρτάρι)."""

from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.api.project
import numpy as np

from pagonis_bim.cli import main
from pagonis_bim.glb_arthroseis import efarmose
from pagonis_bim.glb_klasi import diavase_glb


def _stoixeio(f: Any, klasi: str, onoma: str, thesi: tuple[float, float, float]) -> Any:
    e = ifcopenshell.api.run("root.create_entity", f, ifc_class=klasi, name=onoma)
    m = np.eye(4)
    m[:3, 3] = thesi
    ifcopenshell.api.run("geometry.edit_object_placement", f, product=e, matrix=m, is_si=True)
    return e


def _lista(f: Any, onoma: str, v: list[float]) -> Any:
    return f.create_entity("IfcPropertyListValue", Name=onoma, ListValues=[f.create_entity("IfcReal", x) for x in v])


def _ifc(p: Path) -> dict[str, str]:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcProject", name="Δ")
    ifcopenshell.api.run("unit.assign_unit", f)
    porta = _stoixeio(f, "IfcDoor", "Π1", (1.0, 2.0, 0.5))
    porta.OperationType = "SINGLE_SWING_LEFT"
    porta.OverallWidth, porta.OverallHeight = 900.0, 2100.0  # mm του αρχείου
    par = _stoixeio(f, "IfcWindow", "Π2", (0, 0, 0))
    tp = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcWindowType", name="ΤΠ")
    tp.PartitioningType = "SINGLE_PANEL"
    ifcopenshell.api.run("type.assign_type", f, related_objects=[par], relating_type=tp)
    ps = f.create_entity(
        "IfcWindowPanelProperties",
        GlobalId=ifcopenshell.guid.new(),
        Name="Φύλλο",
        OperationType="TILTANDTURNRIGHTHAND",
        PanelPosition="LEFT",
    )
    tp.HasPropertySets = [ps]
    rolo = _stoixeio(f, "IfcShadingDevice", "Ρολό", (0, 0, 0))
    rolo.PredefinedType = "SHUTTER"
    sy = _stoixeio(f, "IfcFurniture", "Συρτάρι", (2.0, 0.0, 1.0))
    pset = ifcopenshell.api.run("pset.add_pset", f, product=sy, name="PAGONIS_Arthrosi")
    ifcopenshell.api.run(
        "pset.edit_pset",
        f,
        pset=pset,
        properties={
            "JointType": "PRISMATIC",
            "AxisLocation": _lista(f, "AxisLocation", [0.0, 0.0, 0.0]),
            "AxisDirection": _lista(f, "AxisDirection", [0.0, 1.0, 0.0]),
            "LowerLimit": 0.0,
            "UpperLimit": 0.4,
            "DefaultValue": 0.0,
            "Mode": "ANOIGMA",
        },
    )
    f.write(str(p))
    return {"porta": porta.GlobalId, "parathyro": par.GlobalId, "rolo": rolo.GlobalId, "syrtari": sy.GlobalId}


def _glb(features: list[dict[str, Any]]) -> bytes:
    js = {"asset": {"version": "2.0"}, "meshes": [{"primitives": [], "extras": {"features": features}}]}
    b = json.dumps(js, separators=(",", ":")).encode()
    b += b" " * ((-len(b)) % 4)
    soma = struct.pack("<II", len(b), 0x4E4F534A) + b
    return struct.pack("<III", 0x46546C67, 2, 12 + len(soma)) + soma


def _fakelos(tmp: Path, g: dict[str, str]) -> Path:
    d = tmp / "glb"
    d.mkdir()
    (d / "montelo_3d_0.glb").write_bytes(_glb([{"n": k, "gid": v} for k, v in g.items()] + [{"n": "χ"}]))
    return d


def _fts(p: Path) -> dict[str, Any]:
    js, _ = diavase_glb(p.read_bytes())
    return {f["n"]: f for f in js["meshes"][0]["extras"]["features"]}


def test_arthroseis(tmp_path: Path) -> None:
    ifc = tmp_path / "m.ifc"
    g = _ifc(ifc)
    eis = _fakelos(tmp_path, g)
    a = efarmose(eis, ifc, tmp_path / "exo")
    f = _fts(tmp_path / "exo" / "montelo_3d_0.glb")
    assert f["porta"]["operationType"] == {"OperationType": "SINGLE_SWING_LEFT"}
    # (x, y, z) IFC → (x, z, −y) 3D· πλάτος / ύψος από το IFC
    assert f["porta"]["plaisio"]["arxi"] == [1.0, 0.5, -2.0]
    assert f["porta"]["plaisio"]["platos"] == 0.9 and f["porta"]["plaisio"]["ypsos"] == 2.1
    assert f["parathyro"]["operationType"] == {
        "PartitioningType": "SINGLE_PANEL",
        "panel_OperationType": "TILTANDTURNRIGHTHAND",
        "panel_PanelPosition": "LEFT",
    }
    assert f["rolo"]["operationType"] == {"PredefinedType": "SHUTTER"}
    ar = f["syrtari"]["arth"]
    assert ar["JointType"] == "PRISMATIC" and ar["Mode"] == "ANOIGMA" and ar["UpperLimit"] == 0.4
    assert ar["AxisLocation"] == [2.0, 1.0, -0.0] or ar["AxisLocation"] == [2.0, 1.0, 0.0]
    assert ar["AxisDirection"] == [0.0, 0.0, -1.0]
    assert "operationType" not in f["χ"] and "arth" not in f["porta"]
    assert a.anafora["pigi_ifc"]["sha256"]
    assert a.anafora["stoixeia_ifc"] == 4


def test_entoli_kai_apagoreusi(tmp_path: Path) -> None:
    ifc = tmp_path / "m.ifc"
    g = _ifc(ifc)
    eis = _fakelos(tmp_path, g)
    assert main(["glb-arthroseis", str(eis), str(ifc), str(tmp_path / "exo")]) == 0
    assert main(["glb-arthroseis", str(eis), str(ifc), str(eis / "ent")]) == 2
