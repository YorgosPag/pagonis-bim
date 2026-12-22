"""Τεστ ΔΙΑΓ-01 (#302): συνθετικό IFC + συνθετικό BCF 3.0, χωρίς πραγματικά μοντέλα."""

from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.validate

from pagonis_bim.diagrafi import bcf, efarmose, parametroi
from pagonis_bim.entoles import diagrafi_apo_themata as entoli

XML = '<?xml version="1.0" encoding="UTF-8"?>'


def _ifc(tmp: Path) -> tuple[Path, dict[str, str]]:
    f = ifcopenshell.api.run("project.create_file", version="IFC4")
    ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcProject", name="P")
    g: dict[str, str] = {}

    def _el(klasi: str, onoma: str, lb: bool | None) -> None:
        e = ifcopenshell.api.run("root.create_entity", f, ifc_class=klasi, name=onoma)
        if lb is not None:
            ps = ifcopenshell.api.run("pset.add_pset", f, product=e, name=f"Pset_{klasi[3:]}Common")
            ifcopenshell.api.run("pset.edit_pset", f, pset=ps, properties={"LoadBearing": lb})
        g[onoma] = str(e.GlobalId)

    _el("IfcWall", "mi_feron", False)
    _el("IfcWall", "feron", True)
    _el("IfcColumn", "kolona_mi_feron", False)
    _el("IfcColumn", "kolona_xoris_pset", None)
    _el("IfcBeam", "dokos", False)
    _el("IfcFooting", "themelio", False)
    p = tmp / "mont.ifc"
    f.write(str(p))
    return p, g


def _bcf(tmp: Path, themata: list[tuple[str, str, list[str]]], ekdosi: str = "3.0") -> Path:
    p = tmp / "themata.bcfzip"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("bcf.version", f'{XML}<Version VersionId="{ekdosi}"/>')
        for guid, tipos, els in themata:
            z.writestr(
                f"{guid}/markup.bcf",
                f'{XML}<Markup><Topic Guid="{guid}" TopicType="{tipos}" TopicStatus="Open"><Title>t</Title></Topic>'
                "</Markup>",
            )
            comps = "".join(f'<Component IfcGuid="{e}"/>' for e in els)
            z.writestr(
                f"{guid}/vp.bcfv",
                f"{XML}<VisualizationInfo><Components><Selection>{comps}</Selection></Components></VisualizationInfo>",
            )
    return p


def test_diagrafontai_mono_epitrepta(tmp_path: Path) -> None:
    ifc, g = _ifc(tmp_path)
    b = _bcf(tmp_path, [("t1", "Διαγραφή", [g["mi_feron"], g["kolona_mi_feron"]])])
    ap = efarmose(ifc, b, tmp_path / "v2.ifc", tmp_path / "v2.bcfzip", "v2", tmp_path / "a.json")
    assert {x["onoma"] for x in ap.diagrafikan} == {"mi_feron", "kolona_mi_feron"}
    assert not ap.thelei_apofasi
    f2 = ifcopenshell.open(str(tmp_path / "v2.ifc"))
    assert {e.Name for e in f2.by_type("IfcWall")} == {"feron"}
    log = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f2, log)
    assert not [x for x in log.statements if x.get("level") == "ERROR"]
    assert len(ifcopenshell.open(str(ifc)).by_type("IfcWall")) == 2  # το προηγούμενο δεν αλλάζει
    th = bcf.diavase(tmp_path / "v2.bcfzip")[0]
    assert th.katastasi == "Προς έλεγχο"
    with zipfile.ZipFile(tmp_path / "v2.bcfzip") as z:
        m = z.read("t1/markup.bcf").decode()
    assert "εφαρμόστηκε στο v2" in m and g["mi_feron"] in m
    assert json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))["ifc_sha256"] == ap.ifc_sha256


def test_feronta_kai_amfivola_den_agizontai(tmp_path: Path) -> None:
    ifc, g = _ifc(tmp_path)
    ids = [g[k] for k in ("feron", "dokos", "themelio", "kolona_xoris_pset")] + ["0000000000000000000000"]
    b = _bcf(tmp_path, [("t1", "Διαγραφή", ids)])
    ap = efarmose(ifc, b, tmp_path / "v2.ifc", tmp_path / "v2.bcfzip", "v2")
    assert not ap.diagrafikan
    assert len(ap.thelei_apofasi) == 5
    assert not (tmp_path / "v2.ifc").exists()  # τίποτα προς εφαρμογή ⇒ κανένα νέο αρχείο


def test_alla_themata_kai_diplo_aitima(tmp_path: Path) -> None:
    ifc, g = _ifc(tmp_path)
    b = _bcf(
        tmp_path,
        [("t1", "Διαγραφή", [g["mi_feron"]]), ("t2", "Διαγραφή", [g["mi_feron"]]), ("t3", "Σφάλμα", [g["feron"]])],
    )
    ap = efarmose(ifc, b, tmp_path / "v2.ifc", tmp_path / "v2.bcfzip", "v2")
    assert [x["onoma"] for x in ap.diagrafikan] == ["mi_feron"]  # μία φορά
    assert {t.guid: t.katastasi for t in bcf.diavase(tmp_path / "v2.bcfzip")} == {
        "t1": "Προς έλεγχο",
        "t2": "Προς έλεγχο",
        "t3": "Open",
    }


def test_bcf_21_sxolio(tmp_path: Path) -> None:
    ifc, g = _ifc(tmp_path)
    b = _bcf(tmp_path, [("t1", "Διαγραφή", [g["mi_feron"]])], ekdosi="2.1")
    efarmose(ifc, b, tmp_path / "v2.ifc", tmp_path / "v2.bcfzip", "v2")
    with zipfile.ZipFile(tmp_path / "v2.bcfzip") as z:
        assert "<Comment " in z.read("t1/markup.bcf").decode()


def test_arnisi_pano_se_yparxon(tmp_path: Path) -> None:
    ifc, g = _ifc(tmp_path)
    b = _bcf(tmp_path, [("t1", "Διαγραφή", [g["mi_feron"]])])
    yparxon = tmp_path / "yparxon.ifc"
    yparxon.write_text("x")
    for exodos in (yparxon, ifc):
        try:
            efarmose(ifc, b, exodos, tmp_path / "n.bcfzip", "v2")
        except ValueError as e:
            assert "υπάρχον" in str(e)
        else:
            raise AssertionError("έπρεπε να αρνηθεί")


def test_parametroi_kai_entoli(tmp_path: Path, capsys: object) -> None:
    par = parametroi()
    assert "IfcBeam" in par["aporriptomenes_klaseis"] and "IfcFooting" in par["aporriptomenes_klaseis"]
    ifc, g = _ifc(tmp_path)
    b = _bcf(tmp_path, [("t1", "Διαγραφή", [g["mi_feron"]])])
    p = argparse.ArgumentParser()
    entoli.parser(p.add_subparsers())
    a = p.parse_args(
        [entoli.ONOMA, str(ifc), str(b), str(tmp_path / "v2.ifc"), str(tmp_path / "v2.bcfzip"), "--ekdosi", "v2"]
    )
    assert entoli.trexe(a) == 0
    a2 = p.parse_args(
        [entoli.ONOMA, str(ifc), str(b), str(tmp_path / "v2.ifc"), str(tmp_path / "v3.bcfzip"), "--ekdosi", "v2"]
    )
    assert entoli.trexe(a2) == 2
