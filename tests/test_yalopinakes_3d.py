"""Υαλοπίνακας με χωριστά τζάμια στο 3D: ένα στοιχείο, κάθε σώμα με το υλικό του. Φτιαχτά μοντέλα."""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path
from typing import Any

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("ifcopenshell")

import ifcopenshell.api.material  # noqa: E402

from pagonis_bim.glb_klasi import emploutismos as glb  # noqa: E402
from test_paketo_allagon import KYVOS_T, KYVOS_V, Montelo, _vgale  # noqa: E402

ONOMA = "ΣΥΣΤΗΜΑ_ΤΖΑΜΙΩΝ_0"
ALFA = 0.35


@pytest.fixture(autouse=True)
def _meshopt(monkeypatch: pytest.MonkeyPatch) -> None:
    if importlib.util.find_spec("meshoptimizer") is None:
        monkeypatch.setitem(sys.modules, "meshoptimizer", types.ModuleType("meshoptimizer"))


def _kouti(m: Montelo, x: tuple[float, float], y: tuple[float, float], z: tuple[float, float], styl: Any) -> Any:
    v = [tuple(a + c * (b - a) for c, (a, b) in zip(k, (x, y, z), strict=True)) for k in KYVOS_V]
    s = m.f.create_entity(
        "IfcTriangulatedFaceSet", m.f.create_entity("IfcCartesianPointList3D", v), None, True, list(KYVOS_T)
    )
    if styl is not None:
        m.f.create_entity("IfcStyledItem", s, (styl,), None)
    return s


def _styl(m: Montelo, onoma: str, diafaneia: float) -> Any:
    rgb = m.f.create_entity("IfcColourRgb", None, 0.5, 0.6, 0.7)
    return m.f.create_entity(
        "IfcSurfaceStyle", onoma, "BOTH", (m.f.create_entity("IfcSurfaceStyleShading", rgb, diafaneia),)
    )


def _yalopinakas(m: Montelo, tzamia: int, idiotites: dict[str, Any], *, mapped: bool = True) -> Any:
    """Τζάμια 4 χιλ. με κενά 12, μια λωρίδα αποστάτη ανά κενό και ένα λάστιχο. Τα σώματα μέσα σε IfcMappedItem."""
    f, e = m.f, m[ONOMA]
    tz, ap, la = _styl(m, "ΤΖ_ΠΟΛΛΑ", 0.9), _styl(m, "ΑΠΟΣΤ", 0.0), _styl(m, "ΛΑΣΤ", 0.0)
    items = [_kouti(m, (0, 800), (16 * i, 16 * i + 4), (0, 1500), tz) for i in range(tzamia)]
    items += [_kouti(m, (3, 797), (16 * i + 4, 16 * i + 16), (3, 13), ap) for i in range(tzamia - 1)]
    items.append(_kouti(m, (-10, 810), (-5, 0), (-10, 5), la))
    rep = f.create_entity("IfcShapeRepresentation", m.soma, "Body", "Tessellation", items)
    if mapped:
        simeio = f.create_entity("IfcCartesianPoint", (0.0, 0.0, 0.0))
        xartis = f.create_entity("IfcRepresentationMap", f.create_entity("IfcAxis2Placement3D", simeio), rep)
        t = f.create_entity(
            "IfcCartesianTransformationOperator3D",
            LocalOrigin=f.create_entity("IfcCartesianPoint", (100.0, 0.0, 0.0)),
        )
        rep = f.create_entity(
            "IfcShapeRepresentation",
            m.soma,
            "Body",
            "MappedRepresentation",
            [f.create_entity("IfcMappedItem", xartis, t)],
        )
    e.Representation = f.create_entity("IfcProductDefinitionShape", None, None, [rep])
    mere = [
        f.create_entity("IfcMaterialConstituent", None, None, f.create_entity("IfcMaterial", n))
        for n in ("ΚΟΥΦ_Τ", "ΑΠΟΣΤ")
    ]
    ifcopenshell.api.material.assign_material(
        f, products=[e], material=f.create_entity("IfcMaterialConstituentSet", "ΣΥΝ", None, mere)
    )
    if idiotites:
        m.idiotita(e, "PAG_Dokimi", idiotites)
    return e


@pytest.fixture()
def palio(tmp_path: Path) -> Path:
    m = Montelo()
    m.kyvos(ONOMA, diastaseis=(800, 36, 1500), klasi="IfcPlate")
    m.kyvos("TOIXOS", (3000, 0, 0))
    return m.grapse(tmp_path / "palio.ifc")


def _glb(palio: Path, m: Montelo) -> dict[str, Any]:
    _, ex = _vgale(palio, m.grapse(palio.parent / "neo.ifc"))
    [p] = ex.glob("*.glb")
    return glb.diavase_glb(p.read_bytes())[0]


@pytest.mark.parametrize(("tzamia", "onoma"), [(2, "GlassLayers"), (3, "GlassPaneCount"), (4, "GlassPaneCount")])
@pytest.mark.parametrize("mapped", [True, False])
def test_ena_stoixeio_me_xorista_tzamia(palio: Path, tzamia: int, onoma: str, mapped: bool) -> None:
    m = Montelo.apo(palio)
    e = _yalopinakas(m, tzamia, {onoma: tzamia}, mapped=mapped)
    js = _glb(palio, m)
    [ft] = glb._features(js)
    assert (ft["gid"], ft["fylla"], ft["n"]) == (e.GlobalId, tzamia, ONOMA)
    assert ft["t"] == 12 * (2 * tzamia - 1)  # τζάμια και αποστάτες, όχι το λάστιχο
    x = 0.1 if mapped else 0.0
    y = (16 * tzamia - 12) / 1000
    assert ft["bb"] == pytest.approx([x, 0, -y, x + 0.8, 1.5, 0], abs=2e-3)
    assert ft["ly"] == "ΚΟΥΦΩΜΑΤΑ"  # από το υλικό του τζαμιού, όχι τοιχοποιία
    yal, apost = js["materials"]
    assert (yal["extras"]["tzami"], yal["extras"]["fylla"], yal["alphaMode"]) == (True, tzamia, "BLEND")
    a1 = yal["pbrMetallicRoughness"]["baseColorFactor"][3]
    assert 1 - (1 - a1) ** tzamia == pytest.approx(ALFA, abs=1e-3)
    assert (apost["extras"]["yliko"], apost["extras"]["tzami"], apost["extras"]["kleisto"]) == ("ΑΠΟΣΤ", False, True)
    assert "fylla" not in apost["extras"] and "alphaMode" not in apost
    assert len(js["meshes"][0]["primitives"]) == 2


@pytest.mark.parametrize("idiotites", [{}, {"GlassPaneCount": 2}])
def test_xoris_plithos_i_me_allo_plithos_menei_ena_kouti(palio: Path, idiotites: dict[str, Any]) -> None:
    m = Montelo.apo(palio)
    _yalopinakas(m, 3, idiotites)
    js = _glb(palio, m)
    [ft] = glb._features(js)
    assert ft["t"] == 12 and "fylla" not in ft
    [y] = js["materials"]
    assert "fylla" not in y["extras"] and y["pbrMetallicRoughness"]["baseColorFactor"][3] == ALFA


def test_i_diafonia_plithous_grafetai() -> None:
    from pagonis_bim.paketo_allagon.paketo import VENDOR_MONTELO

    spec = importlib.util.spec_from_file_location("ifc_se_montelo3d", VENDOR_MONTELO)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    m = Montelo()
    m.kyvos(ONOMA, klasi="IfcPlate")
    assert mod.yalopinakas(m[ONOMA]) is None
    e = _yalopinakas(m, 3, {"GlassPaneCount": 2})
    assert mod.yalopinakas(e) == "δηλώνει 2 τζάμια, έχει 3 διαφανή σώματα"
    m.idiotita(e, "PAG_Dokimi", {"GlassPaneCount": 3})
    y = mod.yalopinakas(e)
    assert (y["fylla"], y["ektos"], [s[4] for s in y["somata"]]) == (3, 1, [True] * 3 + [False] * 2)


def test_lepto_plaisio_vgainei_kleisto_me_kathetes_pros_ta_ekso(palio: Path) -> None:
    """Ο αποστάτης έχει μικρό όγκο ως προς το κουτί του· κρίνεται από την τοπολογία του."""
    from pagonis_bim.glb_orofon import fortose_paragogo

    m = Montelo.apo(palio)
    e = _yalopinakas(m, 2, {"GlassPaneCount": 2}, mapped=False)
    s = e.Representation.Representations[0].Items[2]
    s.CoordIndex = [t[::-1] for t in s.CoordIndex]  # ανάποδη φορά
    mod = fortose_paragogo()
    mod.SETTINGS["MESHOPT_SYMPIESI"] = False
    pr: list[Any] = []
    palia = mod.write_glb

    def grapse(*a: Any, **k: Any) -> Any:
        pr.extend(a[2])
        return palia(*a, **k)

    mod.write_glb = grapse
    from pagonis_bim.glb_orofon import paragogi
    from pagonis_bim.paketo_allagon.paketo import _montelo3d

    neo = m.grapse(palio.parent / "anapoda.ifc")
    _montelo3d(m.f, neo, {e.GlobalId}, palio.parent / "m")
    paragogi(palio.parent / "m", palio.parent / "g", paragogos=mod)
    assert len(pr) == 2
    for _, P, I, fid in pr:  # noqa: E741
        assert mod.signed_volume(P.astype(float), I) > 0
        assert set(fid.tolist()) == {0}
