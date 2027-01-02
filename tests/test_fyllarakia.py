"""Ένα φυλλαράκι ανά κουρτίνα στο GLB (ADR-0037). Φτιαχτό ρολό από κουτιά, σε μέτρα και Y πάνω.

Το meshoptimizer δεν είναι εξάρτηση του repository: τα GLB γράφονται ασυμπίεστα."""

from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.api.project
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.fora.glb import _accessor
from pagonis_bim.glb_arthroseis import fyllarakia as fy
from pagonis_bim.glb_klasi import diavase_glb
from pagonis_bim.glb_orofon import fortose_paragogo
from pagonis_bim.paketo_allagon.paketo import mia_ana_kourtina

ROLO = {
    "SlatHeight": 0.05,
    "SlatThickness": 0.01,
    "SlatPitch": 0.05,
    "GuideWidth": 0.03,
    "SlatProfile": [[-0.005, 0.0], [0.005, 0.0], [0.005, 0.05], [-0.005, 0.05]],
    "DepthDirection": [0.0, 0.0, 1.0],
}
ARTH = {
    "JointType": "ROLL",
    "AxisLocation": [0.0, 2.0, 0.0],
    "AxisDirection": [0.0, 1.0, 0.0],
    "LowerLimit": 0.0,
    "UpperLimit": 2.0,
    "DefaultValue": 0.0,
}
KOYR = {
    **{g: fy.Kourtina("Κουρτίνα 1", "R", "Ρολό 1") for g in ("K", "F0", "F1", "F2", "F3")},
    **{g: fy.Kourtina("", "R", "Ρολό 1") for g in ("O1", "O2", "B")},
}
TRIGONA = np.array(
    [0, 1, 3, 0, 3, 2, 4, 6, 7, 4, 7, 5, 0, 4, 5, 0, 5, 1, 2, 3, 7, 2, 7, 6, 0, 2, 6, 0, 6, 4, 1, 5, 7, 1, 7, 3],
    dtype=np.uint32,
)
Kouti = tuple[float, float, float, float, float, float]


@pytest.fixture(autouse=True)
def _meshopt(monkeypatch: pytest.MonkeyPatch) -> None:
    if importlib.util.find_spec("meshoptimizer") is None:
        monkeypatch.setitem(sys.modules, "meshoptimizer", types.ModuleType("meshoptimizer"))


def _rolo(**allagi: Any) -> list[tuple[dict[str, Any], Kouti]]:
    """Τοίχος, κουτί, δύο οδηγοί και τέσσερα φυλλαράκια· `allagi`: άλλα πεδία `rolo` ή `arth` στα φυλλαράκια."""
    rolo = {**ROLO, **{k: v for k, v in allagi.items() if k in ROLO}}
    arth = {**ARTH, **{k: v for k, v in allagi.items() if k in ARTH}}
    meri: list[tuple[dict[str, Any], Kouti]] = [
        ({"gid": "T", "n": "TOIXOS", "p": "A/TOIXOS"}, (2, 0, 0, 3, 2, 0.2)),
        ({"gid": "B", "n": "KOUTI", "p": "A/KOUTI", "goneas": "R", "rolo": rolo}, (-0.5, 2, -0.1, 0.5, 2.2, 0.1)),
        ({"gid": "O1", "n": "ODIGOS_1", "p": "A/O1", "goneas": "R"}, (-0.5, 0, -0.02, -0.47, 2, 0.02)),
        ({"gid": "O2", "n": "ODIGOS_2", "p": "A/O2", "goneas": "R"}, (0.47, 0, -0.02, 0.5, 2, 0.02)),
    ]
    for i in range(4):
        ft = {"gid": f"F{i}", "n": f"FYLLO_{i}", "p": f"A/FYLLO_{i}", "goneas": "K", "rolo": rolo, "arth": [arth]}
        meri.append((ft, (-0.48, 0.05 * i, -0.005, 0.48, 0.05 * i + 0.05, 0.005)))
    return meri


def _glb(p: Path, meri: list[tuple[dict[str, Any], Kouti]]) -> Path:
    thesi, deiktes, fid, fts = [], [], [], []
    for i, (ft, (x0, y0, z0, x1, y1, z1)) in enumerate(meri):
        thesi += [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        deiktes.append(TRIGONA + 8 * i)
        fid += [i] * 8
        fts.append({**ft, "bb": [x0, y0, z0, x1, y1, z1]})
    prim = (0, np.array(thesi, np.float32), np.concatenate(deiktes), np.array(fid, np.uint16))
    fortose_paragogo().write_glb(str(p), "01", [prim], [{"name": "Y"}], fts, {"orofos": "01"}, sympiesi=False)
    return p


def _symptyxi(tmp: Path, meri: list[tuple[dict[str, Any], Kouti]]) -> tuple[list[dict[str, Any]], Any, fy.Apotelesma]:
    js, chunks = diavase_glb(_glb(tmp / "p.glb", meri).read_bytes())
    neo, nchunks, ap = fy.symptyxe(js, chunks, KOYR)
    return neo["meshes"][0]["extras"]["features"], (neo, nchunks), ap


def _koutia(js: dict[str, Any], bn: bytes) -> dict[str, list[float]]:
    """Όρια του σχήματος κάθε feature, από τα τρίγωνα."""
    apo = {}
    fts = js["meshes"][0]["extras"]["features"]
    for p in js["meshes"][0]["primitives"]:
        v, fid = (_accessor(js, bn, p["attributes"][k]) for k in ("POSITION", "_FEATURE_ID_0"))
        ix = _accessor(js, bn, p["indices"]).astype(int).ravel()
        for i, ft in enumerate(fts):
            s = v[ix[fid.ravel()[ix] == i]]
            apo[ft["n"]] = [round(float(x), 4) for x in (*s.min(0), *s.max(0))]
    return apo


def test_mia_kourtina_ena_fyllaraki_me_ola_ta_globalid(tmp_path: Path) -> None:
    fts, (js, chunks), ap = _symptyxi(tmp_path, _rolo())
    assert [ft["n"] for ft in fts] == ["TOIXOS", "KOUTI", "ODIGOS_1", "ODIGOS_2", "Κουρτίνα 1"]
    k = fts[-1]
    assert (sorted(k["gid"]), k[fy.PLITHOS], k["goneas"], k["p"]) == (["F0", "F1", "F2", "F3"], 4, "K", "A/Κουρτίνα 1")
    assert k["bb"] == [-0.48, 0.0, -0.005, 0.48, 0.2, 0.005]
    assert ap.omades == [k["gid"]] and ap.olokliro == []
    # το σχήμα είναι ενός φυλλαρακιού, και των υπόλοιπων στοιχείων δεν άλλαξε
    koutia = _koutia(js, chunks[1][1])
    y0, y1 = koutia["Κουρτίνα 1"][1], koutia["Κουρτίνα 1"][4]
    assert y1 - y0 == pytest.approx(0.05, abs=1e-3)
    assert koutia["TOIXOS"] == [2, 0, 0, 3, 2, 0.2]
    assert koutia["ODIGOS_2"] == [0.47, 0, -0.02, 0.5, 2, 0.02]
    assert fy.metra(js) == {"stoixeia": 5, "trigwna": 60}
    assert js["scenes"][0]["extras"] == {"orofos": "01"}


def _xoris(gid: str) -> list[tuple[dict[str, Any], Kouti]]:
    return [m for m in _rolo() if m[0]["gid"] != gid]


def _enomenoi_odigoi() -> list[tuple[dict[str, Any], Kouti]]:
    return [(ft, (-0.5, 0, -0.02, 0.5, 2, 0.02)) if ft["gid"] == "O1" else (ft, k) for ft, k in _xoris("O2")]


def _alli_arthrosi() -> list[tuple[dict[str, Any], Kouti]]:
    meri = _rolo()
    meri[-1][0]["arth"] = [{**ARTH, "UpperLimit": 1.5}]
    return meri


@pytest.mark.parametrize(
    ("meri", "logos"),
    [
        (_xoris("O2"), "οδηγό"),
        (_enomenoi_odigoi(), "οδηγό"),
        (_rolo(SlatPitch=0.0), "SlatPitch"),
        (_rolo(SlatHeight=0.06), "SlatProfile"),
        (_rolo(DepthDirection=[0.0, 1.0, 0.0]), "DepthDirection"),
        (_rolo(GuideWidth=0.6), "GuideWidth"),
        (_rolo(AxisLocation=None), "AxisLocation"),
        (_alli_arthrosi(), "άρθρωση"),
    ],
)
def test_rolo_pou_den_sxediazei_i_selida_krata_ola(tmp_path: Path, meri: Any, logos: str) -> None:
    fts, (js, _), ap = _symptyxi(tmp_path, meri)
    assert [ft["n"] for ft in fts] == [m[0]["n"] for m in meri]
    assert ap.omades == []
    [x] = ap.olokliro
    assert (x["gid"], x["onoma"], x[fy.PLITHOS]) == ("R", "Ρολό 1", 4)
    assert logos in x["logos"]
    assert fy.metra(js)["stoixeia"] == len(meri)


def test_mesaios_odigos_dyo_kourtines(tmp_path: Path) -> None:
    meri = _rolo()
    meri.append(({"gid": "O3", "n": "ODIGOS_3", "p": "A/O3", "goneas": "R"}, (0.485, 0, -0.02, 0.515, 2, 0.02)))
    meri[3] = (meri[3][0], (1.47, 0, -0.02, 1.5, 2, 0.02))
    for i in (6, 7):
        ft, k = meri[i]
        meri[i] = (ft, (0.5, *k[1:3], 1.48, *k[4:]))
    fts, _, ap = _symptyxi(tmp_path, meri)
    assert sorted(map(sorted, ap.omades)) == [["F0", "F1"], ["F2", "F3"]]
    assert [ft[fy.PLITHOS] for ft in fts if fy.PLITHOS in ft] == [2, 2]


def test_paketo_mia_eggrafi_ana_kourtina() -> None:
    def eggrafi(g: str, kat: str) -> dict[str, Any]:
        return {"kat": kat, "onoma": g, **({"eidi": ["idiotites"]} if kat == "allaxe" else {})}

    st = {"F0": eggrafi("F0", "neo"), "F1": eggrafi("F1", "allaxe"), "T": eggrafi("T", "neo")}
    mia_ana_kourtina(st, [["F0", "F1", "F2"], ["X0", "X1"]], {"F1", "F2"}, eggrafi)
    assert set(st) == {"F1", "T"}
    assert st["F1"]["kat"] == "allaxe" and st["F1"]["eidi"] == ["geometria", "idiotites"]
    assert st["F1"]["fyllarakia"] == {"synolo": 3, "nea": 1, "allaxan": 1}

    # μόνο νέα φυλλαράκια σε κουρτίνα που υπήρχε: άλλαξε η κουρτίνα· ολόκληρη νέα κουρτίνα: νέο στοιχείο
    st = {g: eggrafi(g, "neo") for g in ("F0", "N0", "N1")}
    mia_ana_kourtina(st, [["F0", "F1"], ["N0", "N1"]], {"F1"}, eggrafi)
    assert {g: e["kat"] for g, e in st.items()} == {"F1": "allaxe", "N0": "neo"}


def test_entoli_glb_arthroseis(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcProject", name="Δ")
    ifcopenshell.api.run("unit.assign_unit", f)
    onomata = {"R": "Ρολό 1", "K": "Κουρτίνα 1"}
    e = {
        g: ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcShadingDevice", name=onomata.get(g, ""))
        for g in ("R", "K", "B", "O1", "O2", "F0", "F1", "F2", "F3")
    }
    for goneas, meri in (("K", ["F0", "F1", "F2", "F3"]), ("R", ["K", "B", "O1", "O2"])):
        ifcopenshell.api.run("aggregate.assign_object", f, products=[e[g] for g in meri], relating_object=e[goneas])
    f.write(str(tmp_path / "m.ifc"))
    gid = {g: x.GlobalId for g, x in e.items()}
    meri = _rolo()
    for ft, _ in meri:
        ft["gid"] = gid.get(ft["gid"], "T")
        if "goneas" in ft:
            ft["goneas"] = gid[ft["goneas"]]
    (tmp_path / "glb").mkdir()
    _glb(tmp_path / "glb/montelo_3d_01.glb", meri)
    index = {"orofoi": [{"id": "01", "stoixeia": 8, "trigwna": 96, "bytes": 0, "sha256": ""}]}
    (tmp_path / "glb/montelo_3d_index.json").write_text(json.dumps(index), encoding="utf-8")

    entoli = ["glb-arthroseis", str(tmp_path / "glb"), str(tmp_path / "m.ifc")]
    assert main([*entoli, str(tmp_path / "ena")]) == 0
    assert "1 κουρτίνες με ένα φυλλαράκι στη θέση 4" in capsys.readouterr().out
    ap = json.loads((tmp_path / "ena/glb_arthroseis.json").read_text(encoding="utf-8"))
    assert ap["rola"] == {"kourtines": 1, "fyllarakia": 4, "olokliro": []}
    o = json.loads((tmp_path / "ena/montelo_3d_index.json").read_text(encoding="utf-8"))["orofoi"][0]
    assert (o["stoixeia"], o["trigwna"]) == (5, 60)

    assert main([*entoli, str(tmp_path / "ola"), "--ola-ta-fyllarakia"]) == 0
    js, _ = diavase_glb((tmp_path / "ola/montelo_3d_01.glb").read_bytes())
    assert len(js["meshes"][0]["extras"]["features"]) == 8


def _kvantise(js: dict[str, Any], bn: bytes) -> tuple[dict[str, Any], bytes]:
    """Όπως μετά την κβάντιση (``KHR_mesh_quantization``): θέσεις int16 κανονικοποιημένες, μέτρα μέσω του κόμβου."""
    klimaka, metatopisi = 4.0, [0.5, 1.0, 0.0]
    for p in js["meshes"][0]["primitives"]:
        i = p["attributes"]["POSITION"]
        m = (_accessor(js, bn, i).astype(np.float64) - metatopisi) / klimaka
        q = np.zeros((len(m), 4), np.int16)  # 3 συνιστώσες + γέμισμα, βήμα 8
        q[:, :3] = np.round(m * 32767)
        js["bufferViews"].append({"buffer": 0, "byteOffset": len(bn), "byteLength": q.nbytes, "byteStride": 8})
        bn += q.tobytes()
        js["accessors"][i] = {**js["accessors"][i], "bufferView": len(js["bufferViews"]) - 1, "byteOffset": 0}
        js["accessors"][i] |= {"componentType": 5122, "normalized": True}
    js["nodes"][0] |= {"scale": [klimaka] * 3, "translation": metatopisi}
    js["extensionsUsed"] = js["extensionsRequired"] = ["KHR_mesh_quantization"]
    js["buffers"][0]["byteLength"] = len(bn)
    return js, bn


def test_kvantismeno_glb_dinei_ta_idia_metra(tmp_path: Path) -> None:
    js, chunks = diavase_glb(_glb(tmp_path / "p.glb", _rolo()).read_bytes())
    js, bn = _kvantise(js, chunks[1][1])
    neo, nchunks, ap = fy.symptyxe(js, [chunks[0], (chunks[1][0], bn)], KOYR)
    assert [len(o) for o in ap.omades] == [4]
    koutia = _koutia(neo, nchunks[1][1])
    assert koutia["TOIXOS"] == pytest.approx([2, 0, 0, 3, 2, 0.2], abs=1e-3)
    assert koutia["ODIGOS_2"] == pytest.approx([0.47, 0, -0.02, 0.5, 2, 0.02], abs=1e-3)
    # οι θέσεις είναι πια σε μέτρα: κλίμακα στον κόμβο θα τις εφάρμοζε δεύτερη φορά
    assert not {"scale", "translation"} & set(neo["nodes"][0])
    assert "KHR_mesh_quantization" not in neo.get("extensionsUsed", []) + neo.get("extensionsRequired", [])
