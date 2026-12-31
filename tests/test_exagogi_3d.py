"""#553: η `exagogi-3d` αλλάζει μόνο τον χρόνο. Η έξοδος είναι του παραγωγού, και ξανακόβεται ό,τι άλλαξε."""

from __future__ import annotations

import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

ifcopenshell = pytest.importorskip("ifcopenshell")
pytest.importorskip("ifcopenshell.geom")

import pagonis_bim.exagogi_3d as ex  # noqa: E402
from pagonis_bim.cli import main  # noqa: E402

GID = {"a": "0PLAKA000000000000000A", "b": "0PLAKA000000000000000B"}
_KATHE_FORA = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d|χρόνος [\d.]+ s")


def _kouti(f: Any, ctx: Any, x: float, y: float, z: float) -> Any:
    """Κουτί x × y × z χιλ. γύρω από την αρχή των αξόνων."""
    simeia = [(i * x / 2, j * y / 2, k * z / 2) for k in (-1, 1) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    t = [(1, 3, 2), (1, 4, 3), (5, 6, 7), (5, 7, 8), (1, 2, 6), (1, 6, 5)]
    t += [(4, 8, 7), (4, 7, 3), (1, 5, 8), (1, 8, 4), (2, 3, 7), (2, 7, 6)]
    fs = f.createIfcTriangulatedFaceSet(f.createIfcCartesianPointList3D(simeia), None, True, t)
    return f.createIfcProductDefinitionShape(
        None, None, [f.createIfcShapeRepresentation(ctx, "Body", "Tessellation", [fs])]
    )


def _thesi(f: Any, sxetiki: Any = None, x: float = 0.0) -> Any:
    a = f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((x, 0.0, 0.0)), None, None)
    return f.createIfcLocalPlacement(sxetiki, a)


def _trypa(f: Any, foreas: Any, sxima: Any, x: float = 0.0) -> Any:
    guid = ifcopenshell.guid.new
    o = f.createIfcOpeningElement(guid(), None, "ΟΠΗ", None, None, _thesi(f, foreas.ObjectPlacement, x), sxima)
    f.createIfcRelVoidsElement(guid(), None, None, None, foreas, o)
    return o


def _ifc(p: Path, allagi: Callable[[Any, Any], None] | None = None) -> Path:
    """Δύο πλάκες 4 × 4 × 0,2 μ., κάθε μία με μία οπή. `allagi`: τι αλλάζει στο μοντέλο πριν γραφτεί."""
    f, guid = ifcopenshell.file(schema="IFC4"), ifcopenshell.guid.new
    ctx = f.createIfcGeometricRepresentationContext(None, "Model", 3, 1.0e-5, _thesi(f).RelativePlacement, None)
    mm = f.createIfcUnitAssignment([f.createIfcSIUnit(None, "LENGTHUNIT", "MILLI", "METRE")])
    ergo = f.createIfcProject(guid(), None, "ΔΟΚΙΜΗ", None, None, None, None, [ctx], mm)
    ktirio = f.createIfcBuilding(guid(), None, "ΚΤΙΡΙΟ", None, None, _thesi(f))
    orofos = f.createIfcBuildingStorey(guid(), None, "01", None, None, _thesi(f, ktirio.ObjectPlacement))
    f.createIfcRelAggregates(guid(), None, None, None, ergo, [ktirio])
    f.createIfcRelAggregates(guid(), None, None, None, ktirio, [orofos])
    plakes = []
    for i, (onoma, gid) in enumerate(GID.items()):
        thesi = _thesi(f, orofos.ObjectPlacement, i * 6000.0)
        plakes.append(f.createIfcSlab(gid, None, onoma, None, None, thesi, _kouti(f, ctx, 4000.0, 4000.0, 200.0)))
        _trypa(f, plakes[-1], _kouti(f, ctx, 500.0, 500.0, 300.0))
    f.createIfcRelContainedInSpatialStructure(guid(), None, None, None, plakes, orofos)
    if allagi is not None:
        allagi(f, ctx)
    f.write(str(p))
    return p


def _exodos(d: Path) -> dict[str, bytes | str]:
    """Όσα γράφτηκαν. Από την αναφορά λείπουν μόνο η ώρα και η διάρκεια."""
    return {
        p.name: _KATHE_FORA.sub("", p.read_text(encoding="utf-8")) if p.suffix == ".txt" else p.read_bytes()
        for p in sorted(d.iterdir())
    }


def _paragogos(ifc: Path, exodos: Path) -> dict[str, bytes | str]:
    subprocess.run([sys.executable, "-X", "utf8", str(ex.PARAGOGOS), str(ifc), str(exodos)], check=True)
    return _exodos(exodos)


def _megali_opi(f: Any, ctx: Any) -> None:
    f.by_type("IfcOpeningElement")[0].Representation = _kouti(f, ctx, 9000.0, 9000.0, 900.0)


def _metakinisi_opis(f: Any, _: Any) -> None:
    f.by_type("IfcOpeningElement")[0].ObjectPlacement.RelativePlacement.Location.Coordinates = (700.0, 0.0, 0.0)


def _metakinisi_forea(f: Any, _: Any) -> None:
    f.by_guid(GID["a"]).ObjectPlacement.RelativePlacement.Location.Coordinates = (0.0, 9000.0, 0.0)


def _allo_paxos(f: Any, ctx: Any) -> None:
    f.by_guid(GID["a"]).Representation = _kouti(f, ctx, 4000.0, 4000.0, 250.0)


def _deyteri_opi(f: Any, ctx: Any) -> None:
    _trypa(f, f.by_guid(GID["a"]), _kouti(f, ctx, 300.0, 300.0, 300.0), 1200.0)


def _opi_se_synolo(f: Any, ctx: Any) -> None:
    a = f.by_guid(GID["a"])
    synolo = f.createIfcElementAssembly(ifcopenshell.guid.new(), None, "ΣΥΝΟΛΟ", None, None, a.ObjectPlacement)
    f.createIfcRelAggregates(ifcopenshell.guid.new(), None, None, None, synolo, [a])
    _trypa(f, synolo, _kouti(f, ctx, 300.0, 300.0, 300.0), 1200.0)


ALLAGES = [_megali_opi, _metakinisi_opis, _metakinisi_forea, _allo_paxos, _deyteri_opi, _opi_se_synolo]


@pytest.mark.parametrize("nimata", [1, 4])
def test_idia_exodos_me_ton_paragogo(tmp_path: Path, nimata: int) -> None:
    ifc, db = _ifc(tmp_path / "m.ifc"), tmp_path / "a" / "kopes.sqlite"
    anafora = _paragogos(ifc, tmp_path / "p")
    argv = list(sys.argv)
    assert ex.exagogi(ifc, tmp_path / "x", nimata=nimata) == ex.Metrisi(0, 2)
    assert ex.exagogi(ifc, tmp_path / "1", apothiki=db, nimata=nimata) == ex.Metrisi(0, 2)
    assert ex.exagogi(ifc, tmp_path / "2", apothiki=db, nimata=nimata) == ex.Metrisi(2, 0)
    assert _exodos(tmp_path / "x") == _exodos(tmp_path / "1") == _exodos(tmp_path / "2") == anafora
    assert sys.argv == argv


@pytest.mark.parametrize("allagi", ALLAGES)
def test_xanakovetai_mono_oti_allaxe(tmp_path: Path, allagi: Callable[[Any, Any], None]) -> None:
    db = tmp_path / "kopes.sqlite"
    ex.exagogi(_ifc(tmp_path / "prin.ifc"), tmp_path / "0", apothiki=db)
    ifc = _ifc(tmp_path / "meta.ifc", allagi)
    m = ex.exagogi(ifc, tmp_path / "1", apothiki=db)
    assert m.etoima == 1  # η δεύτερη πλάκα δεν άλλαξε, παρότι οι αριθμοί γραμμών και τα GlobalId των οπών άλλαξαν
    assert _exodos(tmp_path / "1") == _paragogos(ifc, tmp_path / "p")


def test_metakinisi_forea_me_opi_pou_menei_sti_thesi_tis(tmp_path: Path) -> None:
    """Η θέση της οπής δεν κρέμεται από τον φορέα: όταν μετακινείται μόνο εκείνος, η οπή πέφτει σε άλλο σημείο του."""

    def opi_ston_orofo(f: Any, _: Any) -> None:
        orofos = f.by_type("IfcBuildingStorey")[0]
        f.by_type("IfcOpeningElement")[0].ObjectPlacement = _thesi(f, orofos.ObjectPlacement)

    def kai_metakinisi(f: Any, ctx: Any) -> None:
        opi_ston_orofo(f, ctx)
        f.by_guid(GID["a"]).ObjectPlacement.RelativePlacement.Location.Coordinates = (0.0, 1000.0, 0.0)

    db = tmp_path / "kopes.sqlite"
    ex.exagogi(_ifc(tmp_path / "prin.ifc", opi_ston_orofo), tmp_path / "0", apothiki=db)
    ifc = _ifc(tmp_path / "meta.ifc", kai_metakinisi)
    assert ex.exagogi(ifc, tmp_path / "1", apothiki=db) == ex.Metrisi(1, 1)
    assert _exodos(tmp_path / "1") == _paragogos(ifc, tmp_path / "p")


def test_oti_den_vgike_to_kovei_o_paragogos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ifc = _ifc(tmp_path / "m.ifc")
    monkeypatch.setattr(ex, "_kopse", lambda *_: iter(()))
    assert ex.exagogi(ifc, tmp_path / "1") == ex.Metrisi(0, 0)
    assert _exodos(tmp_path / "1") == _paragogos(ifc, tmp_path / "p")


def test_allos_paragogos_xanakovei_ola(tmp_path: Path) -> None:
    ifc, db = _ifc(tmp_path / "m.ifc"), tmp_path / "kopes.sqlite"
    ex.exagogi(ifc, tmp_path / "1", apothiki=db)
    allos = tmp_path / "allos.py"
    allos.write_bytes(ex.PARAGOGOS.read_bytes() + b"\n# 2\n")
    assert ex.exagogi(ifc, tmp_path / "2", apothiki=db, paragogos=allos) == ex.Metrisi(0, 2)


def test_entoli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = _ifc(tmp_path / "m.ifc")
    assert main(["exagogi-3d", str(ifc), str(tmp_path / "1"), "--nimata", "2", "--anatheorisi", "P07"]) == 0
    assert "0 έτοιμα · 2 κόπηκαν" in capsys.readouterr().out
    assert main(["exagogi-3d", str(tmp_path / "leipei.ifc"), str(tmp_path / "2")]) == 2
    assert main(["exagogi-3d", str(ifc), str(tmp_path / "2"), "--nimata", "0"]) == 2
    assert not (tmp_path / "2").exists()
