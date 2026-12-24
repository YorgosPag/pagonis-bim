"""ΗΛΕ-02 (#373): πρόταση ηλεκτρολογικών από τα έπιπλα (συνθετικά IFC, μόνο ανάγνωση)."""

from __future__ import annotations

import json
from pathlib import Path

import ifcopenshell
import ifcopenshell.api.project
import ifcopenshell.api.root

from pagonis_bim.cli import main
from pagonis_bim.ilektrika import Simeio, protasi


def _montelo() -> ifcopenshell.file:
    f = ifcopenshell.api.project.create_file(version="IFC4")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="p")
    for onoma, typos in (("Κρεβάτι", "BED"), ("Καναπές", "SOFA"), ("Ράφι", "USERDEFINED")):
        e = ifcopenshell.api.root.create_entity(f, ifc_class="IfcFurniture", name=onoma)
        e.PredefinedType = typos
    return f


def test_protasi_apo_epipla() -> None:
    d = protasi(_montelo())
    assert [e["kanonas"] for e in d["epipla"]] == ["BED", "SOFA"]
    assert d["synolo_simeion"] == {"IfcOutlet": 4, "IfcSwitchingDevice": 2}
    assert d["epipla_xoris_kanona"] == {"USERDEFINED": 1}


def test_parametros_allazei_to_apotelesma() -> None:
    d = protasi(_montelo(), {"BED": (Simeio("IfcOutlet", 5, 0.4),)})
    assert d["synolo_simeion"] == {"IfcOutlet": 5}


def test_entoli_kanones_arxeio_kai_anafora(tmp_path: Path) -> None:
    ifc = tmp_path / "m.ifc"
    _montelo().write(str(ifc))
    k = tmp_path / "k.json"
    k.write_text(json.dumps({"sofa": [{"klasi": "IfcOutlet", "plithos": 3, "ypsos_m": 0.3}]}), encoding="utf-8")
    out = tmp_path / "a.json"
    assert main(["hle-protasi", str(ifc), "--kanones", str(k), "--anafora", str(out)]) == 0
    d = json.loads(out.read_text(encoding="utf-8"))
    assert d["synolo_simeion"] == {"IfcOutlet": 3}
    assert len(d["pigi_ifc"]["sha256"]) == 64
    assert main(["hle-protasi", str(ifc), "--anafora", str(out)]) == 2  # υπάρχει ήδη
    assert main(["hle-protasi", str(ifc), "--anafora", str(ifc), "--force"]) == 2


def test_agnosti_klasi_ston_kanona(tmp_path: Path) -> None:
    ifc = tmp_path / "m.ifc"
    _montelo().write(str(ifc))
    k = tmp_path / "k.json"
    k.write_text(json.dumps({"BED": [{"klasi": "IfcWall", "plithos": 1, "ypsos_m": 0}]}), encoding="utf-8")
    assert main(["hle-protasi", str(ifc), "--kanones", str(k)]) == 2
