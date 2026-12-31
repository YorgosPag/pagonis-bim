"""ΚΛΑΣΗ-01 (#130): κλάση IFC, τύπος και γονέας στα features των GLB — συνθετικό IFC και συνθετικά GLB."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.api.project
import pytest

from pagonis_bim.cli import main
from pagonis_bim.glb_klasi import ANAFORA, diavase_glb, emploutise, grapse_glb

BIN = bytes(range(256)) * 3  # «γεωμετρία»: πρέπει να μείνει ίδια byte προς byte


def _ifc(p: Path) -> dict[str, str]:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    proj = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcProject", name="Δ")
    ifcopenshell.api.run("unit.assign_unit", f)
    site = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcSite", name="Οικόπεδο")
    kt = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcBuilding", name="Κτίριο")
    st = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcBuildingStorey", name="Ισόγειο")
    ifcopenshell.api.run("aggregate.assign_object", f, products=[site], relating_object=proj)
    ifcopenshell.api.run("aggregate.assign_object", f, products=[kt], relating_object=site)
    ifcopenshell.api.run("aggregate.assign_object", f, products=[st], relating_object=kt)
    toixos = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcWall", name="Τ1")
    tt = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcWallType", name="ΤΟΙΧΟΣ 25")
    ifcopenshell.api.run("type.assign_type", f, related_objects=[toixos], relating_type=tt)
    kolona = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcColumn", name="Κ1")
    kolona.ObjectType = "Κ 40x40"
    gymno = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcBuildingElementProxy", name="Χ")
    kagkelo = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcRailing", name="Κάγκελο")
    kouposti = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcMember", name="Κουπαστή")
    ifcopenshell.api.run("aggregate.assign_object", f, products=[kouposti], relating_object=kagkelo)
    ifcopenshell.api.run(
        "spatial.assign_container", f, products=[toixos, kolona, gymno, kagkelo], relating_structure=st
    )
    f.write(str(p))
    return {
        "toixos": toixos.GlobalId,
        "kolona": kolona.GlobalId,
        "gymno": gymno.GlobalId,
        "kagkelo": kagkelo.GlobalId,
        "kouposti": kouposti.GlobalId,
        "orofos": st.GlobalId,
    }


def _glb(features: list[dict[str, Any]], diaxoristika: bool = True) -> bytes:
    js = {
        "asset": {"version": "2.0", "generator": "δοκιμή"},
        "buffers": [{"byteLength": len(BIN)}],
        "meshes": [{"name": "Δ", "primitives": [], "extras": {"features": features}}],
    }
    sep = (",", ":") if diaxoristika else (", ", ": ")
    b = json.dumps(js, ensure_ascii=False, separators=sep).encode("utf-8")
    b += b" " * ((-len(b)) % 4)
    soma = struct.pack("<II", len(b), 0x4E4F534A) + b + struct.pack("<II", len(BIN), 0x004E4942) + BIN
    return struct.pack("<III", 0x46546C67, 2, 12 + len(soma)) + soma


def _fakelos(riza: Path, g: dict[str, str]) -> Path:
    d = riza / "glb"
    d.mkdir()
    feats0 = [
        {"n": "Τ1", "gid": g["toixos"]},
        {"n": "Κ1", "gid": g["kolona"]},
        {"n": "Χ", "gid": g["gymno"]},
        {"n": "όγκος", "gid": [g["kouposti"], g["kagkelo"], "0000000000000000000000"]},
        {"n": "χωρίς gid"},
        {"n": "άγνωστο", "gid": "1111111111111111111111"},
    ]
    feats_st = [{"n": "Κ1", "gid": g["kolona"]}]
    for fk, ff in (("0", feats0), ("st", feats_st)):
        data = _glb(ff, diaxoristika=fk == "0")
        (d / f"montelo_3d_{fk}.glb").write_bytes(data)
        (d / f"montelo_3d_{fk}.js").write_text("παλιό", encoding="utf-8")
    index = {
        "v": 1,
        "pigi": {"eggrafo": "e", "xronos": "x", "allages_prin": 0},
        "orofoi": [
            {"id": "0", "bytes": 1, "sha256": "x"},
            {"id": "st", "bytes": 1, "sha256": "x"},
        ],
    }
    (d / "montelo_3d_index.json").write_text(json.dumps(index), encoding="utf-8")
    (d / "montelo_3d_index.js").write_text("παλιό", encoding="utf-8")
    (d / "montelo_3d_anafora.txt").write_text("αναφορά παραγωγού\n", encoding="utf-8")
    (d / "_raw_montelo_3d_0.glb").write_bytes(b"x")
    return d


@pytest.fixture
def periptosi(tmp_path: Path) -> tuple[Path, Path, dict[str, str]]:
    ifc = tmp_path / "m.ifc"
    g = _ifc(ifc)
    return _fakelos(tmp_path, g), ifc, g


def _features(p: Path) -> list[dict[str, Any]]:
    js, _ = diavase_glb(p.read_bytes())
    return list(js["meshes"][0]["extras"]["features"])


def test_klasi_typos_goneas(periptosi: tuple[Path, Path, dict[str, str]], tmp_path: Path) -> None:
    eis, ifc, g = periptosi
    a = emploutise(eis, ifc, tmp_path / "exo")
    f = _features(tmp_path / "exo" / "montelo_3d_0.glb")
    assert (f[0]["ifc"], f[0]["typos"], f[0]["goneas"]) == ("IfcWall", "ΤΟΙΧΟΣ 25", None)
    assert (f[1]["ifc"], f[1]["typos"], f[1]["goneas"]) == ("IfcColumn", "Κ 40x40", None)
    assert (f[2]["ifc"], f[2]["typos"], f[2]["goneas"]) == ("IfcBuildingElementProxy", "", None)
    # λίστα gid → λίστες με την ίδια σειρά· γονέας μόνο για το μέρος (όχι όροφος / κτίριο)
    assert f[3]["ifc"] == ["IfcMember", "IfcRailing", None]
    assert f[3]["typos"] == ["", "", None]
    assert f[3]["goneas"] == [g["kagkelo"], None, None]
    assert "ifc" not in f[4]
    assert f[5]["ifc"] is None and f[5]["typos"] is None and f[5]["goneas"] is None
    r = a.anafora["glb"][0]
    assert r["features"] == 6 and r["me_gid"] == 5 and r["xoris_gid"] == 1
    assert r["agnosta_gid"] == ["0000000000000000000000", "1111111111111111111111"]
    assert r["klaseis"] == {"IfcBuildingElementProxy": 1, "IfcColumn": 1, "IfcMember": 1, "IfcRailing": 1, "IfcWall": 1}
    assert a.anafora["synolo"]["agnosta_gid"] == 2


def test_orofos_me_arnitiko_arithmo(periptosi: tuple[Path, Path, dict[str, str]], tmp_path: Path) -> None:
    """Το υπόγειο (montelo_3d_-1.glb) εμπλουτίζεται όπως κάθε όροφος, δεν περνά σιωπηλά όπως ήρθε."""
    eis, ifc, g = periptosi
    (eis / "montelo_3d_-1.glb").write_bytes(_glb([{"n": "Τ1", "gid": g["toixos"]}]))
    a = emploutise(eis, ifc, tmp_path / "exo")
    f = _features(tmp_path / "exo" / "montelo_3d_-1.glb")
    assert (f[0]["ifc"], f[0]["typos"], f[0]["goneas"]) == ("IfcWall", "ΤΟΙΧΟΣ 25", None)
    assert (
        (tmp_path / "exo" / "montelo_3d_-1.js")
        .read_text(encoding="ascii")
        .splitlines()[1]
        .startswith('ELEGXOI3D.orofos("-1",')
    )
    assert len(a.anafora["glb"]) == 3


def test_mono_to_json_allazei(periptosi: tuple[Path, Path, dict[str, str]], tmp_path: Path) -> None:
    eis, ifc, _ = periptosi
    a = emploutise(eis, ifc, tmp_path / "exo")
    for onoma in ("montelo_3d_0.glb", "montelo_3d_st.glb"):
        prin_js, prin = diavase_glb((eis / onoma).read_bytes())
        meta_js, meta = diavase_glb((tmp_path / "exo" / onoma).read_bytes())
        assert prin[1:] == meta[1:] and meta[1][1] == BIN
        # χωρίς τα νέα πεδία, το JSON είναι ίδιο (όπως το sygkrisi_glb --epitrepetai ifc,typos,goneas)
        for ft in meta_js["meshes"][0]["extras"]["features"]:
            for k in ("ifc", "typos", "goneas"):
                ft.pop(k, None)
        assert meta_js == prin_js
        assert len(meta[0][1]) % 4 == 0
    assert a.anafora["synolo"]["alla_chunks_idia"] is True


def test_perityligma_index_kai_antigrafa(periptosi: tuple[Path, Path, dict[str, str]], tmp_path: Path) -> None:
    eis, ifc, _ = periptosi
    prin = {p.name: p.read_bytes() for p in eis.iterdir()}
    exo = tmp_path / "exo"
    emploutise(eis, ifc, exo)
    assert {p.name: p.read_bytes() for p in eis.iterdir()} == prin  # η είσοδος δεν αλλάζει
    data = (exo / "montelo_3d_0.glb").read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    js = (exo / "montelo_3d_0.js").read_text(encoding="ascii").splitlines()
    assert js[0] == "/* montelo_3d_0: GLB (glTF 2.0) base64 - internal only, never on a public page */"
    assert js[1] == f'ELEGXOI3D.orofos("0","{sha}","{base64.b64encode(data).decode("ascii")}");'
    index = json.loads((exo / "montelo_3d_index.json").read_text(encoding="utf-8"))
    assert index["orofoi"][0] == {"id": "0", "bytes": len(data), "sha256": sha}
    # το index δεν δήλωνε πηγή γεωμετρίας: ο εμπλουτισμός δεν τη μαντεύει
    assert index["pigi"] == {"eggrafo": "e", "xronos": "x", "allages_prin": 0}
    assert index["pigi_ifc"] == {"arxeio": "m.ifc", "sha256": None}
    assert (exo / "montelo_3d_index.js").read_text(encoding="utf-8").startswith("ELEGXOI3D.index({")
    assert (exo / "montelo_3d_anafora.txt").read_text(encoding="utf-8") == "αναφορά παραγωγού\n"
    assert not (exo / "_raw_montelo_3d_0.glb").exists()
    assert (exo / ANAFORA).is_file()


def test_xoroi_kai_ntetermenismos(periptosi: tuple[Path, Path, dict[str, str]], tmp_path: Path) -> None:
    eis, ifc, g = periptosi
    (eis / "montelo_3d_xoroi.glb").write_bytes(_glb([{"gid": g["orofos"], "ifc": "IfcSpace"}]))
    index = json.loads((eis / "montelo_3d_index.json").read_text(encoding="utf-8"))
    index["xoroi"] = {"arxeio": "montelo_3d_xoroi.glb", "bytes": 0, "sha256": ""}
    (eis / "montelo_3d_index.json").write_text(json.dumps(index), encoding="utf-8")
    emploutise(eis, ifc, tmp_path / "a")
    emploutise(eis, ifc, tmp_path / "b")
    for p in sorted((tmp_path / "a").iterdir()):
        assert p.read_bytes() == (tmp_path / "b" / p.name).read_bytes(), p.name
    js = (tmp_path / "a" / "montelo_3d_xoroi.js").read_text(encoding="ascii").splitlines()[1]
    assert js.startswith("ELEGXOI3D.xoroi(")
    x = json.loads((tmp_path / "a" / "montelo_3d_index.json").read_text(encoding="utf-8"))["xoroi"]
    assert x["bytes"] == (tmp_path / "a" / "montelo_3d_xoroi.glb").stat().st_size
    assert _features(tmp_path / "a" / "montelo_3d_xoroi.glb")[0]["ifc"] == "IfcBuildingStorey"


@pytest.mark.parametrize("kleidi", ["xoroi", "domatia"])
def test_stroseis_xoron_js_kai_index(periptosi: tuple[Path, Path, dict[str, str]], tmp_path: Path, kleidi: str) -> None:
    """GLB-ΜΕΝΤ-02 (pagonis-elegxoi#528): η στρώση Δωμάτια του παραγωγού 1.4 μένει στρώση, όχι όροφος."""
    eis, ifc, g = periptosi
    onoma = f"montelo_3d_{kleidi}.glb"
    (eis / onoma).write_bytes(_glb([{"gid": g["orofos"], "ifc": "IfcSpace"}]))
    index = json.loads((eis / "montelo_3d_index.json").read_text(encoding="utf-8"))
    index[kleidi] = {"arxeio": onoma, "js": f"montelo_3d_{kleidi}.js", "bytes": 1, "sha256": "palio"}
    (eis / "montelo_3d_index.json").write_text(json.dumps(index), encoding="utf-8")
    emploutise(eis, ifc, tmp_path / "a")
    exo = tmp_path / "a"
    sha = hashlib.sha256((exo / onoma).read_bytes()).hexdigest()
    js = (exo / f"montelo_3d_{kleidi}.js").read_text(encoding="ascii").splitlines()[1]
    assert js.startswith(f'ELEGXOI3D.{kleidi}("{sha}","')
    x = json.loads((exo / "montelo_3d_index.json").read_text(encoding="utf-8"))[kleidi]
    assert (x["bytes"], x["sha256"]) == ((exo / onoma).stat().st_size, sha)
    assert x["js"] == f"montelo_3d_{kleidi}.js"


def test_arnisi(periptosi: tuple[Path, Path, dict[str, str]], tmp_path: Path) -> None:
    eis, ifc, _ = periptosi
    with pytest.raises(ValueError, match="άλλος φάκελος"):
        emploutise(eis, ifc, eis)
    with pytest.raises(ValueError, match="άλλος φάκελος"):
        emploutise(eis, ifc, eis / "mesa")
    with pytest.raises(ValueError, match="public"):
        emploutise(eis, ifc, tmp_path / "public" / "x")
    with pytest.raises(ValueError, match="δεν υπάρχει"):
        emploutise(tmp_path / "leipei", ifc, tmp_path / "x")
    adeio = tmp_path / "adeio"
    adeio.mkdir()
    with pytest.raises(ValueError, match="κανένα"):
        emploutise(adeio, ifc, tmp_path / "x")


@pytest.mark.parametrize(
    ("data", "minima"),
    [
        (b"abc", "12 bytes"),
        (struct.pack("<III", 1, 2, 12), "GLB 2.0"),
        (struct.pack("<III", 0x46546C67, 2, 16) + b"\x00" * 4, "κομμένο"),
        (struct.pack("<III", 0x46546C67, 2, 20) + struct.pack("<II", 99, 0x4E4F534A), "κομμένο"),
        (struct.pack("<III", 0x46546C67, 2, 24) + struct.pack("<II", 4, 0x004E4942) + b"\x00" * 4, "JSON"),
        (struct.pack("<III", 0x46546C67, 2, 24) + struct.pack("<II", 4, 0x4E4F534A) + b"[1] ", "αντικείμενο"),
    ],
)
def test_xalasmeno_glb(data: bytes, minima: str) -> None:
    with pytest.raises(ValueError, match=minima):
        diavase_glb(data)


def test_grapse_glb_idio_me_eisodo_xoris_allages() -> None:
    data = _glb([{"gid": "a"}])
    js, chunks = diavase_glb(data)
    assert grapse_glb(js, chunks) == data


def test_cli(periptosi: tuple[Path, Path, dict[str, str]], tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    eis, ifc, _ = periptosi
    assert main(["glb-klasi", str(eis), str(ifc), str(tmp_path / "exo")]) == 0
    out = capsys.readouterr().out
    assert "montelo_3d_0.glb: 5/6 features με gid · άγνωστα 2 · γεωμετρία ίδια ναι" in out
    assert "σύνολο: 2 GLB · 6/7 features" in out
    assert main(["glb-klasi", str(eis), str(ifc), str(eis)]) == 2
    assert "✗ glb-klasi" in capsys.readouterr().err


def test_sygkrisi_glb_tou_claude(periptosi: tuple[Path, Path, dict[str, str]], tmp_path: Path) -> None:
    """Το vendor/claude_bim/sygkrisi_glb.py: BIN ίδιο και JSON ίδιο εκτός από τα τρία νέα πεδία."""
    eis, ifc, _ = periptosi
    emploutise(eis, ifc, tmp_path / "exo")
    script = Path(__file__).resolve().parents[1] / "vendor" / "claude_bim" / "sygkrisi_glb.py"
    r = subprocess.run(
        [sys.executable, str(script), str(eis), str(tmp_path / "exo"), "--epitrepetai", "ifc,typos,goneas"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8"),
        check=False,
    )
    assert r.returncode == 0, r.stdout + r.stderr


def test_pliroforia_klasi_me_predefined_type() -> None:
    import ifcopenshell.api

    from pagonis_bim.glb_klasi.emploutismos import pliroforia

    f = ifcopenshell.api.run("project.create_file", version="IFC4X3")
    x = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcSpace", name="Χ", predefined_type="INTERNAL")
    t = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcWall", name="Τ")
    pl = pliroforia(f)
    assert pl[x.GlobalId][0] == "IfcSpace.INTERNAL"
    assert pl[t.GlobalId][0] == "IfcWall"


def test_pliroforia_klasi_notdefined_opws_o_paragogos() -> None:
    """NOTDEFINED (και USERDEFINED) γράφονται όπως στο ifc_se_montelo3d.py: `Κλάση.PredefinedType`."""
    import ifcopenshell.api

    from pagonis_bim.glb_klasi.emploutismos import pliroforia

    f = ifcopenshell.api.run("project.create_file", version="IFC4X3")
    nd = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcSlab", name="Π", predefined_type="NOTDEFINED")
    ud = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcMember", name="Μ", predefined_type="USERDEFINED")
    ka = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcColumn", name="Κ")
    ka.PredefinedType = None
    pl = pliroforia(f)
    assert pl[nd.GlobalId][0] == "IfcSlab.NOTDEFINED"
    assert pl[ud.GlobalId][0] == "IfcMember.USERDEFINED"
    assert pl[ka.GlobalId][0] == "IfcColumn"
    # ίδια συνάρτηση με τον παραγωγό
    for e in (nd, ud, ka):
        assert pl[e.GlobalId][0] == e.is_a() + ("." + e.PredefinedType if getattr(e, "PredefinedType", None) else "")


def _ifc_koufomata(p: Path) -> dict[str, str]:
    """ΚΟΥΦ-GLB-01: παράθυρο-σύνολο χωρίς γεωμετρία (όπως το c4d_se_ifc.py) και δύο πόρτες-ενιαίο σώμα."""
    f = ifcopenshell.api.project.create_file(version="IFC4")
    proj = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcProject", name="Δ")
    st = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcBuildingStorey", name="01")
    ifcopenshell.api.run("aggregate.assign_object", f, products=[st], relating_object=proj)
    par = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcWindow", name="ΚΟΥΦΩΜΑ_1")
    par.Tag, par.PartitioningType = "Π1.01", "DOUBLE_PANEL_VERTICAL"
    fyllo = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcMember", name="ΦΥΛΛΟ_1")
    tzami = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcPlate", name="ΤΖΑΜΙ_1")
    ifcopenshell.api.run("aggregate.assign_object", f, products=[fyllo, tzami], relating_object=par)
    porta = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcDoor", name="ΠΟΡΤΕΣ_1.01")
    pt = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcDoorType", name="Π 90")
    pt.OperationType = "SINGLE_SWING_RIGHT"
    ifcopenshell.api.run("type.assign_type", f, related_objects=[porta], relating_type=pt)
    xoris = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcDoor", name="ΠΟΡΤΑ_ΠΑΤ_01_1")
    toixos = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcWall", name="Τ1")
    ifcopenshell.api.run("spatial.assign_container", f, products=[par, porta, xoris, toixos], relating_structure=st)
    opi = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcOpeningElement", name="Ο1")
    ifcopenshell.api.run("feature.add_feature", f, feature=opi, element=toixos)
    ifcopenshell.api.run("feature.add_filling", f, opening=opi, element=porta)
    f.write(str(p))
    return {
        "par": par.GlobalId,
        "fyllo": fyllo.GlobalId,
        "tzami": tzami.GlobalId,
        "porta": porta.GlobalId,
        "xoris": xoris.GlobalId,
        "opi": opi.GlobalId,
        "toixos": toixos.GlobalId,
    }


def test_goneis_kai_leitourgia_koufomaton(tmp_path: Path) -> None:
    """ΚΟΥΦ-GLB-01 (#355): ο γονέας-παράθυρο ως μονάδα στο index / αναφορά, με operationType από στοιχείο ή τύπο."""
    ifc = tmp_path / "k.ifc"
    g = _ifc_koufomata(ifc)
    d = tmp_path / "glb"
    d.mkdir()
    (d / "montelo_3d_01.glb").write_bytes(
        _glb([{"gid": g["tzami"]}, {"gid": g["fyllo"]}, {"gid": g["porta"]}, {"gid": [g["xoris"], g["fyllo"]]}])
    )
    (d / "montelo_3d_index.json").write_text(json.dumps({"v": 1, "orofoi": [{"id": "01"}]}), encoding="utf-8")
    a = emploutise(d, ifc, tmp_path / "exo")
    f = _features(tmp_path / "exo" / "montelo_3d_01.glb")
    assert [x["goneas"] for x in f[:3]] == [g["par"], g["par"], None]
    assert f[3]["goneas"] == [None, g["par"]]
    assert all("operationType" not in x for x in f)  # τα features τα γράφει το glb-arthroseis (ΚΙΝ-01-Α)
    gon = {
        "gid": g["par"],
        "ifc": "IfcWindow",
        "onoma": "ΚΟΥΦΩΜΑ_1",
        "tag": "Π1.01",
        "operationType": "DOUBLE_PANEL_VERTICAL",
        "goneas": None,
        "meri": sorted([g["fyllo"], g["tzami"]]),
        "glb": ["montelo_3d_01.glb"],
    }
    assert a.anafora["goneis"] == [gon]
    assert a.anafora["synolo"]["goneis"] == 1
    index = json.loads((tmp_path / "exo" / "montelo_3d_index.json").read_text(encoding="utf-8"))
    assert index["goneis"] == [gon]
    assert '"goneis": [{' in (tmp_path / "exo" / "montelo_3d_index.js").read_text(encoding="utf-8")
    # ΚΟΥΦ-ΟΠΗ-01 (#357): κούφωμα ↔ οπή ↔ φορέας· τα μέρη (ΦΥΛΛΟ, ΤΖΑΜΙ) δεν είναι κουφώματα
    kf: list[dict[str, str | None]] = [
        {"gid": g["par"], "opi": None, "foreas": None},
        {"gid": g["porta"], "opi": g["opi"], "foreas": g["toixos"]},
        {"gid": g["xoris"], "opi": None, "foreas": None},
    ]
    kf.sort(key=lambda x: str(x["gid"]))
    assert index["koufomata"] == kf
    assert a.anafora["koufomata"] == kf
    assert (a.anafora["synolo"]["koufomata"], a.anafora["synolo"]["koufomata_xoris_opi"]) == (3, 2)


def test_leitourgia_apo_stoixeio_i_typo() -> None:
    from pagonis_bim.glb_klasi.emploutismos import leitourgia

    f = ifcopenshell.api.project.create_file(version="IFC4")
    p1 = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcDoor", name="Π1")
    p1.OperationType = "SINGLE_SWING_LEFT"
    p2 = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcDoor", name="Π2")
    pt = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcDoorType", name="Τ")
    pt.OperationType = "SLIDING_TO_LEFT"
    ifcopenshell.api.run("type.assign_type", f, related_objects=[p2], relating_type=pt)
    p3 = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcDoor", name="Π3")
    t = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcWall", name="Τ")
    assert [leitourgia(x) for x in (p1, p2, p3, t)] == ["SINGLE_SWING_LEFT", "SLIDING_TO_LEFT", None, None]


def test_goneis_grafoun_ton_gonea_tous_alysida_rolou(tmp_path: Path) -> None:
    """#439: φυλλαράκι → κόμβος κουρτίνας → ρολό· ο κόμβος (χωρίς γεωμετρία) γράφει `goneas` = ρολό, ώστε η σελίδα να
    βρίσκει όλη την αλυσίδα. Το ρολό (στον όροφο) έχει `goneas` null."""
    f = ifcopenshell.api.project.create_file(version="IFC4")
    proj = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcProject", name="Δ")
    st = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcBuildingStorey", name="01")
    ifcopenshell.api.run("aggregate.assign_object", f, products=[st], relating_object=proj)
    rolo = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcShadingDevice", name="Ρ1")
    rolo.PredefinedType = "SHUTTER"
    ifcopenshell.api.run("spatial.assign_container", f, products=[rolo], relating_structure=st)
    komvos = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcShadingDevice", name="Κουρτίνα Ρ1")
    komvos.PredefinedType, komvos.ObjectType = "USERDEFINED", "ΚΟΥΡΤΙΝΑ"
    kouti = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcShadingDevice", name="ΚΟΥΤΙ_1")
    ifcopenshell.api.run("aggregate.assign_object", f, products=[komvos, kouti], relating_object=rolo)
    fylla = [ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcMember", name=f"Φ{i}") for i in range(2)]
    ifcopenshell.api.run("aggregate.assign_object", f, products=fylla, relating_object=komvos)
    ifc = tmp_path / "r.ifc"
    f.write(str(ifc))
    d = tmp_path / "glb"
    d.mkdir()
    (d / "montelo_3d_01.glb").write_bytes(_glb([{"gid": x.GlobalId} for x in [*fylla, kouti]]))
    (d / "montelo_3d_index.json").write_text(json.dumps({"v": 1, "orofoi": [{"id": "01"}]}), encoding="utf-8")
    a = emploutise(d, ifc, tmp_path / "exo")
    goneis = {g["gid"]: g for g in a.anafora["goneis"]}
    assert goneis[komvos.GlobalId]["goneas"] == rolo.GlobalId
    assert goneis[komvos.GlobalId]["meri"] == sorted(x.GlobalId for x in fylla)
    assert goneis[rolo.GlobalId]["goneas"] is None and goneis[rolo.GlobalId]["meri"] == [kouti.GlobalId]
    assert [x["goneas"] for x in _features(tmp_path / "exo" / "montelo_3d_01.glb")] == [komvos.GlobalId] * 2 + [
        rolo.GlobalId
    ]
