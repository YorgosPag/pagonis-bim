"""GLB-SHA-02: πηγή γεωμετρίας (`pigi`) χωριστά από το IFC εμπλουτισμού (`pigi_ifc`) — συνθετικά δεδομένα."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.unit
import pytest

from pagonis_bim.cli import main
from pagonis_bim.glb_arthroseis.arthroseis import efarmose
from pagonis_bim.glb_klasi import ANAFORA, emploutise, grapse_glb
from pagonis_bim.glb_klasi.proelefsi import ypologise

A, B = "a" * 64, "b" * 64


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _ifc(p: Path, plithos: int) -> list[str]:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="Δ")
    ifcopenshell.api.unit.assign_unit(f)
    gids = [ifcopenshell.api.root.create_entity(f, ifc_class="IfcWall", name=f"Τ{i}").GlobalId for i in range(plithos)]
    f.write(str(p))
    return gids


def _index(d: Path) -> dict[str, Any]:
    js = json.loads((d / "montelo_3d_index.json").read_text(encoding="utf-8"))
    assert isinstance(js, dict)
    kommeno = (d / "montelo_3d_index.js").read_text(encoding="utf-8")
    assert json.loads(kommeno.removeprefix("ELEGXOI3D.index(").removesuffix(");\n")) == js  # ίδιο .js και .json
    return js


@pytest.fixture
def f(tmp_path: Path) -> dict[str, Path]:
    """Γεωμετρία από το `geo.ifc` (2 τοίχοι)· το `allo.ifc` δεν έχει κανένα από τα GlobalId της."""
    geo, allo, glb = tmp_path / "geo.ifc", tmp_path / "allo.ifc", tmp_path / "glb"
    gids = _ifc(geo, 2)
    _ifc(allo, 1)
    glb.mkdir()
    feats = [{"n": g, "gid": g} for g in gids]
    data = grapse_glb({"asset": {"version": "2.0"}, "meshes": [{"extras": {"features": feats}}]}, [(0x4E4F534A, b"")])
    (glb / "montelo_3d_0.glb").write_bytes(data)
    return {"geo": geo, "allo": allo, "glb": glb, "exo": tmp_path / "exo", "exo2": tmp_path / "exo2"}


def _grapse_index(f: dict[str, Path], **pedia: Any) -> None:
    index = {"v": 1, "orofoi": [{"id": "0", "bytes": 1, "sha256": "x"}], **pedia}
    (f["glb"] / "montelo_3d_index.json").write_text(json.dumps(index), encoding="utf-8")


def test_idio_ifc(f: dict[str, Path]) -> None:
    sha = _sha(f["geo"])
    _grapse_index(f, pigi={"eggrafo": "e", "sha256": sha})
    ana = emploutise(f["glb"], f["geo"], f["exo"]).anafora
    index = _index(f["exo"])
    assert index["pigi"] == {"eggrafo": "e", "sha256": sha}
    assert index["pigi_ifc"] == {"arxeio": "geo.ifc", "sha256": sha}
    assert ana["idia_pigi"] is True and ana["proeidopoiiseis"] == []
    assert ana["pigi_geometrias"] == {"eggrafo": "e", "sha256": sha}


def test_allo_ifc_den_allazei_tin_pigi_geometrias(f: dict[str, Path], capsys: pytest.CaptureFixture[str]) -> None:
    _grapse_index(f, pigi={"eggrafo": "e", "sha256": _sha(f["geo"])})
    assert main(["glb-klasi", str(f["glb"]), str(f["allo"]), str(f["exo"])]) == 0
    index = _index(f["exo"])
    assert index["pigi"]["sha256"] == _sha(f["geo"])
    assert index["pigi_ifc"] == {"arxeio": "allo.ifc", "sha256": _sha(f["allo"])}
    ana = json.loads((f["exo"] / ANAFORA).read_text(encoding="utf-8"))
    assert ana["idia_pigi"] is False
    (m,) = ana["proeidopoiiseis"]
    assert "allo.ifc" in m and "(e)" in m and m.endswith("λείπουν από αυτό: 2")
    assert m in capsys.readouterr().err


@pytest.mark.parametrize("pigi", [None, {"eggrafo": "e"}, {"eggrafo": "e", "sha256": "όχι-sha"}])
def test_agnosti_pigi(f: dict[str, Path], pigi: dict[str, Any] | None) -> None:
    _grapse_index(f, **({} if pigi is None else {"pigi": pigi}))
    ana = emploutise(f["glb"], f["geo"], f["exo"]).anafora
    index = _index(f["exo"])
    assert index["pigi"] == (pigi or {})
    assert index["pigi_ifc"] == {"arxeio": "geo.ifc", "sha256": None}  # αλλιώς η σελίδα το παίρνει για γεωμετρία
    assert ana["pigi_ifc"]["sha256"] == _sha(f["geo"])  # το πραγματικό μένει στην αναφορά
    assert ana["idia_pigi"] is None and "άγνωστη πηγή" in ana["proeidopoiiseis"][0]


def test_palio_emploutismeno_index(f: dict[str, Path]) -> None:
    _grapse_index(f, pigi={"eggrafo": "e", "sha256": _sha(f["geo"])}, goneis=[])
    ana = emploutise(f["glb"], f["geo"], f["exo"]).anafora
    assert _index(f["exo"])["pigi"] == {"eggrafo": "e"}
    assert ana["idia_pigi"] is None and "παλιό εμπλουτισμό" in ana["proeidopoiiseis"][0]


def test_dilosi_ifc_geometrias(f: dict[str, Path]) -> None:
    _grapse_index(f, pigi={"eggrafo": "e", "sha256": B}, goneis=[])  # αναξιόπιστο: η δήλωση υπερισχύει
    args = ["glb-klasi", str(f["glb"]), str(f["allo"]), str(f["exo"]), "--ifc-geometrias", str(f["geo"])]
    assert main(args) == 0
    index = _index(f["exo"])
    assert index["pigi"] == {"eggrafo": "e", "sha256": _sha(f["geo"])}
    assert index["pigi_ifc"]["sha256"] == _sha(f["allo"])


def test_dilosi_antifasi_i_leipei(f: dict[str, Path], capsys: pytest.CaptureFixture[str]) -> None:
    _grapse_index(f, pigi={"sha256": _sha(f["geo"])})
    vasi = ["glb-klasi", str(f["glb"]), str(f["geo"]), str(f["exo"]), "--ifc-geometrias"]
    assert main([*vasi, str(f["allo"])]) == 2
    assert "δεν είναι η πηγή που δηλώνει το index" in capsys.readouterr().err
    assert main([*vasi, str(f["exo2"] / "leipei.ifc")]) == 2
    assert not f["exo"].exists()  # καμία μισή έξοδος
    assert main([*vasi, str(f["geo"])]) == 0


def test_index_oxi_antikeimeno(f: dict[str, Path]) -> None:
    (f["glb"] / "montelo_3d_index.json").write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="δεν είναι αντικείμενο"):
        emploutise(f["glb"], f["geo"], f["exo"])
    assert not f["exo"].exists()


def test_xoris_index(f: dict[str, Path]) -> None:
    ana = emploutise(f["glb"], f["geo"], f["exo"]).anafora
    assert ana["idia_pigi"] is None and not (f["exo"] / "montelo_3d_index.json").exists()


def test_alysida_klasi_arthroseis(f: dict[str, Path]) -> None:
    _grapse_index(f, pigi={"sha256": _sha(f["geo"])})
    emploutise(f["glb"], f["geo"], f["exo"])
    ana = efarmose(f["exo"], f["geo"], f["exo2"]).anafora
    index = _index(f["exo2"])
    assert index["pigi"]["sha256"] == index["pigi_ifc"]["sha256"] == _sha(f["geo"])
    assert ana["idia_pigi"] is True and ana["proeidopoiiseis"] == []


def test_arthroseis_me_allo_ifc(f: dict[str, Path], capsys: pytest.CaptureFixture[str]) -> None:
    _grapse_index(f, pigi={"sha256": _sha(f["geo"])})
    emploutise(f["glb"], f["geo"], f["exo"])
    assert main(["glb-arthroseis", str(f["exo"]), str(f["allo"]), str(f["exo2"])]) == 0
    assert "λείπουν από αυτό: 2" in capsys.readouterr().err
    index = _index(f["exo2"])
    assert index["pigi"]["sha256"] == _sha(f["geo"]) and index["pigi_ifc"]["sha256"] == _sha(f["allo"])


def test_arthroseis_den_krybei_proigoumeni_asymfonia(f: dict[str, Path]) -> None:
    _grapse_index(f, pigi={"sha256": _sha(f["geo"])})
    emploutise(f["glb"], f["allo"], f["exo"])
    ana = efarmose(f["exo"], f["geo"], f["exo2"]).anafora
    assert _index(f["exo2"])["pigi_ifc"] == {"arxeio": "allo.ifc", "sha256": _sha(f["allo"])}
    assert ana["proeidopoiiseis"] == ["ο προηγούμενος εμπλουτισμός έγινε από άλλο IFC (allo.ifc)"]


def test_kefalaia_sto_sha() -> None:
    p = ypologise({"pigi": {"sha256": A.upper()}}, "m.ifc", A, A)
    assert p.idia is True and p.pigi["sha256"] == A.upper()  # η τιμή του παραγωγού μένει όπως είναι
