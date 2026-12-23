"""Τεστ ΜΕΤ-01 (#305): συνθετικό IFC (τοίχος με πόρτα, ένωση Γ, φέρον στοιχείο) + συνθετικό BCF."""

from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.util.placement as uplace
import ifcopenshell.validate
import numpy as np
import pytest

from pagonis_bim.entoles import metakinisi as entoli
from pagonis_bim.entoles_koina import bcf
from pagonis_bim.entoles_koina.aitima import Aitima
from pagonis_bim.metakinisi import efarmose
from pagonis_bim.metakinisi.metakinisi import Apotelesma as efarmose_typos

XML = '<?xml version="1.0" encoding="UTF-8"?>'


def _mat(x: float, y: float, z: float) -> np.ndarray:
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m


def _ifc(tmp: Path) -> tuple[Path, dict[str, str]]:
    f = ifcopenshell.api.run("project.create_file", version="IFC4")
    ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcProject", name="P")
    api = ifcopenshell.api
    g: dict[str, str] = {}

    def _el(klasi: str, onoma: str, lb: bool | None, thesi: tuple[float, float, float]) -> ifcopenshell.entity_instance:
        e = api.run("root.create_entity", f, ifc_class=klasi, name=onoma)
        api.run("geometry.edit_object_placement", f, product=e, matrix=_mat(*thesi), is_si=True)
        if lb is not None:
            ps = api.run("pset.add_pset", f, product=e, name=f"Pset_{klasi[3:]}Common")
            api.run("pset.edit_pset", f, pset=ps, properties={"LoadBearing": lb})
        g[onoma] = str(e.GlobalId)
        return e

    toixos = _el("IfcWall", "toixos", False, (0, 0, 0))
    _el("IfcWall", "toixos_gonia", False, (5, 0, 0))
    _el("IfcWall", "feron", True, (0, 3, 0))
    _el("IfcColumn", "kolona", False, (9, 9, 0))
    porta = _el("IfcDoor", "porta", None, (1, 0, 0))
    anoigma = _el("IfcOpeningElement", "anoigma", None, (1, 0, 0))
    api.run("feature.add_feature", f, feature=anoigma, element=toixos)
    api.run("feature.add_filling", f, opening=anoigma, element=porta)
    g["anoigma"] = str(anoigma.GlobalId)
    w1, w2 = f.by_guid(g["toixos"]), f.by_guid(g["toixos_gonia"])
    api.run(
        "geometry.connect_path",
        f,
        relating_element=w1,
        related_element=w2,
        relating_connection="ATEND",
        related_connection="ATSTART",
    )
    p = tmp / "mont.ifc"
    f.write(str(p))
    return p, g


def _bcf(tmp: Path, guid: str = "t1", perigrafi: str = "", tipos: str = "Μετακίνηση") -> Path:
    p = tmp / "themata.bcfzip"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("bcf.version", f'{XML}<Version VersionId="3.0"/>')
        z.writestr(
            f"{guid}/markup.bcf",
            f'{XML}<Markup><Topic Guid="{guid}" TopicType="{tipos}" TopicStatus="Open">'
            f"<Title>t</Title><Description>{perigrafi}</Description></Topic></Markup>",
        )
    return p


def _efarmose(tmp: Path, ifc: Path, ait: list[Aitima], exodos: str = "v2.ifc") -> efarmose_typos:
    """Με θέμα «t1» (απόφαση 4: το θέμα είναι υποχρεωτικό)."""
    b = _bcf(tmp)
    return efarmose(ifc, ait, tmp / exodos, "v2", b, tmp / ("bcf_" + exodos + ".bcfzip"))


def _thesi(f: ifcopenshell.file, guid: str) -> np.ndarray:
    return np.array(uplace.get_local_placement(f.by_guid(guid).ObjectPlacement))[:3, 3]


def _aitima(g: str, dx: float = 0.1, dy: float = 0.0, dz: float = 0.0, thema: str = "t1") -> Aitima:
    return Aitima(entoli="metakinisi", guid=g, parametroi={"dx": dx, "dy": dy, "dz": dz}, thema_id=thema)


def test_kolona_metakineitai_kai_to_ifc_einai_egkyro(tmp_path: Path) -> None:
    ifc, g = _ifc(tmp_path)
    ap = _efarmose(tmp_path, ifc, [_aitima(g["kolona"], 0.5, -0.25, 0.0)])
    assert [x["globalid"] for x in ap.metakinithikan] == [g["kolona"]]
    f2 = ifcopenshell.open(str(tmp_path / "v2.ifc"))
    assert np.allclose(_thesi(f2, g["kolona"]), (9.5, 8.75, 0.0))
    assert np.allclose(_thesi(ifcopenshell.open(str(ifc)), g["kolona"]), (9, 9, 0))  # το αρχικό δεν αλλάζει
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f2, logger)
    assert not logger.statements


def test_kleidonei_ena_thema_kai_to_epistrefei_pros_elegxo(tmp_path: Path) -> None:
    ifc, g = _ifc(tmp_path)
    b = _bcf(tmp_path)
    efarmose(
        ifc,
        [_aitima(g["kolona"], thema="t1")],
        tmp_path / "v2.ifc",
        "v2",
        b,
        tmp_path / "v2.bcfzip",
        tmp_path / "a.json",
    )
    assert bcf.diavase(tmp_path / "v2.bcfzip")[0].katastasi == "Προς έλεγχο"
    with zipfile.ZipFile(tmp_path / "v2.bcfzip") as z:
        assert "εφαρμόστηκε στο v2" in z.read("t1/markup.bcf").decode()
    assert json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))["metakinithikan"]


def test_feron_kai_enosi_kai_agnosto_den_agizontai(tmp_path: Path) -> None:
    ifc, g = _ifc(tmp_path)
    ait = [_aitima(g[k]) for k in ("feron", "toixos_gonia")] + [_aitima("0000000000000000000000")]
    ap = _efarmose(tmp_path, ifc, ait)
    assert not ap.metakinithikan
    logoi = " ".join(x["logos"] for x in ap.thelei_apofasi)
    assert len(ap.thelei_apofasi) == 3 and "ΕΝΩΣΗ-ΤΟΙΧΟΥ" in logoi and "ΑΓΝΩΣΤΟ-GUID" in logoi
    assert not (tmp_path / "v2.ifc").exists()  # τίποτα να γραφτεί


def test_toixos_me_enosi_menei_kai_i_porta_akolouthei_ton_toixo_choris_enosi(tmp_path: Path) -> None:
    ifc, g = _ifc(tmp_path)
    f = ifcopenshell.open(str(ifc))
    # η πόρτα και το άνοιγμα με τοποθέτηση ΣΧΕΤΙΚΗ με τον τοίχο (ο τοίχος είναι στην αρχή, άρα ίδιες συντεταγμένες)
    for k in ("porta", "anoigma"):
        f.by_guid(g[k]).ObjectPlacement.PlacementRelTo = f.by_guid(g["toixos"]).ObjectPlacement
    # αφαιρούμε την ένωση ώστε ο τοίχος να είναι επιτρεπτός: η πόρτα και το άνοιγμα πρέπει να ακολουθήσουν
    for r in f.by_type("IfcRelConnectsPathElements"):
        f.remove(r)
    p2 = tmp_path / "xoris_enosi.ifc"
    f.write(str(p2))
    ap = _efarmose(tmp_path, p2, [_aitima(g["toixos"], 0.0, 0.2, 0.0)])
    assert not ap.thelei_apofasi, ap.thelei_apofasi
    assert {x["globalid"] for x in ap.metakinithikan} == {g["toixos"], g["porta"], g["anoigma"]}
    f2 = ifcopenshell.open(str(tmp_path / "v2.ifc"))
    assert np.allclose(_thesi(f2, g["porta"]), (1.0, 0.2, 0.0))
    assert np.allclose(_thesi(f2, g["toixos_gonia"]), (5, 0, 0))


def test_xoris_bcf_kai_yparxon_exodos(tmp_path: Path) -> None:
    ifc, g = _ifc(tmp_path)
    with pytest.raises(ValueError, match="θέμα BCF"):
        efarmose(ifc, [_aitima(g["kolona"])], tmp_path / "v2.ifc", "v2")
    (tmp_path / "yparxei.ifc").write_bytes(b"x")
    with pytest.raises(ValueError):
        _efarmose(tmp_path, ifc, [_aitima(g["kolona"])], "yparxei.ifc")


def test_entoli_cli(tmp_path: Path) -> None:
    ifc, g = _ifc(tmp_path)
    ait = tmp_path / "ait.json"
    ait.write_text(json.dumps([_aitima(g["kolona"]).se_dict(), _aitima(g["feron"]).se_dict()]), encoding="utf-8")
    a = argparse.Namespace(
        ifc=str(ifc),
        aitimata=str(ait),
        ifc_exodos=str(tmp_path / "v2.ifc"),
        ekdosi="v2",
        bcf=str(_bcf(tmp_path)),
        bcf_exodos=str(tmp_path / "v2.bcfzip"),
        json_arxeio=None,
    )
    assert entoli.trexe(a) == 1  # το φέρον θέλει απόφαση
    assert (tmp_path / "v2.ifc").exists()
