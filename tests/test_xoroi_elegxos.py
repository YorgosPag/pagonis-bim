"""Έλεγχος δωματίων στο IFC (ΧΩΡ-01 φάση β, #241)."""

from __future__ import annotations

import argparse
from pathlib import Path

import ifcopenshell
import ifcopenshell.api

from pagonis_bim.domatia.elegxos import elegxe, elegxe_athroisma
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
    assert {"XOR-PSET", "XOR-QTO", "XOR-ZONI", "XOR-DIPLO"} <= kod


def test_entoli_kodikos_exodou(tmp_path: Path) -> None:
    p = _ifc(tmp_path, pset=True, diplo=False)
    out = tmp_path / "a.json"
    assert xoroi_elegxos.trexe(argparse.Namespace(ifc=str(p), json_arxeio=str(out))) == 1
    assert out.is_file()
    assert xoroi_elegxos.trexe(argparse.Namespace(ifc=str(p), json_arxeio=str(out))) == 2  # δεν αντικαθιστά
    assert xoroi_elegxos.trexe(argparse.Namespace(ifc=str(tmp_path / "x.ifc"), json_arxeio=None)) == 2


def _athroisma_ifc(net: float, gross: float) -> ifcopenshell.file:
    api = ifcopenshell.api
    f = ifcopenshell.api.run("project.create_file", version="IFC4")
    api.run("root.create_entity", f, ifc_class="IfcProject", name="p")
    nok = api.run("root.create_entity", f, ifc_class="IfcSpace", name="A-DI-3.01")
    api.run(
        "pset.edit_qto",
        f,
        qto=api.run("pset.add_qto", f, product=nok, name="Qto_SpaceBaseQuantities"),
        properties={"GrossFloorArea": float(gross)},
    )
    r = api.run("root.create_entity", f, ifc_class="IfcSpace", name="A-DI-3.01-R01")
    r.ObjectType = "ΔΩΜΑΤΙΟ"
    api.run(
        "pset.edit_qto",
        f,
        qto=api.run("pset.add_qto", f, product=r, name="Qto_SpaceBaseQuantities"),
        properties={"NetFloorArea": float(net)},
    )
    z = api.run("root.create_entity", f, ifc_class="IfcZone", name="ΔΩΜΑΤΙΑ A-DI-3.01")
    z.ObjectType = "ΔΩΜΑΤΙΑ_ΑΚΙΝΗΤΟΥ"
    api.run("group.assign_group", f, products=[r], group=z)
    return f


def test_athroisma_ektos_oriou() -> None:
    ev = [e for e in elegxe(_athroisma_ifc(50.0, 100.0)) if e["kodikos"] == "XOR-ATHROISMA"]
    assert len(ev) == 1 and ev[0]["onoma"] == "A-DI-3.01" and "50.0 %" in ev[0]["keimeno"]
    assert ev[0]["globalid"]


def test_athroisma_entos_oriou() -> None:
    assert not [e for e in elegxe(_athroisma_ifc(80.0, 100.0)) if e["kodikos"] == "XOR-ATHROISMA"]
    assert [e for e in elegxe(_athroisma_ifc(96.0, 100.0)) if e["kodikos"] == "XOR-ATHROISMA"]
    assert not elegxe_athroisma(_athroisma_ifc(50.0, 100.0), orio=(40.0, 60.0))


def test_isexternal() -> None:
    from pagonis_bim.domatia.katigoria import einai_exoterikos

    for o in ("ΗΜΙΥΠΑΙΘΡΙΟΣ", "Εξώστης", "ΔΩΜΑ", "ΜΠΑΛΚΟΝΙ"):
        assert einai_exoterikos(o)
    for o in ("ΔΩΜΑΤΙΟ 1", "ΣΑΛΟΝΙ", "ΛΟΥΤΡΟ", "", None):
        assert not einai_exoterikos(o)
