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
    assert {"XOR-PSET", "XOR-QTO", "XOR-ZONI", "XOR-DIPLO"} <= kod


def test_entoli_kodikos_exodou(tmp_path: Path) -> None:
    p = _ifc(tmp_path, pset=True, diplo=False)
    out = tmp_path / "a.json"
    assert xoroi_elegxos.trexe(argparse.Namespace(ifc=str(p), json_arxeio=str(out))) == 1
    assert out.is_file()
    assert xoroi_elegxos.trexe(argparse.Namespace(ifc=str(p), json_arxeio=str(out))) == 2  # δεν αντικαθιστά
    assert xoroi_elegxos.trexe(argparse.Namespace(ifc=str(tmp_path / "x.ifc"), json_arxeio=None)) == 2
