"""Τεστ ΕΝΤ-ΑΥΤΟ-01 (#311): worker σε προσωρινή ρίζα, συνθετικό IFC + BCF 3.0, χωρίς πραγματικά μοντέλα."""

from __future__ import annotations

import argparse
import json
import shutil
import zipfile
from pathlib import Path

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.validate
import numpy as np
import pytest

from pagonis_bim.entoles import entoles_afto as entoli
from pagonis_bim.entoles_afto import arxikopoiisi, epistrofi, grapse_apofasi, gyros
from pagonis_bim.entoles_afto.ergatis import Riza, diavase_istoriko, trexousa

XML = '<?xml version="1.0" encoding="UTF-8"?>'


def _ora() -> str:
    return "2026-12-23T10:00:00+02:00"


def _ifc(tmp: Path) -> tuple[Path, dict[str, str]]:
    api = ifcopenshell.api
    f = api.run("project.create_file", version="IFC4")
    api.run("root.create_entity", f, ifc_class="IfcProject", name="P")
    g: dict[str, str] = {}

    def _el(klasi: str, onoma: str, lb: bool | None) -> ifcopenshell.entity_instance:
        e = api.run("root.create_entity", f, ifc_class=klasi, name=onoma)
        m = np.eye(4)
        api.run("geometry.edit_object_placement", f, product=e, matrix=m, is_si=True)
        if lb is not None:
            ps = api.run("pset.add_pset", f, product=e, name=f"Pset_{klasi[3:]}Common")
            api.run("pset.edit_pset", f, pset=ps, properties={"LoadBearing": lb})
        g[onoma] = str(e.GlobalId)
        return e

    _el("IfcWall", "mi_feron", False)
    _el("IfcWall", "feron", True)
    _el("IfcColumn", "kolona", False)
    xoros = _el("IfcSpace", "Σαλόνι", None)
    q = api.run("pset.add_qto", f, product=xoros, name="Qto_SpaceBaseQuantities")
    api.run("pset.edit_qto", f, qto=q, properties={"NetFloorArea": 20.5})
    p = tmp / "pigi" / "mont.ifc"
    p.parent.mkdir(parents=True)
    f.write(str(p))
    return p, g


def _bcf(p: Path, guid: str, tipos: str, els: list[str]) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("bcf.version", f'{XML}<Version VersionId="3.0"/>')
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


@pytest.fixture
def riza(tmp_path: Path) -> tuple[Path, Path, dict[str, str]]:
    ifc, g = _ifc(tmp_path)
    r = tmp_path / "afto"
    arxikopoiisi(r, ifc, "P1", _ora)
    return r, ifc, g


def _exerxomena(fakelos: Path) -> list[dict[str, object]]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(fakelos.glob("*.json"))]


def test_arxikopoiisi_antigrafei_kai_den_ksanaginetai(riza: tuple[Path, Path, dict[str, str]]) -> None:
    r, ifc, _ = riza
    assert trexousa(Riza(r))["anatheorisi"] == "P1"
    assert (r / "SHARED" / "mont_P1.ifc").read_bytes() == ifc.read_bytes()
    with pytest.raises(ValueError, match="ήδη"):
        arxikopoiisi(r, ifc, "P1", _ora)


def test_diagrafi_anamoni_egkrisi_dimosieusi(riza: tuple[Path, Path, dict[str, str]]) -> None:
    r, ifc, g = riza
    prin = ifc.read_bytes()
    _bcf(r / "eiserxomena" / "d1.bcfzip", "t1", "Διαγραφή", [g["mi_feron"]])
    assert gyros(r, _ora) == ["d1: anamoni"]
    rz = Riza(r)
    # μόνο WIP: η δημοσιευμένη δεν άλλαξε, το πρωτότυπο ούτε
    assert trexousa(rz)["anatheorisi"] == "P1"
    assert ifc.read_bytes() == prin
    wip = r / "WIP" / "P2" / "model.ifc"
    f2 = ifcopenshell.open(str(wip))
    assert {e.Name for e in f2.by_type("IfcWall")} == {"feron"}
    log = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f2, log)
    assert not [x for x in log.statements if x.get("level") == "ERROR"]
    assert not list((r / "eiserxomena").glob("*"))
    assert (r / "epexergasmena" / "d1.bcfzip").is_file()
    tg = _exerxomena(rz.telegram)
    assert len(tg) == 1
    koumpia = tg[0]["reply_markup"]["inline_keyboard"][0]  # type: ignore[index]
    assert [k["callback_data"] for k in koumpia] == ["afto:d1:egkrisi", "afto:d1:aporripsi"]
    assert "Διαφορές" in str(tg[0]["text"]) and "Εμβαδά χώρων" in str(tg[0]["text"]) and "Έλεγχοι" in str(tg[0]["text"])
    elegxoi = json.loads((r / "WIP" / "P2" / "elegxoi.json").read_text(encoding="utf-8"))
    assert elegxoi["diafores"]["lipoun"] == [g["mi_feron"]]
    assert set(elegxoi["xronoi"]) >= {"anagnosi", "efarmogi", "validate", "ids", "diafores"}
    # χωρίς απάντηση: αναμονή, και νέα είσοδος δεν εφαρμόζεται (μία τη φορά)
    _bcf(r / "eiserxomena" / "d2.bcfzip", "t2", "Διαγραφή", [g["kolona"]])
    assert gyros(r, _ora) == ["d1: αναμονή απόφασης"]
    assert not (r / "WIP" / "P3").exists()
    # «Εγκρίνω» ⇒ SHARED + θέμα «Προς έλεγχο»
    grapse_apofasi(r, "d1", "egkrisi", "test", _ora)
    apot = gyros(r, _ora)
    assert apot[0] == "d1: dimosieusi"
    assert trexousa(rz) == {"anatheorisi": "P2", "ifc": "mont_P2.ifc", "sha256": trexousa(rz)["sha256"]}
    assert (r / "SHARED" / "mont_P2.ifc").read_bytes() == wip.read_bytes()
    th = [x for x in _exerxomena(rz.themata) if x["guid"] == "t1"]
    assert th[-1]["katastasi"] == "Προς έλεγχο"
    assert th[-1]["sxolio"] == "Εφαρμόστηκε στην αναθεώρηση P2"
    # ελευθερώθηκε η ουρά: η d2 εφαρμόστηκε στον ίδιο γύρο, στη βάση P2
    assert apot[1] == "d2: anamoni"
    assert json.loads((r / "anamoni" / "d2.json").read_text(encoding="utf-8"))["vasi"] == "P2"
    gegonota = [x["gegonos"] for x in diavase_istoriko(rz)]
    assert gegonota == ["arxikopoiisi", "efarmogi", "dimosieusi", "efarmogi"]


def test_aporripsi_xanaanoigei_kai_i_wip_menei(riza: tuple[Path, Path, dict[str, str]]) -> None:
    r, _, g = riza
    _bcf(r / "eiserxomena" / "d1.bcfzip", "t1", "Διαγραφή", [g["mi_feron"]])
    gyros(r, _ora)
    grapse_apofasi(r, "d1", "aporripsi", "test", _ora)
    assert gyros(r, _ora) == ["d1: aporripsi"]
    rz = Riza(r)
    assert trexousa(rz)["anatheorisi"] == "P1"
    assert (r / "WIP" / "P2" / "model.ifc").is_file()
    assert not (r / "SHARED" / "mont_P2.ifc").exists()
    assert _exerxomena(rz.themata)[-1]["katastasi"] == "Ανοιχτό"
    # η επόμενη εντολή δεν ξαναχρησιμοποιεί το P2
    _bcf(r / "eiserxomena" / "d2.bcfzip", "t2", "Διαγραφή", [g["kolona"]])
    gyros(r, _ora)
    assert (r / "WIP" / "P3" / "model.ifc").is_file()


def test_feron_krisimo_statiki_kai_telegram(riza: tuple[Path, Path, dict[str, str]]) -> None:
    r, _, g = riza
    _bcf(r / "eiserxomena" / "d1.bcfzip", "t1", "Διαγραφή", [g["feron"]])
    assert gyros(r, _ora) == ["d1: apotyxia"]
    rz = Riza(r)
    th = _exerxomena(rz.themata)[-1]
    assert (th["guid"], th["sovarotita"], th["ypefthynos"]) == ("t1", "Κρίσιμο", "Στατική")
    assert "katastasi" not in th  # ποτέ «Κλειστό» ή «Προς έλεγχο» σε αποτυχία
    tg = _exerxomena(rz.telegram)[-1]
    assert "reply_markup" not in tg and "Κρίσιμο" in str(tg["text"])
    assert not (r / "anamoni").exists() or not list((r / "anamoni").glob("*.json"))
    assert trexousa(rz)["anatheorisi"] == "P1"
    assert diavase_istoriko(rz)[-1]["gegonos"] == "apotyxia"


def test_metakinisi_xoris_aitimata_apotyxia(riza: tuple[Path, Path, dict[str, str]]) -> None:
    r, _, g = riza
    _bcf(r / "eiserxomena" / "m1.bcfzip", "t1", "Μετακίνηση", [g["kolona"]])
    assert gyros(r, _ora) == ["m1: apotyxia"]
    assert "αιτήματα JSON" in str(diavase_istoriko(Riza(r))[-1]["logoi"])


def test_metakinisi_me_aitimata(riza: tuple[Path, Path, dict[str, str]]) -> None:
    r, _, g = riza
    _bcf(r / "eiserxomena" / "m1.bcfzip", "t1", "Μετακίνηση", [g["kolona"]])
    ait = [{"entoli": "metakinisi", "guid": g["kolona"], "parametroi": {"dx": 0.1, "dy": 0, "dz": 0}, "thema_id": "t1"}]
    (r / "eiserxomena" / "m1.json").write_text(json.dumps(ait), encoding="utf-8")
    assert gyros(r, _ora) == ["m1: anamoni"]
    a = json.loads((r / "anamoni" / "m1.json").read_text(encoding="utf-8"))
    assert a["eidos"] == "metakinisi" and a["diafores"]["metakinithikan"] == [g["kolona"]]
    assert (r / "epexergasmena" / "m1.json").is_file()


def test_epistrofi_stin_proigoumeni(riza: tuple[Path, Path, dict[str, str]]) -> None:
    r, _, g = riza
    rz = Riza(r)
    with pytest.raises(ValueError, match="προηγούμενη"):
        epistrofi(r, _ora)
    _bcf(r / "eiserxomena" / "d1.bcfzip", "t1", "Διαγραφή", [g["mi_feron"]])
    gyros(r, _ora)
    grapse_apofasi(r, "d1", "egkrisi", "test", _ora)
    gyros(r, _ora)
    assert trexousa(rz)["anatheorisi"] == "P2"
    assert epistrofi(r, _ora) == "P1"
    assert trexousa(rz)["ifc"] == "mont_P1.ifc"
    assert (r / "SHARED" / "mont_P2.ifc").is_file()  # τίποτα δεν σβήνεται
    with pytest.raises(ValueError, match="προηγούμενη"):
        epistrofi(r, _ora)


def test_wip_allaxe_den_dimosieuetai(riza: tuple[Path, Path, dict[str, str]]) -> None:
    r, _, g = riza
    _bcf(r / "eiserxomena" / "d1.bcfzip", "t1", "Διαγραφή", [g["mi_feron"]])
    gyros(r, _ora)
    wip = r / "WIP" / "P2" / "model.ifc"
    wip.write_bytes(wip.read_bytes() + b"\n")
    grapse_apofasi(r, "d1", "egkrisi", "test", _ora)
    assert gyros(r, _ora) == ["d1: sfalma"]
    assert trexousa(Riza(r))["anatheorisi"] == "P1"
    assert (r / "anamoni" / "d1.json").is_file()


def test_apofasi_elegxoi(riza: tuple[Path, Path, dict[str, str]]) -> None:
    r, _, _ = riza
    with pytest.raises(ValueError, match="καμία εντολή"):
        grapse_apofasi(r, "d1", "egkrisi")
    with pytest.raises(ValueError, match="μη έγκυρη"):
        grapse_apofasi(r, "../x", "egkrisi")


def test_entoles_dimosieusis(riza: tuple[Path, Path, dict[str, str]], monkeypatch: pytest.MonkeyPatch) -> None:
    import sys

    from pagonis_bim.entoles_afto import ergatis

    r, _, g = riza
    orig = ergatis.parametroi

    def _par() -> dict[str, object]:
        p = orig()
        p["entoles_dimosieusis"] = [[sys.executable, "-c", "import sys; open(sys.argv[1]+'.ok','w')", "{ifc}"]]
        return p

    monkeypatch.setattr(ergatis, "parametroi", _par)
    _bcf(r / "eiserxomena" / "d1.bcfzip", "t1", "Διαγραφή", [g["mi_feron"]])
    gyros(r, _ora)
    grapse_apofasi(r, "d1", "egkrisi", "test", _ora)
    gyros(r, _ora)
    assert (r / "SHARED" / "mont_P2.ifc.ok").is_file()


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc, g = _ifc(tmp_path)
    r = tmp_path / "afto"

    def _a(**kw: object) -> argparse.Namespace:
        b: dict[str, object] = {"riza": str(r), "ifc": None, "anatheorisi": None, "id_": None, "apofasi": None}
        return argparse.Namespace(**{**b, **kw})

    assert entoli.trexe(_a(energeia="gyros")) == 2  # χωρίς αρχικοποίηση
    assert entoli.trexe(_a(energeia="arxikopoiisi", ifc=str(ifc), anatheorisi="P1")) == 0
    (r / "eiserxomena").mkdir()
    shutil.copy2(_bcf(tmp_path / "b" / "d1.bcfzip", "t1", "Διαγραφή", [g["mi_feron"]]), r / "eiserxomena" / "d1.bcfzip")
    assert entoli.trexe(_a(energeia="gyros")) == 0
    assert entoli.trexe(_a(energeia="apofasi", id_="d1", apofasi="egkrisi")) == 0
    assert entoli.trexe(_a(energeia="gyros")) == 0
    assert entoli.trexe(_a(energeia="epistrofi")) == 0
    assert "P1" in capsys.readouterr().out
