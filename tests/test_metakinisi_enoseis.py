"""Τεστ ΜΕΤ-01 (#305), αποφάσεις 1–4: ενώσεις τοίχων Γ / Τ, χώροι, όριο επιβεβαίωσης, BCF.

Συνθετικό μοντέλο σε mm (ώστε να ελέγχεται και η κλίμακα μονάδων), σε m στα σχόλια:

    B (κάθετος, x 5.8–6.0, y 0–4)  ── ένωση Γ: A ATEND ↔ B ATSTART
    A (οριζόντιος, x 0–6, y 0–0.2)
    C (κάθετος, x 3.0–3.2, y 0.2–3.2) ── ένωση Τ: C ATSTART ↔ A ATPATH
    χώρος S1: x 0.2–3.0, y 0.2–3.0 · χώρος S2: x 3.2–5.8, y 0.2–3.0 (δεξιά και αριστερά του C)
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import ifcopenshell.validate
import numpy as np
import pytest

from pagonis_bim.entoles_koina import bcf
from pagonis_bim.entoles_koina.aitima import Aitima
from pagonis_bim.metakinisi import efarmose
from pagonis_bim.metakinisi.metakinisi import Apotelesma
from pagonis_bim.xoroi_oria import oria

XML = '<?xml version="1.0" encoding="UTF-8"?>'
API = ifcopenshell.api


def _mat(x: float, y: float, gonia_deg: float = 0.0) -> np.ndarray:
    a = np.radians(gonia_deg)
    m = np.eye(4)
    m[:2, :2] = [[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]
    m[:2, 3] = (x, y)
    return m


def _xoros(f: Any, body: Any, storey: Any, onoma: str, x0: float, y0: float, x1: float, y1: float) -> Any:
    sp = API.run("root.create_entity", f, ifc_class="IfcSpace", name=onoma)
    API.run("aggregate.assign_object", f, products=[sp], relating_object=storey)
    API.run("geometry.edit_object_placement", f, product=sp, matrix=np.eye(4), is_si=True)
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    pl = f.createIfcPolyline([f.createIfcCartesianPoint((x * 1000.0, y * 1000.0)) for x, y in pts])
    pr = f.createIfcArbitraryClosedProfileDef("AREA", None, pl)
    ax = f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, 0.0)), None, None)
    solid = f.createIfcExtrudedAreaSolid(pr, ax, f.createIfcDirection((0.0, 0.0, 1.0)), 3000.0)
    rep = f.createIfcShapeRepresentation(body, "Body", "SweptSolid", [solid])
    API.run("geometry.assign_representation", f, product=sp, representation=rep)
    return sp


def _montelo(
    tmp: Path, *, porta_sto_c: float | None = None, feron_b: bool = False, mikos_c: float = 3.0
) -> tuple[Path, dict[str, str]]:
    f = API.run("project.create_file", version="IFC4")
    proj = API.run("root.create_entity", f, ifc_class="IfcProject", name="P")
    API.run("unit.assign_unit", f)  # mm
    ctx = API.run("context.add_context", f, context_type="Model")
    body = API.run(
        "context.add_context", f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=ctx
    )
    axis = API.run(
        "context.add_context", f, context_type="Model", context_identifier="Axis", target_view="GRAPH_VIEW", parent=ctx
    )
    site = API.run("root.create_entity", f, ifc_class="IfcSite", name="S")
    bld = API.run("root.create_entity", f, ifc_class="IfcBuilding", name="K")
    storey = API.run("root.create_entity", f, ifc_class="IfcBuildingStorey", name="0")
    API.run("aggregate.assign_object", f, products=[site], relating_object=proj)
    API.run("aggregate.assign_object", f, products=[bld], relating_object=site)
    API.run("aggregate.assign_object", f, products=[storey], relating_object=bld)
    g: dict[str, str] = {}

    def toixos(onoma: str, m: np.ndarray, mikos: float, lb: bool) -> Any:
        w = API.run("root.create_entity", f, ifc_class="IfcWall", name=onoma)
        API.run("spatial.assign_container", f, products=[w], relating_structure=storey)
        API.run("geometry.edit_object_placement", f, product=w, matrix=m, is_si=True)
        rep = API.run("geometry.add_wall_representation", f, context=body, length=mikos, height=3.0, thickness=0.2)
        API.run("geometry.assign_representation", f, product=w, representation=rep)
        ar = API.run("geometry.add_axis_representation", f, context=axis, axis=[(0.0, 0.0), (mikos, 0.0)])
        API.run("geometry.assign_representation", f, product=w, representation=ar)
        ps = API.run("pset.add_pset", f, product=w, name="Pset_WallCommon")
        API.run("pset.edit_pset", f, pset=ps, properties={"LoadBearing": lb})
        g[onoma] = str(w.GlobalId)
        return w

    a = toixos("A", _mat(0, 0), 6.0, False)
    b = toixos("B", _mat(6.0, 0, 90), 4.0, feron_b)
    c = toixos("C", _mat(3.2, 0.2, 90), mikos_c, False)
    API.run(
        "geometry.connect_path",
        f,
        relating_element=a,
        related_element=b,
        relating_connection="ATEND",
        related_connection="ATSTART",
    )
    API.run(
        "geometry.connect_path",
        f,
        relating_element=c,
        related_element=a,
        relating_connection="ATSTART",
        related_connection="ATPATH",
    )
    if porta_sto_c is not None:  # πόρτα στο C, `porta_sto_c` m από την αρχή του
        an = API.run("root.create_entity", f, ifc_class="IfcOpeningElement", name="anoigma")
        API.run("geometry.edit_object_placement", f, product=an, matrix=_mat(3.2, 0.2 + porta_sto_c, 90), is_si=True)
        rep = API.run("geometry.add_wall_representation", f, context=body, length=0.9, height=2.1, thickness=0.2)
        API.run("geometry.assign_representation", f, product=an, representation=rep)
        API.run("feature.add_feature", f, feature=an, element=c)
        g["anoigma"] = str(an.GlobalId)
    kolona = API.run("root.create_entity", f, ifc_class="IfcColumn", name="kolona")  # ελεύθερο, μη φέρον
    API.run("spatial.assign_container", f, products=[kolona], relating_structure=storey)
    API.run("geometry.edit_object_placement", f, product=kolona, matrix=_mat(9, 9), is_si=True)
    ps = API.run("pset.add_pset", f, product=kolona, name="Pset_ColumnCommon")
    API.run("pset.edit_pset", f, pset=ps, properties={"LoadBearing": False})
    g["kolona"] = str(kolona.GlobalId)
    g["S1"] = str(_xoros(f, body, storey, "S1", 0.2, 0.2, 3.0, 3.0).GlobalId)
    g["S2"] = str(_xoros(f, body, storey, "S2", 3.2, 0.2, 5.8, 3.0).GlobalId)
    p = tmp / "mont.ifc"
    f.write(str(p))
    return p, g


def _bcf(tmp: Path, themata: dict[str, str] | None = None, tipos: str = "Μετακίνηση") -> Path:
    """`themata`: guid θέματος → περιγραφή."""
    p = tmp / "themata.bcfzip"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("bcf.version", f'{XML}<Version VersionId="3.0"/>')
        for guid, perigrafi in (themata or {"t1": ""}).items():
            z.writestr(
                f"{guid}/markup.bcf",
                f'{XML}<Markup><Topic Guid="{guid}" TopicType="{tipos}" TopicStatus="Open">'
                f"<Title>t</Title><Description>{perigrafi}</Description></Topic></Markup>",
            )
    return p


def _ait(g: str, dx: float = 0.0, dy: float = 0.0, thema: str = "t1", **par: Any) -> Aitima:
    return Aitima(entoli="metakinisi", guid=g, parametroi={"dx": dx, "dy": dy, "dz": 0.0, **par}, thema_id=thema)


def _trexe(tmp: Path, ifc: Path, ait: list[Aitima], b: Path | None = None) -> Apotelesma:
    return efarmose(ifc, ait, tmp / "v2.ifc", "v2", b or _bcf(tmp), tmp / "v2.bcfzip", tmp / "anafora.json")


def _x_oria(f: ifcopenshell.file, guid: str) -> tuple[np.ndarray, np.ndarray]:
    """min / max των κορυφών του σώματος σε κόσμο (m)."""
    rs = ifcopenshell.geom.settings()
    rs.set("use-world-coords", True)
    sh: Any = ifcopenshell.geom.create_shape(rs, f.by_guid(guid))
    v = np.asarray(sh.geometry.verts, dtype=float).reshape(-1, 3)
    return v.min(axis=0), v.max(axis=0)


def _egkyro(p: Path) -> None:
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(ifcopenshell.open(str(p)), logger)
    assert not logger.statements, logger.statements


# ── Απόφαση 1: ενώσεις ─────────────────────────────────────────────────────────


def test_enosi_g_o_geitonas_makrainei(tmp_path: Path) -> None:
    ifc, g = _montelo(tmp_path)
    ap = _trexe(tmp_path, ifc, [_ait(g["B"], dx=0.10)])
    assert not ap.thelei_apofasi, ap.thelei_apofasi
    assert [(e["toixos"], e["akri"]) for e in ap.enoseis] == [(g["A"], "ATEND")]
    assert ap.enoseis[0]["metatopisi_m"] == pytest.approx(0.10)
    f2 = ifcopenshell.open(str(tmp_path / "v2.ifc"))
    mn, mx = _x_oria(f2, g["A"])
    assert mn[0] == pytest.approx(0.0, abs=1e-6) and mx[0] == pytest.approx(6.10, abs=1e-6)
    _, mx_b = _x_oria(f2, g["B"])
    assert mx_b[0] == pytest.approx(6.10, abs=1e-6)
    _egkyro(tmp_path / "v2.ifc")


def test_enosi_t_kai_g_kontainoun(tmp_path: Path) -> None:
    ifc, g = _montelo(tmp_path)
    ap = _trexe(tmp_path, ifc, [_ait(g["A"], dy=0.10)])
    assert not ap.thelei_apofasi, ap.thelei_apofasi
    enoseis = {(e["toixos"], e["akri"]): e["metatopisi_m"] for e in ap.enoseis}
    assert enoseis == {(g["B"], "ATSTART"): pytest.approx(0.10), (g["C"], "ATSTART"): pytest.approx(0.10)}
    f2 = ifcopenshell.open(str(tmp_path / "v2.ifc"))
    mn_c, mx_c = _x_oria(f2, g["C"])
    assert mn_c[1] == pytest.approx(0.30, abs=1e-6) and mx_c[1] == pytest.approx(3.20, abs=1e-6)
    mn_b, _ = _x_oria(f2, g["B"])
    assert mn_b[1] == pytest.approx(0.10, abs=1e-6)
    _egkyro(tmp_path / "v2.ifc")


def test_porta_konta_stin_akri_anoigei_thema(tmp_path: Path) -> None:
    ifc, g = _montelo(tmp_path, porta_sto_c=0.05)
    b = _bcf(tmp_path)
    ap = _trexe(tmp_path, ifc, [_ait(g["A"], dy=0.10)], b)
    assert not ap.metakinithikan and not (tmp_path / "v2.ifc").exists()
    assert "ΕΝΩΣΗ-ΤΟΙΧΟΥ" in ap.thelei_apofasi[0]["logos"] and "άνοιγμα" in ap.thelei_apofasi[0]["logos"]
    themata = {th.guid: th for th in bcf.diavase(tmp_path / "v2.bcfzip")}
    assert themata["t1"].katastasi == "Θέλει απόφαση"
    nea = [th for gu, th in themata.items() if gu != "t1"]
    assert len(nea) == 1 and nea[0].katastasi == "Θέλει απόφαση"
    with zipfile.ZipFile(tmp_path / "v2.bcfzip") as z:
        markup = z.read(f"{nea[0].guid}/markup.bcf").decode()
        vp = z.read(f"{nea[0].guid}/viewpoint.bcfv").decode()
        ext = z.read("extensions.xml").decode()
    assert 'RelatedTopic Guid="t1"' in markup and "Μετακίνηση" in markup
    assert g["A"] in vp and g["C"] in vp
    assert "<TopicType>Μετακίνηση</TopicType>" in ext


def test_feron_geitonas_den_allazei(tmp_path: Path) -> None:
    ifc, g = _montelo(tmp_path, feron_b=True)
    ap = _trexe(tmp_path, ifc, [_ait(g["A"], dy=0.10)])
    assert not ap.metakinithikan and not ap.enoseis
    assert "φέρον" in ap.thelei_apofasi[0]["logos"].lower() or "LoadBearing" in ap.thelei_apofasi[0]["logos"]


def test_elaxisto_mikos(tmp_path: Path) -> None:
    ifc, g = _montelo(tmp_path)
    ap = _trexe(tmp_path, ifc, [_ait(g["A"], dy=2.95)])
    assert not ap.metakinithikan
    assert "ΕΝΩΣΗ-ΤΟΙΧΟΥ" in ap.thelei_apofasi[0]["logos"]


# ── Απόφαση 2: χώροι ──────────────────────────────────────────────────────────


def test_emvado_xoron_allazei_kata_mikos_epi_metakinisi(tmp_path: Path) -> None:
    ifc, g = _montelo(tmp_path)
    ap = _trexe(tmp_path, ifc, [_ait(g["C"], dx=0.10)])
    assert not ap.thelei_apofasi and not ap.eurimata, (ap.thelei_apofasi, ap.eurimata)
    x = {z["globalid"]: z for z in ap.xoroi}
    mikos = 2.8  # η κοινή ακμή χώρου – τοίχου C
    assert x[g["S1"]]["emvado_meta_m2"] - x[g["S1"]]["emvado_prin_m2"] == pytest.approx(mikos * 0.10, abs=1e-4)
    assert x[g["S2"]]["emvado_meta_m2"] - x[g["S2"]]["emvado_prin_m2"] == pytest.approx(-mikos * 0.10, abs=1e-4)
    f2 = ifcopenshell.open(str(tmp_path / "v2.ifc"))
    qto = uel.get_psets(f2.by_guid(g["S1"]))["Qto_SpaceBaseQuantities"]
    assert qto["NetFloorArea"] == pytest.approx(x[g["S1"]]["emvado_meta_m2"], abs=1e-3)  # μονάδα εμβαδού: m²
    _egkyro(tmp_path / "v2.ifc")


# ── Απόφαση 3: όριο επιβεβαίωσης ────────────────────────────────────────────


def test_orio_epivevaiosis(tmp_path: Path) -> None:
    ifc, g = _montelo(tmp_path)
    ap = _trexe(tmp_path, ifc, [_ait(g["kolona"], dx=4.99)])
    assert [x["globalid"] for x in ap.metakinithikan] == [g["kolona"]] and not ap.anamoni_epivevaiosis
    (tmp_path / "v2.ifc").unlink()
    (tmp_path / "v2.bcfzip").unlink()
    (tmp_path / "anafora.json").unlink()
    ap = _trexe(tmp_path, ifc, [_ait(g["kolona"], dx=5.01)])
    assert not ap.metakinithikan and not (tmp_path / "v2.ifc").exists()
    assert ap.anamoni_epivevaiosis[0]["megethos_m"] == pytest.approx(5.01)
    assert bcf.diavase(tmp_path / "v2.bcfzip")[0].katastasi == "Αναμονή επιβεβαίωσης"
    with zipfile.ZipFile(tmp_path / "v2.bcfzip") as z:
        assert "σίγουρα 5,01 m;" in z.read("t1/markup.bcf").decode()
    (tmp_path / "v2.bcfzip").unlink()
    (tmp_path / "anafora.json").unlink()
    ap = _trexe(tmp_path, ifc, [_ait(g["kolona"], dx=5.01, epivevaiosi=True)])
    assert [x["globalid"] for x in ap.metakinithikan] == [g["kolona"]]


# ── Απόφαση 4: BCF ───────────────────────────────────────────────────────────


def test_aitima_xoris_thema_aporriptetai(tmp_path: Path) -> None:
    ifc, g = _montelo(tmp_path)
    ap = _trexe(tmp_path, ifc, [_ait(g["kolona"], dx=0.1, thema=""), _ait(g["C"], dx=0.1, thema="den_yparxei")])
    assert not ap.metakinithikan and not (tmp_path / "v2.ifc").exists()
    assert [x["logos"].split(":")[0] for x in ap.aporrifthikan] == ["ΧΩΡΙΣ-ΘΕΜΑ", "ΧΩΡΙΣ-ΘΕΜΑ"]


def test_thema_allou_typou_aporriptetai(tmp_path: Path) -> None:
    ifc, g = _montelo(tmp_path)
    ap = _trexe(tmp_path, ifc, [_ait(g["kolona"], dx=0.1)], _bcf(tmp_path, tipos="Issue"))
    assert ap.aporrifthikan and not ap.metakinithikan


def test_thema_xoris_aitima_den_kanei_tipota(tmp_path: Path) -> None:
    ifc, _ = _montelo(tmp_path)
    ap = _trexe(tmp_path, ifc, [], _bcf(tmp_path, {"t1": "", "t2": "Μετακίνηση dx=0,10 dy=0 dz=0 m"}))
    assert not ap.metakinithikan and ap.themata_xoris_aitima == ["t1", "t2"]
    assert not (tmp_path / "v2.ifc").exists() and not (tmp_path / "v2.bcfzip").exists()


def test_perigrafi_diaforetiki_apo_to_json(tmp_path: Path) -> None:
    ifc, g = _montelo(tmp_path)
    b = _bcf(tmp_path, {"t1": "Μετακίνηση dx=0,50 dy=0 dz=0 m"})
    ap = _trexe(tmp_path, ifc, [_ait(g["kolona"], dx=0.10)], b)
    assert [x["dx_dy_dz"][0] for x in ap.metakinithikan] == [pytest.approx(0.10)]  # μετρά το JSON
    assert any(p.startswith("ΠΡΟΕΙΔ-ΠΕΡΙΓΡΑΦΗ") for p in ap.proeidopoiiseis)
    assert json.loads((tmp_path / "anafora.json").read_text(encoding="utf-8"))["proeidopoiiseis"]
    with zipfile.ZipFile(tmp_path / "v2.bcfzip") as z:
        assert "Μετακίνηση dx=0,10 dy=0 dz=0 m" in z.read("t1/markup.bcf").decode()


def test_ta_oria_xorou_xanagrafontai_xoris_dipla_guid(tmp_path: Path) -> None:
    ifc, g = _montelo(tmp_path)
    f = ifcopenshell.open(str(ifc))
    oria.dimiourgise_oria(f, 0.10)
    assert f.by_type("IfcRelSpaceBoundary")
    me_oria = tmp_path / "me_oria.ifc"
    f.write(str(me_oria))
    ap = _trexe(tmp_path, me_oria, [_ait(g["C"], dx=0.10)])
    assert not ap.eurimata, ap.eurimata
    f2 = ifcopenshell.open(str(tmp_path / "v2.ifc"))
    gids = [str(e.GlobalId) for e in f2.by_type("IfcRoot")]
    assert len(gids) == len(set(gids))
    assert {r.RelatingSpace.GlobalId for r in f2.by_type("IfcRelSpaceBoundary")} == {g["S1"], g["S2"]}
    _egkyro(tmp_path / "v2.ifc")
