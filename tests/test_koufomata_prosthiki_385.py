"""#385, σημεία 3 και 4: `ParentGlobalId` έξω από το κούφωμα → προειδοποίηση· αρνητική επικάλυψη → κωδικός 2.
Μόνο ΣΥΝΘΕΤΙΚΟ IFC (κανένα δεδομένο του έργου)."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import ifcopenshell
import pytest

from pagonis_bim.entoles import koufomata_prosthiki as entoli
from pagonis_bim.koufomata.prosthiki import prosthiki
from test_koufomata_prosthiki import LISTA, _arthrosi, _tag, ftiaxe


def _eisodos(tmp_path: Path, goneas: str | None) -> tuple[Path, Path]:
    eis = tmp_path / "e.ifc"
    ftiaxe(eis)
    f = ifcopenshell.open(str(eis))
    porta = _tag(f, "Π1.01")
    idiotites = [f.createIfcPropertySingleValue("JointType", None, f.createIfcLabel("REVOLUTE"), None)]
    if goneas is not None:
        g = goneas if goneas != "τοίχος" else f.by_type("IfcWall")[0].GlobalId
        idiotites.append(f.createIfcPropertySingleValue("ParentGlobalId", None, f.createIfcLabel(g), None))
    _arthrosi(f, porta, idiotites)
    f.write(str(eis))
    lista = tmp_path / "l.json"
    lista.write_text(json.dumps({"koufomata": [LISTA["koufomata"][0]]}, ensure_ascii=False), encoding="utf-8")
    return eis, lista


def test_goneas_ekso_apo_to_koufoma_proeidopoiisi(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Ο γονέας είναι ο τοίχος (όχι μέρος του προτύπου): η γραμμή γράφεται κανονικά, με προειδοποίηση στην αναφορά
    και στο stderr· ο κωδικός εξόδου δεν αλλάζει από αυτό."""
    eis, lista = _eisodos(tmp_path, "τοίχος")
    toixos = ifcopenshell.open(str(eis)).by_type("IfcWall")[0].GlobalId
    an = prosthiki(eis, tmp_path / "x.ifc", lista=lista)
    (g,) = an["nea_koufomata"]
    assert g["energeia"] == "neo"
    (m,) = g["proeidopoiiseis"]
    assert toixos in m and "ParentGlobalId" in m
    sub = argparse.ArgumentParser().add_subparsers()
    a = entoli.parser(sub).parse_args([str(eis), str(tmp_path / "y.ifc"), "--lista", str(lista)])
    entoli.trexe(a)
    assert f"⚠ {g['kodikos']}" in capsys.readouterr().err


@pytest.mark.parametrize("goneas", [None, "μέσα"])
def test_xoris_proeidopoiisi(tmp_path: Path, goneas: str | None) -> None:
    """Χωρίς ParentGlobalId, ή με γονέα το ίδιο το πρότυπο: κανένα κλειδί `proeidopoiiseis` (ίδια αναφορά με πριν)."""
    eis, lista = _eisodos(tmp_path, None)
    if goneas:
        f = ifcopenshell.open(str(eis))
        porta = _tag(f, "Π1.01")
        (pset,) = [p for p in f.by_type("IfcPropertySet") if p.Name == "PAGONIS_Arthrosi"]
        pset.HasProperties = [
            *pset.HasProperties,
            f.createIfcPropertySingleValue("ParentGlobalId", None, f.createIfcLabel(porta.GlobalId), None),
        ]
        f.write(str(eis))
    (g,) = prosthiki(eis, tmp_path / "x.ifc", lista=lista)["nea_koufomata"]
    assert g["energeia"] == "neo" and "proeidopoiiseis" not in g


@pytest.mark.parametrize("timi", [-1.0, math.nan])
def test_arnitiki_epikalypsi_kodikos_2(tmp_path: Path, timi: float, capsys: pytest.CaptureFixture[str]) -> None:
    eis, lista = _eisodos(tmp_path, None)
    with pytest.raises(ValueError, match="≥ 0"):
        prosthiki(eis, tmp_path / "x.ifc", lista=lista, epikalypsi_preki_podia_xil=timi)
    assert not (tmp_path / "x.ifc").exists()
    sub = argparse.ArgumentParser().add_subparsers()
    a = entoli.parser(sub).parse_args([str(eis), str(tmp_path / "y.ifc"), "--epikalypsi-preki-podia-xil", str(timi)])
    assert entoli.trexe(a) == 2
    assert "≥ 0" in capsys.readouterr().err
    assert (
        prosthiki(eis, tmp_path / "z.ifc", lista=lista, epikalypsi_preki_podia_xil=0.0)["synolo"]["nea_koufomata"] == 1
    )
