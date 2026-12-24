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


def _lista(f: Any, onoma: str, v: list[Any], tp: str = "IfcReal") -> Any:
    return f.create_entity("IfcPropertyListValue", Name=onoma, ListValues=[f.create_entity(tp, x) for x in v])


def _mia(f: Any, onoma: str, v: Any, tp: str) -> Any:
    return f.create_entity("IfcPropertySingleValue", Name=onoma, NominalValue=f.create_entity(tp, v))


def _arthrosi(f: Any, e: Any, idiotites: list[Any]) -> None:
    f.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=ifcopenshell.guid.new(),
        RelatedObjects=[e],
        RelatingPropertyDefinition=f.create_entity(
            "IfcPropertySet", GlobalId=ifcopenshell.guid.new(), Name="PAGONIS_Arthrosi", HasProperties=idiotites
        ),
    )


def _ifc(p: Path) -> dict[str, str]:
    """Αρχείο σε mm (μονάδα της `unit.assign_unit`)."""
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
    # συρτάρι: μία άρθρωση, όριο IfcLengthMeasure σε mm → μέτρα
    sy = _stoixeio(f, "IfcFurniture", "Συρτάρι", (2.0, 0.0, 1.0))
    _arthrosi(
        f,
        sy,
        [
            _mia(f, "JointType", "PRISMATIC", "IfcLabel"),
            _lista(f, "AxisLocation", [0.0, 0.0, 0.0]),
            _lista(f, "AxisDirection", [0.0, 1.0, 0.0]),
            _mia(f, "LowerLimit", 0.0, "IfcLengthMeasure"),
            _mia(f, "UpperLimit", 400.0, "IfcLengthMeasure"),
            _mia(f, "DefaultValue", 0.0, "IfcNormalisedRatioMeasure"),
            _mia(f, "Mode", "ANOIGMA", "IfcLabel"),
        ],
    )
    # ανοιγόμενο-ανακλινόμενο USERDEFINED: δύο αρθρώσεις, θέση ≠ 0 και στροφή 90° γύρω από το Z
    ak = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcWindow", name="Π3")
    m = np.array([[0.0, -1.0, 0.0, 3.0], [1.0, 0.0, 0.0, 4.0], [0.0, 0.0, 1.0, 1.0], [0.0, 0.0, 0.0, 1.0]])
    ifcopenshell.api.run("geometry.edit_object_placement", f, product=ak, matrix=m, is_si=True)
    _arthrosi(
        f,
        ak,
        [
            _lista(f, "JointType", ["REVOLUTE", "REVOLUTE"], "IfcLabel"),
            _lista(f, "AxisLocation", [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]),  # mm, τοπικά
            _lista(f, "AxisDirection", [0.0, 0.0, 1.0, 1.0, 0.0, 0.0]),
            _lista(f, "LowerLimit", [0.0, 0.0], "IfcPlaneAngleMeasure"),
            _lista(f, "UpperLimit", [90.0, 12.0], "IfcPlaneAngleMeasure"),
            _mia(f, "DefaultValue", 0.0, "IfcNormalisedRatioMeasure"),
            _lista(f, "Mode", ["ANOIGMA", "ANAKLISI"], "IfcLabel"),
        ],
    )
    # ασυνεπές: 2 τύποι, 3 όρια ⇒ δεν γράφεται, πάει στα προβλήματα
    la = _stoixeio(f, "IfcFurniture", "Λάθος", (0, 0, 0))
    _arthrosi(
        f,
        la,
        [
            _lista(f, "JointType", ["REVOLUTE", "REVOLUTE"], "IfcLabel"),
            _lista(f, "LowerLimit", [0.0, 0.0, 0.0], "IfcPlaneAngleMeasure"),
        ],
    )
    f.write(str(p))
    return {
        "porta": porta.GlobalId,
        "parathyro": par.GlobalId,
        "rolo": rolo.GlobalId,
        "syrtari": sy.GlobalId,
        "anaklisi": ak.GlobalId,
        "lathos": la.GlobalId,
    }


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
    index = {"orofoi": [{"id": "0"}], "goneis": [{"gid": "Γ"}], "koufomata": [{"gid": "Κ"}]}
    (d / "montelo_3d_index.json").write_text(json.dumps(index), encoding="utf-8")
    return d


def _fts(p: Path) -> dict[str, Any]:
    js, _ = diavase_glb(p.read_bytes())
    return {f["n"]: f for f in js["meshes"][0]["extras"]["features"]}


# ό,τι ελέγχει το `apoPedioArth` / `elegxosArthrosis` του pagonis-elegxoi `public/v3/arthroseis.js`
TYPOI_JS = {"REVOLUTE", "PRISMATIC", "ROLL"}


def _dianysma(v: Any) -> bool:
    return isinstance(v, list) and len(v) == 3 and all(isinstance(x, float | int) and np.isfinite(x) for x in v)


def _sxhma_viewer(ft: dict[str, Any]) -> None:
    if "operationType" in ft:
        assert isinstance(ft["operationType"], str)
    if "arth" in ft:
        assert isinstance(ft["arth"], list) and ft["arth"]
        for a in ft["arth"]:
            assert a["JointType"] in TYPOI_JS
            assert _dianysma(a["AxisLocation"]) and _dianysma(a["AxisDirection"])
            assert isinstance(a["LowerLimit"], float) and isinstance(a["UpperLimit"], float)


def _konta(a: list[float], b: list[float]) -> bool:
    return bool(np.allclose(a, b, atol=1e-9))


def test_arthroseis(tmp_path: Path) -> None:
    ifc = tmp_path / "m.ifc"
    g = _ifc(ifc)
    eis = _fakelos(tmp_path, g)
    a = efarmose(eis, ifc, tmp_path / "exo")
    f = _fts(tmp_path / "exo" / "montelo_3d_0.glb")
    for ft in f.values():
        _sxhma_viewer(ft)
    assert f["porta"]["operationType"] == "SINGLE_SWING_LEFT"
    # (x, y, z) IFC → (x, z, −y) 3D· πλάτος / ύψος από το IFC (mm → m)
    assert f["porta"]["plaisio"]["arxi"] == [1.0, 0.5, -2.0]
    assert f["porta"]["plaisio"]["platos"] == 0.9 and f["porta"]["plaisio"]["ypsos"] == 2.1
    assert f["parathyro"]["operationType"] == "TILTANDTURNRIGHTHAND"
    assert "operationType" not in f["rolo"]  # SHUTTER δεν είναι τρόπος λειτουργίας
    (sy,) = f["syrtari"]["arth"]
    assert sy["JointType"] == "PRISMATIC" and sy["Mode"] == "ANOIGMA"
    assert sy["UpperLimit"] == 0.4  # IfcLengthMeasure 400 mm → m
    assert _konta(sy["AxisLocation"], [2.0, 1.0, 0.0]) and _konta(sy["AxisDirection"], [0.0, 0.0, -1.0])
    assert "operationType" not in f["χ"] and "arth" not in f["porta"]
    assert "arth" not in f["lathos"]
    assert a.anafora["provlimata"] == [
        {"gid": g["lathos"], "onoma": "Λάθος", "provlima": "LowerLimit: 3 τιμές για 2 αρθρώσεις"}
    ]
    assert a.anafora["pigi_ifc"]["sha256"]
    # γονείς / κουφώματα του glb-klasi μένουν, το GLB παίρνει νέο sha256
    idx = json.loads((tmp_path / "exo" / "montelo_3d_index.json").read_text(encoding="utf-8"))
    assert idx["goneis"] == [{"gid": "Γ"}] and idx["koufomata"] == [{"gid": "Κ"}]
    assert idx["orofoi"][0]["sha256"] and idx["pigi"]["sha256"] == a.anafora["pigi_ifc"]["sha256"]


def test_dyo_arthroseis_se_thesi_kai_mm(tmp_path: Path) -> None:
    """Δύο αρθρώσεις σε στοιχείο στο (3, 4, 1) m με στροφή 90°: δύο εγγραφές, άξονες σε κόσμο, γωνίες σε μοίρες."""
    ifc = tmp_path / "m.ifc"
    g = _ifc(ifc)
    efarmose(_fakelos(tmp_path, g), ifc, tmp_path / "exo")
    an, ak = _fts(tmp_path / "exo" / "montelo_3d_0.glb")["anaklisi"]["arth"]
    assert (an["Mode"], ak["Mode"]) == ("ANOIGMA", "ANAKLISI")
    assert (an["UpperLimit"], ak["UpperLimit"]) == (90.0, 12.0)  # μοίρες, όχι μέτρα
    assert an["DefaultValue"] == ak["DefaultValue"] == 0.0  # μία τιμή ισχύει για όλες
    # αρχή του τοπικού = θέση του στοιχείου (mm → m): IFC (3, 4, 1) → 3D (3, 1, −4)
    assert _konta(an["AxisLocation"], [3.0, 1.0, -4.0]) and _konta(ak["AxisLocation"], [3.0, 1.0, -4.0])
    # κατακόρυφος άξονας μένει κατακόρυφος· τοπικός +X με στροφή 90° γίνεται +Y του IFC → −Z του 3D
    assert _konta(an["AxisDirection"], [0.0, 1.0, 0.0])
    assert _konta(ak["AxisDirection"], [0.0, 0.0, -1.0])


def test_entoli_kai_apagoreusi(tmp_path: Path) -> None:
    ifc = tmp_path / "m.ifc"
    g = _ifc(ifc)
    eis = _fakelos(tmp_path, g)
    assert main(["glb-arthroseis", str(eis), str(ifc), str(tmp_path / "exo")]) == 0
    assert main(["glb-arthroseis", str(eis), str(ifc), str(eis / "ent")]) == 2


def _ifc_gonia(monada: str | None, ano: float) -> Any:
    """Παράθυρο με μία REVOLUTE· όριο IfcPlaneAngleMeasure στη μονάδα γωνίας του έργου (None: χωρίς PLANEANGLEUNIT)."""
    import ifcopenshell.api.unit

    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcProject", name="Γ")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "METERS"})
    if monada == "RADIAN":
        ifcopenshell.api.unit.assign_unit(f, units=[ifcopenshell.api.unit.add_si_unit(f, unit_type="PLANEANGLEUNIT")])
    elif monada == "DEGREE":
        ifcopenshell.api.unit.assign_unit(f, units=[ifcopenshell.api.unit.add_conversion_based_unit(f, name="degree")])
    par = _stoixeio(f, "IfcWindow", "Π", (0, 0, 0))
    _arthrosi(
        f,
        par,
        [
            _mia(f, "JointType", "REVOLUTE", "IfcLabel"),
            _lista(f, "AxisLocation", [0.0, 0.0, 0.0]),
            _lista(f, "AxisDirection", [0.0, 0.0, 1.0]),
            _mia(f, "LowerLimit", 0.0, "IfcPlaneAngleMeasure"),
            _mia(f, "UpperLimit", ano, "IfcPlaneAngleMeasure"),
        ],
    )
    return f, par.GlobalId


def test_gonies_stis_moires_apo_ti_monada_tou_ergou() -> None:
    """#365: όρια IfcPlaneAngleMeasure → μοίρες με την PLANEANGLEUNIT του έργου (RADIAN ⇒ ×180/π)."""
    import math

    from pagonis_bim.glb_arthroseis.arthroseis import arthroseis_ifc, moires_ana_monada

    for monada, ano in (("RADIAN", math.pi / 2), ("DEGREE", 90.0), (None, 90.0)):
        f, gid = _ifc_gonia(monada, ano)
        assert math.isclose(moires_ana_monada(f), 180.0 / math.pi if monada == "RADIAN" else 1.0)
        (a,) = arthroseis_ifc(f)[gid]["arth"]
        assert a["LowerLimit"] == 0.0 and math.isclose(a["UpperLimit"], 90.0), (monada, a)
