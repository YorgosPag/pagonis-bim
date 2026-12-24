"""ΗΛΕ-02 (#373): πρόταση ηλεκτρολογικών από τα έπιπλα (συνθετικά IFC, μόνο ανάγνωση)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.type
import ifcopenshell.api.unit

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
    assert sorted(e["kanonas"] for e in d["epipla"]) == ["BED", "SOFA"]  # σειρά κατά GlobalId
    assert d["synolo_simeion"] == {"IfcOutlet": 4, "IfcSwitchingDevice": 2}
    assert d["epipla_xoris_kanona"] == {"IfcFurniture": 1}  # USERDEFINED χωρίς ObjectType
    assert all(s["telikh_thesi"] is False and "χωρίς IfcSpace" in s["sxolio"] for e in d["epipla"] for s in e["simeia"])
    assert d["pigi_timon"]["BED"].startswith("χωρίς πηγή")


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
    assert d["pigi_timon"] == {"SOFA": "αρχείο --kanones k.json (ρητή τιμή του μελετητή)"}
    assert len(d["pigi_ifc"]["sha256"]) == 64
    assert main(["hle-protasi", str(ifc), "--anafora", str(out)]) == 2  # υπάρχει ήδη
    assert main(["hle-protasi", str(ifc), "--anafora", str(ifc), "--force"]) == 2


def test_agnosti_klasi_ston_kanona(tmp_path: Path) -> None:
    ifc = tmp_path / "m.ifc"
    _montelo().write(str(ifc))
    k = tmp_path / "k.json"
    k.write_text(json.dumps({"BED": [{"klasi": "IfcWall", "plithos": 1, "ypsos_m": 0}]}), encoding="utf-8")
    assert main(["hle-protasi", str(ifc), "--kanones", str(k)]) == 2
    for lathos in (
        {"BED": "IfcOutlet"},
        {"BED": [{"klasi": "IfcOutlet"}]},
        {"BED": [{"klasi": "IfcOutlet", "plithos": "x", "ypsos_m": 0}]},
    ):
        k.write_text(json.dumps(lathos), encoding="utf-8")
        assert main(["hle-protasi", str(ifc), "--kanones", str(k)]) == 2  # όχι traceback


def test_typos_apo_type_object_kai_objecttype_kai_monades() -> None:
    f = ifcopenshell.api.project.create_file(version="IFC4")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="p")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS"})
    domatio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSpace", name="Υ1")
    typos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcFurnitureType", name="Διπλό")
    typos.PredefinedType = "BED"
    krevati: Any = ifcopenshell.api.root.create_entity(f, ifc_class="IfcFurniture", name="Κρεβάτι")
    ifcopenshell.api.type.assign_type(f, related_objects=[krevati], relating_type=typos)
    rafi: Any = ifcopenshell.api.root.create_entity(f, ifc_class="IfcFurniture", name="Γραφείο")
    rafi.PredefinedType = "USERDEFINED"
    rafi.ObjectType = "desk"
    ifcopenshell.api.spatial.assign_container(f, products=[krevati, rafi], relating_structure=domatio)
    import numpy as np

    m = np.eye(4)
    m[0][3], m[1][3] = 2500.0, 1000.0  # χιλιοστά
    ifcopenshell.api.geometry.edit_object_placement(f, product=krevati, matrix=m, is_si=False)
    d = protasi(f)
    kanones = sorted(e["kanonas"] for e in d["epipla"])
    assert kanones == ["BED", "DESK"]
    assert d["epipla_xoris_kanona"] == {}
    e = next(e for e in d["epipla"] if e["kanonas"] == "BED")
    assert (e["x_m"], e["y_m"]) == (2.5, 1.0)
    assert all(s["telikh_thesi"] is True for s in e["simeia"])
    assert [x["global_id"] for x in d["epipla"]] == sorted(x["global_id"] for x in d["epipla"])


def _montelo_loutro(
    *, me_mpaniera: bool = True, typos_mono_sto_type: bool = False, anafora: bool = False
) -> ifcopenshell.file:
    f = ifcopenshell.api.project.create_file(version="IFC4")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="p")
    domatio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSpace", name="Λουτρό")
    niptiras: Any = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSanitaryTerminal", name="Νιπτήρας")
    niptiras.PredefinedType = "WASHHANDBASIN"
    ifcopenshell.api.spatial.assign_container(f, products=[niptiras], relating_structure=domatio)
    if me_mpaniera:
        mpaniera: Any = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSanitaryTerminal", name="Μπανιέρα")
        if typos_mono_sto_type:
            t = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSanitaryTerminalType", name="Μπανιέρα 170")
            t.PredefinedType = "BATH"
            mpaniera.PredefinedType = "NOTDEFINED"
            ifcopenshell.api.type.assign_type(f, related_objects=[mpaniera], relating_type=t)
        else:
            mpaniera.PredefinedType = "BATH"
        if anafora:
            ifcopenshell.api.spatial.reference_structure(f, products=[mpaniera], relating_structure=domatio)
        else:
            ifcopenshell.api.spatial.assign_container(f, products=[mpaniera], relating_structure=domatio)
    return f


def test_priza_se_loutro_me_mpaniera_den_einai_teliki() -> None:
    d = protasi(_montelo_loutro())
    simeia = d["epipla"][0]["simeia"]
    prizes = [s for s in simeia if s["klasi"] == "IfcOutlet"]
    fota = [s for s in simeia if s["klasi"] == "IfcLightFixture"]
    assert prizes and all(s["telikh_thesi"] is False and "ΕΛΟΤ 60364-7-701" in s["sxolio"] for s in prizes)
    assert fota and all(s["telikh_thesi"] is True for s in fota)


def test_priza_se_domatio_xoris_mpaniera_einai_teliki() -> None:
    d = protasi(_montelo_loutro(me_mpaniera=False))
    simeia = d["epipla"][0]["simeia"]
    assert all(s["telikh_thesi"] is True for s in simeia)
    assert all("ΕΛΟΤ 60364-7-701" not in s["sxolio"] for s in simeia)


def test_mpaniera_typos_mono_sto_type_object() -> None:
    """Μπανιέρα με occurrence NOTDEFINED και IfcSanitaryTerminalType = BATH: η πρίζα του νιπτήρα δεν είναι τελική."""
    d = protasi(_montelo_loutro(typos_mono_sto_type=True))
    prizes = [s for s in d["epipla"][0]["simeia"] if s["klasi"] == "IfcOutlet"]
    assert prizes and all(s["telikh_thesi"] is False and "ΕΛΟΤ 60364-7-701" in s["sxolio"] for s in prizes)


def test_mpaniera_me_anafora_sto_xoro() -> None:
    """Μπανιέρα με IfcRelReferencedInSpatialStructure (όχι ένταξη) μετρά κι αυτή."""
    d = protasi(_montelo_loutro(anafora=True))
    prizes = [s for s in d["epipla"][0]["simeia"] if s["klasi"] == "IfcOutlet"]
    assert prizes and all(s["telikh_thesi"] is False for s in prizes)
