"""ΟΠΗ-GLB-01 (#335): οι οπές δεν βγαίνουν ποτέ ως γεωμετρία στο GLB· ο φορέας βγαίνει κομμένος.

Πρότυπο IFC 4.3 (ISO 16739-1): το IfcFeatureElementSubtraction (IfcOpeningElement) αφαιρείται από τον φορέα του
μέσω IfcRelVoidsElement και δεν είναι αντικείμενο. Το fixture φτιάχνεται εδώ με το ifcopenshell: μία πλάκα
4 × 4 × 0,2 μ. (IfcTriangulatedFaceSet) με διαμπερή οπή 0,5 × 0,5 μ. στη μέση. Περνά όλη η αλυσίδα:
IFC → `vendor/claude_bim/ifc_se_montelo3d.py` (1.3) → `montelo_3d.json / .bin` → `montelo_3d_glb.py` → GLB.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path
from typing import Any

import pytest

np = pytest.importorskip("numpy")
ifcopenshell = pytest.importorskip("ifcopenshell")
pytest.importorskip("ifcopenshell.geom")

from pagonis_bim.glb_orofon import orofoi as pg  # noqa: E402

VENDOR_IFC = Path(__file__).resolve().parents[1] / "vendor" / "claude_bim" / "ifc_se_montelo3d.py"

# χιλ. (μονάδες του fixture)· η οπή περνά όλο το πάχος της πλάκας με περιθώριο 50 χιλ. πάνω και κάτω
PLAKA = (0.0, 0.0, 0.0, 4000.0, 4000.0, 200.0)
OPI = (1750.0, 1750.0, -50.0, 2250.0, 2250.0, 250.0)
GID_PLAKA = "0PLAKA0000000000000000"
GID_OPI = "0OPI000000000000000000"

_TRIGONA_KOUTIOU = [
    (1, 3, 2),
    (1, 4, 3),
    (5, 6, 7),
    (5, 7, 8),
    (1, 2, 6),
    (1, 6, 5),
    (4, 8, 7),
    (4, 7, 3),
    (1, 5, 8),
    (1, 8, 4),
    (2, 3, 7),
    (2, 7, 6),
]


def _kouti(f: Any, ctx: Any, bb: tuple[float, ...]) -> Any:
    x0, y0, z0, x1, y1, z1 = bb
    simeia = [
        (x0, y0, z0),
        (x1, y0, z0),
        (x1, y1, z0),
        (x0, y1, z0),
        (x0, y0, z1),
        (x1, y0, z1),
        (x1, y1, z1),
        (x0, y1, z1),
    ]
    fs = f.createIfcTriangulatedFaceSet(f.createIfcCartesianPointList3D(simeia), None, True, _TRIGONA_KOUTIOU)
    return f.createIfcProductDefinitionShape(
        None, None, [f.createIfcShapeRepresentation(ctx, "Body", "Tessellation", [fs])]
    )


def _thesi(f: Any, sxetiki: Any = None) -> Any:
    a = f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, 0.0)), None, None)
    return f.createIfcLocalPlacement(sxetiki, a)


def _ifc(diadromi: Path) -> Path:
    f = ifcopenshell.file(schema="IFC4")
    mm = f.createIfcSIUnit(None, "LENGTHUNIT", "MILLI", "METRE")
    ctx = f.createIfcGeometricRepresentationContext(
        None, "Model", 3, 1.0e-5, f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, 0.0))), None
    )
    erg = f.createIfcProject(
        ifcopenshell.guid.new(), None, "ΔΟΚΙΜΗ ΟΠΗΣ", None, None, None, None, [ctx], f.createIfcUnitAssignment([mm])
    )
    kt = f.createIfcBuilding(ifcopenshell.guid.new(), None, "ΚΤΙΡΙΟ", None, None, _thesi(f), None, None, None)
    # όροφος «01»: στάθμη L_OFS + 1·L_STEP = 0 (ifc_se_montelo3d) → διαδρομή ΟΡΟΦΟΣ_1, GLB montelo_3d_1.glb
    orofos = f.createIfcBuildingStorey(
        ifcopenshell.guid.new(), None, "01", None, None, _thesi(f, kt.ObjectPlacement), None, None, None, 0.0
    )
    f.createIfcRelAggregates(ifcopenshell.guid.new(), None, None, None, erg, [kt])
    f.createIfcRelAggregates(ifcopenshell.guid.new(), None, None, None, kt, [orofos])
    plaka = f.createIfcSlab(
        GID_PLAKA,
        None,
        "ΠΛΑΚΑ_ΔΟΚΙΜΗΣ",
        None,
        None,
        _thesi(f, orofos.ObjectPlacement),
        _kouti(f, ctx, PLAKA),
        None,
        "FLOOR",
    )
    f.createIfcRelContainedInSpatialStructure(ifcopenshell.guid.new(), None, None, None, [plaka], orofos)
    opi = f.createIfcOpeningElement(
        GID_OPI,
        None,
        "Οπή διέλευσης ΔΟΚΙΜΗΣ",
        None,
        None,
        _thesi(f, plaka.ObjectPlacement),
        _kouti(f, ctx, OPI),
        None,
        "OPENING",
    )
    f.createIfcRelVoidsElement(ifcopenshell.guid.new(), None, None, None, plaka, opi)
    f.write(str(diadromi))
    return diadromi


def _fortose_vendor() -> types.ModuleType:
    spec = importlib.util.spec_from_file_location("ifc_se_montelo3d", VENDOR_IFC)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def montelo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """IFC με πλάκα + οπή → montelo_3d.json / .bin με τον vendor μετατροπέα (ίδιο αρχείο, ίδια md5)."""
    mod = _fortose_vendor()
    exodos = tmp_path / "montelo"
    monkeypatch.setattr(sys, "argv", ["ifc_se_montelo3d.py", str(_ifc(tmp_path / "opi.ifc")), str(exodos)])
    mod.main()
    return exodos


@pytest.fixture()
def paragogos(monkeypatch: pytest.MonkeyPatch) -> types.ModuleType:
    if importlib.util.find_spec("meshoptimizer") is None:
        monkeypatch.setitem(sys.modules, "meshoptimizer", types.ModuleType("meshoptimizer"))
    return pg.fortose_paragogo()


def _antikeimena(montelo: Path) -> list[dict[str, Any]]:
    objs: list[dict[str, Any]] = json.loads((montelo / "montelo_3d.json").read_text(encoding="ascii"))["objs"]
    return objs


def _plegma(montelo: Path, o: dict[str, Any]) -> tuple[Any, Any]:
    data = (montelo / "montelo_3d.bin").read_bytes()
    off, n, ioff, nt, _ = o["seg"][0]
    P = np.frombuffer(data, np.float32, n * 3, off).reshape(-1, 3)
    I = np.frombuffer(data, np.uint32, nt * 3, ioff).reshape(-1, 3)  # noqa: E741
    return P, I


def _tomes_katakoryfis(P: Any, I: Any, x: float, z: float) -> int:  # noqa: E741
    """Τρίγωνα που τέμνει η κατακόρυφη (άξονας Y του C4D) στο (x, z) — προβολή στο επίπεδο XZ."""
    A, B, C = P[I[:, 0]], P[I[:, 1]], P[I[:, 2]]

    def cr(U: Any, V: Any) -> Any:
        return (V[:, 0] - U[:, 0]) * (z - U[:, 2]) - (V[:, 2] - U[:, 2]) * (x - U[:, 0])

    d1, d2, d3 = cr(A, B), cr(B, C), cr(C, A)
    mesa = ((d1 >= 0) & (d2 >= 0) & (d3 >= 0)) | ((d1 <= 0) & (d2 <= 0) & (d3 <= 0))
    return int(mesa.sum())


def test_kamia_opi_os_antikeimeno(montelo: Path) -> None:
    objs = _antikeimena(montelo)
    assert [o["gid"] for o in objs] == [GID_PLAKA]
    assert not any(o["ifc"].startswith("IfcOpeningElement") for o in objs)
    anafora = (montelo / "ifc_se_montelo3d_anafora.txt").read_text(encoding="utf-8")
    assert "κομμένοι 1 (οπές 1)" in anafora


def test_i_plaka_exei_trypa(montelo: Path) -> None:
    (plaka,) = _antikeimena(montelo)
    P, I = _plegma(montelo, plaka)  # noqa: E741
    assert plaka["nt"] > 12  # ακέραιο κουτί = 12 τρίγωνα· με τρύπα περισσότερα
    # C4D σε εκ.: X = x/10 + TX, Z = y/10 + TZ (ifc_se_montelo3d)
    vendor = _fortose_vendor()
    tx, tz = vendor.TX, vendor.TZ
    kentro_opis = (200.0 + tx, 200.0 + tz)
    assert _tomes_katakoryfis(P, I, *kentro_opis) == 0  # μέση της οπής: περνά κανείς χωρίς να βρει πλάκα
    assert _tomes_katakoryfis(P, I, 30.0 + tx, 70.0 + tz) == 2  # στο συμπαγές μέρος: πάνω και κάτω όψη
    # τα όρια μένουν της πλάκας (η οπή δεν προσθέτει γεωμετρία έξω από τον φορέα)
    assert plaka["bb"] == pytest.approx([tx, 0.0, tz, 400.0 + tx, 20.0, 400.0 + tz], abs=0.01)


def test_glb_xoris_opi(montelo: Path, tmp_path: Path, paragogos: types.ModuleType) -> None:
    pg.paragogi(montelo, tmp_path / "glb", paragogos=paragogos)
    fts = pg.features((tmp_path / "glb" / "montelo_3d_1.glb").read_bytes())
    assert [ft["gid"] for ft in fts] == [GID_PLAKA]
    assert fts[0]["t"] > 12
    assert not any("Οπή" in ft["n"] or ft["gid"] == GID_OPI for ft in fts)
