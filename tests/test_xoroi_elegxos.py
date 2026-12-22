"""Έλεγχος δωματίων στο IFC (ΧΩΡ-01 φάση β, #241)."""

from __future__ import annotations

import argparse
from pathlib import Path

import ifcopenshell
import ifcopenshell.api

from pagonis_bim.domatia.elegxos import elegxe
from pagonis_bim.entoles import xoroi_elegxos


def _ifc(tmp: Path, *, pset: bool, diplo: bool) -> Path:
    f = ifcopenshell.api.run("project.create_file", version="IFC4")
    api = ifcopenshell.api
    api.run("root.create_entity", f, ifc_class="IfcProject", name="p")
    for i in range(2 if diplo else 1):
        s = api.run("root.create_entity", f, ifc_class="IfcSpace", name="Α1-01")
        s.ObjectType = "ΔΩΜΑΤΙΟ"
        if pset and i == 0:
            ps = api.run("pset.add_pset", f, product=s, name="Pset_SpaceCommon")
            api.run("pset.edit_pset", f, pset=ps, properties={"Reference": "Α1-01", "Category": "ΔΙΑΜΟΝΗ"})
    p = tmp / "m.ifc"
    f.write(str(p))
    return p


def test_ευρηματα(tmp_path: Path) -> None:
    f = ifcopenshell.open(str(_ifc(tmp_path, pset=False, diplo=True)))
    kod = {e["kodikos"] for e in elegxe(f)}
    assert {"XOR-PSET", "XOR-QTO", "XOR-ZONI", "XOR-DIPLO", "XOR-ORIO"} <= kod


def test_entoli_kodikos_exodou(tmp_path: Path) -> None:
    p = _ifc(tmp_path, pset=True, diplo=False)
    out = tmp_path / "a.json"
    assert xoroi_elegxos.trexe(argparse.Namespace(ifc=str(p), json_arxeio=str(out))) == 1
    assert out.is_file()
    assert xoroi_elegxos.trexe(argparse.Namespace(ifc=str(p), json_arxeio=str(out))) == 2  # δεν αντικαθιστά
    assert xoroi_elegxos.trexe(argparse.Namespace(ifc=str(tmp_path / "x.ifc"), json_arxeio=None)) == 2


def _athroisma_ifc(net: float, gross: float | None) -> ifcopenshell.file:
    api = ifcopenshell.api
    f = ifcopenshell.api.run("project.create_file", version="IFC4")
    api.run("root.create_entity", f, ifc_class="IfcProject", name="p")
    d = api.run("root.create_entity", f, ifc_class="IfcSpace", name="Α1-01")
    d.ObjectType = "ΔΩΜΑΤΙΟ"
    q = api.run("pset.add_qto", f, product=d, name="Qto_SpaceBaseQuantities")
    api.run("pset.edit_qto", f, qto=q, properties={"NetFloorArea": net})
    z = api.run("root.create_entity", f, ifc_class="IfcZone", name="ΔΩΜΑΤΙΑ Α1")
    z.ObjectType = "ΔΩΜΑΤΙΑ_ΑΚΙΝΗΤΟΥ"
    api.run("group.assign_group", f, products=[d], group=z)
    if gross is not None:
        s = api.run("root.create_entity", f, ifc_class="IfcSpace", name="Α1")
        qn = api.run("pset.add_qto", f, product=s, name="Qto_SpaceBaseQuantities")
        api.run("pset.edit_qto", f, qto=qn, properties={"GrossFloorArea": gross})
    return f


def _athroisma(f: ifcopenshell.file, **kw: float) -> list[dict[str, str]]:
    return [e for e in elegxe(f, **kw) if e["kodikos"] == "XOR-ATHROISMA"]


def test_athroisma_entos_orion() -> None:
    assert _athroisma(_athroisma_ifc(80.0, 100.0)) == []


def test_athroisma_ektos_orion() -> None:
    ev = _athroisma(_athroisma_ifc(50.0, 100.0))
    assert len(ev) == 1 and "50.0%" in ev[0]["keimeno"] and "50.00" in ev[0]["keimeno"]
    assert len(_athroisma(_athroisma_ifc(99.0, 100.0))) == 1


def test_athroisma_orio_apo_rythmisi() -> None:
    f = _athroisma_ifc(50.0, 100.0)
    assert _athroisma(f, athroisma_elaxisto=0.4) == []


def test_athroisma_xoris_xoro_nok() -> None:
    ev = _athroisma(_athroisma_ifc(50.0, None))
    assert len(ev) == 1 and "δεν βρέθηκε" in ev[0]["keimeno"]


def test_koinoxrista_xoris_athroisma_kai_xoris_xor_zoni() -> None:
    f = _athroisma_ifc(80.0, 100.0)
    api = ifcopenshell.api
    d = api.run("root.create_entity", f, ifc_class="IfcSpace", name="06-Κ-03")
    d.ObjectType = "ΔΩΜΑΤΙΟ"
    z = api.run("root.create_entity", f, ifc_class="IfcZone", name="ΚΟΙΝΟΧΡΗΣΤΑ")
    z.ObjectType = "ΔΩΜΑΤΙΑ_ΑΚΙΝΗΤΟΥ"
    api.run("group.assign_group", f, products=[d], group=z)
    ev = [e for e in elegxe(f) if e["onoma"] in ("06-Κ-03", "ΚΟΙΝΟΧΡΗΣΤΑ")]
    assert not [e for e in ev if e["kodikos"] in ("XOR-ZONI", "XOR-ATHROISMA")]


def test_orio_dapedou(tmp_path: Path) -> None:
    f = ifcopenshell.open(str(_ifc(tmp_path, pset=True, diplo=False)))
    assert "XOR-ORIO" in {e["kodikos"] for e in elegxe(f)}
    sp = f.by_type("IfcSpace")[0]
    pl = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcSlab", name="Π")
    f.create_entity(
        "IfcRelSpaceBoundary", GlobalId=ifcopenshell.guid.new(), RelatingSpace=sp, RelatedBuildingElement=pl,
        PhysicalOrVirtualBoundary="PHYSICAL", InternalOrExternalBoundary="INTERNAL",
    )  # fmt: skip
    assert "XOR-ORIO" not in {e["kodikos"] for e in elegxe(f)}
