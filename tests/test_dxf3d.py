"""ΡΟΗ-3D-01 `dxf-3d`: τρισδιάστατο DXF από το IFC (μόνο συνθετικά IFC, φτιαγμένα στο tmp_path)."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import ifcopenshell.api.feature
import ifcopenshell.api.material
import ifcopenshell.api.pset
import ifcopenshell.api.style
import ifcopenshell.guid
import numpy as np
import pytest
from ezdxf.filemanagement import new as neo_dxf
from ezdxf.filemanagement import readfile
from shapely.geometry import Polygon

from pagonis_bim.cli import main
from pagonis_bim.dxf3d import APPID, APPID_PSET, exagage, grapse_xdata, idiotites, stoixeia
from pagonis_bim.dxf3d import emfanisi as em
from pagonis_bim.dxf3d import sxima as sx
from pagonis_bim.dxf3d.dxf import dekto_onoma
from pagonis_bim.katopseis.ifc import sha256 as em_sha
from test_symfiliosi import Kouti, Mont, _plegma

MAKRY = "γραμμή 1\nγραμμή ^2 " + "α" * 700


def _yliko(m: Mont, onoma: str, *stoix: Any) -> None:
    y = ifcopenshell.api.material.add_material(m.f, name=onoma)
    ifcopenshell.api.material.assign_material(m.f, products=list(stoix), material=y)


def _pset(m: Mont, e: Any, onoma: str, **kw: Any) -> None:
    p = ifcopenshell.api.pset.add_pset(m.f, product=e, name=onoma)
    ifcopenshell.api.pset.edit_pset(m.f, pset=p, properties=kw)


def _anoigma(m: Mont, toixos: Any, onoma: str, orofos: str, k: Kouti) -> Any:
    # προσωρινά στον όροφο για να πάρει σχήμα, μετά ανήκει μόνο στον τοίχο, όπως σε κάθε IFC
    a = m.stoixeio("IfcOpeningElement", onoma, orofos, [k])
    for r in a.ContainedInStructure or ():
        r.RelatedElements = [x for x in r.RelatedElements if x != a]
    ifcopenshell.api.feature.add_feature(m.f, feature=a, element=toixos)
    return a


def _sfina(m: Mont, onoma: str, orofos: str) -> None:
    """Πλάκα με κεκλιμένη πάνω όψη."""
    e = m.stoixeio("IfcSlab", onoma, orofos, [(0, 0, 6, 10, 8, 6.2)])
    s = e.Representation.Representations[0].Items[0].Coordinates
    s.CoordList = [(x, y, z + (1.0 if z > 6.1 and x > 5 else 0.0)) for x, y, z in s.CoordList]


def _ktirio_a(p: Path) -> Path:
    m = Mont([("00", 0.0), ("01", 3.0), ("RF", 6.0)])
    t = m.stoixeio("IfcWall", "Τ-01", "01", [(0, 0, 3, 10, 0.25, 5.8)])
    _pset(m, t, "Pset_WallCommon", IsExternal=True, FireRating="REI 90", ThermalTransmittance=0.35)
    _pset(m, t, "DOK_Σημειώσεις", Κείμενο=MAKRY, Στρώσεις=3)
    a = _anoigma(m, t, "ΑΝ-01", "01", (2, 0, 3.9, 3.2, 0.25, 5.2))
    k = m.stoixeio("IfcWindow", "Π-01", "01", [(2, 0.05, 3.9, 3.2, 0.13, 5.2)])
    k.OverallWidth, k.OverallHeight = 1.2, 1.5  # το ονομαστικό ύψος μετρά και το κουτί του ρολού
    m.f.create_entity(
        "IfcRelFillsElement",
        GlobalId=ifcopenshell.guid.new(),
        RelatingOpeningElement=a,
        RelatedBuildingElement=k,
    )
    pl = m.stoixeio("IfcSlab", "ΠΛ-01", "01", [(0, 0, 2.8, 10, 2, 3), (0, 6, 2.8, 10, 8, 3)])
    s = m.stoixeio("IfcWall", "Τ-02", "01", [(0, 4, 3, 5, 4.2, 5.8), (5, 4, 3.2, 10, 4.2, 5.8)])
    _sfina(m, "ΣΤ-01", "RF")
    _yliko(m, "Σκυρόδεμα C25/30", pl)
    _yliko(m, "Τούβλο", t, s)
    return m.grapse(p)


def _ktirio_b(p: Path) -> Path:
    """Άλλο κτίριο: άλλα ονόματα ορόφων, πλάκα σε δύο κομμάτια, layers γραμμένα στο IFC, ίδιο όνομα δύο φορές."""
    m = Mont([("ΙΣ", -2.5), ("ΟΡ-A", 0.4)])
    k = [(0.0, 0.0, 0.2, 6.0, 1.0, 0.4), (0.0, 2.0, 0.2, 6.0, 5.0, 0.4)]
    pl = [
        m.stoixeio("IfcSlab", f"P{i}", "ΟΡ-A", [(a, b, c + i, d, e, f + i) for a, b, c, d, e, f in k]) for i in (0, 1)
    ]
    for e in pl:
        e.Name = "Πλάκα"
    kol = m.stoixeio("IfcColumn", "K:1", "ΙΣ", [(1, 1, -2.5, 1.4, 1.4, 0.2)])
    for onoma, q in (("Α-ΠΛΑΚΕΣ", pl), ("Α ΚΟΛΟΝΕΣ", [kol])):
        m.f.create_entity(
            "IfcPresentationLayerAssignment",
            Name=onoma,
            AssignedItems=[e.Representation.Representations[0] for e in q],
        )
    return m.grapse(p)


def _diavase(p: Path) -> tuple[Any, dict[str, Any]]:
    d = readfile(p)
    return d, {stoixeia(e)["GlobalId"]: e for e in d.modelspace()}


def _me_onoma(o: dict[str, Any], onoma: str) -> Any:
    return next(e for e in o.values() if stoixeia(e)["Name"] == onoma)


@pytest.mark.parametrize("ktirio", [_ktirio_a, _ktirio_b])
def test_kathe_stoixeio_mia_ontotita(ktirio: Callable[[Path], Path], tmp_path: Path) -> None:
    ifc = ktirio(tmp_path / "DOKIMASTIKO.ifc")
    prin = ifc.read_bytes()
    an = exagage(ifc, tmp_path / "x", nimata=1)
    d, o = _diavase(tmp_path / "x" / "DOKIMASTIKO_3D.dxf")
    f = ifcopenshell.open(str(ifc))
    assert set(o) == {e.GlobalId for e in f.by_type("IfcElement")}
    assert len(d.modelspace()) == len(o) == an["ontotites"]
    assert ifc.read_bytes() == prin
    assert d.units == 6 and not d.audit().errors
    assert ("IFC sha256", an["ifc"]["sha256"]) in d.header.custom_vars.properties
    for e in o.values():
        s = stoixeia(e)
        assert (s["OriginalHandle"], s["OriginalLayer"]) == (e.dxf.handle, e.dxf.layer)
        assert all(t.code != 1005 for a in (APPID, APPID_PSET) if e.has_xdata(a) for t in e.get_xdata(a))


def test_toixos_anoigma_koufoma(tmp_path: Path) -> None:
    exagage(_ktirio_a(tmp_path / "DOKIMASTIKO.ifc"), tmp_path / "x", nimata=1)
    _, o = _diavase(tmp_path / "x" / "DOKIMASTIKO_3D.dxf")
    t = _me_onoma(o, "Τ-01")
    assert t.dxftype() == "LWPOLYLINE" and t.closed and len(t) == 4  # ολόκληρος, χωρίς το άνοιγμα
    assert t.dxf.layer == "IfcWall" and (t.dxf.elevation, t.dxf.thickness) == pytest.approx((3.0, 2.8))
    s = stoixeia(t)
    assert (s["Material"], s["Storey"], s["IfcClass"], s["ThicknessSource"]) == ("Τούβλο", "01", "IfcWall", "σχήμα")
    assert (s["Thickness"], s["Height"]) == pytest.approx((0.25, 2.8), abs=1e-3)
    assert "SillHeight" not in s
    assert [float(x) for x in s["OriginalPosition"].split()] == pytest.approx([*t[0][:2], 3.0])
    ps = idiotites(t)
    assert set(ps) == {"Pset_WallCommon"}
    assert {k: ps["Pset_WallCommon"][k] for k in ("IsExternal", "FireRating", "ThermalTransmittance")} == {
        "IsExternal": True,
        "FireRating": "REI 90",
        "ThermalTransmittance": 0.35,
    }
    a, k = _me_onoma(o, "ΑΝ-01"), _me_onoma(o, "Π-01")
    for e in (a, k):
        q = stoixeia(e)
        assert q["Storey"] == "01" and (q["SillHeight"], q["Height"]) == pytest.approx((0.9, 1.3))
        assert (e.dxf.elevation, e.dxf.thickness) == pytest.approx((3.9, 1.3))
    assert stoixeia(a)["HostGlobalId"] == s["GlobalId"]
    assert stoixeia(k)["HostGlobalId"] == stoixeia(a)["GlobalId"]
    assert (stoixeia(k)["OverallWidth"], stoixeia(k)["OverallHeight"]) == (1.2, 1.5)
    assert stoixeia(k)["Thickness"] == pytest.approx(0.08, abs=1e-3)


def test_ola_ta_pset_otan_zitithoun(tmp_path: Path) -> None:
    exagage(_ktirio_a(tmp_path / "DOKIMASTIKO.ifc"), tmp_path / "x", nimata=1, psets=["*"])
    _, o = _diavase(tmp_path / "x" / "DOKIMASTIKO_3D.dxf")
    assert idiotites(_me_onoma(o, "Τ-01"))["DOK_Σημειώσεις"] == {"Κείμενο": MAKRY, "Στρώσεις": 3}


def test_stoiva_kai_keklimeno(tmp_path: Path) -> None:
    an = exagage(_ktirio_a(tmp_path / "DOKIMASTIKO.ifc"), tmp_path / "x", nimata=1)
    d, o = _diavase(tmp_path / "x" / "DOKIMASTIKO_3D.dxf")
    b = _me_onoma(o, "Τ-02")  # πατά σε δύο στάθμες: ένα block, το κάθε κομμάτι αλλάζει μόνο του
    assert (b.dxftype(), b.dxf.name) == ("INSERT", "Τ-02")
    p = list(d.blocks["Τ-02"])
    ogkos = sum(Polygon(x.get_points("xy")).area * x.dxf.thickness for x in p)
    assert ogkos == pytest.approx(0.2 * (5 * 2.8 + 5 * 2.6), rel=1e-3)
    assert [stoixeia(x)["Part"] for x in p] == [f"{i}/{len(p)}" for i in range(1, len(p) + 1)]
    assert {stoixeia(x)["GlobalId"] for x in p} == {stoixeia(b)["GlobalId"]}
    assert min(x.dxf.elevation for x in p) == pytest.approx(3.0)
    m = _me_onoma(o, "ΣΤ-01")
    assert m.dxftype() == "MESH" and max(v[2] for v in m.vertices) == pytest.approx(7.2)
    assert any("ΣΤ-01" in x for x in an["evrimata"]["χωρίς πάχος"])
    assert any("ΣΤ-01" in x for x in an["evrimata"]["χωρίς υλικό"])


def test_layers_tou_ifc_kai_diplo_onoma(tmp_path: Path) -> None:
    an = exagage(_ktirio_b(tmp_path / "DOKIMASTIKO.ifc"), tmp_path / "x", nimata=1)
    _, o = _diavase(tmp_path / "x" / "DOKIMASTIKO_3D.dxf")
    assert {e.dxf.layer for e in o.values()} == {"Α-ΠΛΑΚΕΣ", "Α ΚΟΛΟΝΕΣ"}
    plakes = {g: e.dxf.name for g, e in o.items() if stoixeia(e)["IfcClass"] == "IfcSlab"}
    assert sorted(n == g for g, n in plakes.items()) == [False, True] and "Πλάκα" in plakes.values()
    assert len(an["evrimata"]["ίδιο όνομα σε δύο blocks, μπήκε ο GlobalId"]) == 1
    # όνομα που δεν δέχεται το DXF μένει ακέραιο στα στοιχεία, η κολόνα δεν χρειάζεται block
    assert stoixeia(_me_onoma(o, "K:1"))["Storey"] == "ΙΣ"


def test_akyro_layer_stamata(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = _ktirio_b(tmp_path / "DOKIMASTIKO.ifc")
    f = ifcopenshell.open(str(ifc))
    f.by_type("IfcPresentationLayerAssignment")[0].Name = "Τοίχοι/έξω"
    f.write(str(ifc))
    assert main(["dxf-3d", str(ifc), str(tmp_path / "x"), "--nimata", "1"]) == 2
    assert "«Τοίχοι/έξω»" in capsys.readouterr().err
    assert not (tmp_path / "x").exists()


def test_entoli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc, x = _ktirio_b(tmp_path / "DOKIMASTIKO.ifc"), tmp_path / "x"
    ent = ["dxf-3d", str(ifc), str(x), "--nimata", "1"]
    assert main(ent) == 0
    an = json.loads((x / "DOKIMASTIKO_3D.json").read_text(encoding="utf-8"))
    assert an["ana_orofo"] == {"ΙΣ": 1, "ΟΡ-A": 2} and an["monades"] == "m"
    assert main(ent) == 2 and "--force" in capsys.readouterr().err
    assert main([*ent, "--force"]) == 0
    assert main(["dxf-3d", str(ifc), str(tmp_path / "public")]) == 2
    assert "χωρίς layer" not in capsys.readouterr().out
    a = _ktirio_a(tmp_path / "ALLO.ifc")
    assert main(["dxf-3d", str(a), str(x), "--nimata", "1"]) == 0
    assert "πήραν το όνομα της κλάσης τους: 5" in capsys.readouterr().out


def test_xdata_oria() -> None:
    d = neo_dxf("R2018")
    for a in (APPID, APPID_PSET):
        d.appids.new(a)
    e = d.modelspace().add_point((0, 0))
    megalo = {f"κ{i}": "ω" * 200 for i in range(50)}
    assert grapse_xdata(e, {"GlobalId": "g", "Name": None}, {"Α": megalo, "Β": {"x": 1.5}}) == ["Α"]
    assert stoixeia(e) == {"GlobalId": "g"} and idiotites(e) == {"Β": {"x": 1.5}}
    with pytest.raises(ValueError, match="δεν χωρούν"):
        grapse_xdata(e, megalo, {})


@pytest.mark.parametrize("onoma", ["", " α", "α|β", "α:β", "α\nβ", "x" * 256])
def test_mi_dekto_onoma(onoma: str) -> None:
    assert not dekto_onoma(onoma)


def test_paxos_kai_plagio_koufoma() -> None:
    gonia = Polygon([(0, 0), (5, 0), (5, 0.2), (0.2, 0.2), (0.2, 4), (0, 4)])
    assert sx.paxos(gonia, 3.0) == pytest.approx(0.2, abs=0.005)
    assert sx.paxos(Polygon([(0, 0), (5, 0), (5, 4), (0, 4)]), 0.15) == 0.15
    c, s = np.cos(0.5), np.sin(0.5)
    th = np.array([[c, -s, 0, 7], [s, c, 0, 8], [0, 0, 1, 1], [0, 0, 0, 1.0]])
    v, t = _plegma([(0, 0, 0, 1.2, 0.08, 1.3)])
    k = sx.kouti((v @ th[:3, :3].T + th[:3, 3], t), th)
    assert k and (k.z, k.ypsos, k.perigrammata[0].area) == pytest.approx((1.0, 1.3, 0.096))


def _vafi(m: Mont, e: Any, rgb: tuple[float, float, float], diafaneia: float = 0.0) -> None:
    st = ifcopenshell.api.style.add_style(m.f, name="Σ")
    ifcopenshell.api.style.add_surface_style(
        m.f,
        style=st,
        ifc_class="IfcSurfaceStyleShading",
        attributes={
            "SurfaceColour": dict(zip(("Name", "Red", "Green", "Blue"), (None, *rgb), strict=True)),
            "Transparency": diafaneia,
        },
    )
    ifcopenshell.api.style.assign_representation_styles(
        m.f, shape_representation=e.Representation.Representations[0], styles=[st]
    )


def _ktirio_xromata(p: Path) -> tuple[Path, dict[str, str]]:
    """Τοίχος, τζάμι, στοιχείο χωρίς χρώμα, άνοιγμα, και χώρος που στο IFC μοιράζεται layer με τον τοίχο."""
    m = Mont([("00", 0.0)])
    t = m.stoixeio("IfcWall", "Τ", "00", [(0, 0, 0, 4, 0.2, 3)])
    a = _anoigma(m, t, "ΑΝ", "00", (1, 0, 1, 2, 0.2, 2))
    j = m.stoixeio("IfcPlate", "ΤΖ", "00", [(1, 0.09, 1, 2, 0.11, 2)])
    g = m.stoixeio("IfcColumn", "Κ", "00", [(6, 6, 0, 6.3, 6.3, 3)])
    x = m.stoixeio("IfcSpace", "ΧΩΡΟΣ", "00", [(0, 0.2, 0, 4, 4, 2.5)])
    _vafi(m, t, (1.0, 0.0, 0.0))
    _vafi(m, j, (0.0, 1.0, 1.0), 0.6)
    _yliko(m, "Τούβλο: 9/19", t)
    m.f.create_entity(
        "IfcPresentationLayerAssignment",
        Name="ΚΟΙΝΟ",
        AssignedItems=[e.Representation.Representations[0] for e in (t, x)],
    )
    return m.grapse(p), {e.Name: e.GlobalId for e in (t, a, j, g, x)}


def test_xoroi_kai_anoigmata_pagomena(tmp_path: Path) -> None:
    ifc, g = _ktirio_xromata(tmp_path / "D.ifc")
    an = exagage(ifc, tmp_path / "x", nimata=1)
    d, o = _diavase(tmp_path / "x" / "D_3D.dxf")
    assert an["krymmena"] == 2 and set(o) == set(g.values())
    assert {y.dxf.name for y in d.layers if y.is_frozen()} == set(em.KRYFA)
    x = o[g["ΧΩΡΟΣ"]]
    assert x.dxf.layer == "IfcSpace" and stoixeia(x)["IfcLayer"] == "ΚΟΙΝΟ"
    assert o[g["ΑΝ"]].dxf.layer == "IfcOpeningElement" and o[g["Τ"]].dxf.layer == "ΚΟΙΝΟ"
    for klasi, layer in (("IfcSpace", "ΚΟΙΝΟ"), ("IfcWall", "IfcSpace")):
        with pytest.raises(ValueError, match=f"{klasi} στο «{layer}» × 1"):
            em.elegxos_oraton([(klasi, layer)], d)


def test_xroma_yliko_kai_diafaneia(tmp_path: Path) -> None:
    ifc, g = _ktirio_xromata(tmp_path / "D.ifc")
    an = exagage(ifc, tmp_path / "x", nimata=1)
    d, o = _diavase(tmp_path / "x" / "D_3D.dxf")
    t, j, k = (o[g[n]] for n in ("Τ", "ΤΖ", "Κ"))
    assert (t.dxf.true_color, j.dxf.true_color, k.dxf.true_color) == (0xFF0000, 0x00FFFF, em.OUDETERO)
    assert len(an["evrimata"]["χωρίς χρώμα, μπήκε ουδέτερο γκρι"]) == 1
    y = d.entitydb[t.dxf.material_handle]
    assert y.dxf.name == "Τούβλο- 9-19" and stoixeia(t)["Material"] == "Τούβλο: 9/19"
    assert y.dxf.diffuse_color_value & 0xFFFFFF == 0xFF0000 and y.dxf.specular_color_factor == 0
    koino = d.entitydb[j.dxf.material_handle]  # διάφανο: χωρίς δικό του υλικό, ισχύει η διαφάνεια της οντότητας
    assert koino.dxf.name == "Global" and koino.dxf.diffuse_color_method == 0 and koino.dxf.specular_color_factor == 0
    assert j.transparency == pytest.approx(0.6, abs=0.01) and not t.dxf.hasattr("transparency")
    assert d.layers.get("ΚΟΙΝΟ").dxf.true_color == 0xFF0000
    assert not d.audit().errors


def test_anoigei_se_3d_me_skiasi_ana_opsi(tmp_path: Path) -> None:
    ifc, _ = _ktirio_xromata(tmp_path / "D.ifc")
    exagage(ifc, tmp_path / "x", nimata=1)
    d = readfile(tmp_path / "x" / "D_3D.dxf")
    v = d.viewports.get("*Active")[0]
    assert d.entitydb[v.dxf.visual_style_handle].dxf.description == em.STYL
    assert em.poiotita_fotismou(d) == em.ANA_OPSI
    assert min(abs(q) for q in v.dxf.direction) > 0.1
    assert tuple(v.dxf.target) == pytest.approx((3.15, 3.15, 1.5))


def test_egkekrimena_xromata(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc, g = _ktirio_xromata(tmp_path / "D.ifc")
    x = tmp_path / "x.json"
    ent = ["dxf-3d", str(ifc), str(tmp_path / "x"), "--nimata", "1", "--xromata", str(x)]
    egk = {
        "sxima": em.SXIMA_XROMATON,
        "montelo": ["0" * 64],
        "xromata": [{"xroma": "#102030"}, {"xroma": "#aabbcc"}],
        "orofoi": {"0": {g["ΤΖ"]: 1}},
    }
    x.write_text(json.dumps(egk), encoding="utf-8")
    assert main(ent) == 2 and "άλλη έκδοση" in capsys.readouterr().err and not (tmp_path / "x").exists()
    x.write_text(json.dumps(egk | {"montelo": [em_sha(ifc)]}), encoding="utf-8")
    assert main(ent) == 0
    _, o = _diavase(tmp_path / "x" / "D_3D.dxf")
    j = o[g["ΤΖ"]]
    assert j.dxf.true_color == 0xAABBCC and j.transparency == pytest.approx(0.6, abs=0.01)  # διαφάνεια του IFC
    assert o[g["Τ"]].dxf.true_color == 0xFF0000  # όπου δεν ορίζεται, του IFC


def _tags(p: Path, typos: str) -> list[list[tuple[int, str]]]:
    """Οι ωμές ετικέτες κάθε αντικειμένου: το ezdxf ξαναδιαβάζει χωρίς παράπονο και ό,τι δεν δέχεται το AutoCAD."""
    g = p.read_text(encoding="utf-8").splitlines()
    r: list[list[tuple[int, str]]] = []
    for k, v in zip(g[::2], g[1::2], strict=True):
        if int(k) == 0:
            r.append([])
        r[-1].append((int(k), v.strip()))
    return [x for x in r if x[0][1] == typos]


def test_yliko_mono_me_kodikous_pou_anoigoun_sto_autocad(tmp_path: Path) -> None:
    ifc, _ = _ktirio_xromata(tmp_path / "D.ifc")
    exagage(ifc, tmp_path / "x", nimata=1)
    ylika = _tags(tmp_path / "x" / "D_3D.dxf", "MATERIAL")
    assert len(ylika) >= 5  # τρία του DXF και τα δικά μας
    for y in ylika:
        kodikoi = [k for k, _ in y]
        assert 290 not in kodikoi  # AutoCAD 2021: «Unexpected DXF group code: 290 -- drawing discarded»
        assert kodikoi[kodikoi.index(44) + 1] == 76  # μέθοδος χρώματος λάμψης, όχι 73
    dika = [dict(y) for y in ylika if any(k == 468 for k, _ in y)]
    assert dika and all(y[76] == "1" and float(y[45]) == 0 for y in dika)
    # και μετά από άνοιγμα και αποθήκευση με το ezdxf
    d = readfile(tmp_path / "x" / "D_3D.dxf")
    d.saveas(tmp_path / "ksana.dxf")
    assert [[k for k, _ in y] for y in _tags(tmp_path / "ksana.dxf", "MATERIAL")] == [[k for k, _ in y] for y in ylika]


def test_styl_xoris_akmes(tmp_path: Path) -> None:
    ifc, _ = _ktirio_xromata(tmp_path / "D.ifc")
    exagage(ifc, tmp_path / "x", nimata=1)
    d = readfile(tmp_path / "x" / "D_3D.dxf")
    styl = {e.dxf.description: em.times_styl(e) for e in d.objects.query("VISUALSTYLE")}
    for n in (em.STYL, "Shaded", "Realistic"):
        assert styl[n][8] == 0, n  # χωρίς ακμές
        assert styl[n][2] == em.ANA_OPSI, n  # επίπεδη σκίαση
    assert styl[em.STYL][9] == 0  # ούτε κρυφές
    assert styl[em.STYL] == styl["Shaded"] | {9: 0} and styl[em.STYL][26] & 4  # με υλικά, για σωστά χρώματα
    assert styl["Realistic"][26] & 4  # το Realistic δείχνει υλικά
