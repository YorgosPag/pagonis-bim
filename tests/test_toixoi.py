"""ΤΟΙΧ-01: χωρισμός ενιαίων ζωνών τοιχοποιίας σε ένα IfcWall ανά συνεκτικό κομμάτι (συνθετικό IFC της μετατροπής)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.util.element as uel
import ifcopenshell.validate
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.toixoi import kommatia, ogkos, xorismos

Kouti = tuple[float, float, float, float, float, float]
_TRI = [
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
]  # fmt: skip


def _mesh(koutia: list[Kouti]) -> tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]:
    """Κουτιά σε ένα τριγωνικό στερεό· κορυφές με ίδιες συντεταγμένες γίνονται κοινές (όπως η μετατροπή)."""
    simeia: list[tuple[float, float, float]] = []
    thesi: dict[tuple[float, float, float], int] = {}
    tri: list[tuple[int, int, int]] = []
    for x0, y0, z0, x1, y1, z1 in koutia:
        k = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        idx = []
        for p in k:
            if p not in thesi:
                thesi[p] = len(simeia)
                simeia.append(p)
            idx.append(thesi[p])
        tri.extend((idx[a] + 1, idx[b] + 1, idx[c] + 1) for a, b, c in _TRI)
    return simeia, tri


ZONI: list[Kouti] = [
    (0.0, 0.0, 0.0, 4000.0, 100.0, 3000.0),  # ευθύγραμμος
    (0.0, 2000.0, 0.0, 3000.0, 2100.0, 3000.0),  # ευθύγραμμος, δεν ακουμπά τον πρώτο
    (6000.0, 0.0, 0.0, 7000.0, 100.0, 3000.0),  # Γ: δύο κουτιά με κοινές κορυφές
    (6900.0, 100.0, 0.0, 7000.0, 1000.0, 3000.0),
]


def ftiaxe(diadromi: Path, *, me_anoigma: bool = False) -> Path:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="TOIX")
    ifcopenshell.api.unit.assign_unit(f)  # mm
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
    orofos.Elevation = 3000.0
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)
    xroma = f.create_entity("IfcColourRgb", Red=0.8, Green=0.4, Blue=0.3)
    skiasi = f.create_entity("IfcSurfaceStyleShading", SurfaceColour=xroma)
    styl = f.create_entity("IfcSurfaceStyle", Name="Τούβλο", Side="BOTH", Styles=[skiasi])
    mat = ifcopenshell.api.material.add_material(f, name="Τούβλο 10")

    def toixos(onoma: str, koutia: list[Kouti]) -> Any:
        t = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWall", name=onoma, predefined_type="PARTITIONING")
        ifcopenshell.api.spatial.assign_container(f, products=[t], relating_structure=orofos)
        ifcopenshell.api.geometry.edit_object_placement(f, product=t)
        simeia, tri = _mesh(koutia)
        cl = f.create_entity("IfcCartesianPointList3D", CoordList=simeia)
        fs = f.create_entity("IfcTriangulatedFaceSet", Coordinates=cl, Closed=True, CoordIndex=tri)
        f.create_entity("IfcStyledItem", Item=fs, Styles=[styl])
        sr = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=soma,
            RepresentationIdentifier="Body",
            RepresentationType="Tessellation",
            Items=[fs],
        )
        t.Representation = f.create_entity("IfcProductDefinitionShape", Representations=[sr])
        f.create_entity("IfcPresentationLayerAssignment", Name="ΤΟΙΧΟΠΟΙΙΕΣ", AssignedItems=[sr])
        ifcopenshell.api.material.assign_material(f, products=[t], material=mat)
        ps = ifcopenshell.api.pset.add_pset(f, product=t, name="Pset_WallCommon")
        ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"IsExternal": False, "LoadBearing": False})
        return t

    toixos("ΕΣΩΤ_ΤΟΙΧΟΠΟΙΙΕΣ_10_1", ZONI)
    monos = toixos("ΤΟΙΧΟΣ_ΜΟΝΟΣ", [ZONI[0]])
    if me_anoigma:
        zoni2 = toixos("ΖΩΝΗ_ΜΕ_ΑΝΟΙΓΜΑ", ZONI[:2])
        op = ifcopenshell.api.root.create_entity(f, ifc_class="IfcOpeningElement", name="Ο1")
        f.create_entity(
            "IfcRelVoidsElement",
            GlobalId=ifcopenshell.guid.new(),
            RelatingBuildingElement=zoni2,
            RelatedOpeningElement=op,
        )
    eksothesi = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWall", name="ΕΞΩΘΗΣΗ")
    ifcopenshell.api.spatial.assign_container(f, products=[eksothesi], relating_structure=orofos)
    ifcopenshell.api.geometry.edit_object_placement(f, product=eksothesi)
    rep = ifcopenshell.api.geometry.add_wall_representation(f, context=soma, length=2.0, height=3.0, thickness=0.1)
    ifcopenshell.api.geometry.assign_representation(f, product=eksothesi, representation=rep)
    assert monos is not None
    p = diadromi / "toixoi.ifc"
    f.write(str(p))
    return p


def test_kommatia_kai_ogkos() -> None:
    simeia, tri = _mesh(ZONI)
    s = np.asarray(simeia, dtype=np.float64)
    t = np.asarray(tri, dtype=np.int64) - 1
    assert sorted(len(o) for o in kommatia(t, s)) == [12, 12, 24]
    assert ogkos(s, t) == pytest.approx((4000 * 100 + 3000 * 100 + 1000 * 100 + 100 * 900) * 3000)


def test_xorismos_zonis(tmp_path: Path) -> None:
    eisodos = ftiaxe(tmp_path)
    prin = eisodos.read_bytes()
    a = xorismos(eisodos, tmp_path / "exodos.ifc")
    assert eisodos.read_bytes() == prin  # η είσοδος μόνο διαβάζεται
    f = ifcopenshell.open(str(a.arxeio))
    zoni = next(w for w in f.by_type("IfcWall") if w.Name == "ΕΣΩΤ_ΤΟΙΧΟΠΟΙΙΕΣ_10_1")
    assert zoni.Representation is None
    meri = [m for r in zoni.IsDecomposedBy for m in r.RelatedObjects]
    assert len(meri) == 3
    assert {m.Name for m in meri} == {f"ΕΣΩΤ_ΤΟΙΧΟΠΟΙΙΕΣ_10_1_0{i}" for i in (1, 2, 3)}
    ly = f.by_type("IfcPresentationLayerAssignment")[0]
    for m in meri:
        assert m.PredefinedType == "PARTITIONING"
        assert not m.ContainedInStructure and uel.get_aggregate(m) == zoni
        assert uel.get_material(m).Name == "Τούβλο 10"
        assert uel.get_pset(m, "Pset_WallCommon")["LoadBearing"] is False
        sr = m.Representation.Representations[0]
        assert sr in ly.AssignedItems
        assert [s.Styles[0].Name for s in f.get_inverse(sr.Items[0]) if s.is_a("IfcStyledItem")] == ["Τούβλο"]
        assert len(sr.Items[0].Coordinates.CoordList) in (8, 14)
    assert uel.get_container(zoni).Name == "01"
    # μόνο αναφερόμενα σημεία· η παλιά αναπαράσταση έφυγε από το layer
    assert all(len(r.Items[0].Coordinates.CoordList) < 30 for r in ly.AssignedItems)
    o = a.anafora["ana_orofo"]["01"]
    assert o["toixoi_prin"] == 3 and o["toixoi_meta"] == 5
    assert o["ogkos_meta"] == pytest.approx(o["ogkos_prin"])
    assert o["mi_eythygramma"] == 1
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(str(a.arxeio), logger, express_rules=True)
    assert logger.statements == []
    assert a.anafora["xorismenoi"] == [{"global_id": zoni.GlobalId, "onoma": zoni.Name, "meri": 3}]
    assert [p["onoma"] for p in a.anafora["parakampsi"]] == ["ΕΞΩΘΗΣΗ"]


def test_globalid_statheria_kai_deftero_perasma(tmp_path: Path) -> None:
    eisodos = ftiaxe(tmp_path)
    a = xorismos(eisodos, tmp_path / "a.ifc")
    b = xorismos(eisodos, tmp_path / "b.ifc")

    def ids(p: Path) -> set[str]:
        return {w.GlobalId for w in ifcopenshell.open(str(p)).by_type("IfcWall")}

    assert ids(a.arxeio) == ids(b.arxeio)
    g = xorismos(a.arxeio, tmp_path / "g.ifc")
    assert ids(g.arxeio) == ids(a.arxeio) and g.anafora["xorismenoi"] == []


def test_toixos_me_anoigma_den_aggizetai(tmp_path: Path) -> None:
    a = xorismos(ftiaxe(tmp_path, me_anoigma=True), tmp_path / "e.ifc")
    assert {"onoma": "ΖΩΝΗ_ΜΕ_ΑΝΟΙΓΜΑ", "aitia": "ανοίγματα"}.items() <= next(
        p for p in a.anafora["parakampsi"] if p["onoma"] == "ΖΩΝΗ_ΜΕ_ΑΝΟΙΓΜΑ"
    ).items()


def test_lathi(tmp_path: Path) -> None:
    eisodos = ftiaxe(tmp_path)
    with pytest.raises(ValueError, match="νέο αρχείο"):
        xorismos(eisodos, eisodos)
    with pytest.raises(FileNotFoundError):
        xorismos(tmp_path / "den_yparxei.ifc", tmp_path / "x.ifc")


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    eisodos = ftiaxe(tmp_path)
    assert main(["toixoi", str(eisodos), str(tmp_path / "ex" / "neo.ifc")]) == 0
    out = capsys.readouterr().out
    assert "χωρίστηκαν 1" in out
    anafora = json.loads((tmp_path / "ex" / "neo.ifc.toixoi.json").read_text(encoding="utf-8"))
    assert anafora["ana_orofo"]["01"]["toixoi_meta"] == 5
    assert main(["toixoi", str(eisodos), str(eisodos)]) == 2
