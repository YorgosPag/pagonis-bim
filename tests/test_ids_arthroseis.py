"""ΚΙΝ-01-Α (#338): το IDS `ids/ARTHROSEIS.ids` (κάθε ανοιγόμενο φύλλο έχει OperationType ή PAGONIS_Arthrosi).

Συνθετικό IFC που το περνά, και μεταλλάξεις που κοκκινίζουν ακριβώς τον κανόνα που πρέπει.
Κανένα αρχείο μοντέλου στο git.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ifcopenshell.api.aggregate
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.unit
import pytest

from pagonis_bim.ids import elegxos

IDS = Path(__file__).resolve().parents[1] / "ids" / "ARTHROSEIS.ids"

PLIRES = {"JointType": "PRISMATIC", "LowerLimit": 0.0, "UpperLimit": 0.4, "DefaultValue": 0.0, "Mode": "ANOIGMA"}


def _ifc(diadromi: Path, *, xoris: frozenset[str] = frozenset()) -> Path:
    f = ifcopenshell.api.project.create_file(version="IFC4X3_ADD2")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="P")
    ifcopenshell.api.unit.assign_unit(f)
    api = ifcopenshell.api

    def arthrosi(el: Any, idiotites: dict[str, Any]) -> None:
        ps = api.pset.add_pset(f, product=el, name="PAGONIS_Arthrosi")
        api.pset.edit_pset(f, pset=ps, properties=idiotites)

    def fyllo(goneas: Any) -> Any:
        m = api.root.create_entity(f, ifc_class="IfcMember", name="ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_1")
        api.aggregate.assign_object(f, products=[m], relating_object=goneas)
        return m

    porta = api.root.create_entity(f, ifc_class="IfcDoor", name="Π1")
    if "porta-op" not in xoris:
        porta.OperationType = "SINGLE_SWING_LEFT"
    fyllo(porta)

    par = api.root.create_entity(f, ifc_class="IfcWindow", name="Π2")
    if "par-op" not in xoris:
        par.PartitioningType = "SINGLE_PANEL"
    fyllo(par)

    # μη τυποποιημένη πόρτα: USERDEFINED + PAGONIS_Arthrosi
    eid = api.root.create_entity(f, ifc_class="IfcDoor", name="Π3")
    eid.OperationType, eid.UserDefinedOperationType = "USERDEFINED", "ΑΝΑΚΛΙΣΗ_45"
    if "eidiki-arth" not in xoris:
        arthrosi(eid, {**PLIRES, "JointType": "REVOLUTE", "UpperLimit": 45.0, "Mode": "ANAKLISI"})

    ntoulapi = api.root.create_entity(f, ifc_class="IfcFurniture", name="Ντουλάπι")
    ft = fyllo(ntoulapi)
    if "epiplo-arth" not in xoris:
        arthrosi(ft, PLIRES)
    elif "epiplo-misi" in xoris:
        arthrosi(ft, {"JointType": "PRISMATIC"})
    if "lathos-joint" in xoris:
        arthrosi(api.root.create_entity(f, ifc_class="IfcFurniture", name="Χ"), {**PLIRES, "JointType": "SPIRAL"})
    f.write(str(diadromi))
    return diadromi


def _apotyxies(tmp_path: Path, **kw: Any) -> dict[str, int]:
    r = elegxos(_ifc(tmp_path / "m.ifc", **kw), IDS)
    return {p["onoma"][:3]: p["apotyxies"] for p in r.dedomena["prodiagrafes"] if p["apotyxies"]}


def test_to_ids_anoigei_kai_exei_epta_prodiagrafes(tmp_path: Path) -> None:
    r = elegxos(_ifc(tmp_path / "m.ifc"), IDS)
    assert r.dedomena["synopsi"]["prodiagrafes"] == 7
    assert r.dedomena["pigi_ids"]["ekdosi"] == "1.0"


def test_plires_montelo_perna(tmp_path: Path) -> None:
    assert _apotyxies(tmp_path) == {}


@pytest.mark.parametrize(
    ("xoris", "anamenetai"),
    [
        ({"porta-op"}, {"A01": 1}),
        ({"par-op"}, {"A02": 1}),
        ({"eidiki-arth"}, {"A03": 1}),
        ({"epiplo-arth"}, {"A05": 1}),
        ({"epiplo-arth", "epiplo-misi"}, {"A05": 1, "A06": 1}),
        ({"lathos-joint"}, {"A06": 1}),
    ],
)
def test_elleipsi_kokkinizei_ton_kanona(tmp_path: Path, xoris: set[str], anamenetai: dict[str, int]) -> None:
    assert _apotyxies(tmp_path, xoris=frozenset(xoris)) == anamenetai
